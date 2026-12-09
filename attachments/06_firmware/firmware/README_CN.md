# Firmware（Nucleo-F072RB）使用说明

这个 firmware 跑在 **Nucleo-F072RB** 上，通过杜邦线接 RF 板的 **J2**。
PC 通过 Nucleo 的 USB 线（ST-LINK virtual COM port，115200 baud）发命令，命令格式见 `../PROTOCOL.md`。

## 1. 接线（Nucleo ↔ RF 板 J2）

| RF 板 J2 | 信号 | Nucleo pin | Nucleo 上的位置 |
|---|---|---|---|
| 1（或任意偶数 pin） | GND | GND | CN10 pin 9 或 pin 20 |
| 3 | I2C_SCL | PB8 | CN10 pin 3 |
| 5 | I2C_SDA | PB9 | CN10 pin 5 |
| 7 | I2S_BCLK | PB13 | CN10 pin 30 |
| 9 | I2S_WCLK | PB12 | CN10 pin 16 |
| 11 | I2S_DOUT（codec 输出） | PB15 | CN10 pin 26 |
| 14 | CODEC_RESET_N | PB14 | CN10 pin 28 |
| 2 | +3V3 | **不要接** | RF 板自己的 LDO 供电；两个 3.3 V 稳压器不能并在一起 |
| 13 | I2S_DIN | 不接 | 我们不往 codec 送数据 |
| 15 | DAC_FC | 不接 | 板上 R60/R61 已经给了约 1.5 V |
| 16 | MCLK | 不接 | 这是 Si5351 给 codec 的时钟，MCU 用不到 |

出处：Nucleo pin 位置来自 UM1724 Table 26；J2 每个 pin 的网络来自 `NanoVNA_RF_Frontend_PCB_v1.kicad_pcb`。
板上已经有 I2C pull-up（R90/R91 2.2k）和 codec reset pull-up（R7 10k），不用另外加电阻。

Varactor bias 的 DAC 输出（以后接 op amp 用）：
- bias ch 0 → **PA4**（CN7 pin 32）
- bias ch 1 → **PA5**（CN10 pin 11）。⚠️ PA5 也接了 Nucleo 上的绿色 LED LD2，要用 PA5 测电压就得把 **SB21** 断开（UM1724）。

## 2. 上电顺序

1. RF 板 **J1** 接 5 V（用限流的 bench supply，LDO 最高 5.5 V），量 3.3 V 正常。
2. 再插 Nucleo 的 USB 线。
3. 如果顺序反了（Nucleo 先上电），RF 板上电后跑一次 `python3 -m matcher --port <串口> reinit`。

## 3. 编译和烧录

需要 ARM compiler（`brew install --cask gcc-arm-embedded`，装完要输入 Mac 密码）。

```bash
cd software/firmware
make test     # 在电脑上跑 firmware 的单元测试（不需要板子）
make          # 编译，生成 build/fw.bin
make flash    # 插着 Nucleo 时，把 fw.bin 拷到 NODE_F072RB 盘，Nucleo 自动烧录
```

如果 `make` 说找不到 `arm-none-eabi-gcc`，在终端先跑：
`export PATH="/Applications/ArmGNUToolchain/15.3.rel2/arm-none-eabi/bin:$PATH"`

## 4. 找串口、检查板子

```bash
ls /dev/tty.usbmodem*                                   # 找到 Nucleo 的串口名
cd software
python3 -m venv .venv && .venv/bin/pip install pyserial  # 第一次用才需要
.venv/bin/python -m matcher --port /dev/tty.usbmodemXXXX ping
.venv/bin/python -m matcher --port /dev/tty.usbmodemXXXX scan     # 应该看到 0x18 和 0x60
.venv/bin/python -m matcher --port /dev/tty.usbmodemXXXX status   # 4 项都应该 OK / LOCKED
```

