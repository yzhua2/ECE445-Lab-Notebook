/* U4 bring-up benchmark, NUCLEO-F072RB + NanoVNA RF Rev A1.
 * No HAL, no RTOS, no RF mixers required. No board measurements are simulated.
 * CMSIS register definitions: ST cmsis-device-f0; core: ARM CMSIS 5.9.0.
 *
 * v2.2: adds RF <Hz> [IF_Hz] / RF OFF (CLK1 = RF, CLK0 = LO = RF + IF) for the
 * R4 mixers. Everything else is the v2.1 R4 build.
 *
 * PORT TO NanoVNA_RF_MCU R4 (4th board, on-board STM32F072CBT6), from the
 * PCB-R2 port of v2.1. Pin nets were read from the R4 Gerber
 * (NanoVNA_RF_MCU_R4_gerber, KiCad 10.0.6, 2026-11-04):
 *   - CODEC_RESET_N: PB14 (pin 27) -> U4 pin 31, R7 pull-up to 3V3.
 *     (PCB-R2 used PB0; PB0 is unconnected on R4.)
 *   - I2C1 PB8/PB9 (pins 45/46) -> U3 pins 4/5 and U4 pins 9/10, R90/R91 pull-ups.
 *   - I2S2 slave: PB12 WCLK <- U4.3, PB13 BCLK <- U4.2, PB15 SD <- U4.5.
 *   - MCLK: U3 CLK2 (pin 6) -> R62 -> U4 pin 1. Only CLK2 is enabled.
 *   - PC link: USART3 on J105 (pin 1 GND, pin 2 PB10 = MCU TX, pin 3 PB11 = MCU RX), AF4.
 *   - PA4 (TONE) and PA5 (LED) are unconnected on R4; inject a signal instead.
 *   - ADC L = IN2L(+) - IN2R(-). On R4 IN2L = REF_N and IN2R = REF_P, so the
 *     sign of the reference channel is inverted vs PCB-R2. Frequency and
 *     amplitude are unaffected. U7 OUT_A (pad 3) -> R28 -> C40 -> REF_P.
 * The HELP banner text is unchanged so the existing v2.1 PC console accepts it.
 */
#include "stm32f072xb.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "clock_plan.h"

#define RST_PIN 14U         /* PB14 (pin 27) = CODEC_RESET_N on R4 */
#define UART USART3         /* J105 */

#define FRAMES 2048U
#define CODEC_ADDR 0x18U
#define CLOCK_ADDR 0x60U
uint32_t SystemCoreClock = 48000000U;
static volatile uint32_t ticks;
static int16_t samples[FRAMES * 2U];
static volatile bool dma_done, dma_bad;
static volatile uint32_t dma_final_count, capture_spi_status;
static bool initialized;
static bool external_clock;
static bool codec_held_reset;
static uint32_t clock_requested_hz;
/* RF test source (v2.2): CLK1 = RF, CLK0 = LO = RF + IF. 0 = off. */
static uint32_t rf_hz, rf_if_hz;
static const char *clock_state = "UNVERIFIED";
static uint32_t tone_requested_hz, tone_requested_mvpp;
static const char *last_error = "NONE";
static uint8_t codec_page = 0xff;

void SysTick_Handler(void) { ++ticks; }
static void delay_ms(uint32_t ms) { uint32_t t = ticks; while (ticks - t < ms) {} }
#include "demo_tone.h"
static void putc_uart(char c) { while (!(UART->ISR & USART_ISR_TXE)) {} UART->TDR = (uint8_t)c; }
static void puts_uart(const char *s) { while (*s) putc_uart(*s++); }
static void line(const char *s) { puts_uart(s); puts_uart("\r\n"); }
static void number(int32_t n) {
    char buf[12]; unsigned len = 0; uint32_t v;
    if (n < 0) { putc_uart('-'); v = (uint32_t)(-(n + 1)) + 1U; } else v = (uint32_t)n;
    do { buf[len++] = (char)('0' + v % 10U); v /= 10U; } while (v);
    while (len) putc_uart(buf[--len]);
}
static void hex8(uint8_t v) { const char *h = "0123456789ABCDEF"; putc_uart(h[v >> 4]); putc_uart(h[v & 15]); }
static bool same(const char *a, const char *b) { while (*a && *a == *b) { ++a; ++b; } return *a == *b; }
static bool starts(const char *s, const char *prefix) {
    while (*prefix) { if (*s++ != *prefix++) return false; }
    return true;
}
static bool fail(const char *s) { last_error = s; return false; }
static void error_line(void) { puts_uart("ERROR,"); line(last_error); }

