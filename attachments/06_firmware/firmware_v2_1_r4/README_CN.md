# v2.1 demo firmware：第四版板子（NanoVNA_RF_MCU R4）用

从旧板子已跑通的版本（`../firmware_v2_1_r2`）复制过来，**只改了 U4 的 reset 脚**。旧文件夹没有动。

## 和旧板子版本的区别

| | 旧板子 | 第四版 |
|---|---|---|
| U4 reset | PB0（pin 18） | **PB14（pin 27）** |
| 其他（I²C、I²S、串口 J105、烧录 J102、U3 CLK2→R62→U4） | 一样 | 一样 |

依据：第四版 Gerber（KiCad 10.0.6，2026-11-04）里的连线。PB14 也是上次 progress demo 在 Nucleo 上用的 reset 脚。

## 烧录、串口

和旧板子完全一样：Nucleo CN4 → J102 烧 `build/u4_benchmark_r4.hex`；J105 经 Nucleo CN3 接电脑，115200 8N1。

## 1 kHz 信号接哪（⚠️ 和旧板子不一样）

第四版 U7 的焊盘换了功能：

| U7 焊盘 | 第四版 |
|---|---|
| **pad 3** | **OUT_A → R28 → C40 → U4（REF_P）** ← 红夹子 |
| **pad 4** | **GND** ← 黑夹子（或 TP3） |

旧板子是接 pad 4，**第四版 pad 4 是 GND，接错了就采不到信号**。
signal generator：正弦、1 kHz、100 mVpp、High-Z、offset 0。

第四版 reference 通道的正负号和旧板子相反，**频率和幅度不受影响**。

## 测试顺序

HELP → CHECK U3（ACK,0x60）→ CHECK U4（ACK,0x18）→ INIT SI5351 → CAPTURE
→ CLOCK 6000000 / 10000000 / 12000000（示波器量 R62 靠 U4 那端）→ 再 INIT SI5351

## 编译

```bash
cd software/firmware_v2_1_r4 && make
```
0 warning（-Werror），输出 `build/u4_benchmark_r4.hex`。**还没在第四版实物上跑过。**
