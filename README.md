# Automated PCB Tester — Dual-Arm Flying Probe Continuity Tester

**Team Name:** Twilight  
**Project Name:** Automated PCB Tester  
**Event:** Hardware Hackathon 4.0  
**Live Interactive Simulation & Overview:** https://flying-probe-pcb-tester.vercel.app/

---

## 1. Problem Statement
Testing bare prototype PCBs before soldering expensive components is tedious and error-prone with a handheld multimeter, while custom spring-pogo bed-of-nails test fixtures are expensive and only work for a single board layout.

**Our Solution:** A low-cost, modular **Dual-Arm Flying Probe PCB Tester** built from **3 mm laser-cut clear acrylic**, **3D-printed mounts/clips/gears**, and off-the-shelf electronics (`GLYPH C5 ESP32-C5`, `28BYJ-48` steppers, `MG90S` servos, `0.96"` OLED, and `ESP32S-CAM`). A Python host tool parses any **KiCad 9 `.kicad_pcb`** file, extracts pad coordinates and netlists, and streams them to the controller to automatically probe nets for **opens and shorts** on unpowered bare PCBs up to **`100 × 100 mm`**.

---

## 2. Target Users
- **Hardware Makers & Students:** Rapid bare-board continuity and solder-bridge checks before populating SMD/THT parts.
- **PCB Prototyping Labs & Hackathons:** Reusable XY-Z fixture that adapts to any new KiCad PCB layout without building a new bed-of-nails jig.

---

## 3. System Architecture & Key Features
- **Dual Diagonal MeArm-Style Arms (`3 mm` Acrylic):** Mounted at opposite corners `(-95, -95)` and `(+95, +95)` with `L1 = 80 mm` upper arm and `L2 = 95 mm` forearm (`175 mm` max reach per arm), driven by `28BYJ-48` base steppers (`64:1` internal gearbox) and `MG90S` reach servos (`90°` center), homed via `2×` micro limit switches.
- **Springless 1-Servo Vertical Z-Lift PCB Platform:** Center `124 × 124 × 3 mm` tray riding on `4×` `64 mm` corner guide pillars (`Ø4.4 mm` clearance holes), positively pushed up (`+30.8 mm` stroke) and pulled down by `1× MG90S` under-bed servo via an `18 mm` crank and `22 mm` connecting link—zero springs required.
- **Under-Base Battery Ballast:** `2× 18650` Li-Ion cells (`7.4 V`) mounted underneath the `300 × 300 mm` base plate between `4×` `25 mm` corner legs, lowering the center of gravity and feeding an `LM2596` buck converter (`5.0 V`).
- **Custom Dual-Probe Carrier PCB (`120 × 90 mm`, 2-Layer FR4):** Integrates the `GLYPH C5 (ESP32-C5)`, `0.96"` I2C OLED, `2× ULN2003` drivers, `3×` servo headers, `2×` limit switch headers, isolated `LOGIC_5V` / `MOTOR_5V` screw terminals, and `1 kΩ` / `10 kΩ` pull-down probe protection networks.
- **KiCad 9 Host Parser & Uploader (`pcb_tester_corrected.py`):** Extracts distinct pad coordinates and net names from `.kicad_pcb` files and streams `BEGIN` / `PAD,<name>,<net>,<x>,<y>` / `END` over USB Serial (`115200` baud).

---

## 4. Bill of Materials (BOM)

| Component | Qty | Role |
|---|---|---|
| **GLYPH C5 (ESP32-C5)** | 1 | Main controller (Wi-Fi 6, BLE, GPIO/PWM/I2C/UART) |
| **Dual-Probe Controller PCB** | 1 | Custom `120 × 90 mm` 2-layer KiCad carrier PCB |
| **28BYJ-48 Stepper + ULN2003** | 2 | Base rotation (`θ`) for Arm A and Arm B |
| **MG90S Metal-Gear Micro Servo** | 3–4 | `1×` per arm (reach `R`) + `1×` center Z-lift PCB bed |
| **Micro Limit Switch** | 2 | Base rotation homing (`θ = 0°`) on Arm A & Arm B |
| **0.96" OLED Display (I2C)** | 1 | Displays upload status, active net, and PASS/FAIL |
| **ESP32S-CAM (RHYX-M21-45)** | 1 | Overhead camera on mast for visual PCB inspection |
| **18650 Li-Ion Cells + LM2596** | 2 + 1 | `2S (7.4 V)` under-base pack → `5.0 V` regulated rail |
| **2×40 Male Pin Header** | 2 pins | Rigid `0.64 mm` probe tips clamped in `Probe Clamp A/B` |
| **Resistors (`1 kΩ` ×2, `10 kΩ` ×2)** | 4 | `R6/R7` series protection & `R8/R9` pull-downs on carrier PCB |
| **3 mm Clear Acrylic Sheet** | 1 (`755 × 340 mm`) | Laser-cut structural frame, arms, Z-lift tray, and mast |
| **3D Printed Parts (PLA/PETG)** | 1 plate (`all_in_one_3d_parts.stl`) | `ESP32S-CAM` 2-part angular mount, `4×` PCB hold-down clips, `2×` `12T/24T` `2:1` arm gears |