static void gpio_mode(GPIO_TypeDef *g, unsigned pin, unsigned mode, unsigned af) {
    g->MODER = (g->MODER & ~(3UL << (2U * pin))) | (mode << (2U * pin));
    g->AFR[pin / 8U] = (g->AFR[pin / 8U] & ~(15UL << (4U * (pin % 8U)))) | (af << (4U * (pin % 8U)));
}
static void hardware_init(void) {
    RCC->CR |= RCC_CR_HSION;
    while (!(RCC->CR & RCC_CR_HSIRDY)) {}
    FLASH->ACR = FLASH_ACR_PRFTBE | FLASH_ACR_LATENCY;
    RCC->CFGR = RCC_CFGR_PLLMUL12; /* 8MHz HSI / 2 * 12 = 48MHz. APB=48MHz. */
    RCC->CR |= RCC_CR_PLLON;
    while (!(RCC->CR & RCC_CR_PLLRDY)) {}
    RCC->CFGR |= RCC_CFGR_SW_PLL;
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_PLL) {}
    (void)SysTick_Config(48000U);
    RCC->AHBENR |= RCC_AHBENR_GPIOAEN | RCC_AHBENR_GPIOBEN | RCC_AHBENR_DMA1EN;
    RCC->APB1ENR |= RCC_APB1ENR_USART3EN | RCC_APB1ENR_I2C1EN | RCC_APB1ENR_SPI2EN;
    RCC->APB2ENR |= RCC_APB2ENR_SYSCFGEN;
    (void)RCC->APB1ENR;
    gpio_mode(GPIOB, 10, 2, 4); gpio_mode(GPIOB, 11, 2, 4); /* USART3 TX/RX on J105, AF4 */
    GPIOB->PUPDR = (GPIOB->PUPDR & ~(3UL << 22)) | (1UL << 22); /* RX pull-up when adapter is absent */
    gpio_mode(GPIOA, 5, 1, 0); /* Nucleo LED pin; not connected on R4 */
    UART->BRR = (48000000U + 57600U) / 115200U;
    UART->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE;
    gpio_mode(GPIOB, 8, 2, 1); gpio_mode(GPIOB, 9, 2, 1);
    GPIOB->OTYPER |= (1UL << 8) | (1UL << 9);
    GPIOB->OSPEEDR |= (3UL << 16) | (3UL << 18);
    /* No MCU pull-ups: RF-board R90/R91 pull I2C to its own 3V3. */
    GPIOB->PUPDR &= ~((3UL << 16) | (3UL << 18));
    GPIOB->BSRR = 1UL << RST_PIN; /* Release RESET (external R7 pull-up). */
    GPIOB->OTYPER |= 1UL << RST_PIN;
    gpio_mode(GPIOB, RST_PIN, 1, 0);
    gpio_mode(GPIOB, 12, 2, 0); gpio_mode(GPIOB, 13, 2, 0); gpio_mode(GPIOB, 15, 2, 0);
    RCC->CFGR3 &= ~RCC_CFGR3_I2C1SW; /* independent 8MHz HSI I2C kernel */
    I2C1->CR1 = 0;
    /* Standard-mode timing: prescaler2, SCL low5us/high4us plus synchronization/filter delays. */
    I2C1->TIMINGR = 0x10420F13U;
    I2C1->CR1 = I2C_CR1_PE;
    SYSCFG->CFGR1 &= ~SYSCFG_CFGR1_SPI2_DMA_RMP; /* SPI2_RX default DMA1 channel4 */
    NVIC_SetPriority(DMA1_Channel4_5_6_7_IRQn, 0);
    NVIC_EnableIRQ(DMA1_Channel4_5_6_7_IRQn);
}

