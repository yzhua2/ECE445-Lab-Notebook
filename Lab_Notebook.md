# ECE 445 — Individual Lab Notebook

**Main notebook:** This `Lab_Notebook.md` contains the individual lab entries E01–E17 and the retrospective engineering analysis. Use the contents below to navigate; `attachments/` contains supporting records.

**Yanheng Zhuang (Austin), yzhua2 · Team 21 · Fall 2026**  
**Project:** Wearable Adaptive Resonance Matcher  
**Teammates:** Xinyang Liu and Tian Tu  
**TA:** Shiyuan Duan  
**Record preparation:** Consolidated December 8–9, 2026 from project records. Entry dates refer to the historical work dates in Central Time.

## Scope and contributions

This notebook organizes notes and records I kept during the project, including dated messages, photographs, measurements and software records. The original records were made during the project; this Markdown version was organized and formatted on December 8–9, 2026. Calculations and interpretations newly added during this preparation appear in the retrospective analysis section.

My contributions included component checks, soldering, physical measurements, debugging, specifying software requirements and operating the demonstration interface. I performed most of the soldering and rework on December 2–3, with joint work identified below. Xinyang collected the early ADC captures on his Windows setup.

**Software contribution:** I wrote the main project code attributed to me in this notebook; AI assistance was limited to debugging, as I reconfirmed on December 9, 2026. Teammate contributions are identified in the relevant entries, and vendor code retains its original licensing. I connected and tested the board and personally operated the web interface on December 3. Supplementary analysis scripts created during preparation of this document are identified separately in the analysis folder.

## Contents

