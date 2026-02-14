# Raspberry Pi 5 Robot Arm PoC (PCA9685)

This project includes a proof-of-concept script, `robot_arm_demo.py`, that controls your robot arm directly from a Raspberry Pi over I2C using a PCA9685 servo board.

It follows your Arduino behavior (minus LCD/torque logic):
- 50 Hz servo frequency
- pulse range 150..725
- channels:
  - gripper=11
  - wrist=12
  - elbow=13 (**reversed**)
  - shoulder=14
  - base=15

## Runtime governance

Runtime behavior and contribution expectations are governed by
`.specify/memory/constitution.md`. For bedside safety, the runtime defaults to
fail-closed behavior (no actuation on uncertainty), deterministic safety gates,
HAL-based testability, bounded latency targets for Raspberry Pi 5, privacy-default
telemetry, and structured traceable logs.

---

## 1) Wiring checklist

> Important: power servos from a proper external 5V supply, **not** from the Pi 5V pin when multiple servos are active.

- Raspberry Pi GPIO2 (SDA, pin 3) -> PCA9685 SDA
- Raspberry Pi GPIO3 (SCL, pin 5) -> PCA9685 SCL
- Raspberry Pi 3.3V (pin 1) -> PCA9685 VCC (logic)
- Raspberry Pi GND -> PCA9685 GND
- External 5V servo power -> PCA9685 V+ and GND
- Ensure **common ground** between Pi and servo supply/PCA9685

Default PCA9685 I2C address is usually `0x40`.

---

## 2) Enable I2C on Raspberry Pi

```bash
sudo raspi-config
```

Then:
- Interface Options -> I2C -> Enable
- Reboot if prompted.

---

## 3) Create and use a virtual environment (recommended)

```bash
sudo apt update
sudo apt install -y python3-venv
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

You should now see `(.venv)` in your shell prompt.

---

## 4) Install dependencies

```bash
sudo apt update
sudo apt install -y python3-smbus i2c-tools python3-dev libgpiod3 python3-lgpio
python -m pip install -r requirements.txt
```

---

## 5) Verify the PCA9685 is detected

```bash
sudo i2cdetect -y 1
```

You should see `40` in the table (hex address `0x40`).

---

## 6) Run commands

From this folder:

### A) Built-in demo sequence (best first test)
```bash
python3 robot_arm_demo.py --demo
```

### B) Reset pose
```bash
python3 robot_arm_demo.py --reset
```

### C) Move one joint
```bash
python3 robot_arm_demo.py --joint base --angle 120
python3 robot_arm_demo.py --joint shoulder --angle 95
python3 robot_arm_demo.py --joint elbow --angle 60
python3 robot_arm_demo.py --joint wrist --angle 100
python3 robot_arm_demo.py --joint gripper --angle 40
```

### D) Move to a full pose
```bash
python3 robot_arm_demo.py --pose base=90 shoulder=110 elbow=70 wrist=100 gripper=20
```

### E) Interactive keyboard mode (teleop)
```bash
python3 robot_arm_demo.py --teleop
```

Teleop keys:
- `j` / `l` -> base -/+
- `i` / `k` -> shoulder +/-
- `w` / `s` -> elbow +/-
- `a` / `d` -> wrist +/-
- `o` / `c` -> gripper open/close
- `r` -> reset pose
- `h` -> show help
- `q` -> quit

Arrow keys are still accepted as fallback, but `i/j/k/l` is the primary mapping.

Works over SSH too: run this command on the Pi from your laptop SSH terminal, then press keys in that terminal window.

### Optional motion tuning
- `--step` = degrees per interpolation step (lower = smoother/slower)
- `--delay` = seconds between interpolation steps
- `--wrist-scale` = wrist speed relative to other joints (lower = slower wrist)
- `--teleop-step` = degrees per key press in teleop mode
- `--teleop-rate` = keyboard polling interval in teleop mode

Example:
```bash
python3 robot_arm_demo.py --demo --step 2 --delay 0.02
```

Slower wrist example:
```bash
python3 robot_arm_demo.py --demo --step 2 --delay 0.02 --wrist-scale 0.2
```

Slower teleop control example:
```bash
python3 robot_arm_demo.py --teleop --teleop-step 1 --teleop-rate 0.04 --wrist-scale 0.2
```

---

## 7) Notes and safety

- Servo mechanical limits vary; start with conservative angles.
- Keep a hand near power-off for first movement tests.
- If a joint moves opposite of expected (except elbow, intentionally reversed), you can add it to `REVERSED_JOINTS` in the script.
- If your PCA9685 address differs, pass `--address`, e.g.:
  ```bash
  python3 robot_arm_demo.py --demo --address 0x41
  ```

---

## Quick start (copy/paste)

```bash
cd /home/handwash/Projects/RobotArm
sudo apt update
sudo apt install -y python3-venv
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
sudo apt update
sudo apt install -y python3-smbus i2c-tools python3-dev libgpiod3 python3-lgpio
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python robot_arm_demo.py --demo
```

Why `--system-site-packages`? On Raspberry Pi 5, Blinka may rely on system-installed `python3-lgpio`. This flag allows the venv to access that package.

> Note: On newer Debian/Raspberry Pi OS releases, the package is `libgpiod3` (not `libgpiod2`).
