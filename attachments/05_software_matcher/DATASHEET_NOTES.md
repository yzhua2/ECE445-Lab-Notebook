# Datasheet 核对笔记（写 software 用）

日期：2026-10-28。datasheet 原件都在 `datasheets/` 文件夹里。
只记 software 需要的数字。每一条都写了出处，方便自己再去查。

---

## 1. MCU：STM32F072CBT6（R3 板）/ STM32F072RBT6（Nucleo-F072RB）

出处：`STM32F072x8-xB_datasheet.pdf`（DocID025004 Rev 5），Table 14 pin 定义、Table 15 alternate function、Table 60 DAC

| 项目 | datasheet 写的 | 我们怎么用 |
|---|---|---|
| Flash / RAM | 128 KB / 16 KB | 原版 NanoVNA firmware 需要 128 KB，所以用 CB，不能用 C8 |
| DAC | 1 个 12-bit DAC，2 个 channel：**DAC_OUT1 = PA4，DAC_OUT2 = PA5** | 两路 varactor bias |
| DAC reference | 48-pin 封装没有单独的 VREF+ pin，reference 就是 **VDDA（3.3 V）** | |
| DAC 输出范围（buffer ON） | **0.2 V ~ VDDA − 0.2 V，也就是 0.2 ~ 3.1 V** | 要放大到 3–8 V，op amp 的 gain 至少要约 2.6 |
| DAC 负载 | buffer ON 时 ≥ 5 kΩ，≤ 50 pF | op amp 输入阻抗很高，没问题 |
| I2C1 | PB8 = I2C1_SCL，PB9 = I2C1_SDA（AF1） | 配置 Si5351 和 codec |
| I2S2 | PB12 = I2S2_WS，PB13 = I2S2_CK，PB15 = I2S2_SD（AF0） | 接收 codec 的数据，MCU 当 slave |
| PB14 | 它的 alternate function 是 I2S2_MCK | 我们拿来当 codec reset 的普通 GPIO。I2S 当 slave 时用不到 MCK，**没有冲突** |
| USART3 | PB10 = TX，PB11 = RX（AF4） | R3 板的 debug UART |
| USB | crystal-less USB，用 HSI48 + CRS | R3 板不需要外接晶振 |

## 2. Nucleo-F072RB（配 Xinyang 板用）

出处：`Nucleo-64_UM1724.pdf`

| 项目 | datasheet 写的 | 注意 |
|---|---|---|
| 和 PC 通信 | **USART2（PA2/PA3）默认接到 ST-LINK 的 virtual COM port**，插 USB 线就能用 | 我们的 command protocol 走这个 |
| **PA5** | **接了板上的绿色 LED（LD2）**，由 solder bridge SB21 控制 | 如果要用 PA5 当 DAC，要把 SB21 断开，否则 LED 会吃电流、影响电压 |
| PB8 / PB9 | 在 Arduino 接口 D15 / D14 上 | I2C |
| PB12–PB15 | 在 morpho 排针 CN10 上 | I2S 和 codec reset |
| PA4 | 在 Arduino A2 上 | DAC_OUT1 |

## 3. 时钟芯片：Si5351A-B-GT

出处：`Si5351-B_datasheet.pdf` 第 4.1 节、第 6.6 节（Figure 14）、电气参数表；`Si5351_AN619_register_map.pdf`

| 项目 | datasheet 写的 | 我们的情况 |
|---|---|---|
| I2C address | 0x60 | ✅ |
| reference 频率 | fXTAL **25 ~ 27 MHz** | 我们用 26 MHz，✅ 在范围内 |
| 用外部时钟驱动 XA | 允许：0.1 µF 隔直电容接 XA，XB 悬空，示例输入 1 Vpp | ✅ 板上就是这么接的（C61） |
| XA 绝对最大电压 | −0.5 ~ 1.3 V | oscillator 输出约 0.8 Vpp，✅ |
| 输出频率 | 2.5 kHz ~ 200 MHz | 13.56 MHz 附近没问题 |
| PLL（VCO） | 600 ~ 900 MHz | firmware 算分频时要遵守 |
| 输出 > 150 MHz | 要用 DIVBY4 模式 | 我们用不到 |
| 寄存器 | AN619：reg 15 选 PLL 来源（XA = 0），reg 183 = XTAL_CL（外部时钟时设最小） | |

## 4. Codec：TLV320AIC3204

出处：`TLV320AIC3204_datasheet.pdf`（Rev E）电气参数表；`TLV320AIC3204_SLAA557_app_guide.pdf` 第 2.7.1 节、Table 2-25、Table 2-26，以及第 2.7 节的推荐设置表

| 项目 | datasheet 写的 | 我们的情况 |
|---|---|---|
| I2C address | 0011000 = **0x18** | ✅ |
| I2C 速度 | 最高 400 kHz | firmware 不能设成 1 MHz |
| MCLK | DVDD ≥ 1.65 V 时最高 50 MHz | 12 MHz ✅ |
| PLL 输入（D ≠ 0 时） | PLL_CLKIN / P 必须在 **10 ~ 20 MHz** | 原版 NanoVNA 用 8 MHz，❌ 不合规；12 MHz ✅ |
| PLL 输出范围 | AVDD ≥ 1.65 V：mode 0 是 80–118 MHz，mode 1 是 92–123 MHz | |
| ADC_MOD_CLK | 最高 6.758 MHz | |
| reset | hardware reset 之后约 1 ms 内完成初始化 | firmware 拉 reset 之后要等 ≥ 1 ms |
| PLL 锁定 | 上电后典型约 10 ms | |
| 输入信号最大幅度 | **0.530 Vpeak**（common mode 0.75 V） | 用 signal generator 喂假 IF 时，峰值不要超过约 0.5 V |

