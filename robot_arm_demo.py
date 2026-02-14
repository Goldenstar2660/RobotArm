#!/usr/bin/env python3
"""
Robot arm proof-of-concept controller for Raspberry Pi + PCA9685.

Based on the provided Arduino behavior:
- PWM frequency: 50 Hz
- Pulse limits: MIN=150, MAX=725
- Channels: gripper=11, wrist=12, elbow=13, shoulder=14, base=15
- Elbow direction reversed
"""

from __future__ import annotations

import argparse
import select
import sys
import termios
import time
import tty
from typing import Dict, Iterable, Tuple

MIN_PULSE_WIDTH = 150
MAX_PULSE_WIDTH = 725
FREQUENCY = 50
WRIST_STEP_SCALE = 0.35  # Lower means slower wrist motion vs other joints.

CHANNELS = {
    "gripper": 11,
    "wrist": 12,
    "elbow": 13,
    "shoulder": 14,
    "base": 15,
}

REVERSED_JOINTS = {"elbow"}


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def angle_to_pulse(angle: float, reverse: bool = False) -> int:
    """Map 0..180 degrees to pulse range 150..725 (Arduino-style)."""
    angle = clamp(angle, 0.0, 180.0)
    if reverse:
        angle = 180.0 - angle
    ratio = angle / 180.0
    pulse = MIN_PULSE_WIDTH + ratio * (MAX_PULSE_WIDTH - MIN_PULSE_WIDTH)
    return int(clamp(round(pulse), MIN_PULSE_WIDTH, MAX_PULSE_WIDTH))


def pulse_to_duty_cycle_16bit(pulse_count: int) -> int:
    """Convert 12-bit PCA9685 count (0..4095) to 16-bit duty_cycle (0..65535)."""
    pulse_count = int(clamp(pulse_count, 0, 4095))
    return pulse_count << 4


class RobotArm:
    def __init__(
        self,
        i2c_address: int = 0x40,
        frequency: int = FREQUENCY,
        wrist_step_scale: float = WRIST_STEP_SCALE,
    ) -> None:
        try:
            import board
            import busio
            from adafruit_pca9685 import PCA9685
        except Exception as exc:  # pragma: no cover
            print("Failed to import hardware libraries.")
            print("Install dependencies first (see README.md).")
            print("If using venv on Raspberry Pi, create it with --system-site-packages.")
            print(f"Import error: {exc}")
            raise SystemExit(1)

        self.i2c = busio.I2C(board.SCL, board.SDA)
        self.pca = PCA9685(self.i2c, address=i2c_address)
        self.pca.frequency = frequency
        self.wrist_step_scale = clamp(wrist_step_scale, 0.05, 1.0)

        # Track last known angles for smooth interpolation.
        self.current_angles: Dict[str, float] = {
            "base": 90,
            "shoulder": 90,
            "elbow": 90,
            "wrist": 90,
            "gripper": 20,
        }

    def close(self) -> None:
        try:
            self.pca.deinit()
        except Exception:
            pass

    def set_joint_angle(self, joint: str, angle: float) -> None:
        if joint not in CHANNELS:
            raise ValueError(f"Unknown joint '{joint}'. Valid: {', '.join(CHANNELS)}")

        reverse = joint in REVERSED_JOINTS
        pulse = angle_to_pulse(angle, reverse=reverse)
        duty_cycle = pulse_to_duty_cycle_16bit(pulse)

        channel = CHANNELS[joint]
        self.pca.channels[channel].duty_cycle = duty_cycle
        self.current_angles[joint] = clamp(angle, 0.0, 180.0)

        print(
            f"{joint:8s} -> angle={self.current_angles[joint]:6.1f}°, "
            f"pulse={pulse:3d}, channel={channel}"
        )

    def set_pose(self, pose: Dict[str, float], step: float = 2.0, step_delay: float = 0.015) -> None:
        """
        Move multiple joints smoothly with per-joint speed limits.
        Wrist is intentionally slower for safer/cleaner motion.
        """
        targets = dict(self.current_angles)
        for joint, angle in pose.items():
            if joint not in CHANNELS:
                raise ValueError(f"Unknown joint in pose: '{joint}'")
            targets[joint] = clamp(angle, 0.0, 180.0)

        base_step = max(step, 0.1)
        per_joint_step = {joint: base_step for joint in CHANNELS.keys()}
        per_joint_step["wrist"] = base_step * self.wrist_step_scale

        while True:
            remaining_max = 0.0
            for joint in CHANNELS.keys():
                current = self.current_angles[joint]
                target = targets[joint]
                delta = target - current
                remaining_max = max(remaining_max, abs(delta))

                if abs(delta) < 1e-6:
                    continue

                max_step = max(per_joint_step[joint], 0.1)
                move = clamp(delta, -max_step, max_step)
                self.set_joint_angle(joint, current + move)

            if remaining_max < 0.1:
                break
            time.sleep(step_delay)

    def reset_pose(self) -> None:
        """Mirror your Arduino reset sequence approximately."""
        self.set_joint_angle("wrist", 141)     # about pulse 600
        time.sleep(1.0)
        self.set_joint_angle("elbow", 39)      # reversed -> about pulse 600 effective
        time.sleep(1.0)
        self.set_joint_angle("shoulder", 0)    # about pulse 150
        time.sleep(1.0)
        self.set_joint_angle("base", 0)        # about pulse 150
        time.sleep(1.0)
        self.set_joint_angle("gripper", 0)     # closed-ish


