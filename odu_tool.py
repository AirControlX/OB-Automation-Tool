import time
from pymodbus.client import ModbusSerialClient
import operator

# ---------------------------
# Register descriptions
# ---------------------------
REGISTER_DESCRIPTIONS = {
    0: "Number of Registers",
    1: "Slave Address",
    2: "Device Type",
    3: "Hardware Version",
    4: "Firmware Version",
    5: "Register Table Version",
    6: "Model Number",
    7: "Compressor Type",
    8: "Configuration Flags",
    9: "Save Settings Password",
    10: "Command Operation Mode",
    11: "Command Compressor Speed",
    12: "Actual Operation Mode",
    13: "Actual Compressor Speed",
    14: "Status Flags",
    15: "Error Code",
        16: "IDU Fan Percent",
    17: "IDU Fan RPM",
    18: "IDU Temperature",
    19: "IDU Error Code",
    20: "ODU Ambient Temperature",
    21: "ODU Coil Temperature",
    22: "Liquid Heat Temperature",
    23: "Liquid Cool Temperature",
    24: "Discharge Temperature",
    25: "Suction Temperature",
    26: "HP Saturation Temperature",
    27: "LP Saturation Temperature",
    28: "HP Pressure",
    29: "LP Pressure",
    30: "0-10V Input",
    31: "0-10V Output",
    32: "Relay Outputs",
    33: "DIP Switches & External Inputs",
    34: "EXV Pulses Target",
    35: "EXV Pulses Actual",
    36: "OB State",
    37: "OB State Time",
    38: "OB Set Compressor Speed",
    39: "Error Flags",
    40: "Other Flags",
    41: "Oil Loss Time",
    42: "Oil Return Speed",
    43: "Defrost Confirm Time",
    44: "Defrost Hold Time",
    45: "Operating Envelope",
    46: "(Reserved)",
    47: "Superheat",
    48: "Superheat Target",
    49: "Superheat Control Divider",
    50: "Shutdown Trip Count",
    51: "Error Log 1 (Latest)",
    52: "Error Log 2",
    53: "Error Log 3",
    54: "Error Log 4",
    55: "Error Log 5 (Oldest)",
    56: "IDU Modbus Good Packets",
    57: "IDU Modbus Bad Packets",
    58: "Test Functions",
    59: "(Reserved)",
    60: "VSD Compressor Speed",
    61: "VSD Torque",
    62: "VSD DC Bus Voltage",
    63: "(Reserved)",
    64: "VSD DC Bus Voltage",
    65: "VSD AC Input Voltage (RMS)",
    66: "VSD AC Input Current (RMS)",
    67: "VSD AC Input Power (RMS)",
    68: "VSD Motor Phase Current (RMS)",
    69: "(Not provided)",
    70: "VSD Inverter Temp",
    71: "(Not provided)",
    72: "(Not provided)",
    73: "VSD PFC IGBT Temp",
    74: "(Not provided)",
    75: "(Not provided)",
    76: "(Not provided)",
    77: "VSD Sensor 2 (Thermistor, DLT)",
    78: "Immediate Shutdown 1st Fault I",
    79: "Controlled Shutdown 1st Fault I",
    80: "Immediate Shutdown Faults I",
    81: "Controlled Shutdown Faults I",
    82: "Immediate Shutdown 1st Fault II",
    83: "Controlled Shutdown 1st Fault II",
    84: "Immediate Shutdown Faults II",
    85: "Controlled Shutdown Faults II",
    86: "VSD Direct Access Address",
    87: "VSD Direct Access Data",
    88: "VSD Skip RPM Min",
    89: "VSD Skip RPM Max",
    90: "BMS Operation Mode",
    91: "BMS Indoor Fan Level",
    92: "BMS Set Temperature",
    93: "BMS Room Temperature",
    94: "Direct Compressor Speed",
    95: "Direct Indoor Fan Speed",
    96: "BMS Change Flags",
    97: "BMS Zones On Off",
    98: "Test Reg Addr",
    99: "Test Reg Data",
    100: "IDU Fan Low PWM",
    101: "IDU Fan Med PWM",
    102: "IDU Fan High PWM",
    103: "IDU Fan Low RPM Limit",
    104: "IDU Fan Med RPM Limit",
    105: "IDU Fan High RPM Limit",
    106: "IDU Fan Defrost PWM",
    107: "IDU Fan Idle PWM",
    108: "IDU Fan Filter Hours Countdown",
    109: "IDU Fan Filter Hours Reset",
    110: "IDU Econ 0-10V Output",
    111: "IDU Fan Sensor Poles",
    112: "Proportional Band",
    113: "Integral Divider",
    114: "(IDU Reserved)",
    115: "(IDU Reserved)",
    116: "(IDU Reserved)",
    117: "BMS-WC Sync 1",
    118: "BMS-WC Sync 2",
    119: "IDU Auxiliary S1 Temperature",
    120: "IDU Auxiliary S2 Temperature",
    121: "IDU Auxiliary S3 Temperature",
    122: "Wall Controller 1 Temperature",
    123: "Wall Controller 2 Temperature",
    124: "Wall Controller 3 Temperature",
}

