/* ECE 445 Team 21 firmware for Nucleo-F072RB + NanoVNA RF front-end.
 * Text command protocol over the ST-LINK virtual COM port: see ../PROTOCOL.md. */
#include <stdint.h>

#include "board.h"
#include "codec.h"
#include "dsp.h"
#include "hw.h"
#include "si5351.h"

#define FW_VERSION      "ece445-fw 0.2"
#define LINE_MAX        80
#define MAX_AVG         64
#define MIN_POINTS      2
#define MAX_POINTS      201
#define WAVE_DEFAULT    240         /* 5 ms = 5 cycles of 1 kHz */
#define SETTLE_MS       10          /* after a frequency change: 100 nF / 10k input = 1 ms tau */
#define MIN_REF_PEAK    50.0f       /* counts; below this the reference channel is "no signal" */

static int16_t buf_l[CAPTURE_N], buf_r[CAPTURE_N];
static uint32_t freq_hz = FREQ_DEFAULT_HZ;
static int32_t bias_mv[2];
static int si_ok, codec_ok;

/* ---------- output helpers ---------- */
static void put_u(uint32_t v)
{
    char buf[11];
    int i = 0;
    do {
        buf[i++] = (char)('0' + v % 10u);
        v /= 10u;
    } while (v);
    while (i)
        uart_putc(buf[--i]);
}

static void put_i(int32_t v)
{
    if (v < 0) {
        uart_putc('-');
        put_u((uint32_t)0 - (uint32_t)v);
    } else {
        put_u((uint32_t)v);
    }
}

static void put_f(float v, int decimals)
{
    if (v != v) {                                   /* NaN */
        uart_puts("nan");
        return;
    }
    if (v > 1e9f)
        v = 1e9f;
    if (v < -1e9f)
        v = -1e9f;
    int64_t scale = 1;
    for (int i = 0; i < decimals; i++)
        scale *= 10;
    int64_t q = (int64_t)(v * (float)scale + (v < 0 ? -0.5f : 0.5f));
    if (q < 0) {
        uart_putc('-');
        q = -q;
    }
    put_u((uint32_t)(q / scale));
    if (decimals) {
        uart_putc('.');
        int64_t frac = q % scale;
        for (int64_t d = scale / 10; d > 0; d /= 10)
            uart_putc((char)('0' + (frac / d) % 10));
    }
}

static void put_hex8(uint32_t v)
{
    static const char hex[] = "0123456789abcdef";
    uart_puts("0x");
    uart_putc(hex[(v >> 4) & 0xFu]);
    uart_putc(hex[v & 0xFu]);
}

static void ok(void)
{
    uart_puts("OK\r\n");
}

static void err(const char *code, const char *msg)
{
    uart_puts("ERR ");
    uart_puts(code);
    if (msg && *msg) {
        uart_putc(' ');
        uart_puts(msg);
    }
    uart_puts("\r\n");
}

static void nl(void)
{
    uart_puts("\r\n");
}

/* ---------- parsing helpers ---------- */
static char upper(char c)
{
    return (c >= 'a' && c <= 'z') ? (char)(c - 'a' + 'A') : c;
}

static int word_is(const char *w, const char *name)
{
    while (*w && *name) {
        if (upper(*w++) != *name++)
            return 0;
    }
    return *w == 0 && *name == 0;
}

/* Strict decimal integer: optional '-', digits only, fits in int32. */
static int parse_int(const char *s, int32_t *out)
{
    int neg = 0;
    int64_t v = 0;
    if (*s == '-') {
        neg = 1;
        s++;
    }
    if (!*s)
        return -1;
    for (; *s; s++) {
        if (*s < '0' || *s > '9')
            return -1;
        v = v * 10 + (*s - '0');
        if (v > 2147483647LL)
            return -1;
    }
    *out = (int32_t)(neg ? -v : v);
    return 0;
}

/* ---------- actions ---------- */
static void bias_apply(int ch, int32_t mv)
{
    /* varactor bias = DAC voltage x op-amp gain */
    uint32_t dac_mv = (uint32_t)mv * 1000u / BIAS_GAIN_X1000;
    uint32_t code = (dac_mv * 4095u + VDDA_MV / 2u) / VDDA_MV;
    dac_write(ch, code);
    bias_mv[ch] = mv;
}

static void bias_safe(void)
{
    bias_apply(0, BIAS_MIN_MV);
    bias_apply(1, BIAS_MIN_MV);
}

static int capture(void)
{
    return i2s_capture(buf_l, buf_r, CAPTURE_N);
}

static const char *capture_error(int rc)
{
    return rc == -2 ? "i2s overrun" : "no i2s data from codec";
}

