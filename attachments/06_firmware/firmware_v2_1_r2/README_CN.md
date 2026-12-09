# v2.1 demo firmware：第二版板子（PCB-R2）用

这是上次 demo 跑过的 v2.1 firmware，改成能在 **Tian 第二版板子（板载 STM32F072CBT6）** 上跑。原包 `Nucleo_F072RB_v2_1_AI_Package` 没有动。

## 改了什么（只改了 pin）

| | 上次（Nucleo） | 这次（PCB-R2） |
|---|---|---|
| Codec reset | PB14 | **PB0（pin 18）** |
| 和电脑通信 | USART2，走 Nucleo 自带 USB | **USART3，走 J105** |
| 1 kHz 测试信号 | PA4 → U7 pad 4 | **PA4 在板上没接，改用 signal generator** |

命令、codec 和 Si5351 的设置都**和 v2.1 一模一样**。HELP 返回的版本字符串也没改，所以原来的电脑操作台（NanoVNA_Demo.exe）可以直接用。

## 烧录（用 Nucleo 上的 ST-LINK 当烧录器）

1. 拔掉 Nucleo 上 **CN2 的两个跳线帽**，这样 ST-LINK 就不连 Nucleo 自己的芯片。
2. 用杜邦线把 Nucleo 的 **CN4（SWD）** 接到板子的 **J102**：

| Nucleo CN4 | 板子 J102 |
|---|---|
| pin 1 VDD_TARGET | pin 1 VDD |
| pin 2 SWCLK | pin 4 SWCLK |
| pin 3 GND | pin 3 GND |
| pin 4 SWDIO | pin 2 SWDIO |
| pin 5 NRST | **先不接**（UM1724 说接它要先断开 Nucleo 上的 SB12） |

出处：UM1724 Table 4（CN2 跳线）、Table 5（CN4 pin 定义）。如果连不上，可以在 CubeProgrammer 里把 Reset mode 改成 Software reset 再试。

3. 板子 **J1 接 5 V** 上电；**BOOT 跳线（J104）不要插**。
4. 打开 STM32CubeProgrammer → ST-LINK → SWD → Connect，应该读到 STM32F07x。
5. 下载 `build/u4_benchmark_r2.hex`，勾选校验，然后复位。

用完 Nucleo 要恢复时，把 CN2 两个跳线帽插回去。

## 和电脑连接

需要一根 **3.3 V 的 USB 转串口线**（FTDI、CP2102、CH340 都可以）。**不要用 5 V 的。**

| 串口线 | 板子 J105 |
|---|---|
| GND | pin 1 GND |
| RX | pin 2（MCU TX） |
| TX | pin 3（MCU RX） |

TX、RX 要**交叉接**。串口线的 VCC 不要接。设置是 115200、8N1。

上电后应该先收到两行：
```
U4_BENCH,NUCLEO_F072RB,REV_A1,2.1
READY,115200,8N1,TYPE_HELP
```
（开头写的还是 NUCLEO，是故意留着兼容操作台的，实际跑在 PCB-R2 上。）

## 编译

```bash
cd software/firmware_v2_1_r2
make
```
在 Mac 上用 Arm GNU Toolchain 15.3 编译，0 warning，输出 `build/u4_benchmark_r2.hex` 和 `.bin`。

## 还没验证

这份改动**还没在真板子上跑过**。上板时按顺序测：HELP → CHECK U3 → CHECK U4 → CLOCK 6000000（示波器看 MCLK）→ INIT SI5351 → CAPTURE（signal generator 接 U7 pad 4/5）。
