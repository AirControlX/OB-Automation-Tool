
# ODU Tool README

## Overview

`odu_tool.py` is a Python tool to read, write, and automate testing of Modbus registers on an ODU (Outdoor Unit) board via RS485 using the **PyModbus** library.
It supports executing a sequence of commands from a text file (`test.txt`) for automated testing, including **register assertions, wait commands, and conditional waits**.

---

## Prerequisites

* Python 3.10+
* PyModbus library

Install PyModbus via pip:

```bash
pip install pymodbus
```

---

## Files

* `odu_tool.py`: Main script to connect to the ODU board and execute commands.
* `test.txt`: Test commands file for automation.

**Note:** All connection settings and register descriptions are defined in the script itself.

---

## Connection Settings

Connection parameters are defined in `odu_tool.py`:

```python
SETTINGS = {
    "port": "COM4",
    "slave_id": 100,
    "baudrate": 9600,
    "bytesize": 8,
    "parity": "N",   # N = None, E = Even, O = Odd
    "stopbits": 1,
    "timeout": 1
}
```

Register descriptions (e.g., Slave Address, Firmware Version, Compressor Speed) are also defined in the script for better readability of outputs.

---

## test.txt Commands

The `test.txt` file allows automation of register reads/writes and validations.
Commands are case-insensitive. Inline comments starting with `#` are supported.

### Supported commands

---

### 1. **READ**

```
READ <reg>
```

Reads and prints the value of a single register.

**Example:**

```
READ 1
```

---

### 2. **WRITE**

```
WRITE <reg> <value>
```

Writes a value to a register.

**Example:**

```
WRITE 10 1
```

---

### 3. **EXPECT**

```
EXPECT <reg> <expected_value>
```

Reads a register and compares it against the expected value.
Prints a ✅ or ❌ result.

**Example:**

```
EXPECT 1 100
```

---

### 4. **WAIT**

```
WAIT <seconds>
```

Pauses execution for the specified number of seconds.
Shows progress (`.`) in the console so the script doesn’t look frozen.

**Example:**

```
WAIT 5
```

---

### 5. **WAIT\_FOR**

```
WAIT_FOR <reg> <comparison> <value> [timeout] [interval]
```

Waits until a register meets the specified condition.
Shows progress dots until condition is satisfied or timeout is reached.

**Comparison operators supported:**
`==`, `>=`, `<=`, `>`, `<`

**Parameters:**

* `<reg>` → Register number
* `<comparison>` → Operator (`==`, `>=`, etc.)
* `<value>` → Target value
* `[timeout]` (optional) → Seconds to wait before failing (default 10s)
* `[interval]` (optional) → Polling interval in seconds (default 0.2s)

**Example:**

```
WAIT_FOR 13 >= 50 30 1
```

→ Waits up to 30s, checking every 1s, until register 13 is ≥ 50.

---

## Usage

Run the script:

```bash
python odu_tool.py
```

* Connects to the ODU board using the connection settings in the script.
* Executes commands in `test.txt` sequentially.
* Prints register values, descriptions, pass/fail results, and wait progress.
* Closes the connection automatically when finished.

---

## Notes

* Registers are **zero-indexed** (register 0 = first).
* `WAIT_FOR` requires the operator and value to be separated by a space (`>= 50`, not `>=50`).
* Errors (connection issues, invalid commands, failed expectations) are clearly shown in the console.
* Progress dots (`.`) are printed for `WAIT` and `WAIT_FOR` so execution is visibly active.

---

## Example `test.txt`

```
# Read a register
READ 1

# Write and check
WRITE 10 1
EXPECT 10 1

# Write compressor speed
WRITE 11 100

# Wait until compressor speed reaches at least 50
WAIT_FOR 13 >= 50 20 1

# Wait fixed delay
WAIT 2

# Read multiple registers
READ 10
READ 33
READ 21
```

---

## License

MIT License. Free to use and modify for testing ODU boards.

