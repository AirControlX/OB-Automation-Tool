import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk
from odu_tool import ODUClient
import time
import operator
import threading

# ---------------------------
# Wrapper functions for UI logging
# ---------------------------
COMPARISON_OPS = {
    "==": operator.eq,
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
}

STOP_FLAG = False  # Global flag to stop running tests


class TestStats:
    def __init__(self):
        self.passed = 0
        self.failed = 0


# ---------------------------
# Temperature registers and helper
# ---------------------------
TEMPERATURE_REGS = {
    18: "IDU Temperature",
    19: "ODU Temperature",
    # Add more if needed
}


def signed16(val):
    if val > 32767:
        return val - 65536
    return val


def format_value(reg, val):
    val = signed16(val)
    if reg in TEMPERATURE_REGS:
        return val / 10  # display correct decimal
    return val


def replace_last_log_line(logger, new_text):
    if hasattr(logger, "__self__") and isinstance(logger.__self__, ODUApp):
        log_box = logger.__self__.log_box
        log_box.config(state=tk.NORMAL)
        log_box.delete("end-2l", "end-1l")
        log_box.insert(tk.END, new_text + "\n")
        log_box.see(tk.END)
        log_box.config(state=tk.DISABLED)
        logger.__self__.root.update()
    else:
        logger(new_text)


# ---------------------------
# Command Syntax Validator
# ---------------------------
def validate_commands(lines):
    errors = []
    for i, line in enumerate(lines, start=1):
        parts = line.strip().split()
        if not parts or parts[0].startswith("#"):
            continue  # skip empty or comment

        cmd = parts[0].upper()

        if cmd == "READ":
            if len(parts) != 2 or not parts[1].isdigit():
                errors.append(f"Line {i}: READ requires 1 numeric argument")

        elif cmd == "WRITE":
            # ✅ Updated: allow negative and decimal values
            if len(parts) != 3:
                errors.append(f"Line {i}: WRITE requires 2 numeric arguments")
            else:
                try:
                    int(parts[1])   # Register must be integer
                    float(parts[2]) # Value can be int/float, negative allowed
                except ValueError:
                    errors.append(f"Line {i}: WRITE arguments must be numbers")

        elif cmd == "EXPECT":
            if len(parts) != 4:
                errors.append(f"Line {i}: EXPECT requires 3 arguments")
            elif parts[2] not in COMPARISON_OPS:
                errors.append(f"Line {i}: Invalid operator '{parts[2]}'")
            else:
                try:
                    int(parts[1])
                    float(parts[3])  # ✅ allow decimal expected values
                except ValueError:
                    errors.append(f"Line {i}: EXPECT arguments must be numbers")

        elif cmd == "WAIT":
            if len(parts) != 2:
                errors.append(f"Line {i}: WAIT requires 1 argument")
            else:
                try:
                    float(parts[1])
                except ValueError:
                    errors.append(f"Line {i}: WAIT argument must be a number")

        elif cmd == "WAIT_FOR":
            if len(parts) < 4:
                errors.append(f"Line {i}: WAIT_FOR requires at least 3 arguments")
            elif parts[2] not in COMPARISON_OPS:
                errors.append(f"Line {i}: Invalid operator '{parts[2]}'")
            else:
                try:
                    float(parts[1])
                    float(parts[3])
                    if len(parts) > 4:
                        float(parts[4])
                except ValueError:
                    errors.append(f"Line {i}: WAIT_FOR arguments must be numbers")

        else:
            errors.append(f"Line {i}: Unknown command '{cmd}'")

    return errors


# ---------------------------
# Test Runner
# ---------------------------
def run_tests_from_lines(client, lines, logger=print):
    global STOP_FLAG
    STOP_FLAG = False
    stats = TestStats()
    for line in lines:
        if STOP_FLAG:
            logger("\n⏹ Test stopped by user")
            break
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            process_command(client, line, logger, stats)
        except Exception as e:
            logger(f"❌ Error processing line '{line}': {e}")
            if line.upper().startswith("EXPECT"):
                stats.failed += 1
    logger(f"\n✅ Tests passed: {stats.passed}   ❌ Tests failed: {stats.failed}")


