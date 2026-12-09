# NanoVNA RF + MCU R3：电路修正及固件适配要求

日期：2026-10-22。基线：Tian Tu 的 NanoVNA_RF_MCU R2，以及 ttrftech/NanoVNA 的 rev 0.2 原理图与当前参考源码。

本文说明 R3 采用的工程决定及对应检查目标。固件部分是待实现、待上板验证的要求；本次没有完成固件移植、烧录或射频性能测试。最终文件检查结果见工程 checks 目录，不能用本说明替代 ERC、PCB DRC 或实物验收。

## 1. 本版的电气变更

| 项目 | R2 | R3 | 理由 |
|---|---|---|---|
| 参考通道 U7 到 U4 | OUT_A 经 C40 接 IN2_L；OUT_B 经 C43 接 IN2_R | C40 接 IN2_R（16）；C43 接 IN2_L（15） | 对齐原版图纸及其固件符号约定 |
| 传输通道 U9 到 U4 | OUT_A 经 C54 接 IN1_L；OUT_B 经 C56 接 IN1_R | C54 接 IN1_R（14）；C56 接 IN1_L（13） | 对齐原版图纸及其固件符号约定 |
| 反射通道 U8 到 U4 | C48 接 IN3_R（21）；C50 接 IN3_L（20） | 保持 | 已与原图相同 |
| U4 硬件复位 | U101 PB0（18）连接 U4 /RESET（31） | 接 U101 PB14（27）；R7 10 kΩ 上拉保留 | 上游触摸屏代码会操作 PB0；按用户要求将 PA4/PA5 留给后续变容二极管偏置 |
| U1 型号标记 | ASVTX-11-26.000MHz | TXEABLSANF-26.000000 | 用户选定完整 MPN；现有封装不变，机械兼容性仍待验证 |
| U1 的 C16/C60 | C16 为 VC 滤波，C60 为 VCC 去耦 | C16 为 VCC 到 GND 的 100 nF 去耦；C60 为 OSC_CTRL 到 GND 的 100 nF 滤波 | 使 C16 功能与原版参考一致；没有新增器件或改变电容值 |

U7/U9 的变更不等于原 R2 一定无法测量。固定差分反相可由一致的软件定义及适当校准处理；R3 选择原版接法以减少约定混用。R3 必须重新校准，不能继续使用 R2 保存的校准数据。

同名网络标签在 KiCad 中具有真实电气连接作用，不能把原来的标签式画法称为“完全未连接”。R3 将关联去耦、偏置和测试点放回对应功能电路旁，并用导线表达局部连接；主信号连接与电源连接应能直接阅读。

## 2. 保留的合理适配