# ---------------------------
# ODU Client
# ---------------------------
class ODUClient:
    def __init__(self, settings):
        self.settings = settings
        self.slave_id = settings["slave_id"]
        self.client = ModbusSerialClient(
            method="rtu",
            port=settings["port"],
            baudrate=settings["baudrate"],
            bytesize=settings["bytesize"],
            parity=settings["parity"],
            stopbits=settings["stopbits"],
            timeout=settings["timeout"]
        )

 # add this line:
        self.REGISTER_DESCRIPTIONS = REGISTER_DESCRIPTIONS


    def connect(self):
        return self.client.connect()

    def close(self):
        self.client.close()

    def read_register(self, reg, verbose=True):
        rr = self.client.read_holding_registers(address=reg, count=1, slave=self.slave_id)
        if rr.isError() or not hasattr(rr, "registers"):
            if verbose:
                print(f"❌ Failed to read Reg {reg}")
            return None
        val = rr.registers[0]
        if verbose:
            desc = REGISTER_DESCRIPTIONS.get(reg, "Unknown")
            print(f"Reg {reg} — {desc} — {val}")
        return val

    def write_register(self, reg, value):
        wr = self.client.write_register(address=reg, value=value, slave=self.slave_id)
        return not wr.isError()

# ---------------------------
# Comparison operators
# ---------------------------
COMPARISON_OPS = {
    "==": operator.eq,
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
}

# ---------------------------
# Test runner
# ---------------------------
def run_tests_from_lines(client, lines, logger=print, timer_callback=None):
    summary = {"pass":0, "fail":0}

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        cmd = parts[0].upper()

        try:
            if cmd == "READ":
                reg = int(parts[1])
                val = client.read_register(reg)
                logger(f"Reg {reg} — {val}")

            elif cmd == "WRITE":
                reg, val = int(parts[1]), int(parts[2])
                ok = client.write_register(reg, val)
                logger(f"✅ Wrote {val} to Reg {reg}" if ok else f"❌ Failed to write {val} to Reg {reg}")

            elif cmd == "EXPECT":
                reg, expected = int(parts[1]), int(parts[2])
                val = client.read_register(reg, verbose=False)
                if val == expected:
                    logger(f"✅ EXPECT passed: Reg {reg} == {expected}")
                    summary["pass"] += 1
                else:
                    logger(f"❌ EXPECT failed: Reg {reg} == {val} != {expected}")
                    summary["fail"] += 1

            elif cmd == "WAIT":
                total = float(parts[1])
                start = time.time()
                while time.time() - start < total:
                    if timer_callback:
                        timer_callback(time.time() - start, total)
                    time.sleep(0.1)
                if timer_callback:
                    timer_callback(total, total)

            elif cmd == "WAIT_FOR":
                reg = int(parts[1])
                comp = parts[2]
                target = int(parts[3])
                timeout = float(parts[4]) if len(parts) > 4 else 10
                interval = float(parts[5]) if len(parts) > 5 else 0.2
                op_func = COMPARISON_OPS.get(comp)
                if not op_func:
                    logger(f"❌ Invalid comparison operator: {comp}")
                    continue
                start = time.time()
                while True:
                    val = client.read_register(reg, verbose=False)
                    elapsed = time.time() - start
                    if timer_callback:
                        timer_callback(elapsed, timeout)
                    if val is None:
                        logger(f"❌ Failed to read Reg {reg}")
                        summary["fail"] += 1
                        break
                    if op_func(val, target):
                        logger(f"✅ Condition met: Reg {reg} {comp} {target}")
                        summary["pass"] += 1
                        break
                    if elapsed >= timeout:
                        logger(f"❌ Timeout: Reg {reg} did not reach {comp} {target} (last={val})")
                        summary["fail"] += 1
                        break
                    time.sleep(interval)
                if timer_callback:
                    timer_callback(timeout, timeout)

            else:
                logger(f"❌ Unknown command: {line}")

        except Exception as e:
            logger(f"❌ Error processing line '{line}': {e}")
            summary["fail"] += 1

    logger(f"\n✅ Tests passed: {summary['pass']}   ❌ Tests failed: {summary['fail']}")
