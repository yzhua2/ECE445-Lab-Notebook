# Team 21 Final Presentation: Speaker Script

About 14–15 minutes in total, about 5 minutes per person. Simple words only.
If a word in **bold** comes up, say the short explanation after it the first time.

| Speaker | Slides | Topic | Time |
|---|---|---|---|
| Tian | 1–4, 15 | Intro, problem, original and revised design, ethics | ~4.5 min |
| Xinyang | 5–9, 14 | Block diagram, board, firmware, hardware tests, scorecard | ~5 min |
| Yanheng | 10–13, 16–19 | Algorithm, simulation, failures, conclusions, future work | ~5.5 min |

Change the split if your team divided the work differently. Each person should present the part they actually worked on, because each person gets an individual score.

---

## TIAN

### Slide 1: Cover (20 s)
Good afternoon. We are Team 21: I'm Tian, and this is Xinyang and Yanheng. Our project is an adaptive resonance matcher for wireless power to medical implants. I'll start with the problem, Xinyang will cover the hardware, and Yanheng will cover the software and results.

### Slide 2: The Problem (50 s)
Some medical implants get their power wirelessly. A coil worn on the body sends power to a coil inside the body, at 13.56 megahertz.
This works well only when the two sides are **matched**, which means tuned to each other.
The problem is that the coil moves. The distance changes, the angle changes, and body tissue nearby also changes the tuning. When the match is lost, most of the power bounces back instead of reaching the implant.
A fixed circuit is only right for one position. So our goal was a board that measures how much power bounces back, and retunes itself automatically.
We measure this with **S11**: how much of the signal reflects back. Lower is better.

### Slide 3: Original Design and Requirements (50 s)
Our original plan had two parts. First, a control board with a microcontroller and two **varactors**, which are capacitors whose value changes with voltage. By changing the two voltages, we change the tuning.
Second, a lab instrument called a network analyzer to measure S11, and a Python program to pick the best setting.
On the right are our seven requirements. The key one is R5: after tuning, S11 should improve by at least 6 dB, or reach minus 10 dB. We'll come back to these at the end.

### Slide 4: Revised Design (50 s)
We made one big change. A lab instrument can't be worn on the body, so we decided to build the measurement into our own board, based on an open-source design called NanoVNA.
How it works, at the bottom: a clock chip makes the test signal. Two mixers shift the signal that goes out and the signal that comes back down to a low frequency. Then a codec, which is basically an audio-type ADC, turns them into numbers. S11 is just the ratio of the two.
Because the measurement became the hard part, we built the measurement first, and moved the tuning stage later. In parallel, we wrote the software and a simulator so we could test the algorithm without hardware.
Now Xinyang will walk through the hardware.

---

## XINYANG

### Slide 5: Block Diagram (55 s)
This is the full system. Follow the arrows.
The PC sends commands over a serial link to the microcontroller. The microcontroller controls the clock generator, which makes the test signal and a second signal used by the mixers. The mixers bring the signals down to a low frequency, the codec digitizes them, and the result goes back to the microcontroller to compute S11. Then it would set the varactor voltages at the bottom.
The colors show our status. Solid navy means it worked on hardware: the PC, the microcontroller, and the clock. Red means damaged: the codec. Dashed means not verified, and dotted means not built.

### Slide 6: The Board (40 s)
On the left is our schematic, and on the right is our 4-layer board.
It has all the blocks you just saw on one board: the clock section, the part that separates the outgoing and reflected signals, the mixers, the codec, the microcontroller with USB, and the power supply.

### Slide 7: Assembly, Firmware and Software (45 s)
We assembled the board ourselves. Many parts have pins underneath the chip, so we used hot air to solder and rework them.
The firmware runs on the microcontroller. The PC sends simple text commands, like "set the clock" or "capture samples", and every command answers OK or ERROR, so the PC can run tests automatically.
The software is in Python: a driver for the board, the tuning algorithm, a simulator, and a web page we use to control everything. All 19 software tests pass.

### Slide 8: Clock Test (55 s)
This is our main hardware result on this board.
From the web page, we told the board to set the clock to 6 megahertz. The firmware programmed the clock chip, and we measured the output with an oscilloscope. Then we repeated it at 8 and 10 megahertz.
The scope read [__] megahertz, [__] megahertz and [__] megahertz. Each time the output followed the command.
This proves the whole control path works: from the PC, through our firmware, to the clock chip, to a real signal on the board.

### Slide 9: Codec Test on the Earlier Board (50 s)
We also tested the codec, but on our earlier board, at the progress demo.
We fed in test tones at 1 kilohertz and 2 kilohertz and captured them through the codec. This plot shows the frequencies in the captured data. You can see two clean peaks.
We measured 999.7 and 2000.8 hertz, which is less than 0.05 percent error. So the capture chain worked on the earlier board. As Yanheng will explain, the same chip failed on the new board.
Now Yanheng will cover the algorithm.

---

## YANHENG

