# Automated PCB Tester

**Team:** Twilight  
**Event:** Hardware Hackathon 4.0  
**Live Demo & Simulation:** https://flying-probe-pcb-tester.vercel.app/  
**Demo Video (YouTube):** https://youtube.com/shorts/0oshMjs4j64  

A low-cost tester for bare circuit boards. It reads the net list from a KiCad 9 design, moves two probes to the test pads, and reports which nets are **connected**, **open** (broken track), or **shorted**.

---

## Quick links

| What | Where |
|---|---|
| Controller firmware (`GLYPH-C5`) | [`software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino`](./software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino) |
| PC net list uploader (Python) | [`software/pcb_tester_corrected.py`](./software/pcb_tester_corrected.py) |
| Controller PCB (KiCad + Gerbers) | [`pcb/Dual-Probe-Controller/`](./pcb/Dual-Probe-Controller/) |
| Good reference board (KiCad + Gerbers) | [`pcb/smd-probe-led/`](./pcb/smd-probe-led/) |
| Fault test board (KiCad + Gerbers) | [`pcb/smd-probe-led-fault/`](./pcb/smd-probe-led-fault/) |
| Laser-cut parts (3 mm DXF / SVG) | [`cad/laser_cut_3mm/flying_probe_3mm_laser.dxf`](./cad/laser_cut_3mm/flying_probe_3mm_laser.dxf) |
| 3D models & print plate (STEP / STL) | [`cad/3d_models/`](./cad/3d_models/) |
| FirmGen doc & task list screenshots | [`firmgen/`](./firmgen/) |
| Hardware photos and team photo | [`media/photos/`](./media/photos/) |
| Demo & simulation videos | [`media/videos/`](./media/videos/) |

---

## Contents

