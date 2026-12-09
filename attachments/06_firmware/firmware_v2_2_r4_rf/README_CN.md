# v2.2 firmware：第四版板子 + 打开 U7–U9 需要的 LO / RF

从 `../firmware_v2_1_r4`（已经在第四版上跑通的版本）复制过来，**只加了 RF 命令**，其他命令完全一样。`firmware_v2_1_r4` 没有动。

## 新命令

| 命令 | 作用 |
|---|---|
| `RF <Hz>` | U3 CLK1 输出 RF = Hz，CLK0 输出 LO = Hz + 5000（IF 默认 5 kHz） |
| `RF <Hz> <IF_Hz>` | 自己指定 IF，100–20000 Hz。例：`RF 13560000 1000` → U4 应该看到 1 kHz |
| `RF OFF` | 关掉 CLK0、CLK1（CLK2 给 U4 的 12 MHz 不受影响） |

- RF 范围 1 000 000 – 29 980 000 Hz
- **必须先 `INIT SI5351`**（它锁定 PLLB 624 MHz）。`INIT` / `CLOCK` 会把 RF 关掉
- 三路都用 PLLB，CLK2（MCLK）不受影响；CLK0/CLK1 用 8 mA 驱动
- 主机测试：1–29.98 MHz、IF 100–20000 Hz，寄存器反算的 LO − RF **正好等于 IF**

## ⚠️ 使用前

**U7–U9 没通电（FB1–FB3 拆了）时不要开 RF。** LO 会通过 /OE 脚往没电的芯片里灌电流。

## 测试顺序（U7–U9 修好、FB 焊回以后）

1. 烧 `build/u4_benchmark_r4_rf.hex`
2. `INIT SI5351` → `RF 13560000 1000`
3. 示波器：TP4 看 LO（约 13.561 MHz）
4. `CAPTURE`：左右两路应该看到 **约 1000 Hz**，不需要 signal generator
5. `RF OFF`

**还没在板子上跑过。**