### Slide 10: Algorithm (55 s)
The algorithm has two voltages to choose, one for each varactor. It works in three steps.
First, a coarse search: try a 7 by 7 grid of voltage pairs, which is 49 measurements, and keep the best one.
Second, a fine search: from the best point, take small steps in 8 directions. If one is better, move there. If none is better, make the step smaller, and stop when it's tiny.
Third, finish safely: measure the best point again, stop after 60 seconds no matter what, and go to a safe state on any error.
The code is written so the same algorithm runs on the simulator today and on the real board later.

### Slide 11: Simulation Plot (55 s)
Here is one test case in the simulator, with tissue near the coil.
On the left, the orange line is before tuning: it's almost flat at zero dB, so about 95 percent of the power reflects back. The navy line is after tuning: there's a deep dip right at 13.56 megahertz, minus 21.6 dB, which means less than 1 percent reflects.
On the right is how the algorithm gets there. The coarse search reaches about minus 12 dB. Then the fine search keeps improving it, step by step, to minus 21.6.
We also ran four other cases: normal, coil closer, coil farther, and far plus tissue. All five meet our S11 requirement.
I want to be clear: this is simulation, with estimated coil values. It tests the algorithm logic, not the real coils.

### Slide 12: Failure 1, the Codec (55 s)
Now our two main problems.
First, the codec on the new board gives no signal. We checked step by step. One of its reference pins was shorted to ground. We removed the part next to it: still shorted. We lifted the codec off the board: the short went away. We put it back: the short came back. Then we tested the chip alone, and the short was inside the chip.
So it's not a soldering mistake; the chip itself is damaged. We didn't have a spare in time. Without the codec, we can't measure S11 on hardware.

### Slide 13: Failure 2, RF Turns Off the Link (50 s)
Second, when we turn on the RF output, the board stops answering the PC.
On the scope we did see the RF signal and the mixer signal at 13.56 megahertz. But with them on, the serial link drops, and sometimes the board resets. The clock test from before still works fine.
Our best guess is that the strong signal gets into the ground and disturbs the serial link. The fix would be lower output strength, a better ground, and an isolated serial connection. We haven't confirmed this yet.
At the bottom are other problems we did fix, like two shorted mixers, which we found by removing parts one by one.

---

## XINYANG

### Slide 14: Requirements vs. Results (45 s)
Here's our honest scorecard.
R5, the main S11 requirement, is met in simulation. R2 to R4, saving data, detecting a mismatch and retuning, also work in simulation.
R1, R6 and R7 are not achieved on hardware, because the codec is damaged and the varactor stage wasn't built.
What we did verify on hardware is at the bottom: the PC link, the clock at 6, 8 and 10 megahertz, the RF signals on the scope, and the codec capture on the earlier board.

---

## TIAN

### Slide 15: Ethics and Safety (40 s)
For ethics and safety: a real implant would need limits on how much RF energy the body absorbs, safe materials, and medical approval. We only tested on a bench, with no people or animals.
13.56 megahertz is a band set aside for this kind of use, and our power is low.
Following the IEEE Code of Ethics, we report results honestly: hardware results, simulation results and failures are kept separate.
In the lab, we used ESD protection, a current-limited power supply, and turned power off before any rework.

---

## YANHENG

### Slide 16: Conclusions (30 s)
To sum up, we showed three things. A board that the PC controls from end to end, with its clock confirmed on the scope. A capture chain that measured our test tones within 0.04 percent on the earlier board. And a tuning algorithm that meets the target in all five simulated cases, plus a clear root cause for our main failure.

### Slide 17: What We Learned (40 s)
What we learned: a good ground connection comes first; our programming and serial link only worked after we added one. Remove parts one at a time to find a fault. Always use a current-limited supply; one mistake burned our regulator. And a simulator let us keep working while the hardware was stuck.
If we did it again: buy spare chips, add ground pins and test points, build the tuning stage in parallel, and test one block at a time.

### Slide 18: Future Work (30 s)
Next steps, in order: replace the codec and check the measurement. Fix the RF link problem. Build the varactor stage, which is already designed, and close the loop on real hardware. Then fit the simulator to real data and test the remaining requirements.

### Slide 19: Thank You (5 s)
Thank you. We're happy to take questions.

---

## Q&A cheat sheet (whoever owns the topic answers)

- **What is S11?** How much of the signal bounces back. Minus 10 dB means 10 percent of the power reflects.
- **Why not just use a lab instrument?** It can't be worn; the goal is a self-contained device.
- **How do you know the codec is dead and not a solder problem?** The short follows the chip: gone when lifted, back when soldered, present on the bare chip.
- **Why did the clock work but the link drop with RF?** The clock test turns on only one output. When the RF and mixer outputs are also on, we think noise gets into the ground and disturbs the serial link. Not confirmed.
- **Is the simulator realistic?** It uses estimated coil values. It checks the algorithm logic, not real performance.
- **Would it meet 60 seconds?** It needs 77–101 measurements. On hardware that depends on how fast one measurement is, which we couldn't test.
- **Part numbers (if asked):** clock Si5351, mixers SA612A, codec TLV320AIC3204, microcontroller STM32F072, varactors MAVR-000404-0287FT.
