
import os
import re
import math
import time
import queue
import threading
import tkinter as tk

from tkinter import ttk, filedialog, messagebox

import serial
import serial.tools.list_ports


# =====================================================
# CONFIGURATION
# =====================================================

BAUD_RATE = 115200
MAX_PADS = 64
MAX_NAME_LENGTH = 11

SERIAL_TIMEOUT = 2
WRITE_TIMEOUT = 5


# =====================================================
# KICAD S-EXPRESSION PARSER
# =====================================================

def extract_sexpr_blocks(text, keyword):

    blocks = []
    search_text = "(" + keyword
    position = 0

    while True:

        start = text.find(search_text, position)

        if start == -1:
            break

        depth = 0
        in_string = False
        escaped = False
        end = None

        for i in range(start, len(text)):

            char = text[i]

            if in_string:

                if escaped:
                    escaped = False

                elif char == "\\":
                    escaped = True

                elif char == '"':
                    in_string = False

                continue

            if char == '"':
                in_string = True

            elif char == '(':
                depth += 1

            elif char == ')':
                depth -= 1

                if depth == 0:
                    end = i + 1
                    break

        if end is None:
            raise ValueError(
                "Unclosed KiCad expression: " + keyword
            )

        blocks.append(text[start:end])
        position = end

    return blocks


# =====================================================
# KICAD PCB PARSER
# =====================================================

def parse_kicad_9_pcb(filepath, only_through_holes=False):

    with open(filepath, "r", encoding="utf-8") as file:
        pcb_text = file.read()

    footprints = extract_sexpr_blocks(
        pcb_text,
        "footprint"
    )

    nets = {}

    for footprint in footprints:

        fp_at = re.search(
            r'\(at\s+([-+]?\d*\.?\d+)'
            r'\s+([-+]?\d*\.?\d+)'
            r'(?:\s+([-+]?\d*\.?\d+))?',
            footprint
        )

        if not fp_at:
            continue

        fp_x = float(fp_at.group(1))
        fp_y = float(fp_at.group(2))

        fp_angle = (
            float(fp_at.group(3))
            if fp_at.group(3)
            else 0.0
        )

        angle = math.radians(-fp_angle)

        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pad_blocks = extract_sexpr_blocks(
            footprint,
            "pad"
        )

        for pad in pad_blocks:

            pad_info = re.search(
                r'\(pad\s+"([^"]+)"\s+([A-Za-z_]+)',
                pad
            )

            if not pad_info:
                continue

            pad_number = pad_info.group(1)
            pad_type = pad_info.group(2)

            if only_through_holes and pad_type != "thru_hole":
                continue

            pad_at = re.search(
                r'\(at\s+([-+]?\d*\.?\d+)'
                r'\s+([-+]?\d*\.?\d+)',
                pad
            )

            if not pad_at:
                continue

            local_x = float(pad_at.group(1))
            local_y = float(pad_at.group(2))

            board_x = (
                fp_x
                + local_x * cos_a
                - local_y * sin_a
            )

            board_y = (
                fp_y
                + local_x * sin_a
                + local_y * cos_a
            )

            net_match = re.search(
                r'\(net\s+\d+\s+"([^"]+)"\)',
                pad
            )

            if not net_match:
                continue

            net_name = net_match.group(1)

            if not net_name:
                continue

            if net_name not in nets:
                nets[net_name] = []

            nets[net_name].append({
                "pad_number": pad_number,
                "x": board_x,
                "y": board_y
            })

    # Keep nets with at least two distinct pad positions

    testable_nets = {}

    for net_name, points in nets.items():

        distinct_points = []

        for point in points:

            duplicate = False

            for existing in distinct_points:

                if (
                    abs(point["x"] - existing["x"]) < 0.001
                    and abs(point["y"] - existing["y"]) < 0.001
                ):
                    duplicate = True
                    break

            if not duplicate:
                distinct_points.append(point)

        if len(distinct_points) >= 2:
            testable_nets[net_name] = distinct_points

    return testable_nets


# =====================================================
# VALIDATION
# =====================================================

def validate_nets(nets):

    total_pads = sum(
        len(points)
        for points in nets.values()
    )

    if total_pads == 0:
        raise ValueError("No testable pads found.")

    if total_pads > MAX_PADS:
        raise ValueError(
            f"Found {total_pads} pads. "
            f"ESP32 supports only {MAX_PADS}."
        )

    for net_name in nets:

        if len(net_name) > MAX_NAME_LENGTH:
            raise ValueError(
                f"Net '{net_name}' exceeds "
                f"{MAX_NAME_LENGTH} characters."
            )

        if any(c in net_name for c in ",\r\n"):
            raise ValueError(
                f"Net '{net_name}' contains unsupported characters."
            )

    return total_pads


# =====================================================
# MAIN APPLICATION
# =====================================================