/* S11 = reflect / reference at the IF, averaged over avg captures.
 * Returns 0, or -1 capture error (*rc set), -2 no reference signal. */
static int measure(int32_t avg, cpx_t *s11, int *rc)
{
    float re = 0.0f, im = 0.0f;
    for (int32_t i = 0; i < avg; i++) {
        *rc = capture();
        if (*rc != 0)
            return -1;
        cpx_t ref = dsp_tone(buf_l, CAPTURE_N, (float)IF_HZ, (float)FS_HZ);
        cpx_t rfl = dsp_tone(buf_r, CAPTURE_N, (float)IF_HZ, (float)FS_HZ);
        if (cpx_abs(ref) < MIN_REF_PEAK)
            return -2;
        cpx_t g = cpx_div(rfl, ref);
        re += g.re;
        im += g.im;
    }
    s11->re = re / (float)avg;
    s11->im = im / (float)avg;
    return 0;
}

static int meas_reply(int32_t avg, uint32_t f)
{
    cpx_t g;
    int rc = 0;
    int r = measure(avg, &g, &rc);
    if (r == -1) {
        err("HW", capture_error(rc));
        return -1;
    }
    if (r == -2) {
        err("HW", "no reference signal");
        return -1;
    }
    put_u(f);
    uart_putc(' ');
    put_f(g.re, 6);
    uart_putc(' ');
    put_f(g.im, 6);
    nl();
    return 0;
}

static void init_chips(void)
{
    si_ok = si5351_init() == 0;
    if (si_ok)
        freq_hz = FREQ_DEFAULT_HZ;
    delay_ms(10);                                   /* MCLK must run before the codec PLL */
    codec_ok = codec_init() == 0;
}

/* ---------- command handlers ---------- */
#define MAX_ARGS 4

