# ADAPTIVE RESONANCE MATCHER FOR WEARABLE-TO-IMPLANT POWER TRANSFER

Team Members:

- Yanheng Zhuang (NetID: TBD)
- Team Member 2 (NetID: TBD)
- Team Member 3 (NetID: TBD)

# Problem

Small implanted devices can receive power wirelessly from a coil worn outside the body. This works best when the external circuit and implanted circuit are operating near the same resonant point. In practice, the wearable coil can move, bend, or change its distance and angle from the implanted coil. Nearby tissue and other material can also slightly change the electrical response of the system. These changes can cause a sharp drop in the power received by the implant.

A matching circuit can be designed for one position, but it may stop working well after the user moves. We want to make an external matching system that can detect this change and tune itself again without requiring a person to manually adjust the circuit.

# Solution

We will build a custom PCB that automatically tunes the external wearable coil. The PCB will contain two electronically adjustable capacitors and a microcontroller. Changing the two capacitances will allow the system to adjust the external coil's resonant point and input match.

A laboratory vector network analyzer (VNA) will measure how much of the test signal is reflected from the external coil. A computer program will read this measurement and tell the microcontroller to try different capacitor settings. The program will keep the setting that gives the best match. We will also measure transmission to a second coil to confirm that the implant side actually receives more power after tuning.

Testing will be done on a bench with two representative coils, an adjustable positioning fixture, and tissue-like loading material. The VNA is a laboratory measurement tool and is not part of the final wearable PCB. No human or animal testing is included.

# Solution Components

## Main Control PCB Subsystem

This subsystem controls the tuning circuit and communicates with the computer. An **STM32F072CBT6** microcontroller will set two independent tuning voltages. A **TLV75533PDBVR** regulator will provide 3.3 V power. A **TPS61040DBVR** boost converter and an **OPA2192IDR** dual op amp will provide the larger adjustable voltages required by the tuning components. The PCB will also include USB communication, programming connections, and voltage test points.

Components:

- STM32F072CBT6 microcontroller
- TLV75533PDBVR 3.3 V regulator
- TPS61040DBVR boost converter
- OPA2192IDR dual op amp
- USB connector, protection circuit, and SWD programming header

## Adjustable Matching Subsystem

This subsystem connects to the external coil and changes its electrical response. It will use one adjustable capacitor in series and one in parallel with the coil. We plan to use **MAVR-000404-0287FT** varactor pairs. The PCB will also include fixed-capacitor and zero-ohm resistor footprints so that we can correct the tuning range after measuring the actual coils.

Components:

- 2 × MAVR-000404-0287FT varactor pairs
- Murata GJM C0G/NP0 fixed capacitors
- RF connectors, bias resistors, and decoupling capacitors
- Zero-ohm resistor footprints for circuit reconfiguration

## Measurement and Control Software Subsystem

A Python program will collect reflection and transmission measurements from the available two-port laboratory VNA. It will first test a range of capacitor settings, then search more closely around the best result. The program will send tuning commands to the STM32 over USB and save the measurements and selected settings for each test.

Components:

- Laboratory two-port VNA
- Python measurement and tuning program
- USB serial connection between the computer and STM32

## Coil and Test Fixture Subsystem

We will use an external coil and a smaller implant-representative receive coil approved by our mentor. A nonconductive fixture will let us repeat changes in distance, sideways position, and angle. Tissue-like loading material will be used to test whether the tuner can respond to a small change near the receive coil.

Components:

- External wearable coil
- Implant-representative receive coil
- Nonconductive positioning fixture
- Mentor-approved tissue-like test material

# Criterion For Success

The project will be considered successful if it can:

- Use the custom PCB to control both adjustable capacitor channels independently.
- Automatically collect and save VNA measurements without requiring the user to enter each reading manually.
- Detect a loss of matching after the coil position or nearby loading material is changed.
- Automatically select new capacitor settings without manual adjustment.
- Improve the reflection measurement by at least 6 dB, or reach an S11 value of -10 dB or lower, in at least three repeatable test conditions.
- Improve S21 or the measured receive-coil power by at least 2 dB in at least three test conditions.
- Complete one automatic tuning cycle within 60 seconds and repeat one selected test three times with final S11 results within 2 dB of each other.
