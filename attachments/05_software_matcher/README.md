# ECE 445 Team 21 — Adaptive Matcher Software

电脑这边的 Python 程序：和 board 通信、测 S11、自动调 varactor 找到最好的 match、把每一步存下来。
board 那边的 firmware 在 `firmware/`（Nucleo-F072RB，接线和烧录见 `firmware/README_CN.md`）。
没有板子时用 **simulator**（一个"假 board"）代替，所有功能都能先跑通。

## 文件

| 文件 | 作用 |
|---|---|
| `PROTOCOL.md` | PC 和 board 之间的命令格式。写 firmware 的人照着它来 |
| `firmware/` | Nucleo 上跑的 C 程序 |
| `matcher/protocol.py` | 解析 board 的回复 |
| `matcher/device.py` | 发命令给 board（真的用 USB serial，假的用 simulator） |
| `matcher/sim.py` | 假 board：用电路模型算出 S11，回复格式和真 firmware 一样 |
| `matcher/tuner.py` | Auto-matching 算法：先 coarse grid，再在最好的点附近 fine search |
| `matcher/datalog.py` | 把每次测量存成 `.jsonl` 文件 |
| `matcher/cli.py` | 命令行入口 |
| `tests/` | 自动测试 |

## 怎么用（都在 `software/` 文件夹里运行）

```bash
python3 -m matcher ping                         # 确认连上
python3 -m matcher meas                         # 测一次 S11
python3 -m matcher bias 0 4500                  # series varactor 调到 4.5 V
python3 -m matcher sweep 13000000 14000000 11   # 13–14 MHz 扫 11 个点
python3 -m matcher tune --label "2cm, no tissue"  # 自动调到最好
python3 -m matcher demo                         # 所有 simulator 场景各调一次，看能不能达标
python3 -m matcher status                       # 芯片状态
python3 -m matcher scan                         # I2C 上有哪些芯片
python3 -m matcher adc                          # 两路 codec 输入的频率和幅度
python3 -m matcher scope                        # 实时文字示波器（progress demo 用），Ctrl-C 退出
python3 -m matcher wave 480 --csv wave.csv      # 存原始波形
python3 -m unittest -v tests.test_matcher       # 跑自动测试
```

- 默认用 simulator。换场景：`--sim closer`、`--sim farther`、`--sim tissue`、`--sim far_tissue`。
- 接真 board：先 `pip install pyserial`，再把 `--sim ...` 换成 `--port <串口名>`（Mac 上一般是 `/dev/tty.usbmodemXXXX`）。
- log 存在 `software/logs/`。

## Auto-matching 怎么找

1. **Coarse grid**：两路 bias 各取 7 个电压（3–8 V），一共试 49 组，找出最好的一组。
2. **Fine search**：在最好的点周围 8 个方向各走一步，哪个更好就走过去；都不更好就把步子减半，一直到步子小于 25 mV。
3. 最后把 board 留在最好的那组电压上，再测一次确认。
4. 超过 60 秒就停下，用目前找到最好的。中间出错就让 board 回到 `SAFE`。

## Simulator 的限制

simulator 里的线圈、电容数值是**估的**，只用来测试程序逻辑，不能当成真实硬件的预测。拿到真实线圈的测量数据后，要回来改 `matcher/sim.py` 里 `CoilLink` 的参数。