static void i2c_recover(void) {
    I2C1->CR2 |= I2C_CR2_STOP;
    I2C1->CR1 &= ~I2C_CR1_PE;
    I2C1->ICR = 0xffffffffU;
    I2C1->CR1 |= I2C_CR1_PE;
}
static bool i2c_wait(uint32_t flags) {
    uint32_t t = ticks;
    while (true) {
        uint32_t s = I2C1->ISR;
        if (s & (I2C_ISR_NACKF | I2C_ISR_BERR | I2C_ISR_ARLO | I2C_ISR_OVR)) {
            /* A bus fault must not be reported as an ordinary address NACK. */
            const char *e = (s & (I2C_ISR_BERR | I2C_ISR_ARLO | I2C_ISR_OVR)) ?
                            "I2C_BUS_ERROR" : "I2C_NACK";
            i2c_recover(); return fail(e);
        }
        if (s & flags) return true;
        if (ticks - t > 25U) { i2c_recover(); return fail("I2C_TIMEOUT"); }
    }
}
static bool i2c_start(uint8_t addr, unsigned n, bool read, bool autoend) {
    uint32_t t = ticks;
    while (I2C1->ISR & I2C_ISR_BUSY) {
        if (ticks - t > 25U) { i2c_recover(); return fail("I2C_BUSY_CHECK_POWER_GND_PULLUPS"); }
    }
    I2C1->ICR = 0xffffffffU;
    I2C1->CR2 = ((uint32_t)addr << 1) | (n << I2C_CR2_NBYTES_Pos) | I2C_CR2_START |
                (read ? I2C_CR2_RD_WRN : 0U) | (autoend ? I2C_CR2_AUTOEND : 0U);
    return true;
}
static bool probe(uint8_t addr) {
    if (!i2c_start(addr, 0, false, true)) return false;
    if (!i2c_wait(I2C_ISR_STOPF)) return false;
    I2C1->ICR = I2C_ICR_STOPCF; return true;
}
static bool write_block(uint8_t addr, uint8_t reg, const uint8_t *data, unsigned len) {
    if (!i2c_start(addr, len + 1U, false, true)) return false;
    if (!i2c_wait(I2C_ISR_TXIS)) return false;
    I2C1->TXDR = reg;
    for (unsigned i = 0; i < len; ++i) { if (!i2c_wait(I2C_ISR_TXIS)) return false; I2C1->TXDR = data[i]; }
    if (!i2c_wait(I2C_ISR_STOPF)) return false;
    I2C1->ICR = I2C_ICR_STOPCF; return true;
}
static bool write_reg(uint8_t addr, uint8_t reg, uint8_t value) { return write_block(addr, reg, &value, 1); }
static bool read_reg(uint8_t addr, uint8_t reg, uint8_t *value) {
    if (!i2c_start(addr, 1, false, false)) return false;
    if (!i2c_wait(I2C_ISR_TXIS)) return false;
    I2C1->TXDR = reg;
    if (!i2c_wait(I2C_ISR_TC)) return false;
    /* Repeated START; BUSY is intentionally already set. */
    I2C1->CR2 = ((uint32_t)addr << 1) | (1UL << I2C_CR2_NBYTES_Pos) |
                I2C_CR2_RD_WRN | I2C_CR2_AUTOEND | I2C_CR2_START;
    if (!i2c_wait(I2C_ISR_RXNE)) return false;
    *value = (uint8_t)I2C1->RXDR;
    if (!i2c_wait(I2C_ISR_STOPF)) return false;
    I2C1->ICR = I2C_ICR_STOPCF; return true;
}
static void hold_codec_reset(void) {
    initialized = false; codec_page = 0xff;
    codec_held_reset = true;
    GPIOB->BSRR = 1UL << (RST_PIN + 16); delay_ms(2);
}
static void reset_codec(void) {
    hold_codec_reset();
    GPIOB->BSRR = 1UL << RST_PIN; delay_ms(2);
    codec_held_reset = false;
}
static void check_chip(bool codec) {
    /* Address-only transaction: no register writes or clock/ADC setup. */
    if (codec && codec_held_reset) {
        GPIOB->BSRR = 1UL << RST_PIN;
        /* TI reset initialization takes 1 ms; keep a 2 ms settling margin. */
        delay_ms(2); codec_held_reset = false;
        line("INFO,CODEC_RESET_RELEASED");
    }
    uint8_t address = codec ? CODEC_ADDR : CLOCK_ADDR;
    last_error = "NONE";
    bool ack = probe(address);
    if (!ack && !same(last_error, "I2C_NACK")) {
        initialized = false;
        error_line(); return;
    }
    if (codec && !ack) { initialized = false; codec_page = 0xff; }
    puts_uart(ack ? "ACK,0x" : "NACK,0x"); hex8(address); line("");
    line(codec ? "OK,CHECK,U4" : "OK,CHECK,U3");
}
static bool page(uint8_t p) {
    if (codec_page == p) return true;
    if (!write_reg(CODEC_ADDR, 0, p)) { codec_page = 0xff; return false; }
    codec_page = p; return true;
}
static bool cw(uint8_t p, uint8_t r, uint8_t v) { return page(p) && write_reg(CODEC_ADDR, r, v); }
static bool cr(uint8_t p, uint8_t r, uint8_t *v) { return page(p) && read_reg(CODEC_ADDR, r, v); }
static bool checked(uint8_t p, uint8_t r, uint8_t v, uint8_t mask) {
    uint8_t actual;
    if (!cw(p, r, v) || !cr(p, r, &actual)) return false;
    if ((actual & mask) != (v & mask)) {
        puts_uart("INFO,READBACK_MISMATCH,"); hex8(p); putc_uart(','); hex8(r);
        putc_uart(','); hex8(v); putc_uart(','); hex8(actual); line("");
        return fail("CODEC_REGISTER_READBACK");
    }
    return true;
}