**✅ 推荐的时钟设置：直接用 TI 自己表格里的一行**（SLAA557 第 2.7 节）：
`MCLK = 12 MHz，P = 1，R = 1，J = 7，D = 1680，MADC = 2，NADC = 7，AOSR = 128`
- PLL_CLK = 12 × 7.1680 = 86.016 MHz（在 mode 0 的 80–118 MHz 范围内 ✅）
- ADC_CLK = 86.016 / 7 = 12.288 MHz；ADC_MOD_CLK = 12.288 / 2 = 6.144 MHz（≤ 6.758 ✅）
- 采样率 = 6.144 MHz / 128 = **48 kHz** ✅

R3 文档里另外算的那组（J = 8，D = 1920，NADC = 2，MADC = 8）也合规，但 TI 这组是官方给的，更稳妥。
**同时 Si5351 的 CLK2 必须设成 12 MHz**，两边要一起改。

## 5. Varactor：MAVR-000404-0287FT

出处：`MAVR-000400_varactor.pdf`（Rev V6）第 2、3 页

| 项目 | datasheet 写的 |
|---|---|
| 封装 | **SOT-23**（"0287" = case style 287 = SOT-23），**common cathode**，一个封装里有 2 个 diode |
| 4 V 时电容 | **18 pF**（16.2–19.8 pF），**每个 diode 单独算** |
| **最大 reverse voltage** | **30 V**（absolute max） |
| 线性调节区 | **3 ~ 8 V** |
| Q | ≥ 175（50 MHz，4 V） |

实测电容表（每个 diode，单位 pF），simulator 直接用这张表：

| V | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 | 12 | 15 | 20 | 22 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pF | 59.64 | 40.43 | 30.89 | 24.00 | 18.35 | 13.95 | 10.94 | 7.61 | 6.00 | 5.12 | 4.33 | 3.60 | 3.39 |

3–8 V 之间，电容从 24 pF 变到 7.6 pF，大约 3.2 倍。

⚠️ **纠正**：
- 我之前说封装是 "ODS-287，不是 SOT-23"，**说错了**，就是 SOT-23。
- 我之前引用"reverse voltage 12 V"也是错的，正确值是 30 V。
- proposal 里写的"最低 breakdown 22 V"，在这一版 datasheet 里**查不到**，这一版写的是 absolute max 30 V。建议改 proposal 时用 30 V。

## 6. Op amp：OPA2192（varactor bias 放大）

出处：`OPAx192_opamp.pdf`

| 项目 | datasheet 写的 | 意义 |
|---|---|---|
| 供电 | **4.5 ~ 36 V**（单电源） | |
| 输入 / 输出 | rail-to-rail | 输出最高接近供电电压 |

⚠️ **要输出 8 V，op amp 的供电必须明显高于 8 V，比如 10–12 V**。板上只有 5 V 和 3.3 V，所以：
- 要么用 **TPS61040** 升压（它的输出最高可以到 28 V，输入 1.8–6 V）。**这颗目前还没买**。
- 要么 demo 时用 lab power supply 单独给 op amp 供电。

## 7. 2.5 V 基准：REF5025

出处：`REF50xx_reference.pdf`

| 项目 | datasheet 写的 |
|---|---|
| 输出 | 2.5 V |
| 输入 | VOUT + 0.2 V ~ 18 V，也就是至少 2.7 V |

⚠️ **STM32 的 DAC 不能用它当 reference**（48-pin 没有 VREF+ pin，第 1 节）。Order #3 里买了这颗，**要问 Tian 打算用在哪里**。

## 8. 其他（software 不用管）

- **Taitien TXEABLSANF-26.000000**（`Taitien_TX_VCTCXO.pdf`）：26 MHz VCTCXO，pin 1 = VC，pin 2 = GND，pin 3 = OUT，pin 4 = VDD；VC 范围 0.5–2.5 V；输出 ≥ 0.8 Vpp。纯硬件。
- **TLV75533**（`TLV755P_LDO.pdf`）：3.3 V LDO，纯硬件。
- **SA612AD mixer**：NXP 官网挡下载，这次没能重新下载核对。它没有可编程的部分。之前 R3 文档引用的数据是：外部 LO 经隔直电容接 pin 6，幅度 200–300 mVpp。

---

## 对 software 有影响的结论（汇总）

1. **Codec 时钟**：MCLK 用 12 MHz，codec 用 TI 那组官方设置；Si5351 的 CLK2 同步设成 12 MHz。
2. **Varactor 电压**：software 限制在 **3–8 V**。DAC 只能输出 0.2–3.1 V，所以要靠 op amp 放大，**firmware 里要按实际 gain 换算**（这个 gain 等电路画好再定）。
3. **Nucleo 的 PA5 有 LED**：用它当 DAC 之前要断开 SB21。
4. **假 IF 测试**：信号峰值 ≤ 0.5 V。
5. **I2C ≤ 400 kHz**；codec reset 后要等 ≥ 1 ms；PLL 要等约 10 ms 才稳定。