**MCU 保留 STM32F072CBT6。** 原 PDF 标 STM32F072C8T6，但 C8 的 Flash 为 64 KB，CB 为 128 KB；两者采用相同 LQFP48 引脚布局。上游 `STM32F072xB.ld` 分配 96 KB 程序区及 32 KB 校准数据区，并在 `0x08018000` 开始放置后者。仅为匹配旧图而换成 C8，不能运行这一存储布局。保留 CB 是明确选型决定，仍需针对 R3 接线适配固件。[ST 数据手册](https://www.st.com/resource/en/datasheet/stm32f072cb.pdf)、[上游链接脚本](https://github.com/ttrftech/NanoVNA/blob/master/STM32F072xB.ld)

**LO 保留 1 kΩ 串联 / 82 Ω 对地。** R4/R5/R6 为三个支路的 1 kΩ 串联电阻；R1/R2/R3 为 82 Ω 端接。理想 3.3 Vpp 驱动产生约 `3.3 × 82 / (1000 + 82) = 0.250 Vpp`。NXP 给出的外部 LO 要求是通过隔直电容注入 pin 6、幅度 200–300 mVpp。实际幅度还受 Si5351 输出驱动、负载及布线影响，需测量；不能仅因原图为 300/300 就改回。[SA612A 数据手册，第 6 页](https://www.nxp.com/docs/en/data-sheet/SA612A.pdf)

**U1 到 U3 XA 保留 C61=100 nF。** Skyworks 的外部时钟驱动示例采用 0.1 µF 隔直并让 XB 悬空，示例输入为约 1 Vpp。原图直连是参考差异，不构成删除隔直电容的充分理由。U1 已选定 TXEABLSANF-26.000000，实际输出电平及现有封装与器件机械图的兼容性仍需核对。[Si5351 数据手册 §6.6、图 14](https://www.skyworksinc.com/-/media/SkyWorks/SL/documents/public/data-sheets/Si5351-B.pdf)

**OSC_CTRL 保留固定偏置，未恢复 MCU DAC 驱动。** R60=12 kΩ 从 3.3 V 接到 OSC_CTRL，R61=10 kΩ 从 OSC_CTRL 接 GND，理想空载偏置约 1.5 V；C60 在该节点滤波。PA4/DAC_OUT1、PA5/DAC_OUT2 均保持未连接，保留用于后续变容二极管偏置。U1 型号已选定，但本次没有新增 DAC 驱动或变容偏置电路。实际扫频由 MCU 经 I²C 配置 U3 实现。

## 3. 固件必须适配的内容

### 3.1 PB14 控制 codec 硬件复位

将 codec 复位 GPIO 定义为 **U101 PB14（物理 pin 27）**，不要继续使用 PB0 或上一版的 PA4。PB14 应为普通 GPIO 输出，不应同时配置为 SPI2 的复用功能。上电后确认 IOVDD 与 DVDD 已建立，使 /RESET 为低并保持至少 TI 要求的 10 ns；工程实现可使用明显更长的毫秒级脉冲。释放为高后至少等待 1 ms，再进行 codec 初始化。电源上升时保持低电平是 TI 推荐做法；MCU 启动后仍应明确执行一次硬件复位。随后可以使用 I²C 软件复位，但不能把软件复位当作上电硬件复位的替代。[TI SLAA557 §3.1–3.2](https://www.ti.com/lit/ml/slaa557/slaa557.pdf)

PA4/DAC_OUT1 与 PA5/DAC_OUT2 当前均未连接，按用户要求保留给后续变容二极管偏置设计；本版尚无该偏置电路。PB0 未连接也不意味着 LCD/触摸代码已经适配；本板没有这些操作部件，仍需在固件中禁用或移植相关逻辑。

### 3.2 codec 内部 LDO 与模拟电源

硬件连接为 U4 pin 6 IOVDD、pin 26 LDOIN、pin 30 LDO_SELECT 接 3.3 V；pin 29 DVDD 与 pin 24 AVDD 为各自的内部 LDO 输出，不能接到外部 3.3 V。pin 18 REF 独立去耦。

固件必须先正确建立模拟供电再启用模拟通道和 PLL：Page 1 Register 1 的 D3=1 关闭 AVDD 与 DVDD 的弱连接；Page 1 Register 2 的 D0=1 开启 AVDD LDO、D3=0 启用模拟块。若保持两个 LDO 的默认电压选择，则该寄存器字段组合为 `0x01`，标称 AVDD/DVDD 为 1.72 V。不要照抄使用外部 AVDD 的例程把该寄存器写为 `0x00`，那会保持内部 AVDD LDO 关闭。保留规定的电源建立/参考充电等待，并测量 AVDD、DVDD、REF。具体写入顺序仍须结合 TI 完整上电流程实现。[TI SLAA557 §5.3.2–5.3.3](https://www.ti.com/lit/ml/slaa557/slaa557.pdf)

### 3.3 12 MHz MCLK 候选时钟计划：尚未移植

上游原代码使用 8 MHz MCLK、P=R=1、J=10、D=7520，得到 86.016 MHz PLL。TI 规定 D 非零时 PLL 输入除以 P 必须处于 10–20 MHz；原 8 MHz 配置不满足。同时原高范围模式的 86.016 MHz 也低于对应供电条件下的规定范围。因此不能将其作为已符合器件规格的配置直接复制。

以下是一组计算后的候选参数，必须由固件开发者实现并实测：

| 项目 | 候选设置 / 计算结果 |
|---|---|
| Si5351 CLK2 / U4 MCLK | 12.000 MHz |
| codec PLL | P=1，R=1，J=8，D=1920；输出 `12 MHz × 8.1920 = 98.304 MHz` |
| ADC 分频 | NADC=2，MADC=8，AOSR=128；采样 `98.304 MHz / (2×8×128) = 48 kHz` |
| 如果继续沿用 DAC 时钟树生成串行时钟 | NDAC=2，MDAC=8，DOSR=128；BDIV_CLKIN=DAC_CLK |
| BCLK 分频 | DAC_CLK=49.152 MHz，BCLK_N=32，得到 1.536 MHz |
| 串行接口 | codec 主机输出 BCLK/WCLK；STM32 I²S 从机接收；16-bit stereo，WCLK=48 kHz |

先让内部供电建立，配置 PLL 并留足锁定时间，再启用采样及串行时钟。TI 描述 PLL 上电后典型约 10 ms 可用，这个典型值不能当成所有条件下的保证上限。必须同步修改 Si5351 CLK2、PLL 和所有相关分频；只把 MCLK 的数字改成 12 MHz 会得到错误采样率。若 MCU 使用内部 HSI48/CRS，不能误把新的 12 MHz MCLK 当作其 8 MHz 外部输入。

这张表不是可直接复制的完整寄存器初始化程序。还要核对处理块、接口格式、分频器上电顺序、ADC 使能和 DMA，并测出 MCLK=12 MHz、BCLK=1.536 MHz、WCLK=48 kHz 与正确样本帧。[TI 数据手册 §7.3](https://www.ti.com/lit/ds/symlink/tlv320aic3204.pdf)、[TI SLAA557 §2.7.1](https://www.ti.com/lit/ml/slaa557/slaa557.pdf)

### 3.4 采样通道、控制接口与重新校准

按照原版固件约定，左 ADC 作为参考，取 IN2_L−IN2_R；S11 时右 ADC 取 IN3_R−IN3_L，S21 时切换为 IN1_R−IN1_L。R3 对应参考为 U7 OUT_B−OUT_A，反射/传输为各自 OUT_A−OUT_B。不要再额外应用针对旧 R2 传输接法设置的取反补丁；应从原始样本检查符号并重新建立校准。[上游 tlv320aic3204.c](https://github.com/ttrftech/NanoVNA/blob/master/tlv320aic3204.c)

I²C 使用 PB8/PB9；codec 控制总线不超过 400 kHz。I²S 使用 PB12/WCLK、PB13/BCLK、PB15/codec DOUT；读数据不能用 I²C 替代。PA9 USB VBUS 检测保持原 R2 的低有效逻辑；USB 仍为数据接口，整板依赖 J1 外部 5 V。必须检查实际时钟、codec 供电、连续采样和 USB 传输后再校准；S11 重新进行 OSL，S21 若使用则单独完成传输校准与验证。

## 4. R3 关键网络检查目标

以下为结构断言，供导出 KiCad 网表后比较。`U4.16` 表示 U4 的物理 pin 16。无极性 R/C 如在重画中对调 1/2 引脚，可按连接两端集合等效比较；芯片引脚不能这样交换。网络名可能改变，应比较引脚集合。

| 编号 | 必须成立的连接 / 隔离 |
|---|---|
| N01 | C40 的 codec 侧仅连接 U4.16；C43 的 codec 侧仅连接 U4.15 |
| N02 | C54 的 codec 侧仅连接 U4.14；C56 的 codec 侧仅连接 U4.13 |
| N03 | C48 的 codec 侧连接 U4.21；C50 的 codec 侧连接 U4.20 |
| N04 | U4.31、U101.27、R7 低端同网；R7 高端接 3.3 V；U101.14 和 U101.18 不在该网 |
| N05 | U101.14、U101.15 保持未连接，预留变容二极管偏置；OSC_CTRL 不能连接 U101.14、U101.15 或任何数字输出 |
| N06 | OSC_CTRL = U1.1 + R60 下端 + R61 上端 + C60 非地端；R60 上端接 3.3 V；R61 下端及 C60 另一端接 GND |
| N07 | C16 跨接 U1.4 的 3.3 V 与 GND；U1.2 接 GND |
| N08 | U1.3 经 C61 串联至 U3.2；两端不可导线短接；U3.3 为 NC |
| N09 | U3.1/U3.7 接 3.3 V，U3.8 接 GND；U3.7 的功能为 VDDO |
| N10 | U3.10 → C1 → R6/R5/R4 公共 LO 输入；R6 支路经 C37 到 U7.6，R5 支路经 C38 到 U8.6，R4 支路经 C36 到 U9.6 |
| N11 | R3/R2/R1 分别从上述三个 LO 分压节点接 GND；R4/R5/R6=1 kΩ，R1/R2/R3=82 Ω；U7/U8/U9 的 pin7 全为 NC |
| N12 | U3.9 经 C34 到 RF_DRIVE 电桥网络；RF_DRIVE 不可直接连 X2 信号端 |
| N13 | U3.6 经 R62=33 Ω 到 U4.1；不连 U101.5/PF0 |
| N14 | U4.3 ↔ U101.25；U4.2 ↔ U101.26；U4.5 ↔ U101.28 |
| N15 | U101.45 ↔ U3.4 ↔ U4.9 ↔ R90 下端；U101.46 ↔ U3.5 ↔ U4.10 ↔ R91 下端；两只 2.2 kΩ 上拉的高端为 3.3 V |
| N16 | U4.6/U4.26/U4.30 接 3.3 V；U4.12/U4.7/U4.17/U4.28/U4.33 接 GND |
| N17 | U4.24=CODEC_AVDD，只连 C7/C80 非地端；U4.29=CODEC_DVDD，只连 C8/C81 非地端；U4.18=CODEC_REF，只连 C9/C82 非地端；这三网相互隔离且不直接接 3.3 V |
| N18 | J1 的 5 V 经 FB1/FB2/FB3 分别给 U7.8/U8.8/U9.8；各混频器 pin3 为 GND；5 V 不可直接进入 MCU 或 codec 的 3.3 V 供电 |
| N19 | U101.1/VBAT、.9/VDDA、.24/VDD、.36/VDDIO2、.48/VDD 接 3.3 V；.8/VSSA、.23/.35/.47/VSS 接 GND |

还应保留 USB、SWD、BOOT0、NRST 及 UART 的既有 R2 电气连接，并比较完整网表，不能只凭上述关键列表宣布所有连接正确。

## 5. 参考说明中的一处纠正与待确认边界

用户提供的 README 将 RF_DRIVE 的信号流同时指向 X2 衰减网络；原版 PDF 中 X2 是独立接收输入，没有这条直接连接。重画不能按该箭头新增导线。README 的 U7/U9 codec 引脚极性、原版 C16 功能及 MCU PA5 DAC_FC 描述则已与 PDF 逐线核对。

R3 是基于 NanoVNA 的 RF+MCU 改版。板载显示、触摸、电池和充电电路没有被本次补齐；固定偏置也没有变成 DAC 调谐。U1 已选定 TXEABLSANF-26.000000，保持现有封装后的机械兼容性、实物输出电平、LO 幅度、codec 时钟初始化、校准性能及最终制造条件仍需落实。工程图可读性和文件检查通过不能代替这些实物验证。