| Entry | Activity date, 2026 | Topic |
|---|---|---|
| [E01](#e01--october-22-pcb-arrival-and-component-check) | October 22 | PCB arrival and component check |
| [E02](#e02--october-28-software-and-search-method) | October 28 | Software and search method |
| [E03](#e03--october-30-initial-nucleo-firmware) | October 30 | Initial Nucleo firmware |
| [E04](#e04--november-2-u4-not-responding-on-i2c) | November 2 | U4 I²C failure |
| [E05](#e05--november-3-4-u4-rework-and-progress-demo) | November 3–4 | U4 rework and ADC verification |
| [E06](#e06--november-4-evening-progress-report) | November 4 evening | Progress report |
| [E07](#e07--november-10-varactor-order-follow-up) | November 10 | Varactor procurement |
| [E08](#e08--november-17-integrated-board-checks) | November 17 | Integrated-board checks |
| [E09](#e09--november-30-handoff-programming-and-u10-failure) | November 30 | Handoff, programming and U10 |
| [E10](#e10--december-1-mock-demo-preparation-and-fourth-board-assembly) | December 1 | Mock demo preparation and assembly |
| [E11](#e11--december-2-fourth-board-swd-and-power-debugging) | December 2 | SWD and power debugging |
| [E12](#e12--december-3-early-morning-mixer-branches-and-clock-measurements) | December 3 early morning | Mixer branches and clocks |
| [E13](#e13--december-3-midday-pa4-injection-and-ground-repair) | December 3 midday | PA4 injection and ground repair |
| [E14](#e14--december-3-u4-reference-node-fault) | December 3 | U4 reference fault |
| [E15](#e15--december-3-afternoon-serial-interface-and-rf-failure) | December 3 afternoon | Serial interface and RF failure |
| [E16](#e16--december-3-simulation-results-and-final-demo) | December 3 | Simulation and final demo |
| [E17](#e17--december-5-6-final-presentation) | December 5–6 | Final presentation |

The [analysis appendix](#retrospective-engineering-analysis) contains calculations, an architecture comparison, and proposed follow-up tests. The [source index](SOURCE_INDEX.md) maps entries to attachments.

## Project baseline — September proposal

The [proposal](attachments/01_docs/ECE445_Adaptive_Impedance_Matching_Proposal.md) describes a wearable-to-implant coil link whose input match changes with coil position and loading. The proposed prototype used a laboratory VNA to measure reflection and transmission, a PC search algorithm, and a custom board controlling series and shunt varactor biases. The intended tuning target was at least 6 dB improvement in S11 magnitude, or a final value of −10 dB or lower, under repeatable conditions. The proposal also called for receive-side improvement and a tuning cycle within 60 seconds.

The later hardware work concentrated on constructing a NanoVNA-derived measurement board. We discussed this change as a team and raised it with the TA. The exact meeting date and response were not recorded. The September proposal remains the baseline for comparing the intended design with the final implementation.

## E01 — October 22: PCB arrival and component check

**Objective:** Check the received PCB and components against the reference circuit before assembly.

**Work and observations:** I reviewed the received PCB, component orders and BOM comparison against the NanoVNA reference. I specifically questioned the MCU suffix because a similar part number was not enough to establish that the delivered device matched the intended design. The physical PCB had arrived. The matching-network order showed requested quantities with no recorded receipts at that time, so procurement and assembly still needed separate tracking.

**Result and subsequent work:** The received measurement PCB and the planned tuning components needed separate tracking. Software work began while assembly remained incomplete. The final receipt of the varactors is still unconfirmed.

![Received Rev A1 board](attachments/07_photos_original/20261022_1839_1.jpg)

*Figure 1. Rev A1 PCB received October 22, before completion of assembly and testing.*

**Sources:** Figure 1; order photographs in the [photo folder](attachments/07_photos_original/); [reference schematic](attachments/09_schematic_pcb/nanovna-sch.pdf).

## E02 — October 28: software and search method

**Objective:** Prepare a PC-side control and tuning workflow while the board was only partly assembled.

**Work:** I was responsible for software and wrote the `matcher` implementation and tests based on the project requirements. The retained code separates command parsing, device access, a simulated device, tuning, and JSONL logging. This made it possible to exercise the control logic before a functioning measurement-and-bias board was available.

**Implemented method:** The tuner minimizes S11 magnitude in dB using two bias controls. It reads the device limits, performs a 7 × 7 coarse scan, and then tries eight neighboring directions around the best setting. With the simulator's 3000–8000 mV limits, the initial fine-search step is approximately 416.7 mV; an unsuccessful pass halves the step. Settings are rounded and clamped, and evaluated settings are cached. The measurement request uses four averages.

**Result:** The matcher and simulator provided a software path for testing search behavior while hardware assembly continued. Physical bias control and measured S11 integration were still incomplete. The appendix compares the implemented search with simpler alternatives.

**Sources:** [tuner.py](attachments/05_software_matcher/matcher/tuner.py), [sim.py](attachments/05_software_matcher/matcher/sim.py), [protocol](attachments/05_software_matcher/PROTOCOL.md), [tests](attachments/05_software_matcher/tests/test_matcher.py).

## E03 — October 30: initial Nucleo firmware

**Objective:** Prepare firmware for the proposed control and acquisition workflow.

**Work:** The initial Nucleo firmware was prepared around October 30. It included clock control, codec access, signal processing and command handling. There is no retained flashing or hardware-validation record for this initial version.

**Result and subsequent change:** Progress-demo work subsequently used a separately supplied v2.1 package. The successful early ADC captures therefore belong to that later package and setup.

**Source:** [initial firmware](attachments/06_firmware/firmware/).

## E04 — November 2: U4 not responding on I2C

**Objective:** Establish communication with the clock generator and codec before attempting acquisition.

**Work and observations:** I received the team's v2.1 package and demonstration instructions. The retained GUI logs use Windows COM4. They show a Rev A1/Nucleo setup in which U3 at address `0x60` acknowledged and U4 at `0x18` returned NACK. These are teammate-side results; I reviewed them and participated in the hardware debugging.

**Debugging direction:** A response from U3 narrowed the fault to the U4 path or its local conditions, but did not by itself distinguish poor soldering, missing power, reset, or a broken signal connection. We checked the U4 path and reworked its soldering. Intermediate voltage readings were not retained.

**Follow-up:** The successful captures on November 3 and 4 provide evidence of recovery of the tested ADC path after this fault.

**Sources:** [November 2 serial logs](attachments/02_progress_demo_RevA1/NanoVNA_Demo_results_Nov2/); [validation note](attachments/02_progress_demo_RevA1/Nucleo_pkg_DEMO_VALIDATION.md).

## E05 — November 3-4: U4 rework and progress demo

**Objective:** Recover codec communication and demonstrate acquisition of known low-frequency test signals.

**My contribution:** I soldered some resistors and capacitors and participated in debugging with the oscilloscope and power supply. U4 communication recovered after the team resoldered it. The ADC records were collected on Xinyang's Windows setup.

**Setup:** Rev A1 RF board with external Nucleo-F072RB; the capture report describes the mixers as absent. The Nucleo DAC supplied the requested test tone. The command requested 100 mVpp, but the report explicitly records no calibrated input-amplitude measurement. Each capture contains 2048 frames, analyzed using nominal 48 kS/s.

| Capture, Central Time | Requested tone | Estimated tone | Relative error | Left-channel AC RMS | Left-channel peak-to-peak |
|---|---:|---:|---:|---:|---:|
| November 3, 16:33 | 1000 Hz | 999.6932 Hz | 0.0307% | 882.35 counts | 2504 counts |
| November 4, 14:07 | 2000 Hz | 2000.7643 Hz | 0.0382% | 913.07 counts | 2603 counts |

**Result:** These records support functional left-channel tone acquisition on the early board. They do not validate the RF mixing chain, calibrated amplitude, both analog channels, or S11. The right channel did not contain the commanded tone in these tests. My November 4 message reports a successful progress demo, but no complete set of clock-frequency measurements accompanies that statement.

![Original 1 kHz capture plot](attachments/02_progress_demo_RevA1/legacy_RevA1_captures/1kHz/waveform_fft.png)

*Figure 2. Retained progress-demo plot for the 1 kHz capture. ADC counts are not calibrated volts; the frequency axis uses the nominal sample rate.*

**Sources:** [1 kHz report](attachments/02_progress_demo_RevA1/legacy_RevA1_captures/1kHz/report.json), [1 kHz raw samples](attachments/02_progress_demo_RevA1/legacy_RevA1_captures/1kHz/samples.csv), [2 kHz report](attachments/02_progress_demo_RevA1/legacy_RevA1_captures/2kHz/report.json), [2 kHz raw samples](attachments/02_progress_demo_RevA1/legacy_RevA1_captures/2kHz/samples.csv).

## E06 — November 4 evening: progress report

**Objective:** Summarize the status after the progress demo.

**Work:** I prepared an individual progress report. The source package places this work late on November 4, following the demo. This was a documentation session, not an additional experiment.

**Record organization:** The report summarized the project status. The ADC CSVs, capture reports and photographs remain the supporting records for the measurements described in E05.

## E07 — November 10: varactor order follow-up

**Objective:** Determine whether the components required for physical tuning were available.

**Observations:** The supplied procurement account and screenshot still showed the order as requested, with two MAVR devices requested and no recorded receipt. I asked about the order status. A later handoff note mentions parts marked MAVR in a component box, so the material does not establish the final arrival status conclusively.

**Result:** The final measurement boards did not provide a completed, tested varactor-bias network. Procurement status and implemented function must be distinguished: even arrival of a component would not demonstrate that it was soldered, biased, or tuned under software control.

**Implementation status:** Final receipt is not established by the retained records, and no physical varactor test is documented.

**Sources:** [order screenshot](attachments/07_photos_original/20261110_1833_1.png); [later handoff note](attachments/03_board2_R2/Team21_R2_Mac_Handoff_START_HERE.txt).

## E08 — November 17: integrated-board checks

**Objective:** Check the integrated MCU board before progressing to analog measurements.

**Work and observations:** I reported a damaged MCU pin 30, identified in the discussion as PA9/VBUS sensing. Whether that function could be bypassed depended on the actual interface and firmware configuration; the suggestion to bypass it was not a complete board validation. I also reported approximately 0.53–0.56 Ω between TP2 and TP3. The reading remained about 0.5 Ω after U4 rework and removal. With the bench source set to 1 V and a 0.3 A limit, the reported voltage fell to 0.247 V.

**Interpretation:** The low rail-to-ground resistance and collapsed supply were consistent with an excessive load or short. Removing U4 did not clear the symptom, so attributing this particular fault solely to U4 would have been unsupported. The exact short location was not established that day.

**Software and follow-up:** I adapted the firmware for the integrated board. Subsequent work involved the handoff and renewed power checks on November 30. The naming relationship between this board, “R2,” and the board called “third version” in conversation remains unresolved.

**Sources:** [board photograph](attachments/07_photos_original/20261117_1909_1.jpg), [R2 firmware](attachments/06_firmware/firmware_v2_1_r2/), dated messages.

## E09 — November 30: handoff, programming and U10 failure

**Objective:** Bring up the integrated board on my Mac and recover stable power and communication.

**Afternoon work:** I used the Nucleo interface and STM32CubeProgrammer. Retained screenshots show the sequence from connection problems to memory/UID access and programming. Xinyang's handoff note described his earlier work on R91/SDA and U3.

**Evening observations and actions:** U4 was reworked, with outside help for part of the soldering. I reported approximately 0.6 Ω between TP2 and TP3 even with U4 removed. During the power investigation, the reported regulator input was about 4.9 V and its output was 0 V. I also reported a loaded supply display of about 0.06 V and 2.1 A and an open-circuit reading of 9.5 V. A friend adjusted the supply to 5.0 V operation; the project account records U10 replacement and restoration of the 3.3 V rail. I then reported R91 at 3.3 V and noticed missing C8.

**Conclusion:** The sequence supports a U10/power fault followed by recovery. The exact initial cause and failure time remain uncertain. The unloaded 9.5 V reading does not establish that the board actually experienced 9.5 V under load. Constant-current indication is a symptom of reaching the current limit, not itself proof that the supply caused damage.

**Retrospective follow-up:** Verify source voltage, current limit, polarity and rail resistance before reconnecting a repaired board; then monitor loaded voltage and current. A missing decoupling component also warrants inspection.

**Sources:** [handoff](attachments/03_board2_R2/Team21_R2_Mac_Handoff_START_HERE.txt); selected photographs of the wiring/programming and power-supply checks in the [photo folder](attachments/07_photos_original/); dated messages.

## E10 — December 1: mock demo preparation and fourth-board assembly

**Objective:** Prepare the available functions for the mock demo and assemble the next PCB.

**Status discussed before the mock demo:** The project status summary reported MCU execution, U3/U4 acknowledgements, initialization and a 2048-frame acquisition on the earlier integrated board. The raw transcript for this session was not retained. A known 1 kHz input and oscilloscope frequency verification had not been established for that session.

**Assembly:** In the evening I reported that I had soldered the fourth board except for headers/jumpers, and asked about checks before applying power. I recorded readings of 0.85 kΩ at TP2 and 1.1 MΩ at TP1; the original short message does not explicitly name the second probe point. I also removed headers from an older board for reuse.

**Design limitation:** The later work was still focused on measurement-board bring-up. A complete physical tuning and bias stage was not present. This limited what could be demonstrated, regardless of whether the digital interface worked.

**Sources:** [assembly photograph](attachments/07_photos_original/20261201_2005_1.jpg), dated project messages.

## E11 — December 2: fourth-board SWD and power debugging

**Objective:** Program the fourth board and isolate power faults that prevented stable operation.

**My contribution:** I changed resistor values and soldered the newly available U7/U8/U9 devices. I performed most of the December 2–3 rework. MCU rework and part of the U10 investigation were joint work with teammates. I adapted the firmware to the fourth board, including the codec-reset mapping.

**SWD sequence:** The programmer reported inability to obtain the core ID. Reworking the MCU, changing wires and trying a previously used MCU did not resolve the connection. At approximately 23:32, I reported that adding a wire from TP3 to the Nucleo ground allowed connection. This strongly implicated the ground connection, although the precise defect in the earlier wiring was not established.

**Power sequence:** Earlier that evening, I reported a supply collapse to about 0.1 V/0.09 A, with low resistance between the power rails and ground. We addressed a USB solder bridge and investigated/replaced U10, but the symptom remained. Removing FB1–FB3 restored normal supply behavior, narrowing the problem to the isolated branches rather than proving a particular IC had failed.

**Follow-up performed:** The isolated branches were reconnected and tested individually after midnight, as recorded in E12.

**Sources:** [U8-area photograph](attachments/07_photos_original/20261202_2058_1.jpg), [fourth-board firmware](attachments/06_firmware/firmware_v2_1_r4/), dated messages.

## E12 — December 3 early morning: mixer branches and clock measurements

**Objective:** Restore the isolated branches and check clock/RF-path signals before testing acquisition.

**Isolation sequence, approximately 00:06–00:32:** Reconnecting the ferrite-bead branches brought back the excessive load. I reported that reconnecting FB2 reproduced the symptom and that removing U8 cleared it. After moving the U9 device to the U7 position and fitting another device at U8, power behavior recovered. This is evidence of a fault associated with those components or their soldering. It does not conclusively separate internal IC damage from a soldering defect.

The fourth-board mixer implementation differed from the earlier reference design. The exact installed part identification is not established by the retained photographs, so the old SA612 schematic should not be used as an as-built description of this board.

**Oscilloscope work:** I measured the high-frequency clock path with an Agilent DSO-X 2004A. The 01:02 image, associated with TP4/LO in the messages, displays 13.56 MHz and 3.50 Vpp, with 20 ns/div and 1 V/div. A later 01:14 image displays 13.50 MHz and 3.50 Vpp. These readouts are retained individually; they do not establish a controlled RF-to-LO offset of exactly 1 kHz.

![Original TP4 clock photograph](attachments/07_photos_original/20261203_0102_1.jpg)

*Figure 3. Original 01:02 scope photograph: displayed 13.56 MHz and 3.50 Vpp. The node association comes from the surrounding messages.*

**Acquisition:** Three retained CSV files correspond to RF off, requested RF/IF operation, and no-input testing. They do not establish successful 1 kHz acquisition on this board. Observing a high-frequency waveform alone did not validate the mixer output or the ADC path.

**Sources:** Figure 3; [later scope image](attachments/07_photos_original/20261203_0114_1.jpg); [R4 capture files](attachments/04_board4_bringup_Dec2-3/bench_logs_r4/).

## E13 — December 3 midday: PA4 injection and ground repair

**Objective:** Bypass the uncertain RF/mixer path and try a direct low-frequency test at the codec input path.

**Work:** With no available signal generator in the session, I attempted to route the MCU PA4 test output to R28 by a flying wire. I handled the physical connections and oscilloscope checks; the bench scripts executed the capture commands. The saved midday set contains 18 captures: the named PA4-to-R28 attempt, five `tone_try` files and twelve `wire` files.

**Observations:** The messages explicitly note uncertainty in the connection and requests for repeated captures. The photographs show weak or unstable waveforms rather than a clearly verified 1 kHz source at the codec input. I damaged the TP3 pad while attaching a clip and moved the ground wire to the back of J105 pin 1.

**Result:** The capture set did not demonstrate the intended tone. Because neither the injected signal at the destination nor the codec analog operation had been independently verified, this negative result could not isolate the problem to the mixer. The next investigation focused on the codec bias/reference nodes.

**Sources:** [midday scope image](attachments/07_photos_original/20261203_1241_1.jpg), the `1245` photographs, [capture CSVs and capture.py](attachments/04_board4_bringup_Dec2-3/bench_logs_r4/).

## E14 — December 3: U4 reference-node fault

**Objective:** Determine why the codec path failed to produce a usable signal despite digital communication and sample transfer.

**Work and observations, approximately 13:12–14:49:** I reported C9 at 5.2 mV, C4 at 4.1 mV and C43 at 1.1 mV. A subsequent message reported a very low resistance, approximately 0.15 Ω, with some uncertainty about the exact capacitor identification. The later discussion identified the suspect connection as REF to AVSS.

| Step | Recorded observation | What it supports |
|---|---|---|
| Remove C9 | Continuity symptom remained | C9 alone did not explain the symptom |
| Remove U4 | Initial message still reported continuity; a later 13:30 message reported it cleared | The observations changed during this operation; the final state after removal was reported clear |
| Reinstall U4 | Continuity returned | Fault was associated with U4 or its installation |
| Inspect/check removed device | I reported no visible bridge between the identified pins and concluded an internal fault was likely | Supports suspicion, but lacks a controlled replacement comparison |

**Conclusion:** An internal U4 reference fault was the leading explanation. It was not fully confirmed with a known-good replacement, and the mechanism of damage was not established. The ambiguous bare-device meter readings have not been converted into a precise resistance measurement. There was no spare U4 available in time to complete the repair before the final demo.

**Impact:** A responding I²C interface did not establish a functioning analog reference or ADC signal chain. Neither direct-tone acquisition nor true S11 measurement was recovered on the final board. I performed most of this day's soldering/rework and reported the measurements used in the diagnosis.

![Retrospective comparison of three R4 captures](figures/r4_capture_comparison.png)

*Figure 4. Retrospective FFT analysis of the original left-channel captures: mean removed, Hann window, nominal 48 kS/s. Dashed line: intended 1 kHz. This is a descriptive comparison without a formal detection threshold.*

**Sources:** Dated bench messages; [raw data](attachments/04_board4_bringup_Dec2-3/bench_logs_r4/); [derived statistics](analysis/r4_capture_statistics.csv); [analysis script](analysis/rebuild_analysis.py).

## E15 — December 3 afternoon: serial interface and RF failure

**Objective:** Restore the command interface and identify functions available for the final demonstration.

**Wiring and operation:** The session account records correction of the Nucleo-side ground to CN10 pin 9 and UART wiring to J105, with transmit and receive crossed appropriately for that setup. I personally used the web application to issue commands. These connector numbers describe the reported bench setup, not a verified wiring guide for another board revision.

**Retained console results:**

```text
> SCAN
  ACK,0x18
  ACK,0x60
  OK,SCAN
> CLOCK 10000000
  INFO,CLOCK_RESULT,REGISTER_READBACK_AND_PLL_STATUS_ONLY
  INFO,CODEC_HELD_RESET,RUN_INIT_BEFORE_CAPTURE
  OK,CLOCK,10000000
> RF 13560000 1000
  (no reply)
```

The excerpt omits other status lines; the complete pasted output is linked below. A 12 MHz clock command also returned OK in another retained sequence. The firmware explicitly limited this result to register readback and PLL status. It also reported holding the codec in reset during the clock-only test.

**Debugging and result:** I reworked ground connections and checked U3 with the oscilloscope. RF commands still stopped receiving replies. Power disturbance, MCU reset, grounding and firmware blocking were possible explanations, but none was isolated. The retained 16:15 scope photograph shows an unusable/clipped display and a trigger warning; it is not evidence of a successful clock-frequency measurement.

**Sources:** [complete user-pasted console output](attachments/04_board4_bringup_Dec2-3/serial_output_pasted_by_user_2026-12-03.txt), [web application](attachments/05_software_matcher/demo_r4/), [16:15 scope photograph](attachments/07_photos_original/20261203_1615_1.jpg).

## E16 — December 3: simulation results and final demo

**Objective:** Present the demonstrated functions and separately show the implemented tuning algorithm using its simulator.

**Simulation record:** The JSONL file begins at approximately 14:35 Central Time and contains 439 simulated evaluations across five conditions. It is not a log of physical RF measurements. The table below is recalculated from each scenario's logged start and final values; counts include initial and final evaluations.

| Scenario | Initial S11 (dB) | Final S11 (dB) | Improvement (dB) | Logged evaluations | Final series / shunt (mV) |
|---|---:|---:|---:|---:|---:|
| nominal | −0.264 | −46.683 | 46.419 | 101 | 7375 / 3757 |
| closer | −0.557 | −16.627 | 16.070 | 77 | 6959 / 8000 |
| farther | −0.126 | −11.842 | 11.716 | 81 | 7506 / 3000 |
| tissue | −0.203 | −21.566 | 21.363 | 99 | 7505 / 3000 |
| far_tissue | −0.123 | −9.868 | 9.745 | 81 | 7506 / 3000 |

All five simulated runs satisfy the ≥6 dB improvement branch of the target. The `far_tissue` result does not reach −10 dB. The simulation is an illustrative model, not measured coil performance, and several final shunt settings reach a voltage boundary.

![Archived simulator results](figures/simulator_results.png)

*Figure 5. Plot reconstructed from the December 3 simulation log. All values are simulated.*

**Final demo:** The demonstration took place on December 3 in the afternoon. In my post-demo account, the demonstrated hardware function was clock control at 6/8/10 MHz; the RF test did not work. Exact scope readings for those three settings were not retained. The raw console excerpts support 10/12 MHz command acknowledgements, a different and narrower claim. Successful closed-loop physical tuning, measured S11 improvement, receive-power improvement and a complete RF measurement chain were not demonstrated.

**Sources:** [simulation log](attachments/05_software_matcher/logs/demo_20261203_143530.jsonl), [derived result table](analysis/simulator_summary.csv), and my December 5 post-demo account.

## E17 — December 5-6: final presentation

**Objective:** Explain the implemented system, measured results, faults and unfinished work.

**Work:** I organized the presentation and speaking material with team review. The retained presentation and script separate early ADC validation from later-board failures and discuss matching-network implementation as future work. I prepared to explain measurement/control work and the limitations of the final system.

**Results organization:** The presentation distinguishes the early working ADC tests, the final-board failures and the simulation. The archived simulation run used in this notebook gives a nominal final value of −46.683 dB. Results from different simulation runs are kept separate.

**Sources:** [presentation](attachments/01_docs/Team21_Final_Presentation_ECE.pptx), [speaker script](attachments/01_docs/SPEAKER_SCRIPT.md).

## Retrospective engineering analysis

The following calculations, design comparisons and proposed tests were prepared during consolidation of this notebook.

### A. Architecture and design tradeoffs

| Choice | Advantages considered in this retrospective comparison | Cost or limitation | Evidence of actual choice |
|---|---|---|---|
| Laboratory VNA plus tuning board | Separates measurement instrumentation from the custom bias/tuning circuit | Requires external measurement equipment | Original proposal |
| Custom NanoVNA-derived measurement board | Provides an opportunity to integrate clock generation and acquisition | Adds RF, mixer, codec, firmware and calibration work | Later PCB/firmware and bench records; team discussed change with TA |
| Fine grid alone | Straightforward search with bounded voltage settings | Point count grows rapidly as grid spacing decreases | Alternative analyzed now; no meeting record establishing a historical comparison |
| Local search alone | Fewer nearby evaluations | Sensitive to starting point and objective landscape | Alternative analyzed now |
| Coarse grid followed by local refinement | Covers the range before spending measurements near a promising point | Still needs valid measurements and may reach range boundaries | Implemented in tuner.py |

The original reason for changing measurement architecture and the TA's response remain unrecorded. The implemented measurement board also did not complete the original two-channel actuator requirement.

### B. Measurement architecture and signal interpretation

```mermaid
flowchart TD
    C["U3 clock generator"] -->|RF excitation| R["RF reference and reflection paths"]
    C -->|LO| M["Mixer paths"]
    R --> M
    M -->|Low-frequency IF| A["U4 dual-channel ADC"]
    A --> D["STM32 capture and serial transfer"]
    D --> P["PC analysis"]
    P --> S["Calibrated reflection estimate: planned"]
```

*Figure 6. Intended measurement relationships. This is a functional diagram, not a verified as-built schematic of the fourth board.*

The intended difference frequency is

**Equation (1) — Mixer difference frequency.**

$$
f_{IF}=|f_{RF}-f_{LO}|.
$$

Here, $f_{RF}$ is the RF excitation frequency, $f_{LO}$ is the local-oscillator frequency, and $f_{IF}$ is the difference frequency, all in Hz. The relation follows from the difference-frequency term in the product of two sinusoids.

For example, 13.560 MHz and 13.561 MHz differ by 1 kHz. Observing one 13.56 MHz waveform does not demonstrate that both outputs have the required separation or that the mixer produces the desired IF.

A complex single-frequency estimate can be written as

**Equation (2) — Single-frequency complex estimate.**

$$
X(f)=\frac{2}{N}\sum_{n=0}^{N-1}(x[n]-\bar{x})e^{-j2\pi fn/f_s}.
$$

This is a mean-removed discrete complex projection at the selected frequency; the factor $2/N$ gives a single-sided sinusoidal amplitude convention. It describes an analysis relationship, not a demonstrated calibrated S11 measurement.

Here, $x[n]$ is an ADC sample in counts, $\bar{x}$ is its mean, $N$ is the number of frames, $f$ is frequency in Hz, and $f_s$ is sample rate in samples/s. A reference/reflection ratio is dimensionless, but an uncalibrated channel ratio is not automatically calibrated S11; channel gain, phase, leakage and the RF measurement arrangement must be addressed. The final board never reached that verification stage.

### C. Numerical checks

For $N=2048$ and nominal $f_s=48000$ samples/s:

**Equation (3) — Capture duration and FFT-bin spacing.**

$$
T=N/f_s=42.667\ \mathrm{ms},\qquad \Delta f=f_s/N=23.4375\ \mathrm{Hz}.
$$

Here, $T$ is capture duration in seconds and $\Delta f$ is bin spacing in Hz. There are $N$ samples separated by $1/f_s$ seconds, giving $T=N/f_s$ and $\Delta f=1/T$.

The 1 kHz report's relative error is

**Equation (4) — Relative frequency error.**

$$
100\frac{|999.6931799-1000|}{1000}=0.030682\%.
$$

Relative error is the absolute difference between the estimated and requested frequencies divided by the requested frequency, expressed as a percentage. The estimated value is from the linked 1 kHz capture report.

This is the estimator's result using the nominal sample rate, not an independent absolute frequency calibration. Sub-bin frequency estimation is compatible with an FFT-bin spacing greater than the reported error; a bin spacing is not itself a calibrated error bound.

The two source sample files match the SHA-256 values in their respective reports. The 21 fourth-board CSVs each contain 2048 frames and two channels. Recalculation gives left-channel AC RMS values from approximately 2.06 to 5.15 counts. This is much smaller than the early tone captures, but differences in hardware configuration and input conditions prevent a direct sensitivity comparison. The nominal 1 kHz point is between FFT bins; Figure 4 and the accompanying CSV are descriptive analyses, not a calibrated signal-detection test.

For a simple unloaded divider using the supplied BOM values $R_{23}=470\ \Omega$ and $R_{31}=27\ \Omega$:

**Equation (5) — Unloaded resistor-divider estimate.**

$$
V_{out,pp}\approx 3.5\ \mathrm{V}\frac{27}{470+27}=0.190\ \mathrm{V}_{pp}.
$$

Here, $V_{out,pp}$ is output peak-to-peak voltage. For the ideal unloaded series divider, the same current flows through both resistors, so $V_{out}/V_{in}=R_{31}/(R_{23}+R_{31})$.

This is an approximate comparison with the small high-frequency signal reported near C39. Source impedance, circuit loading, probe attenuation and the exact measurement point affect the result. The supplied BOM is not independent proof of every installed fourth-board resistor value. This calculation was added retrospectively.

For the tuning objective,

**Equation (6) — Reflection coefficient and tuning objective.**

$$
\Gamma=\frac{Z_{in}-Z_0}{Z_{in}+Z_0},\qquad J=20\log_{10}|\Gamma|,\qquad Z_0=50\ \Omega.
$$

Here, $Z_{in}$ is complex input impedance in ohms, $Z_0$ is the reference impedance in ohms, and $\Gamma$ is the dimensionless voltage-wave reflection coefficient. The voltage-wave relations $V=V^++V^-$ and $I=(V^+-V^-)/Z_0$, with $Z_{in}=V/I$, give the stated ratio. The logarithmic quantity $J$ is in dB and uses the voltage-magnitude convention $20\log_{10}$.

$J$ is S11 magnitude in dB. It is the negative of positive-valued return loss. A value of −10 dB corresponds to reflected-power fraction $|\Gamma|^2=0.1$, not directly to 90% power delivered to the receiver. Other losses remain possible.

### D. Search, timing and software limits

**Algorithm 1 — Coarse-grid search with local refinement.** The following pseudocode summarizes [tuner.py](attachments/05_software_matcher/matcher/tuner.py). It is a retrospective explanation of the supplied implementation, not a separate implementation or a hardware validation.

```text
Read allowed bias limits and set test frequency.
Measure initial setting.
Evaluate the coarse grid; cache each rounded, clamped voltage pair.
Keep the best point.
While the fine step is at least the minimum step:
    Try eight directions, updating the best point as improvements are found.
    If the pass finds no improvement, halve the step.
    Check the search time budget before each uncached evaluation.
On search-time expiration, keep the best point found so far.
Measure that best setting again for final confirmation.
On an exception, attempt SAFE and propagate the exception.
```

The grid spacing is $(8000-3000)/6=833.33$ mV. Using a hypothetical 1920-frame capture at 48 kS/s, 49 points × 4 averages × 40 ms gives **7.84 s of capture time only**. Serial transfer, bias settling, processing, fine search and final confirmation are additional costs. The early real captures use 2048 frames, not 1920. The code's budget is also a soft search limit: an ongoing measurement and the final confirmation can extend total duration. A 60-second physical tuning cycle was not verified.

The simulator uses an illustrative coupled-coil model with $L_{TX}=1\ \mu\mathrm{H}$, $L_{RX}=0.5\ \mu\mathrm{H}$ and a 10 Ω receive load. Its default capacitance model uses 16 modeled varactor elements per channel, plus fixed capacitance. That differs from the proposal's physical matching arrangement. The model should therefore not be treated as a prediction of the unbuilt circuit. The capacitance curve in `sim.py` is a model assumption, not measured C–V data.

| Scenario | Coupling coefficient $k$ | Added receive-side loss |
|---|---:|---:|
| nominal | 0.12 | 0 Ω |
| closer | 0.18 | 0 Ω |
| farther | 0.08 | 0 Ω |
| tissue | 0.12 | 5 Ω |
| far_tissue | 0.08 | 2 Ω |

During reconstruction the supplied test suite was rerun: **19 tests passed**. Tests cover protocol parsing, simulated device behavior, bounded biases, simulated tuning, time-limit handling, logging and attempted safe-state behavior under an injected error. This result does not validate physical grounding, voltage generation, calibrated S11, or real RF operation. The [verification record](analysis/VERIFICATION.md) states the exact scope.

### E. Proposed follow-up work

| Unresolved issue | Next discriminating test | Evidence needed |
|---|---|---|
| U4 reference fault | Inspect pads and compare with a known-good device, then apply a verified test tone | Reference voltage, rail current and captured tone before/after replacement |
| RF command receives no reply | Correlate command entry with supply/reset monitoring and firmware progress markers | Determine reset/power failure versus a blocked command path |
| Mixer output unverified | Establish both clock outputs and their offset, then measure IF before relying on ADC data | Frequency/amplitude at clearly identified nodes |
| No physical bias/tuning stage | Implement and bench-check the two bias outputs and matching network | Measured voltage ranges, stability and C–V behavior |
| No end-to-end tuning verification | Calibrate measurement chain and test repeated physical coil conditions | S11, receive-side metric, elapsed time and repeatability |

These are proposed tests, not work claimed as completed during the semester.

## TA discussion

**Retrospective recollection recorded December 9, 2026:** I recall recurring progress check-ins on Tuesdays/Thursdays. The TA asked about progress and offered advice. Individual meeting dates and contemporaneous meeting notes were not retained, so this summary does not establish attendance on every Tuesday or Thursday.

**Specific component-availability discussion:** We had difficulty obtaining a mixer component, which I recall as discontinued or unavailable. The TA suggested possible substitute components to investigate. The exact date, unavailable part number and suggested replacement part numbers are not retained. The reported discontinued status is my recollection, not a verified manufacturer lifecycle statement.

**Subsequent related work and evidence limit:** E11–E12 document later mixer assembly, branch isolation, component replacement and power checks. These entries show continued work on the mixer path, but the retained records do not establish which installed part, if any, came from the TA's suggestions or that a suggested substitute was fully validated. The final RF/mixer chain remained unverified. This recollection therefore documents feedback but does not establish a complete recommendation-to-implementation history.

We also discussed the measurement-architecture change as a team and raised it with the TA. The specific date and the TA's response were not retained.

## References and source scope

1. Team project [proposal](attachments/01_docs/ECE445_Adaptive_Impedance_Matching_Proposal.md): design intent and success criteria.
2. Supplied [NanoVNA reference schematic](attachments/09_schematic_pcb/nanovna-sch.pdf) and [R3 schematic](attachments/09_schematic_pcb/Schematic_R3.pdf): reference designs, not proof of the final assembled board.
3. [Circuit and firmware change note](attachments/01_docs/CIRCUIT_AND_FIRMWARE_CHANGES_CN.md): project design documentation requiring comparison with the actual board.
4. Original ADC reports, CSVs and serial logs linked in E04–E05 and E12–E15.
5. Original simulated tuning log and the supplied `matcher` implementation linked in E02 and E16.
6. Original photographs and handoff note linked throughout, supplemented by dated project messages retained separately.

Selected source files appear beside the notebook for direct reading. Complete supplied firmware source, including vendor licenses, is preserved in [firmware_source.zip](attachments/06_firmware/firmware_source.zip). The board-version folders contain selected files only; use that archive when inspecting the complete firmware tree.