1. [The problem](#1-the-problem)
2. [Our solution](#2-our-solution)
3. [How it works](#3-how-it-works)
4. [Hardware](#4-hardware)
5. [Software](#5-software)
6. [Wiring and pin map](#6-wiring-and-pin-map)
7. [Build and run](#7-build-and-run)
8. [Test board](#8-test-board)
9. [Status](#9-status)
10. [Limitations](#10-limitations)
11. [Repository layout](#11-repository-layout)
12. [Team](#12-team)

---

## 1. The problem

Before a board is assembled, it should be checked for two faults:

- **Open:** a track is broken, so two pads that should connect do not.
- **Short:** two tracks touch, so two pads that should stay separate do connect.

This is usually done by hand with a multimeter. It is slow, easy to get wrong, and someone has to compare every point with the design. Automatic flying-probe testers cost far more than a student or small lab can spend.

## 2. Our solution

The tester takes its checklist from the KiCad design file, so it knows which pads must connect. It moves two probes to the pads and shows PASS or FAIL for each net on a small OLED screen.

**Target users**
- **Makers and students:** quick continuity checks before fitting parts.
- **Prototyping labs and hackathons:** one reusable fixture for any board layout, with no new jig for each design.

---

## 3. How it works

1. **Design the board in KiCad.** The design file lists every pad, its position and its net.
2. **Send the net list.** The Python app reads the KiCad file and sends the pads to the controller over USB. The OLED shows the net list it received.
3. **Check the board is in place.** The board sits inside four printed markers on the plate. The ESP32S-CAM takes one photo at power-up and sends it to the laptop over Wi-Fi. The laptop checks that the board is inside the marked area and replies:
   - `ALIGN OK`: the test continues.
   - `ALIGN FAIL`: the screen says "Start from first". Fix the board and press RESET on the camera.
4. **Move the probes.** Each probe is at the end of a two-link arm. A stepper turns the arm around its base, and a servo bends the elbow. One servo lifts both probes.
5. **Test the connection.** Probe A sends a signal. Probe B listens.
   - **CONNECTED:** probe B follows probe A, so the track is intact.
   - **OPEN:** probe B stays LOW, so the track is cut.
6. **Show the result.** The controller compares each reading with the net list and shows PASS or FAIL.

### Why a pull-down resistor?

Each probe line has a 10 kΩ pull-down to GND. It holds probe B LOW when nothing is connected, so a loose probe reads as OPEN rather than random.

---

## 4. Hardware

| Part | Qty | Role |
|---|---|---|
| GLYPH-C5 (ESP32-C5) | 1 | Main controller |
| 0.96" OLED, SSD1306, I²C | 1 | Shows the net list and results |
| 28BYJ-48 stepper with ULN2003 driver | 2 | Turns each arm around its base |
| MG90S metal-gear servo | 3 | Two elbows, one lifts the probes |
| ESP32S-CAM with RHYX-M21-45 camera | 1 | Photo for the alignment check |
| 18650 Li-ion cell | 2 | Battery (about 7.4 V) |
| LM2596 buck converter | 1 | 5 V supply for motors and logic |
| 1 kΩ resistor | 2 | Series protection on the probe lines |
| 10 kΩ resistor | 2 | Pull-downs on the probe lines |

**Mechanical**
- **Base plate:** 3 mm laser-cut acrylic, 300 × 300 mm. See the [laser-cut DXF](./cad/flying_probe_3mm_laser.dxf).
- **Arms:** two two-link arms, upper arm 80 mm and forearm 95 mm, so each arm reaches up to 175 mm.
- **PCB bed:** 100 × 100 mm, with printed markers that show where the board should sit.
- **Lift:** one MG90S servo raises and lowers the probe carrier through a crank and link.

**Controller board:** a custom 120 × 90 mm two-layer board (KiCad 9, LionCircuits template). It carries the GLYPH-C5, the OLED header, both stepper drivers, the servo headers, the probe headers, and the power terminals. Files are in [`pcb/controller/`](./pcb/controller/).

---

## 5. Software

| Program | Runs on | What it does |
|---|---|---|
| [Controller sketch](./firmware/controller/) | GLYPH-C5 (Arduino) | Receives the net list, waits for alignment, moves the arms, takes readings, shows results |
| [Camera sketch](./firmware/camera/) | ESP32S-CAM (Arduino) | Takes one photo at power-up and uploads it |
| [`pcb_tester_corrected.py`](./software/pcb_tester_corrected.py) | Laptop (Python) | Reads the KiCad file and sends the net list |
| [`alignment_check.py`](./software/alignment_check.py) | Laptop (Python) | Receives the photo, finds the markers and board, sends ALIGN OK or ALIGN FAIL |

**Serial messages** (115200 baud):

| PC sends | Controller replies |
|---|---|
| `BEGIN` | `ACK BEGIN` |
| `PAD,<name>,<net>,<x>,<y>` | `ACK PAD` |
| `END` | `ACK END <count>` |
| `ALIGN OK` / `ALIGN FAIL` | `ACK ALIGN OK` / `ACK ALIGN FAIL` |

**Limits:** up to 64 pads, net names up to 11 characters, no commas in names.

---

## 6. Wiring and pin map

Pins follow `TWILIGHT-Pinout.pdf`.

| Function | GLYPH-C5 pin | Notes |
|---|---|---|
| OLED SDA | GPIO4 | I²C data |
| OLED SCL | GPIO5 | I²C clock (labelled SCK on some modules) |
| Probe A (sends) | GPIO6 | Through 1 kΩ |
| Probe B (receives) | GPIO10 | Through 1 kΩ |
| Stepper A IN1 / IN2 / IN3 / IN4 | GPIO11 / GPIO12 / GPIO25 / GPIO0 | GPIO11 and 12 are UART0 |
| Stepper B IN1 / IN2 / IN3 / IN4 | GPIO3 / GPIO7 / GPIO8 / GPIO9 | GPIO3 and 7 are boot pins |
| Probe A elbow servo | GPIO27 | Boot-related pin |
| Probe B elbow servo | GPIO26 | Boot-related pin |
| Z-lift servo | GPIO28 | Boot-related pin |

**Before you power on:**
- Unplug the stepper and servo connectors while flashing or resetting.
- Keep all grounds on one common GND.
- Power the motors from the 5 V motor rail, not from the 3.3 V pin.

---

## 7. Build, run, and deliverables

**Set up the PC**
```bash
pip install pyserial
```
Install the Arduino IDE with the ESP32 board package, then install the libraries **Adafruit SSD1306** and **Adafruit GFX**.

**Flash the controller**
1. Open [`software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino`](./software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino).
2. Tools → USB CDC On Boot → **Enabled**.
3. Select the ESP32-C5 board and its COM port, then click Upload.

**Run a test**
1. Close the Arduino Serial Monitor.
2. Start the controller. The OLED displays `WAITING FOR PCB`.
3. Run `python software/pcb_tester_corrected.py`, select a KiCad `.kicad_pcb` file (`pcb/smd-probe-led/smd-probe-led.kicad_pcb` or `pcb/smd-probe-led-fault/smd-probe-led-fault.kicad_pcb`), and click **Parse PCB and upload**.
4. The OLED shows the nets, then scans point by point (`PASS` or `FAIL`).

### Demo Video & Live Interactive Simulation
- **1–2 Min Demo Video (YouTube):** https://youtube.com/shorts/0oshMjs4j64
- **Uploaded Hardware Video:** [`media/videos/WhatsApp Video 2026-12-19 at 1.31.15 PM.mp4`](./media/videos/WhatsApp%20Video%202026-12-19%20at%201.31.15%20PM.mp4)
- **Live Interactive Web Simulation:** https://flying-probe-pcb-tester.vercel.app/
- **3D CAD & Animation Videos:** [`media/videos/flying_probe_product_video.mp4`](./media/videos/flying_probe_product_video.mp4) · [`media/videos/base_zlift_mechanism.mp4`](./media/videos/base_zlift_mechanism.mp4)

### FirmGen Deliverables (`firmgen/`)
- **FirmGen Documentation / Export:** [`firmgen/Twilight_28_APT.docx`](./firmgen/Twilight_28_APT.docx)
- **FirmGen Task List & Iteration Screenshots:**

![FirmGen Task List 1](firmgen/firmgen_tasklist_1.jpg)
![FirmGen Task List 2](firmgen/firmgen_tasklist_2.jpg)
![FirmGen Task List 3](firmgen/firmgen_tasklist_3.jpg)
![FirmGen Task List 4](firmgen/firmgen_tasklist_4.jpg)

### Hardware & Team Photos (`media/photos/`)
**Team Twilight:**
![Team Twilight](media/photos/team_twilight_group.jpg)

**Prototype & Build Photos:**
![Prototype 1](media/photos/prototype_1.jpg)
![Prototype 2](media/photos/prototype_2.jpg)
![Prototype 3](media/photos/prototype_3.jpg)
![Prototype 4](media/photos/prototype_4.jpg)

---

## 8. Test board

The demo uses the **fault test board**, which has one cut track and one short. The tester should report both.

| What it tests | Expected result | Files |
|---|---|---|
| Net A cut between pads 1 and 2, short between net B and net C | Open on A, short on B to C | [`pcb/test-board-fault/`](./pcb/test-board-fault/) |

The board is 40 × 30 mm with 1.2 mm holes and 3.0 mm pads.

---

## 9. Status

| Item | Status |
|---|---|
| OLED display | Working |
| Probes, servos and continuity test (bench) | Working |
| Net list upload from KiCad | Working |
| Camera alignment check | Built, to test together |
| Steppers on the full arm | To test |
| Full scan on the fault board | To test |
| Calibration (rest angles, steps per degree) | To measure |

---

## 10. Limitations

- **Hand placement:** the arms have no limit switches yet, so each arm must be placed at its rest position by hand before a run.
- **One lift servo:** both probes lift and lower together.
- **Calibration:** rest angles and steps per degree are measured by hand.
- **Shorts:** a short is only found when a probe touches a second net.
- **Camera check:** it confirms rough placement, not precise position.
- **Reach:** each arm reaches part of the bed. Test pads must stay within about 175 mm of both arm pivots.

---

## 11. Repository layout

| Folder | Contents | Link |
|---|---|---|
| `software/` | ESP32-C5 firmware (`pcb_tester_esp32c5.ino`) & Python netlist uploader | [Open](./software/) |
| `pcb/` | KiCad projects and Gerbers for controller, good board, and fault board | [Open](./pcb/) |
| `cad/` | 3 mm laser-cut DXF/SVG, SolidCraft `.sc`, `.step`, and `.stl` files | [Open](./cad/) |
| `firmgen/` | FirmGen documentation (`Twilight_28_APT.docx`) & task list screenshots | [Open](./firmgen/) |
| `media/` | Hardware & team photos, IKEA guides, demo & simulation videos | [Open](./media/) |

---

## 12. Team

| Name | Role |
|---|---|
| Surya Murali | Hardware, firmware, PC software |
| TODO | TODO |
| TODO | TODO |

---

## Acknowledgements

- LionCircuits KiCad template for the controller board
- Espressif ESP-IDF and the Arduino ESP32 core
- CraftifAI FirmGen for project setup

## License

TODO