def parse_pose_values(pairs: Iterable[str]) -> Dict[str, float]:
    pose: Dict[str, float] = {}
    for item in pairs:
        if "=" not in item:
            raise ValueError(f"Pose item must be key=value, got '{item}'")
        key, value = item.split("=", 1)
        key = key.strip().lower()
        if key not in CHANNELS:
            raise ValueError(f"Unknown joint '{key}'. Valid: {', '.join(CHANNELS)}")
        pose[key] = float(value)
    return pose


def run_demo(arm: RobotArm, step: float, step_delay: float) -> None:
    print("\nStarting demo sequence...")
    arm.reset_pose()

    sequence: Tuple[Dict[str, float], ...] = (
        {"base": 60, "shoulder": 75, "elbow": 100, "wrist": 110, "gripper": 10},
        {"base": 120, "shoulder": 110, "elbow": 75, "wrist": 90, "gripper": 10},
        {"base": 100, "shoulder": 95, "elbow": 85, "wrist": 110, "gripper": 40},  # open
        {"base": 80, "shoulder": 85, "elbow": 95, "wrist": 95, "gripper": 5},      # close
    )

    for idx, pose in enumerate(sequence, start=1):
        print(f"\nPose {idx}/{len(sequence)}: {pose}")
        arm.set_pose(pose, step=step, step_delay=step_delay)
        time.sleep(0.6)

    print("\nReturning to reset pose...")
    arm.reset_pose()
    print("Demo complete.")


def read_key_nonblocking(timeout: float) -> str | None:
    """Read one key (including arrow sequences) from stdin, non-blocking."""
    ready, _, _ = select.select([sys.stdin], [], [], timeout)
    if not ready:
        return None

    ch = sys.stdin.read(1)
    if ch != "\x1b":
        return ch

    # Handle escape sequences for arrow keys: ESC [ A/B/C/D
    ready, _, _ = select.select([sys.stdin], [], [], 0.002)
    if not ready:
        return "\x1b"

    nxt = sys.stdin.read(1)
    if nxt != "[":
        return ch + nxt

    ready, _, _ = select.select([sys.stdin], [], [], 0.002)
    if not ready:
        return ch + nxt
    last = sys.stdin.read(1)
    return ch + nxt + last


def print_teleop_help() -> None:
    print("\n=== Robot Arm Teleop Controls ===")
    print("j / l       : base - / +")
    print("i / k       : shoulder + / -")
    print("w / s       : elbow + / -")
    print("a / d       : wrist + / -")
    print("o / c       : gripper open / close")
    print("r           : reset pose")
    print("h           : show this help")
    print("q           : quit")
    print("(arrow keys are also accepted as fallback)")
    print("=================================\n")