class PCBTesterApp:

    def __init__(self, root):

        self.root = root
        self.root.title("Automated PCB Tester")
        self.root.geometry("760x650")
        self.root.minsize(650, 550)

        self.file_path = tk.StringVar()
        self.port_var = tk.StringVar()

        self.through_hole_var = tk.BooleanVar(value=False)

        self.log_queue = queue.Queue()
        self.upload_running = False

        self.create_widgets()
        self.refresh_ports()

        self.root.after(100, self.process_queue)

    # =================================================
    # USER INTERFACE
    # =================================================

    def create_widgets(self):

        main = ttk.Frame(self.root, padding=15)
        main.pack(fill="both", expand=True)

        ttk.Label(
            main,
            text="AUTOMATED PCB TESTER",
            font=("Arial", 18, "bold")
        ).pack(pady=(0, 15))

        # PCB file

        file_frame = ttk.LabelFrame(
            main,
            text="PCB File",
            padding=10
        )
        file_frame.pack(fill="x", pady=5)

        ttk.Entry(
            file_frame,
            textvariable=self.file_path,
            width=65
        ).pack(side="left", fill="x", expand=True)

        ttk.Button(
            file_frame,
            text="Browse",
            command=self.browse_file
        ).pack(side="right", padx=(8, 0))

        # Pad selection

        options_frame = ttk.LabelFrame(
            main,
            text="Pad Selection",
            padding=10
        )
        options_frame.pack(fill="x", pady=5)

        ttk.Checkbutton(
            options_frame,
            text="Only include through-hole pads",
            variable=self.through_hole_var
        ).pack(anchor="w")

        ttk.Label(
            options_frame,
            text="Unchecked: Include SMD and through-hole pads."
        ).pack(anchor="w", pady=(4, 0))

        # Serial connection

        serial_frame = ttk.LabelFrame(
            main,
            text="ESP32-C5 Connection",
            padding=10
        )
        serial_frame.pack(fill="x", pady=5)

        ttk.Label(
            serial_frame,
            text="COM Port:"
        ).pack(side="left")

        self.port_combo = ttk.Combobox(
            serial_frame,
            textvariable=self.port_var,
            state="readonly",
            width=20
        )
        self.port_combo.pack(side="left", padx=10)

        ttk.Button(
            serial_frame,
            text="Refresh Ports",
            command=self.refresh_ports
        ).pack(side="left")

        ttk.Label(
            serial_frame,
            text="Baud Rate: 115200"
        ).pack(side="right")

        # Upload button

        self.upload_button = ttk.Button(
            main,
            text="PARSE PCB AND UPLOAD",
            command=self.start_upload
        )
        self.upload_button.pack(fill="x", pady=12)

        # Progress bar

        self.progress = ttk.Progressbar(
            main,
            mode="indeterminate"
        )
        self.progress.pack(fill="x", pady=5)

        # Application status log

        log_frame = ttk.LabelFrame(
            main,
            text="Application Status",
            padding=10
        )
        log_frame.pack(fill="both", expand=True, pady=5)

        self.log_text = tk.Text(
            log_frame,
            height=18,
            wrap="word",
            font=("Consolas", 10),
            state="disabled"
        )

        scrollbar = ttk.Scrollbar(
            log_frame,
            orient="vertical",
            command=self.log_text.yview
        )

        self.log_text.configure(
            yscrollcommand=scrollbar.set
        )

        scrollbar.pack(side="right", fill="y")

        self.log_text.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.log("PCB Tester application started.")
        self.log("Select a KiCad PCB file to begin.")

    # =================================================
    # LOGGING
    # =================================================

    def log(self, message):

        self.log_text.configure(state="normal")

        self.log_text.insert(
            "end",
            message + "\n"
        )

        self.log_text.see("end")

        self.log_text.configure(state="disabled")

    def worker_log(self, message):

        self.log_queue.put(("log", message))

    def process_queue(self):

        try:

            while True:

                item = self.log_queue.get_nowait()

                if item[0] == "log":
                    self.log(item[1])

                elif item[0] == "done":

                    self.upload_running = False

                    self.upload_button.configure(
                        state="normal"
                    )

                    self.progress.stop()

        except queue.Empty:
            pass

        self.root.after(100, self.process_queue)

    # =================================================
    # FILE SELECTION
    # =================================================

    def browse_file(self):

        filename = filedialog.askopenfilename(
            title="Select KiCad PCB File",
            filetypes=[
                ("KiCad PCB Files", "*.kicad_pcb"),
                ("All Files", "*.*")
            ]
        )

        if filename:

            self.file_path.set(filename)

            self.log(
                "Selected: " + os.path.basename(filename)
            )

    # =================================================
    # SERIAL PORTS
    # =================================================

    def refresh_ports(self):

        ports = serial.tools.list_ports.comports()

        port_names = [
            port.device
            for port in ports
        ]

        self.port_combo["values"] = port_names

        if port_names:

            if self.port_var.get() not in port_names:
                self.port_var.set(port_names[0])

            self.log(
                "Available ports: " + ", ".join(port_names)
            )

        else:

            self.port_var.set("")
            self.log("No serial ports detected.")

    # =================================================
    # START UPLOAD
    # =================================================

    def start_upload(self):

        if self.upload_running:
            return

        filepath = self.file_path.get()
        port = self.port_var.get()

        if not filepath or not os.path.isfile(filepath):

            messagebox.showerror(
                "File Error",
                "Please select a valid KiCad PCB file."
            )
            return

        if not port:

            messagebox.showerror(
                "Port Error",
                "Please select the ESP32-C5 COM port."
            )
            return

        self.upload_running = True

        self.upload_button.configure(
            state="disabled"
        )

        self.progress.start(10)

        thread = threading.Thread(
            target=self.upload_worker,
            args=(
                filepath,
                port,
                self.through_hole_var.get()
            ),
            daemon=True
        )

        thread.start()

    # =================================================
    # SEND COMMAND AND CHECK ACK
    # =================================================

    def send_command(self, ser, command, expected):

        data = (command + "\n").encode("utf-8")

        written = ser.write(data)
        ser.flush()

        if written != len(data):
            raise RuntimeError("Incomplete serial write.")

        self.worker_log(">> " + command)

        response = ser.readline().decode(
            "utf-8",
            errors="replace"
        ).strip()

        if not response:
            raise TimeoutError(
                f"No response from ESP32 for: {command}"
            )

        self.worker_log("<< " + response)

        if callable(expected):

            if not expected(response):
                raise RuntimeError(
                    f"Unexpected ESP32 response: {response}"
                )

        elif response != expected:

            raise RuntimeError(
                f"Expected '{expected}', received '{response}'"
            )

        return response

    # =================================================
    # UPLOAD WORKER
    # =================================================

    def upload_worker(
        self,
        filepath,
        port,
        only_through_holes
    ):

        ser = None

        try:

            # STEP 1: PARSE PCB

            self.worker_log("")
            self.worker_log("STEP 1: PARSING PCB")

            nets = parse_kicad_9_pcb(
                filepath,
                only_through_holes
            )

            total_pads = validate_nets(nets)

            self.worker_log(
                "PCB: " + os.path.basename(filepath)
            )

            self.worker_log(
                f"Found {len(nets)} testable nets."
            )

            self.worker_log(
                f"Found {total_pads} testable pads."
            )

            for net_name, points in nets.items():

                self.worker_log(
                    f"{net_name}: {len(points)} pads"
                )

            # STEP 2: CONNECT TO ESP32

            self.worker_log("")
            self.worker_log("STEP 2: CONNECTING TO ESP32")

            self.worker_log(
                f"Opening {port} at {BAUD_RATE} baud..."
            )

            ser = serial.Serial(
                port=port,
                baudrate=BAUD_RATE,
                timeout=SERIAL_TIMEOUT,
                write_timeout=WRITE_TIMEOUT,
                xonxoff=False,
                rtscts=False,
                dsrdtr=False
            )

            time.sleep(2)

            ser.reset_input_buffer()

            self.worker_log("Serial connection established.")

            # STEP 3: BEGIN

            self.worker_log("")
            self.worker_log("STEP 3: STARTING UPLOAD")

            self.send_command(
                ser,
                "BEGIN",
                "ACK BEGIN"
            )

            # STEP 4: SEND PAD DATA

            self.worker_log("")
            self.worker_log("STEP 4: SENDING PAD DATA")

            pad_index = 0

            for net_name, points in nets.items():

                for point in points:

                    pad_index += 1

                    pad_name = f"P{pad_index}"

                    command = (
                        f"PAD,{pad_name},{net_name},"
                        f"{point['x']:.3f},"
                        f"{point['y']:.3f}"
                    )

                    self.send_command(
                        ser,
                        command,
                        "ACK PAD"
                    )

                    self.worker_log(
                        f"Uploaded {pad_index}/{total_pads}"
                    )

            # STEP 5: END

            self.worker_log("")
            self.worker_log("STEP 5: FINISHING UPLOAD")

            response = self.send_command(
                ser,
                "END",
                lambda value: value.startswith("ACK END ")
            )

            received_count = int(response.split()[-1])

            if received_count != total_pads:

                raise RuntimeError(
                    f"Pad count mismatch: "
                    f"Python sent {total_pads}, "
                    f"ESP32 stored {received_count}."
                )

            self.worker_log("")
            self.worker_log("================================")
            self.worker_log("PCB DATA UPLOAD SUCCESSFUL")
            self.worker_log(f"Total nets: {len(nets)}")
            self.worker_log(f"Total pads: {received_count}")
            self.worker_log("OLED status updated.")
            self.worker_log("================================")

        except serial.SerialTimeoutException as error:

            self.worker_log(
                "SERIAL WRITE TIMEOUT: " + str(error)
            )

        except serial.SerialException as error:

            self.worker_log(
                "SERIAL ERROR: " + str(error)
            )

        except Exception as error:

            self.worker_log(
                "ERROR: " + str(error)
            )

        finally:

            if ser is not None:

                try:
                    ser.close()
                    self.worker_log("Serial connection closed.")

                except Exception:
                    pass

            self.log_queue.put(("done", None))


# =====================================================
# APPLICATION ENTRY POINT
# =====================================================

if __name__ == "__main__":

    root = tk.Tk()

    app = PCBTesterApp(root)

    root.mainloop()