static void handle(char *line)
{
    char *argv[MAX_ARGS + 1];
    int argc = 0;
    for (char *p = line; *p;) {
        while (*p == ' ' || *p == '\t')
            *p++ = 0;
        if (!*p)
            break;
        if (argc == MAX_ARGS + 1) {
            err("SYNTAX", "too many arguments");
            return;
        }
        argv[argc++] = p;
        while (*p && *p != ' ' && *p != '\t')
            p++;
    }
    if (argc == 0)
        return;                                     /* blank line: not a command */

    const char *cmd = argv[0];
    int n = argc - 1;
    int32_t a[MAX_ARGS];
    for (int i = 0; i < n; i++) {
        if (parse_int(argv[i + 1], &a[i]) != 0) {
            err("SYNTAX", "not an integer");
            return;
        }
    }

    if (word_is(cmd, "PING")) {
        if (n != 0)
            goto syntax;
        ok();
    } else if (word_is(cmd, "VERSION")) {
        if (n != 0)
            goto syntax;
        uart_puts(FW_VERSION);
        nl();
        ok();
    } else if (word_is(cmd, "STATUS")) {
        if (n != 0)
            goto syntax;
        int st = si5351_status();
        uart_puts(si_ok && st >= 0 ? "SI5351=OK" : "SI5351=FAIL");
        uart_puts(st < 0 ? " PLL=UNKNOWN" : (st & 0x60) ? " PLL=UNLOCKED" : " PLL=LOCKED");
        uart_puts(codec_ok && codec_read(0, 0x1B) == 0x0C ? " CODEC=OK" : " CODEC=FAIL");
        uart_puts(i2s_capture(buf_l, buf_r, 16) == 0 ? " I2S=OK" : " I2S=NODATA");
        nl();
        ok();
    } else if (word_is(cmd, "REINIT")) {
        if (n != 0)
            goto syntax;
        init_chips();
        if (!si_ok)
            err("HW", "si5351 not responding");
        else if (!codec_ok)
            err("HW", "codec not responding");
        else
            ok();
    } else if (word_is(cmd, "SCAN")) {
        if (n != 0)
            goto syntax;
        int found = 0;
        for (uint8_t addr = 0x08; addr <= 0x77; addr++) {
            if (i2c_probe(addr) == 0) {
                if (found++)
                    uart_putc(' ');
                put_hex8(addr);
            }
        }
        uart_puts(found ? "\r\n" : "NONE\r\n");
        ok();
    } else if (word_is(cmd, "LIMITS?")) {
        if (n != 0)
            goto syntax;
        put_i(BIAS_MIN_MV);
        uart_putc(' ');
        put_i(BIAS_MAX_MV);
        nl();
        ok();
    } else if (word_is(cmd, "FREQ")) {
        if (n != 1)
            goto syntax;
        if (a[0] < (int32_t)FREQ_MIN_HZ || a[0] > (int32_t)FREQ_MAX_HZ) {
            err("RANGE", "freq");
            return;
        }
        if (si5351_set_freq((uint32_t)a[0]) != 0) {
            err("HW", "si5351 write failed");
            return;
        }
        freq_hz = (uint32_t)a[0];
        delay_ms(SETTLE_MS);
        ok();
    } else if (word_is(cmd, "FREQ?")) {
        if (n != 0)
            goto syntax;
        put_u(freq_hz);
        nl();
        ok();
    } else if (word_is(cmd, "MEAS")) {
        if (n > 1)
            goto syntax;
        int32_t avg = n ? a[0] : 1;
        if (avg < 1 || avg > MAX_AVG) {
            err("RANGE", "avg");
            return;
        }
        if (meas_reply(avg, freq_hz) == 0)
            ok();
    } else if (word_is(cmd, "SWEEP")) {
        if (n != 3)
            goto syntax;
        int32_t start = a[0], stop = a[1], points = a[2];
        if (start < (int32_t)FREQ_MIN_HZ || stop > (int32_t)FREQ_MAX_HZ || start > stop) {
            err("RANGE", "freq range");
            return;
        }
        if (points < MIN_POINTS || points > MAX_POINTS) {
            err("RANGE", "points");
            return;
        }
        uint32_t span = (uint32_t)(stop - start);
        for (int32_t i = 0; i < points; i++) {
            uint32_t f = (uint32_t)start +
                         (uint32_t)(((uint64_t)span * (uint32_t)i + (uint32_t)(points - 1) / 2u) /
                                    (uint32_t)(points - 1));
            if (si5351_set_freq(f) != 0) {
                err("HW", "si5351 write failed");
                return;
            }
            freq_hz = f;
            delay_ms(SETTLE_MS);
            if (meas_reply(1, f) != 0)
                return;                             /* ERR already sent */
        }
        ok();
    } else if (word_is(cmd, "BIAS")) {
        if (n != 2)
            goto syntax;
        if (a[0] != 0 && a[0] != 1) {
            err("RANGE", "channel");
            return;
        }
        if (a[1] < BIAS_MIN_MV || a[1] > BIAS_MAX_MV) {
            err("RANGE", "bias");                   /* reject, never clamp */
            return;
        }
        bias_apply(a[0], a[1]);
        ok();
    } else if (word_is(cmd, "BIAS?")) {
        if (n != 0)
            goto syntax;
        put_i(bias_mv[0]);
        uart_putc(' ');
        put_i(bias_mv[1]);
        nl();
        ok();
    } else if (word_is(cmd, "SAFE")) {
        if (n != 0)
            goto syntax;
        bias_safe();
        ok();
    } else if (word_is(cmd, "ADC")) {
        if (n != 0)
            goto syntax;
        int rc = capture();
        if (rc != 0) {
            err("HW", capture_error(rc));
            return;
        }
        for (int ch = 0; ch < 2; ch++) {
            tone_stats_t s;
            dsp_stats(ch ? buf_r : buf_l, CAPTURE_N, (float)FS_HZ, &s);
            put_i(ch);
            uart_putc(' ');
            put_f(s.freq_hz, 2);
            uart_putc(' ');
            put_f(s.peak, 1);
            uart_putc(' ');
            put_f(s.rms, 1);
            uart_putc(' ');
            put_f(s.dc, 1);
            nl();
        }
        ok();
    } else if (word_is(cmd, "WAVE")) {
        if (n > 1)
            goto syntax;
        int32_t count = n ? a[0] : WAVE_DEFAULT;
        if (count < 1 || count > CAPTURE_N) {
            err("RANGE", "count");
            return;
        }
        int rc = capture();
        if (rc != 0) {
            err("HW", capture_error(rc));
            return;
        }
        for (int32_t i = 0; i < count; i++) {
            put_i(buf_l[i]);
            uart_putc(' ');
            put_i(buf_r[i]);
            nl();
        }
        ok();
    } else {
        err("UNKNOWN", cmd);
    }
    return;
syntax:
    err("SYNTAX", "wrong number of arguments");
}

int main(void)
{
    hw_init();
    bias_safe();                                    /* power-up state = SAFE */
    delay_ms(50);                                   /* let the RF board rails settle */
    init_chips();

    char line[LINE_MAX];
    uint32_t len = 0;
    int overflow = 0;
    for (;;) {
        int c = uart_getc();
        if (c < 0)
            continue;
        if (c == '\n' || c == '\r') {
            if (overflow)
                err("SYNTAX", "line too long");
            else if (len) {
                line[len] = 0;
                handle(line);
            }
            len = 0;
            overflow = 0;
        } else if (len < LINE_MAX - 1u) {
            line[len++] = (char)c;
        } else {
            overflow = 1;
        }
    }
}