def run_teleop(arm: RobotArm, teleop_step: float, teleop_rate: float) -> None:
    teleop_step = clamp(teleop_step, 0.2, 20.0)
    teleop_rate = clamp(teleop_rate, 0.005, 0.2)

    print_teleop_help()
    print("Starting teleop... Press 'q' to quit.")

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)

    keymap = {
        "j": ("base", -teleop_step),
        "l": ("base", +teleop_step),
        "i": ("shoulder", +teleop_step),
        "k": ("shoulder", -teleop_step),
        "\x1b[D": ("base", -teleop_step),      # left
        "\x1b[C": ("base", +teleop_step),      # right
        "\x1b[A": ("shoulder", +teleop_step),  # up
        "\x1b[B": ("shoulder", -teleop_step),  # down
        "w": ("elbow", +teleop_step),
        "s": ("elbow", -teleop_step),
        "a": ("wrist", +teleop_step),
        "d": ("wrist", -teleop_step),
        "o": ("gripper", +teleop_step),
        "c": ("gripper", -teleop_step),
    }

    try:
        tty.setcbreak(fd)
        while True:
            key = read_key_nonblocking(timeout=teleop_rate)
            if key is None:
                continue

            if key in ("q", "Q"):
                print("\nExiting teleop.")
                break

            if key in ("h", "H"):
                print_teleop_help()
                continue

            if key in ("r", "R"):
                print("Reset pose...")
                arm.reset_pose()
                continue

            if key in keymap:
                joint, delta = keymap[key]
                arm.set_joint_angle(joint, arm.current_angles[joint] + delta)
            else:
                # Ignore unknown keys silently to keep console clean.
                pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def main() -> int:
    parser = argparse.ArgumentParser(description="Raspberry Pi robot arm demo controller")
    parser.add_argument("--address", type=lambda x: int(x, 0), default=0x40, help="PCA9685 I2C address (default: 0x40)")
    parser.add_argument("--step", type=float, default=3.0, help="Degrees per interpolation step (default: 3.0)")
    parser.add_argument("--delay", type=float, default=0.02, help="Delay between interpolation steps in seconds (default: 0.02)")
    parser.add_argument(
        "--wrist-scale",
        type=float,
        default=WRIST_STEP_SCALE,
        help="Wrist speed scale vs other joints (0.05..1.0, default: 0.35)",
    )
    parser.add_argument("--teleop-step", type=float, default=2.0, help="Degrees per key press in --teleop mode (default: 2.0)")
    parser.add_argument("--teleop-rate", type=float, default=0.03, help="Keyboard polling period in seconds for --teleop mode (default: 0.03)")

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="Run the built-in demo sequence")
    mode.add_argument("--teleop", action="store_true", help="Interactive keyboard control mode")
    mode.add_argument("--reset", action="store_true", help="Move arm to reset pose")
    mode.add_argument("--joint", choices=CHANNELS.keys(), help="Move one joint (requires --angle)")
    mode.add_argument("--pose", nargs="+", metavar="JOINT=ANGLE", help="Set multiple joints, e.g. --pose base=90 shoulder=120")

    parser.add_argument("--angle", type=float, help="Angle for --joint mode")

    args = parser.parse_args()

    if args.joint and args.angle is None:
        parser.error("--joint requires --angle")

    arm = RobotArm(i2c_address=args.address, wrist_step_scale=args.wrist_scale)
    try:
        if args.demo:
            run_demo(arm, step=args.step, step_delay=args.delay)
        elif args.teleop:
            run_teleop(arm, teleop_step=args.teleop_step, teleop_rate=args.teleop_rate)
        elif args.reset:
            arm.reset_pose()
        elif args.joint:
            arm.set_joint_angle(args.joint, args.angle)
        elif args.pose:
            pose = parse_pose_values(args.pose)
            arm.set_pose(pose, step=args.step, step_delay=args.delay)
        else:
            parser.error("No mode selected")
    finally:
        arm.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
