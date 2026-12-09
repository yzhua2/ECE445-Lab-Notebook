# PC ↔ Board 通信协议 (v0.2)

这份文档规定 PC 上的 Python 和 board 上的 firmware 怎么"对话"。两边都按它来写，就可以分开开发。
以后加功能就在这里加命令，并把版本号往上加。

## 基本规则

- **连接**：USB serial（Nucleo 自带的 ST-LINK virtual COM port），115200 baud，8N1。
- **一行一条命令**：PC 发一行文字，以 `\n` 结尾（board 也要接受 `\r\n`）。命令名不分大小写。
- **回复格式**：board 先回 0 行或多行 **data**，最后**一定**回一行状态：
  - `OK`：成功
  - `ERR <CODE> <说明>`：失败，`<CODE>` 是下面列表里的一个英文单词
- 数字一律用十进制。频率单位是 Hz（整数），电压单位是 mV（整数），S11 用实部和虚部表示（小数）。

## 命令

| 命令 | 作用 | data 行 | 例子 |
|---|---|---|---|
| `PING` | 确认 board 还活着 | 无 | `PING` → `OK` |
| `VERSION` | 查 firmware 版本 | `<版本字符串>` | `VERSION` → `ece445-matcher 0.1` / `OK` |
| `LIMITS?` | 查 varactor bias 的安全范围 | `<min_mV> <max_mV>` | → `3000 8000` / `OK` |
| `FREQ <Hz>` | 设定测量频率 | 无 | `FREQ 13560000` → `OK` |
| `FREQ?` | 查当前测量频率 | `<Hz>` | → `13560000` / `OK` |
| `MEAS [avg]` | 在当前频率测一次 S11，`avg` 是平均次数（默认 1，最大 64） | `<Hz> <re> <im>` | `MEAS 4` → `13560000 0.3120 -0.1450` / `OK` |
| `SWEEP <start> <stop> <points>` | 从 start 扫到 stop，测 `points` 个点（2–201） | 每点一行 `<Hz> <re> <im>` | `SWEEP 13000000 14000000 3` → 3 行 / `OK` |
| `BIAS <ch> <mV>` | 设定 varactor bias 电压。`ch`：0 = series，1 = shunt | 无 | `BIAS 0 4500` → `OK` |
| `BIAS?` | 查两路当前 bias | `<mV_ch0> <mV_ch1>` | → `4500 6000` / `OK` |
| `SAFE` | 两路都回到安全电压（等于 LIMITS 的 min） | 无 | → `OK` |

### v0.2 新增：bring-up 和 progress demo 用

| 命令 | 作用 | data 行 | 例子 |
|---|---|---|---|
| `STATUS` | 查各芯片状态 | `SI5351=<OK\|FAIL> PLL=<LOCKED\|UNLOCKED\|UNKNOWN> CODEC=<OK\|FAIL> I2S=<OK\|NODATA>` | → `SI5351=OK PLL=LOCKED CODEC=OK I2S=OK` / `OK` |
| `REINIT` | 重新设置 Si5351 和 codec（比如 RF 板比 Nucleo 晚上电） | 无 | → `OK` 或 `ERR HW ...` |
| `SCAN` | 扫 I2C 总线 0x08–0x77 | 回应的地址，十六进制，空格分开；没有就是 `NONE` | → `0x18 0x60` / `OK` |
| `ADC` | 采一次（1920 点，40 ms），报两路的频率和幅度 | 两行：`<ch> <freq_hz> <peak> <rms> <dc>`。ch 0 = reference（IN2），ch 1 = reflect（IN3）。幅度单位是 ADC counts（满量程 32768） | → `0 1000.02 8000.0 5656.9 -0.5` / `1 ...` / `OK` |
| `WAVE [n]` | 采一次，送回前 n 个原始点（默认 240 = 5 ms，最大 1920） | 每点一行 `<ch0> <ch1>`（整数 counts） | `WAVE 2` → `8000 1732` / `7932 1587` / `OK` |

说明：
- `MEAS` 用的是 IF = 5 kHz 处的 single-bin DFT：S11 = reflect / reference。reference 太小（峰值 < 50 counts）时回 `ERR HW no reference signal`。
- codec 没送数据时，`MEAS` / `SWEEP` / `ADC` / `WAVE` 回 `ERR HW no i2s data from codec`。
- 频率范围是 500 kHz – 100 MHz（Si5351 的 multisynth 分频比必须在 8–2048 之间）。

## 错误代码

| CODE | 意思 |
|---|---|
| `UNKNOWN` | 没有这个命令 |
| `SYNTAX` | 参数个数或格式不对 |
| `RANGE` | 数值超出允许范围（例如 bias 超出 LIMITS、频率超出硬件能力） |
| `HW` | 硬件出错（例如 codec 没回数据），说明里写具体原因 |

## Firmware 必须遵守的安全规定（来自 proposal）

1. 超出 `LIMITS?` 范围的 `BIAS` 命令**一律拒绝**（回 `ERR RANGE`），不能自己截断后照做。
2. 上电、reset 之后，两路 bias 自动处于 `SAFE` 状态。
3. 每一条完整命令都必须回 `OK` 或 `ERR`，不能不回。

## Python 这边的规定

- 等回复最多 2 秒（`SWEEP` 按点数加时），超时就当作通信断了：停止调谐，尝试发 `SAFE`，记录错误。
- 收到 `ERR` 就不采用这次的测量结果。