---

## 5. Wiring & Pinout (`Dual-Probe-Controller/PinMap.csv`)

| Signal | Carrier Connector | `GLYPH C5` GPIO | Notes |
|---|---|---|---|
| **OLED `SCL` / `SDA`** | `J3.3` / `J3.4` | `GPIO 5` / `GPIO 4` | I2C (`3V3` pull-ups) |
| **Limit Switch X / Y** | `J9.1` / `J10.1` | `GPIO 1` / `GPIO 2` | Base homing (`COM → GND`, `NO → GPIO`) |
| **Stepper A (`IN1..IN4`)** | `J4.3..J4.6` | `GPIO 11, 12, 25, 0` | `ULN2003 A` |
| **Stepper B (`IN1..IN4`)** | `J5.3..J5.6` | `GPIO 3, 7, 8, 9` | `ULN2003 B` |
| **Arm Reach Servo A / B** | `J6.1` / `J7.1` | `GPIO 27` / `GPIO 26` | `MG90S` PWM (`35°–135°`, centered at `90°`) |
| **Center Z-Lift Servo** | `J8.1` | `GPIO 28` | `MG90S` PWM (`20°` down ↔ `115°` up) |
| **Probe A / Probe B** | `J18.1` (`R6`) / `J19.1` (`R7`) | `GPIO 6` / `GPIO 10` | `1 kΩ` series + `10 kΩ` & internal pull-down |
| **Power Rails** | `J16` (`LOGIC_5V`) / `J17` (`MOTOR_5V`) | `5 V` / `GND` | Regulated `5.0 V` from `LM2596` |

---

## 6. Build & Usage Instructions

### Mechanical & Laser-Cut Assembly
1. Cut `cad/laser_cut_3mm/flying_probe_3mm_laser.dxf` (or `flying_probe_3mm_laser_no_text.dxf`) out of **3 mm clear acrylic** (`1:1` mm scale).
2. 3D print `cad/3d_models/all_in_one_3d_parts.stl` (`ESP32S-CAM` angular mount, `4×` slide-on PCB clips, `2×` `12T/24T` `2:1` spur gears).
3. Center all `MG90S` servos to **`90°`** before attaching horns. Assemble both diagonal arms following the IKEA-style visual guides:
   - [Arm Assembly Guide (cm)](media/guides/ikea_arm_assembly_guide.png)
   - [Steps 4–7 Zoomed Guide](media/guides/ikea_steps_4_to_7.png)
   - [Component Fitment Map](media/guides/photo_1_top_view_fitment.png)
4. Bolt the `2× 28BYJ-48` steppers under `(-95, -95)` and `(+95, +95)`, mount the `4×` `64 mm` corner guide pillars at `(±55, ±55)`, and install the `1× MG90S` Z-lift crank linkage underneath the `124 × 124 mm` tray.
5. Mount the `2× 18650` holder underneath `(0, -90)` and wire `7.4 V → LM2596 (5.0 V)`.

### Running a PCB Test
1. **Safety:** Only test **bare, unpowered PCBs** (`Probe A` & `Probe B` drive `3.3 V` logic pulses through `1 kΩ` resistors).
2. Connect `GLYPH C5` via USB, flash [`software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino`](software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino) (`115200` baud; requires `Adafruit_GFX`, `Adafruit_SSD1306`, `Stepper`), then launch `python software/pcb_tester_corrected.py`, select a `.kicad_pcb` file (`pcb/smd-probe-led/smd-probe-led.kicad_pcb` or `pcb/smd-probe-led-fault/smd-probe-led-fault.kicad_pcb`), and click **Upload**.
3. The OLED shows `WAITING FOR PCB`, receives and pages the parsed netlist (`NETLIST <pads>/<nets>`), then scans `31` points along the `BAT+` net (`Stepper A → Elbow A → Elbow B → Z down`), waits `2 s`, samples continuity for `2 s` (`200 µs` pulse from `GPIO 6` → `GPIO 10`, `80%` threshold), and displays **PASS / FAIL** and **CIRCUIT CORRECT / MISMATCH FOUND** on the OLED.

---

## 7. Repository Files & Deliverables