static bool clock_check(uint8_t reg, uint8_t expected) {
    uint8_t actual;
    if (!read_reg(CLOCK_ADDR, reg, &actual)) return false;
    if (actual != expected) return fail("SI5351_REGISTER_READBACK");
    return true;
}
static bool disable_si5351(void) {
    clock_state = "UNVERIFIED"; clock_requested_hz = 0; rf_hz = rf_if_hz = 0;
    /* Attempt both writes even if the first transaction fails. */
    bool oe = write_reg(CLOCK_ADDR, 3, 0xff);
    const char *oe_error = last_error;
    bool pd = write_reg(CLOCK_ADDR, 18, 0x80);
    if (!oe) return fail(oe_error);
    if (!pd || !clock_check(3, 0xff) || !clock_check(18, 0x80)) return false;
    clock_state = "OFF";
    return true;
}
static void clock_cleanup_after_error(void) {
    const char *cause = last_error;
    (void)disable_si5351(); /* Best effort only if device/bus has failed. */
    last_error = cause;
}
static bool configure_si5351(uint32_t hz) {
    ClockPlan plan;
    if (!clock_make_plan(hz, &plan)) return fail("CLOCK_RANGE_1000000_TO_30000000_HZ");
    clock_state = "UNVERIFIED"; clock_requested_hz = 0; rf_hz = rf_if_hz = 0;
    uint8_t s; uint32_t t = ticks;
    do {
        if (!read_reg(CLOCK_ADDR, 0, &s)) return false;
        if (!(s & 0x80)) break;
        if (ticks - t > 500U) return fail("SI5351_SYS_INIT_TIMEOUT");
    } while (true);
    /* AN619: PLLB remains 26MHz*24=624MHz; only MS2 varies. */
    static const uint8_t pll_b[] = {0, 1, 0, 0x0a, 0, 0, 0, 0};
    if (!write_reg(CLOCK_ADDR, 3, 0xff) || !write_reg(CLOCK_ADDR, 16, 0x80) ||
        !write_reg(CLOCK_ADDR, 17, 0x80) || !write_reg(CLOCK_ADDR, 18, 0x80) ||
        !write_reg(CLOCK_ADDR, 19, 0x80) || !write_reg(CLOCK_ADDR, 20, 0x80) ||
        !write_reg(CLOCK_ADDR, 21, 0x80) || !write_reg(CLOCK_ADDR, 22, 0x80) ||
        !write_reg(CLOCK_ADDR, 23, 0xc0) || /* unused CLK7 off; FBB integer mode */
        !write_reg(CLOCK_ADDR, 15, 0x00) || !write_reg(CLOCK_ADDR, 183, 0x92) ||
        !write_block(CLOCK_ADDR, 34, pll_b, sizeof pll_b) ||
        !write_block(CLOCK_ADDR, 58, plan.ms2, sizeof plan.ms2) ||
        !write_reg(CLOCK_ADDR, 18, plan.control)) return false;
    /* Read back the divider and source configuration before enabling output. */
    for (unsigned i = 0; i < 8; ++i) {
        if (!clock_check((uint8_t)(34U + i), pll_b[i]) ||
            !clock_check((uint8_t)(58U + i), plan.ms2[i])) return false;
    }
    if (!clock_check(16, 0x80) || !clock_check(17, 0x80) ||
        !clock_check(18, plan.control) || !clock_check(15, 0x00) ||
        !clock_check(23, 0xc0) || !clock_check(183, 0x92)) return false;
    /* Preserve reserved PLL reset bits at their actual default values. */
    if (!read_reg(CLOCK_ADDR, 177, &s) || !write_reg(CLOCK_ADDR, 177, (s & 0x5fU) | 0x80U)) return false;
    t = ticks;
    do {
        if (!read_reg(CLOCK_ADDR, 0, &s)) return false;
        /* AN619 R0: SYS_INIT7, LOL_B6, LOL_A5, LOS_XTAL3.
           Ignore unused PLLA LOL and Si5351C-only CLKIN status. */
        if (!(s & 0xc8)) break;
        if (ticks - t > 500U) return fail("SI5351_NO_REFERENCE_OR_PLLB_LOCK");
    } while (true);
    if (!write_reg(CLOCK_ADDR, 3, 0xfb) || !clock_check(3, 0xfb)) return false;
    delay_ms(10);
    clock_requested_hz = hz; clock_state = "CONFIGURED";
    return true;
}

/* RF test source for the R4 mixers (Si5351 AN619 register map):
 *   CLK1 (pin 9)  -> C34 -> bridge          = RF
 *   CLK0 (pin 10) -> C1 -> LO_BUS -> U7/U8/U9 /OE = LO = RF + IF
 * Both use PLLB (624 MHz), which INIT SI5351 already locked for CLK2 (MCLK),
 * so CLK2 is not touched. MS0 = regs 42..49, MS1 = regs 50..57, same layout
 * as MS2. Control: PDN bit7, MS_INT bit6, MS_SRC bit5 (1 = PLLB),
 * CLK_SRC bits3:2 = 11 (own MultiSynth), IDRV bits1:0 = 11 (8 mA).
 * Reg 3 OEB: bit0 CLK0, bit1 CLK1, bit2 CLK2; 0 = enabled. */