def process_command(client, line, logger=print, stats=None):
    global STOP_FLAG
    parts = line.split()
    cmd = parts[0].upper()

    if cmd == "READ":
        reg = int(parts[1])
        raw_val = client.read_register(reg)
        val = format_value(reg, raw_val)
        desc = getattr(client, "REGISTER_DESCRIPTIONS", {}).get(reg, TEMPERATURE_REGS.get(reg, "Unknown"))
        logger(f"COMMAND: READ — Reg {reg} — {desc} — {val}")

    elif cmd == "WRITE":
        # ✅ Updated: support negative and decimal values
        reg = int(parts[1])
        val = float(parts[2])
        client.write_register(reg, val)
        desc = getattr(client, "REGISTER_DESCRIPTIONS", {}).get(reg, TEMPERATURE_REGS.get(reg, "Unknown"))
        logger(f"COMMAND: WRITE — Reg {reg} — {desc} — Value Written: {val}")

    elif cmd == "EXPECT":
        reg = int(parts[1])
        operator_str = parts[2]
        try:
            expected_val = float(parts[3])  # ✅ allow decimals
        except ValueError:
            raise ValueError(f"Invalid expected value: {parts[3]}")

        raw_val = client.read_register(reg)
        val = format_value(reg, raw_val)
        op_func = COMPARISON_OPS.get(operator_str)
        desc = getattr(client, "REGISTER_DESCRIPTIONS", {}).get(reg, TEMPERATURE_REGS.get(reg, "Unknown"))

        if op_func is None:
            logger(f"❌ Invalid operator: {operator_str}")
            return

        if op_func(val, expected_val):
            logger(f"✅ EXPECT passed — Reg {reg} — {desc} — {val} {operator_str} {expected_val}")
            if stats:
                stats.passed += 1
        else:
            logger(f"❌ EXPECT failed — Reg {reg} — {desc} — {val} {operator_str} {expected_val}")
            if stats:
                stats.failed += 1

    elif cmd == "WAIT":
        delay = float(parts[1])
        logger(f"COMMAND: WAIT — {delay} seconds")
        start = time.time()
        last_shown = -1
        logger(f"⏱ 0/{int(delay)}s")
        while True:
            if STOP_FLAG:
                logger("\n⏹ WAIT stopped")
                return
            elapsed = int(time.time() - start)
            if elapsed != last_shown:
                replace_last_log_line(logger, f"⏱ {elapsed}/{int(delay)}s")
                last_shown = elapsed
            if elapsed >= delay:
                replace_last_log_line(logger, "⏱ Done ✅")
                break
            time.sleep(0.2)

    elif cmd == "WAIT_FOR":
        reg = int(parts[1])
        comp = parts[2]
        try:
            target = float(parts[3])  # ✅ allow decimals
        except ValueError:
            raise ValueError(f"Invalid target value: {parts[3]}")

        timeout = float(parts[4]) if len(parts) > 4 else 10
        op_func = COMPARISON_OPS.get(comp)
        if not op_func:
            logger(f"❌ Invalid comparison operator: {comp}")
            return
        start = time.time()
        last_shown = -1
        logger(f"COMMAND: WAIT_FOR — Reg {reg} {comp} {target} (timeout {timeout}s)")
        logger(f"⏱ 0/{int(timeout)}s")

        while True:
            if STOP_FLAG:
                logger("\n⏹ WAIT_FOR stopped")
                return

            raw_val = client.read_register(reg, verbose=False)
            val = format_value(reg, raw_val) if raw_val is not None else None

            if val is None:
                client.close()
                try:
                    client.client.connect()
                except:
                    pass
                time.sleep(1)
                continue

            if op_func(val, target):
                replace_last_log_line(logger, f"✅ Condition met — Reg {reg} — {val} {comp} {target}")
                break

            elapsed = int(time.time() - start)
            if elapsed != last_shown:
                replace_last_log_line(logger, f"⏱ {elapsed}/{int(timeout)}s — Last value: {val}")
                last_shown = elapsed

            if elapsed >= timeout:
                replace_last_log_line(logger, f"❌ Timeout reached — Reg {reg} — Last value: {val}")
                if stats:
                    stats.failed += 1
                break

            time.sleep(1)

    else:
        logger(f"❌ Unknown command: {line}")