- **PCB Design & Gerbers (`pcb/`):**
  - Controller Carrier PCB: [`pcb/Dual-Probe-Controller/`](pcb/Dual-Probe-Controller/) (KiCad source + [`Dual-Probe-Gerbers.zip`](pcb/Dual-Probe-Controller/Dual-Probe-Gerbers.zip) + `Schematic.pdf`)
  - Good Reference Test PCB: [`pcb/smd-probe-led/`](pcb/smd-probe-led/) (KiCad source + [`smd-probe-led-Gerbers.zip`](pcb/smd-probe-led/smd-probe-led-Gerbers.zip) + `Continuity.csv`)
  - Fault Demo Test PCB: [`pcb/smd-probe-led-fault/`](pcb/smd-probe-led-fault/) (`4 mm` intentional open + bridge across `R1`, [`smd-probe-led-fault-Gerbers.zip`](pcb/smd-probe-led-fault/smd-probe-led-fault-Gerbers.zip) + `Fault-tests.csv`)
- **Firmware & Host Software (`software/`):**
  - ESP32-C5 (`GLYPH C5`) Firmware: [`software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino`](software/pcb_tester_esp32c5/pcb_tester_esp32c5.ino)
  - Host KiCad Parser & Serial Uploader: [`software/pcb_tester_corrected.py`](software/pcb_tester_corrected.py)
- **CAD & Laser Cutting (`cad/`):**
  - 3D Assembly STEP: [`cad/3d_models/flying_probe_3d_assembly.step`](cad/3d_models/flying_probe_3d_assembly.step) (plus SolidCraft `.sc` & `.obj`)
  - 3D Printable Parts STEP & STL: [`cad/3d_models/all_in_one_3d_parts.step`](cad/3d_models/all_in_one_3d_parts.step) · [`cad/3d_models/all_in_one_3d_parts.stl`](cad/3d_models/all_in_one_3d_parts.stl)
  - 3 mm Laser Cut DXF/SVG: [`cad/laser_cut_3mm/flying_probe_3mm_laser.dxf`](cad/laser_cut_3mm/flying_probe_3mm_laser.dxf)
- **FirmGen Deliverables (`firmgen/`):**
  - FirmGen Chat Export: [`firmgen/`](firmgen/) *(Upload exported chat file here)*
  - FirmGen Task List Screenshots:
    > *[Placeholder: Add FirmGen task list & iteration history screenshots (`firmgen/firmgen_tasklist_1.png`, `firmgen/firmgen_tasklist_2.png`)]*
- **Photos, Interactive Web Simulation & Demo Video (`media/`):**
  - **Live Interactive Web Simulation:** [flying-probe-pcb-tester.vercel.app](https://flying-probe-pcb-tester.vercel.app/)
  - Simulation Animations: [`media/videos/flying_probe_product_video.mp4`](media/videos/flying_probe_product_video.mp4), [`media/videos/base_zlift_mechanism.mp4`](media/videos/base_zlift_mechanism.mp4)
  - 1–2 Min Hardware Demo Video: **[Demo Video — Placeholder Link](https://youtube.com/)** *(Replace with your YouTube / Drive demo link)*
  - **Hardware & Team Photos (`media/photos/`):**
    - **Team Twilight:**
      ![Team Twilight](media/photos/team_twilight_group.jpg)
    - **Prototype & Build Photos:**
      ![Prototype 1](media/photos/prototype_1.jpg)
      ![Prototype 2](media/photos/prototype_2.jpg)
      ![Prototype 3](media/photos/prototype_3.jpg)
      ![Prototype 4](media/photos/prototype_4.jpg)

---

## 8. Current Limitations & Future Improvements
- **Backlash & Pad Pitch:** `28BYJ-48` steppers (`64:1` plastic gearbox) and `MG90S` servos exhibit ~`1–2°` backlash, limiting reliable targeting to larger test pads and `2.54 mm` headers rather than fine-pitch `0.4–0.5 mm` QFNs.
- **Fixed Calibration Scan in Current Firmware:** The current sketch sweeps `31` pre-calibrated angles (`SERVO_MIN=20..50`, `STEPPER_MIN=0..10`) for the `BAT+` net rather than full inverse-kinematics `(X, Y)` lookup or automatic limit-switch homing on `GPIO 1/2` (hardware switches are wired for homing integration).
- **Future Upgrades:**
  - Replace `28BYJ-48` + `MG90S` arm joints with `NEMA 17` closed-loop steppers / belt drives for `< 0.2 mm` repeatability.
  - Swap male header tips for gold-plated spring pogo pins (`P75-B1`).
  - Use the overhead `ESP32S-CAM` for automated optical fiducial calibration.