#define RF_IF_MIN_HZ 100U
#define RF_IF_MAX_HZ 20000U
#define RF_IF_DEFAULT_HZ 5000U
static bool rf_power_down(void) {
    uint8_t oe;
    if (!read_reg(CLOCK_ADDR, 3, &oe)) return false;
    oe |= 0x03U; /* disable CLK0, CLK1; keep CLK2 as it is */
    if (!write_reg(CLOCK_ADDR, 3, oe) || !write_reg(CLOCK_ADDR, 16, 0x80) ||
        !write_reg(CLOCK_ADDR, 17, 0x80)) return false;
    if (!clock_check(3, oe) || !clock_check(16, 0x80) || !clock_check(17, 0x80)) return false;
    rf_hz = rf_if_hz = 0;
    return true;
}
static bool rf_configure(uint32_t hz, uint32_t if_hz) {
    if (external_clock || !same(clock_state, "CONFIGURED")) return fail("RF_NEEDS_INIT_SI5351_FIRST");
    ClockPlan lo, rf;
    if (!clock_make_plan(hz, &rf) || !clock_make_plan(hz + if_hz, &lo)) return fail("RF_RANGE");
    const uint8_t lo_ctl = (uint8_t)(lo.control | 0x03U), rf_ctl = (uint8_t)(rf.control | 0x03U);
    if (!rf_power_down()) return false;  /* outputs off while dividers change */
    if (!write_block(CLOCK_ADDR, 42, lo.ms2, sizeof lo.ms2) ||
        !write_block(CLOCK_ADDR, 50, rf.ms2, sizeof rf.ms2)) return false;
    for (unsigned i = 0; i < 8; ++i) {
        if (!clock_check((uint8_t)(42U + i), lo.ms2[i]) ||
            !clock_check((uint8_t)(50U + i), rf.ms2[i])) return false;
    }
    if (!write_reg(CLOCK_ADDR, 16, lo_ctl) || !write_reg(CLOCK_ADDR, 17, rf_ctl) ||
        !clock_check(16, lo_ctl) || !clock_check(17, rf_ctl)) return false;
    if (!write_reg(CLOCK_ADDR, 3, 0xf8) || !clock_check(3, 0xf8)) return false;
    delay_ms(10);
    rf_hz = hz; rf_if_hz = if_hz;
    return true;
}

typedef struct { uint8_t p, r, v, mask; } Setting;
static bool configure_codec(void) {
    reset_codec();
    if (!cw(0, 1, 1)) return false;
    delay_ms(2); codec_page = 0xff;
    if (!checked(1, 0x01, 0x08, 0xff) || !checked(1, 0x02, 0x01, 0xf9) ||
        !checked(1, 0x0a, 0x40, 0xff) || !checked(1, 0x7b, 0x05, 0xff)) return false;
    delay_ms(50); /* Internal AVDD + 0.75V reference, 40ms REF fast charge. */
    if (!checked(0, 0x05, 0x11, 0xff) || !checked(0, 0x04, 0x03, 0xff) ||
        !checked(0, 0x06, 0x08, 0xff)) return false;
    /* D MSB must be followed immediately by D LSB (SLAA557). */
    if (!cw(0, 0x07, 0x07) || !cw(0, 0x08, 0x80) || !checked(0, 0x05, 0x91, 0xff)) return false;
    delay_ms(20);
    static const Setting settings[] = {
        {0,0x12,0x82,0xff}, {0,0x13,0x88,0xff}, {0,0x14,0x80,0xff}, /* NADC2/MADC8/AOSR128 */
        {0,0x3d,0x01,0x1f}, /* PRB_R1 */
        {0,0x1b,0x0c,0xff}, {0,0x1c,0x00,0xff}, /* 16bit I2S, BCLK/WCLK outputs */
        {0,0x1d,0x02,0xff}, {0,0x20,0x00,0xff}, {0,0x21,0x10,0xff}, /* BCLK=ADC_CLK; WCLK=ADC_FS */
        {0,0x35,0x12,0xfe}, {0,0x36,0x00,0x06}, /* primary DOUT; unused DIN disabled */
        {1,0x34,0x10,0xff}, {1,0x36,0x10,0xff}, /* IN2L=P, IN2R=M -> ADC L */
        {1,0x37,0x04,0xff}, {1,0x39,0x04,0xff}, /* IN3R=P, IN3L=M -> ADC R */
        {1,0x3b,0x00,0xff}, {1,0x3c,0x00,0xff}, {1,0x3d,0x00,0xff}, /* PGA0dB, PTM_R4 */
        {1,0x47,0x32,0xff}, /* input fast charging */
        {0,0x53,0x00,0x7f}, {0,0x54,0x00,0x7f}, /* digital0dB */
        {0,0x52,0x88,0xff}, {0,0x51,0xc0,0xff}, /* mute, both ADCs powerup */
        {0,0x1e,0xa0,0xff} /* ADC_CLK49.152MHz /32 =1.536MHz */
    };
    for (unsigned i = 0; i < sizeof settings / sizeof settings[0]; ++i) {
        const Setting *q = &settings[i];
        if (!checked(q->p, q->r, q->v, q->mask)) return false;
    }
    uint32_t t = ticks; uint8_t status;
    do {
        if (!cr(0, 0x24, &status)) return false;
        if ((status & 0x44) == 0x44) break;
        if (ticks - t > 600U) return fail("ADC_POWERUP_TIMEOUT_CHECK_MCLK_AND_RAILS");
    } while (true);
    if (!checked(0, 0x52, 0x00, 0xff)) return false;
    delay_ms(150);
    initialized = true;
    return true;
}