# ---------------------------
# Tkinter UI
# ---------------------------
class ODUApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ODU Test Runner V2")

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # --------- Test Tab ---------
        test_tab = tk.Frame(self.notebook)
        self.notebook.add(test_tab, text="Test")

        main_frame = tk.Frame(test_tab)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        left_frame = tk.Frame(main_frame)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        tk.Label(left_frame, text="Enter Test Commands:").pack(anchor="w")
        self.command_box = scrolledtext.ScrolledText(left_frame, width=60, height=25, wrap=tk.WORD)
        self.command_box.pack(fill=tk.BOTH, expand=True)

        right_frame = tk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        tk.Label(right_frame, text="Output Log:").pack(anchor="w")
        self.log_box = scrolledtext.ScrolledText(right_frame, width=60, height=25, wrap=tk.WORD, state=tk.DISABLED)
        self.log_box.pack(fill=tk.BOTH, expand=True)

        button_frame = tk.Frame(right_frame)
        button_frame.pack(fill=tk.X, pady=5)

        self.run_button = tk.Button(button_frame, text="▶ Run Test", command=self.run_test)
        self.run_button.pack(side=tk.LEFT, padx=2)
        self.clear_button = tk.Button(button_frame, text="🗑 Clear Log", command=self.clear_log)
        self.clear_button.pack(side=tk.LEFT, padx=2)
        self.stop_button = tk.Button(button_frame, text="⏹ Stop", command=self.stop_test)
        self.stop_button.pack(side=tk.LEFT, padx=2)

        # --------- Settings Tab ---------
        settings_tab = tk.Frame(self.notebook)
        self.notebook.add(settings_tab, text="Settings")

        tk.Label(settings_tab, text="COM Port:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        tk.Label(settings_tab, text="Baudrate:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        tk.Label(settings_tab, text="Slave ID:").grid(row=2, column=0, sticky="e", padx=5, pady=5)

        self.com_var = tk.StringVar(value="COM4")
        self.baud_var = tk.StringVar(value="9600")
        self.slave_var = tk.StringVar(value="100")

        self.com_entry = tk.Entry(settings_tab, textvariable=self.com_var)
        self.com_entry.grid(row=0, column=1, padx=5, pady=5)
        self.baud_entry = tk.Entry(settings_tab, textvariable=self.baud_var)
        self.baud_entry.grid(row=1, column=1, padx=5, pady=5)
        self.slave_entry = tk.Entry(settings_tab, textvariable=self.slave_var)
        self.slave_entry.grid(row=2, column=1, padx=5, pady=5)

        # --------- Help Tab ---------
        help_tab = tk.Frame(self.notebook)
        self.notebook.add(help_tab, text="Help")

        help_text = """
ODU Test Runner - Supported Commands

1. READ <register>
   - Reads the value of a register and displays it.
   - Example: READ 18
     Output: COMMAND: READ — Reg 18 — IDU Temperature — 2.0

2. WRITE <register> <value>
   - Writes a value to a register.
   - Example: WRITE 10 -50
     Output: COMMAND: WRITE — Reg 10 — Some Register — Value Written: -50.0

3. EXPECT <register> <operator> <expected_value>
   - Checks if the register meets the expected value using the operator.
   - Supported operators: ==, >=, <=, >, <
   - Example: EXPECT 18 >= 2
     Output if passed: ✅ EXPECT passed — Reg 18 — IDU Temperature — 2.0 >= 2
     Output if failed: ❌ EXPECT failed — Reg 18 — IDU Temperature — 2.0 >= 3

4. WAIT <seconds>
   - Pauses the test for the specified time. Shows a running timer.
   - Example: WAIT 5
     Output: ⏱ 0/5s … ⏱ 5/5s Done ✅

5. WAIT_FOR <register> <operator> <target> <timeout>
   - Waits until a register meets a condition or timeout occurs.
   - Supported operators: ==, >=, <=, >, <
   - Example: WAIT_FOR 18 >= 2 10
     Output if condition met: ✅ Condition met — Reg 18 — 2.0 >= 2
     Output if timeout: ❌ Timeout reached — Reg 18 — Last value: 1.5


# Comments
- Lines starting with '#' are ignored
- Only EXPECT commands affect pass/fail summary

© 2025 Actronair. All rights reserved.
Unauthorized copying, modification, or distribution is prohibited.
"""
        help_box = scrolledtext.ScrolledText(help_tab, width=100, height=30, wrap=tk.WORD, state=tk.NORMAL)
        help_box.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        help_box.insert(tk.END, help_text)
        help_box.config(state=tk.DISABLED)

    def log(self, message, end="\n"):
        self.log_box.config(state=tk.NORMAL)
        self.log_box.insert(tk.END, message + end)
        self.log_box.see(tk.END)
        self.log_box.config(state=tk.DISABLED)
        self.root.update()

    def clear_log(self):
        self.log_box.config(state=tk.NORMAL)
        self.log_box.delete("1.0", tk.END)
        self.log_box.config(state=tk.DISABLED)

    def stop_test(self):
        global STOP_FLAG
        STOP_FLAG = True

    def run_test(self):
        commands = self.command_box.get("1.0", tk.END).strip().splitlines()
        if not commands:
            messagebox.showwarning("Warning", "No commands entered!")
            return

        # ✅ Validate syntax before running
        errors = validate_commands(commands)
        if errors:
            messagebox.showerror("Syntax Error", "\n".join(errors))
            return

        self.run_button.config(state=tk.DISABLED)

        SETTINGS = {
            "port": self.com_var.get(),
            "slave_id": int(self.slave_var.get()),
            "baudrate": int(self.baud_var.get()),
            "bytesize": 8,
            "parity": "N",
            "stopbits": 1,
            "timeout": 1,
        }

        odu = ODUClient(SETTINGS)
        if not odu.client.connect():
            self.log(f"❌ Not connected: check COM port {SETTINGS['port']}")
            self.run_button.config(state=tk.NORMAL)
            return
        self.log(f"🔌 Connected to ODU board on {SETTINGS['port']} (Slave {SETTINGS['slave_id']})")

        def worker():
            try:
                run_tests_from_lines(odu, commands, logger=self.log)
            finally:
                odu.close()
                self.log("🔒 Connection closed")
                self.run_button.config(state=tk.NORMAL)

        threading.Thread(target=worker, daemon=True).start()


# ---------------------------
# Main
# ---------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = ODUApp(root)
    root.mainloop()