| 看到的 | 意思 | 先查 |
|---|---|---|
| `ping` 超时 | PC 和 Nucleo 没通 | 串口名、USB 线、是否烧录成功 |
| `scan` 什么都没有 | I2C 不通 | RF 板有没有上电，SCL/SDA 是否接反，GND 有没有接 |
| 只有 0x60，没有 0x18 | codec 不回应 | CODEC_RESET_N 那根线（J2-14 ↔ PB14） |
| `PLL=UNLOCKED` | Si5351 没有参考时钟 | U1 26 MHz oscillator 有没有输出 |
| `I2S=NODATA` | codec 没送数据 | BCLK/WCLK/DOUT 三根线；MCLK 有没有 12 MHz（示波器量 J2-16） |

## 5. Progress demo：信号 → codec → MCU → PC

mixer（U7/U8/U9）还没焊。我们用 signal generator 假装 mixer 的输出：

1. Signal generator 设成 **sine，1 kHz（或 5 kHz）**，输出负载设成 **High-Z**，**峰值 ≤ 0.5 V**（codec 输入最大约 0.53 V peak），offset 0。
2. 接到 **U7 的空焊盘**：信号接 **pin 4**，地接 **pin 5**。这一路是 ch0（reference）。
   有第二路的话，同样接到 **U8 pin 4 / pin 5**，这一路是 ch1（reflect）。
3. Signal generator 的地要和 RF 板的 GND 连在一起。
4. 运行：

```bash
.venv/bin/python -m matcher --port /dev/tty.usbmodemXXXX scope
```

屏幕会实时显示两路波形、**频率（Hz）**和**峰值（counts）**。调 signal generator 的频率或幅度，屏幕上的数字也要跟着变。按 Ctrl-C 退出。

两路都接上、并且都设成 5 kHz 时，`meas` 显示的就是"reflect / reference"的比值，也就是 S11 的计算方式。比如第二路幅度是第一路的一半，结果应该约为 −6 dB。

说明：
- 幅度单位是 ADC counts（满量程 32768）。外面的 15k 电阻和 codec 内部的 10k 输入电阻会分压，所以 counts 换算成伏特，要先用已知幅度的信号实测一次，**不要直接用理论值**。
- 板子上 15k + 1 nF 是 low-pass filter（截止约 10.6 kHz），所以输入频率请保持在 1–8 kHz。

## 6. 文件

| 文件 | 内容 |
|---|---|
| `board.h` | pin 对照、频率、bias 范围等常数 |
| `hw.c` | 时钟（HSI48）、UART、I2C、DAC、I2S 底层驱动 |
| `si5351.c` | 时钟芯片：CLK2 = 12 MHz 给 codec，CLK1 = RF，CLK0 = RF + 5 kHz |
| `codec.c` | TLV320AIC3204 设置：48 kHz，16-bit I2S，两路 ADC |
| `dsp.c` | 算频率、幅度、5 kHz 处的复数比值 |
| `main.c` | 命令解析 |
| `test/` | 在电脑上跑的测试（`make test`） |
| `cmsis/` | ST / ARM 官方寄存器定义文件（从 GitHub 下载，许可证在同一个文件夹） |

## 7. 已验证 / 未验证

已验证（`make test`，在电脑上）：
- Si5351 写入的每个寄存器值：PLL 在 600–900 MHz 以内；CLK2 正好 12 MHz；13.56 MHz 完全精确；500 kHz – 100 MHz 范围内 LO − RF 都等于 5 kHz
- codec 设置算出来的时钟：PLL 86.016 MHz，fs 正好 48 kHz，BCLK = 32 × fs，ADC_MOD_CLK ≤ 6.758 MHz
- 每条命令的回复格式和错误处理（跟 `PROTOCOL.md` 一致）
- 频率、幅度、复数比值的计算

**还没在真硬件上验证**（要等接上板子）：
- I2C / I2S 的实际时序
- I2S slave 模式下左右声道对齐
- codec 真实的输入幅度换算