void DMA1_Channel4_5_6_7_IRQHandler(void) {
    uint32_t flags = DMA1->ISR;
    if (flags & (DMA_ISR_TCIF4 | DMA_ISR_TEIF4)) {
        capture_spi_status = SPI2->SR;
        SPI2->I2SCFGR &= ~SPI_I2SCFGR_I2SE;
        SPI2->CR2 &= ~SPI_CR2_RXDMAEN;
        DMA1_Channel4->CCR &= ~DMA_CCR_EN;
        dma_final_count = DMA1_Channel4->CNDTR;
        dma_bad = ((flags & DMA_ISR_TEIF4) != 0) || ((capture_spi_status & SPI_SR_OVR) != 0);
        DMA1->IFCR = DMA_IFCR_CGIF4;
        dma_done = true;
    }
}
static bool capture(void) {
    if (!initialized) return fail("NOT_INITIALIZED_RUN_INIT");
    if (tone_requested_hz && (tone_error() || !tone_is_running())) return fail("TONE_DMA_FAILED");
    dma_done = dma_bad = false;
    DMA1_Channel4->CCR = 0; DMA1->IFCR = DMA_IFCR_CGIF4;
    RCC->APB1RSTR |= RCC_APB1RSTR_SPI2RST;
    RCC->APB1RSTR &= ~RCC_APB1RSTR_SPI2RST;
    SPI2->CR2 = 0; /* 16bit receive threshold in I2S mode */
    SPI2->I2SPR = 2; /* No MCK output; external BCLK/WCLK */
    SPI2->I2SCFGR = SPI_I2SCFGR_I2SMOD | SPI_I2SCFGR_I2SCFG_0; /* slave receiver, Philips,16bit */
    DMA1_Channel4->CPAR = (uint32_t)&SPI2->DR;
    DMA1_Channel4->CMAR = (uint32_t)&samples[1];
    DMA1_Channel4->CNDTR = FRAMES * 2U - 1U;
    DMA1_Channel4->CCR = DMA_CCR_MINC | DMA_CCR_PSIZE_0 | DMA_CCR_MSIZE_0 |
                         DMA_CCR_PL_1 | DMA_CCR_TCIE | DMA_CCR_TEIE;
    /* Enable while WS is INACTIVE (high for Philips I2S), per STM32F072
       erratum. Observe a fresh rising edge so setup cannot end near its fall.
       CHSIDE aligns the first complete word; discard early words after enabling. */
    uint32_t t = ticks;
    while (GPIOB->IDR & (1UL << 12)) {
        if (ticks - t > 100U) return fail("WCLK_STUCK_HIGH");
    }
    while (!(GPIOB->IDR & (1UL << 12))) {
        if (ticks - t > 100U) return fail("WCLK_STUCK_LOW");
    }
    SPI2->I2SCFGR |= SPI_I2SCFGR_I2SE;
    unsigned discarded = 0;
    while (true) {
        uint32_t s = SPI2->SR;
        if (s & SPI_SR_OVR) { SPI2->I2SCFGR &= ~SPI_I2SCFGR_I2SE; return fail("I2S_OVERRUN_DURING_ALIGNMENT"); }
        if (s & SPI_SR_RXNE) {
            /* Atomic read+DMA enable prevents a SysTick ISR delaying the next word. */
            __disable_irq();
            s = SPI2->SR;
            int16_t v = (int16_t)*(volatile uint16_t *)&SPI2->DR;
            if (discarded >= 8U && !(s & SPI_SR_CHSIDE)) {
                samples[0] = v;
                DMA1_Channel4->CCR |= DMA_CCR_EN;
                SPI2->CR2 |= SPI_CR2_RXDMAEN;
                __enable_irq();
                break;
            }
            __enable_irq();
            ++discarded;
        }
        if (ticks - t > 100U) { SPI2->I2SCFGR &= ~SPI_I2SCFGR_I2SE; return fail("NO_I2S_DATA_CHECK_BCLK_WCLK_DOUT"); }
    }
    t = ticks;
    while (!dma_done) {
        if (ticks - t > 300U) {
            SPI2->I2SCFGR &= ~SPI_I2SCFGR_I2SE;
            DMA1_Channel4->CCR &= ~DMA_CCR_EN;
            SPI2->CR2 &= ~SPI_CR2_RXDMAEN;
            return fail("DMA_TIMEOUT_CHECK_CLOCKS");
        }
    }
    uint32_t elapsed = ticks - t;
    if (dma_bad || dma_final_count != 0) return fail("DMA_OR_I2S_OVERRUN");
    if (tone_requested_hz && (tone_error() || !tone_is_running())) return fail("TONE_DMA_FAILED");
    __DMB(); /* DMA-written sample memory is consumed only after completion. */
    puts_uart("INFO,CAPTURE_MS,"); number((int32_t)elapsed); line("");
    line("BEGIN,2048,48000,16");
    for (unsigned i = 0; i < FRAMES; ++i) {
        number((int32_t)i); putc_uart(','); number(samples[2U*i]); putc_uart(','); number(samples[2U*i+1U]); line("");
    }
    line("END,OK");
    GPIOA->ODR ^= 1UL << 5;
    return true;
}
static void status(void) {
    puts_uart("STATUS,INITIALIZED,"); number(initialized ? 1 : 0); line("");
    puts_uart("STATUS,CLOCK_SOURCE,"); line(external_clock ? "EXT12" : "SI5351");
    puts_uart("STATUS,CLOCK_STATE,"); line(clock_state);
    puts_uart("STATUS,CLOCK_REQUESTED_HZ,"); number((int32_t)clock_requested_hz); line("");
    puts_uart("STATUS,CODEC_HELD_RESET,"); number(codec_held_reset ? 1 : 0); line("");
    puts_uart("STATUS,NOMINAL_MCLK_HZ,"); number((int32_t)(external_clock ? 12000000U : clock_requested_hz)); line("");
    puts_uart("STATUS,ADC_TARGETS_VALID,"); number(initialized ? 1 : 0); line("");
    line("STATUS,NOMINAL_FS_HZ,48000");
    line("STATUS,NOMINAL_BCLK_HZ,1536000");
    line("STATUS,NOTE,CLOCK_FREQUENCIES_REQUIRE_SCOPE_VERIFICATION");
    puts_uart("STATUS,RF_HZ,"); number((int32_t)rf_hz); line("");
    puts_uart("STATUS,LO_HZ,"); number((int32_t)(rf_hz ? rf_hz + rf_if_hz : 0U)); line("");
    puts_uart("STATUS,IF_HZ,"); number((int32_t)rf_if_hz); line("");
    puts_uart("STATUS,TONE_ENABLED,"); number(tone_is_running() ? 1 : 0); line("");
    puts_uart("STATUS,TONE_REQUESTED_HZ,"); number((int32_t)tone_requested_hz); line("");
    puts_uart("STATUS,TONE_REQUESTED_MVPP,"); number((int32_t)tone_requested_mvpp); line("");
    puts_uart("STATUS,TONE_ERROR,"); number(tone_error() ? 1 : 0); line("");
    if (codec_held_reset) {
        line("STATUS,NOTE,CODEC_READS_SKIPPED_WHILE_HELD_IN_RESET");
        line("OK,STATUS"); return;
    }
    static const uint8_t registers[] = {0x24,0x05,0x12,0x13,0x14,0x1b,0x1d,0x1e,0x21,0x51};
    for (unsigned i = 0; i < sizeof registers; ++i) {
        uint8_t v;
        if (!cr(0, registers[i], &v)) { error_line(); return; }
        puts_uart("REG,00,"); hex8(registers[i]); putc_uart(','); hex8(v); line("");
    }
    line("OK,STATUS");
}
static void command(const char *s) {
    if (same(s, "HELP")) {
        line("U4_BENCH,NUCLEO_F072RB,REV_A1,2.2");
        line("COMMANDS,HELP,SCAN,CHECK U3,CHECK U4,INIT SI5351,INIT EXT12,STATUS,CAPTURE,CLOCK <Hz>,CLOCK OFF,RF <Hz> [IF_Hz],RF OFF,TONE <Hz> <mVpp>,TONE OFF");
        line("INFO,CLOCK_RANGE_HZ,1000000,30000000");
        line("INFO,RF_RANGE_HZ,1000000,29980000");
        line("INFO,RF_IF_RANGE_HZ,100,20000");
        line("INFO,TONE_RANGE_HZ,100,5000");
        line("INFO,TONE_RANGE_MVPP,50,200");
        line("INFO,EXT12_REQUIRES_PHYSICAL_ISOLATION_FROM_SI5351_OUTPUT");
        line("OK,HELP");
    } else if (same(s, "CHECK U3") || same(s, "CHECK U4")) {
        check_chip(same(s, "CHECK U4"));
    } else if (same(s, "SCAN")) {
        reset_codec(); /* SCAN deliberately invalidates INIT. */
        static const uint8_t addresses[] = {CODEC_ADDR, CLOCK_ADDR};
        for (unsigned i = 0; i < sizeof addresses; ++i) {
            puts_uart(probe(addresses[i]) ? "ACK,0x" : "NACK,0x"); hex8(addresses[i]); line("");
        }
        line("OK,SCAN");
    } else if (same(s,"INIT") || same(s,"INIT SI5351") || same(s,"INIT EXT12")) {
        hold_codec_reset();
        external_clock = same(s, "INIT EXT12");
        if (!external_clock && !configure_si5351(12000000U)) {
            clock_cleanup_after_error(); error_line(); return;
        }
        if (!configure_codec()) { error_line(); return; }
        puts_uart("OK,INIT,"); line(external_clock ? "EXT12" : "SI5351");
    } else if (same(s,"CLOCK OFF")) {
        hold_codec_reset(); external_clock = false;
        if (!disable_si5351()) { error_line(); return; }
        line("INFO,CLOCK_RESULT,REGISTER_READBACK_ONLY");
        line("OK,CLOCK,OFF");
    } else if (starts(s,"CLOCK ")) {
        uint32_t hz; const char *p = s + 6;
        if (!decimal_token(&p, &hz) || *p) {
            fail("CLOCK_SYNTAX_USE_INTEGER_HZ_OR_OFF"); error_line(); return;
        }
        if (hz < CLOCK_MIN_HZ || hz > CLOCK_MAX_HZ) {
            fail("CLOCK_RANGE_1000000_TO_30000000_HZ"); error_line(); return;
        }
        hold_codec_reset(); external_clock = false;
        if (!configure_si5351(hz)) { clock_cleanup_after_error(); error_line(); return; }
        puts_uart("INFO,CLOCK_TARGET_HZ,"); number((int32_t)hz); line("");
        line("INFO,CLOCK_RESULT,REGISTER_READBACK_AND_PLL_STATUS_ONLY");
        line("INFO,CODEC_HELD_RESET,RUN_INIT_BEFORE_CAPTURE");
        puts_uart("OK,CLOCK,"); number((int32_t)hz); line("");
    } else if (same(s,"RF OFF")) {
        if (!rf_power_down()) { error_line(); return; }
        line("OK,RF,OFF");
    } else if (starts(s,"RF ")) {
        uint32_t hz, if_hz = RF_IF_DEFAULT_HZ; const char *p = s + 3;
        if (!decimal_token(&p, &hz) || (*p && (*p++ != ' ' || !decimal_token(&p, &if_hz) || *p))) {
            fail("RF_SYNTAX_USE_RF_HZ_OPTIONAL_IF_HZ"); error_line(); return;
        }
        if (if_hz < RF_IF_MIN_HZ || if_hz > RF_IF_MAX_HZ || hz < CLOCK_MIN_HZ ||
            hz > CLOCK_MAX_HZ - RF_IF_MAX_HZ) {
            fail("RF_RANGE_1000000_TO_29980000_HZ_IF_100_TO_20000"); error_line(); return;
        }
        if (!rf_configure(hz, if_hz)) { error_line(); return; }
        puts_uart("INFO,RF_TARGET_HZ,"); number((int32_t)hz); line("");
        puts_uart("INFO,LO_TARGET_HZ,"); number((int32_t)(hz + if_hz)); line("");
        puts_uart("INFO,IF_NOMINAL_HZ,"); number((int32_t)if_hz); line("");
        line("INFO,RF_RESULT,REGISTER_READBACK_ONLY");
        puts_uart("OK,RF,"); number((int32_t)hz); putc_uart(','); number((int32_t)if_hz); line("");
    } else if (same(s,"TONE OFF")) {
        tone_stop(); tone_requested_hz = tone_requested_mvpp = 0;
        delay_ms(150);
        line("OK,TONE,OFF");
    } else if (starts(s,"TONE ")) {
        uint32_t hz, mvpp; const char *p = s + 5;
        if (!decimal_token(&p, &hz) || *p++ != ' ' ||
            !decimal_token(&p, &mvpp) || *p) {
            fail("TONE_SYNTAX_USE_INTEGER_HZ_AND_MVPP"); error_line(); return;
        }
        if (hz < 100U || hz > 5000U || mvpp < 50U || mvpp > 200U) {
            fail("TONE_RANGE_HZ_100_TO_5000_MVPP_50_TO_200"); error_line(); return;
        }
        if (!tone_start(hz, mvpp)) {
            tone_stop(); tone_requested_hz = tone_requested_mvpp = 0;
            fail("TONE_START_FAILED"); error_line(); return;
        }
        tone_requested_hz = hz; tone_requested_mvpp = mvpp;
        delay_ms(150);
        if (tone_error() || !tone_is_running()) {
            tone_stop(); tone_requested_hz = tone_requested_mvpp = 0;
            fail("TONE_DMA_FAILED"); error_line(); return;
        }
        puts_uart("INFO,TONE_NOMINAL_MILLIHZ,"); number((int32_t)tone_actual_millihz()); line("");
        line("INFO,TONE_RESULT,NOMINAL_SETTINGS_ONLY_VERIFY_AT_INPUT");
        puts_uart("OK,TONE,"); number((int32_t)hz); putc_uart(','); number((int32_t)mvpp); line("");
    } else if (same(s,"CAPTURE")) {
        if (!capture()) error_line();
    } else if (same(s,"STATUS")) status();
    else fail("UNKNOWN_COMMAND_USE_HELP"), error_line();
}
int main(void) {
    hardware_init(); delay_ms(100);
    tone_stop(); /* No waveform until an explicit TONE command. */
    line("U4_BENCH,NUCLEO_F072RB,REV_A1,2.2");
    line("READY,115200,8N1,TYPE_HELP");
    char buf[64]; unsigned len = 0; bool overflow = false;
    while (true) {
        if (UART->ISR & USART_ISR_ORE) UART->ICR = USART_ICR_ORECF;
        if (!(UART->ISR & USART_ISR_RXNE)) continue;
        char c = (char)UART->RDR;
        if (c == '\r' || c == '\n') {
            if (overflow) { fail("COMMAND_TOO_LONG"); error_line(); }
            else if (len) { buf[len] = 0; command(buf); }
            len = 0; overflow = false;
        } else if (c == '\b' || c == 127) { if (len) --len; }
        else if (c >= ' ' && c <= '~') {
            if (len + 1U < sizeof buf) buf[len++] = c; else overflow = true;
        }
    }
}
