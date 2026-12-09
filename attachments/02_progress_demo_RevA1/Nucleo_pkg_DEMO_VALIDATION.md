# NanoVNA Progress Demo 控制台验证记录

日期：2026-11-02。目标：RF PCB Rev A1 + NUCLEO-F072RB，控制台 / 固件 2.1。

## 实物状态与本次范围

用户此前测得 RF 板输入约 5.00 V、3.3 V 轨约 3.33 V，台式电源处于 CV。
最近记录的扫描为 U3 (0x60) ACK、U4 (0x18) NACK；没有已经通过的 U4 ADC / I²S 采样结果。
U7/U8/U9 未装。本次仅编写、编译、离线检查和打包软件；未打开硬件串口、烧录 MCU 或改变板上输出。

## 软件与固件检查

- 全套 69 项 Python 测试通过：11 项数据解析/计算、39 项串口后端、19 项 GUI 状态/操作测试。
- 测试使用明确的离线替身和临时目录，不作为实测结果交付。
- 核对无应答、超时、错误回包、丢帧、越界值、串口断开、初始化失效、重复采集停止和窗口关闭。
- ADC 初始化失败时不能开始采集；收到不完整数据时保留失败证据，不生成替代采样。
- 固件以 ARM GNU GCC 13.3、`-Wall -Wextra -Werror` 构建通过：Flash 9832 bytes、RAM 8372 bytes。
- 新增的独立检测处理程序通过 20 项 Cortex-M0 离线执行测试，涵盖 U3/U4 的 ACK、NACK、总线错误、超时及复位状态。外设寄存器由测试替身提供，不代表实物芯片响应。
- 中英文切换保留连接、参数、采样数据和活动任务；旧固件禁用独立检测按钮并提示升级。
- 独立检测只探测选中地址：U3 为 0x60，U4 为 0x18。U4 若已被保持在复位状态，先释放复位；不会执行 ADC 初始化。ACK 仅确认地址响应。
- 固件镜像的向量、地址范围、HEX 校验和、HEX/BIN 一致性通过，详情见 `IMAGE_VALIDATION.json`。
- 对真实编译的 ARM 时钟计算代码运行 1017 个频率、5 个越界值和 16 个参数解析用例；名义时钟寄存器反算最大舍入误差 0.6253 Hz。不包含晶振误差，也不是实测精度。
- DAC 使用 TIM6/DMA3；I²S 使用 DMA4。采样前后检查 DAC DMA 状态，源故障时不返回成功采样。
- Nucleo 排针与 PA4/A2 的对应关系按 ST UM1724 核对。

当前 HEX SHA256：`29a1606d073c45a81137fc5eeffaf7082c896f92c4b3a6bf0660355d4e6e3aa0`。

## 运行与实物验收

打包后的 Windows EXE 已分别以中文、英文启动，均正常退出，两个界面的实际截图已人工查看。控制台启动、截图和构建检查的机器结果见 `software_validation/release_checks.json`。
完整便携包不需 Python；必须解压整个目录，保留 EXE 旁的 `_internal` 文件夹。

上板仍需逐项完成：

1. 用户手动给 Nucleo 下载并校验 v2.1 HEX；确认串口返回 2.1，再分别执行 U3、U4 检测。
2. 复查共地和输入接线，特别使用 J2-4 GND，避开此前疑似受损的 J2-1。
3. 示波器确认 PA4 输出 1 kHz / 2 kHz，以及 100 / 50 mVpp 的实际变化。设定值不是测量值。
4. U3 独立模式下，在 J2-16 实测 6 / 10 / 12 MHz。时钟计算假设 U1 为 26 MHz。
5. 解决 U4 NACK，成功初始化，再确认 MCLK、BCLK、WCLK 和真实 I²S 采样。
6. 对实际输入的频率与幅度变化保存 ADC 数据；只有这一步通过，才能展示 PCB 采样链路工作。

仅有 Nucleo DAC 波形证明测试源；仅有 U3 时钟证明该时钟控制路径。
本软件不证明完整 NanoVNA、混频器、S11/S21、绝对增益、SNR/THD 或连续无丢帧性能。
ADC 曲线为原始 counts，分批 2048 帧；默认频率轴采用名义 48 kHz，可填入实测 WCLK。

## 重现离线检查

在源代码目录：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s pc -p 'test_*.py' -v
.\.venv\Scripts\python.exe firmware/verify_image.py
```

时钟数学测试见 `firmware/tests/README.md`。源码中旧版验证记录仅保留为历史记录，不代表本次固件。
