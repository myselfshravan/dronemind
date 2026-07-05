#!/usr/bin/env python3
"""A pretty, self-contained terminal demo of a dronemind follow-mode session.

No dependencies, no drone. It renders the same kind of state the real pipeline
produces (tracked objects, follow command, telemetry, event log) as a live
dashboard, so you can screenshot it for the blog/readme.

    python3 scripts/demo.py          # animate until Ctrl-C (screenshot any frame)
    python3 scripts/demo.py --once   # print a single frame and exit

This is a visual demo, not a recording of a real flight.
"""

from __future__ import annotations

import math
import random
import re
import sys
import time

W = 63  # inner content width

# truecolor palette (matches the app's lavender theme)
LAV = (167, 139, 250)
CYAN = (94, 234, 212)
GREEN = (74, 222, 128)
AMBER = (251, 146, 60)
RED = (248, 113, 113)
DIM = (120, 120, 132)
WHITE = (235, 235, 240)

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def c(text, rgb, bold=False):
    r, g, b = rgb
    return f"\x1b[{'1;' if bold else ''}38;2;{r};{g};{b}m{text}\x1b[0m"


def vlen(s: str) -> int:
    return len(_ANSI.sub("", s))


def fit(s: str, w: int = W) -> str:
    pad = w - vlen(s)
    return s + " " * pad if pad > 0 else s


def top(title: str) -> str:
    left = f"─ {title} "
    fill = max(0, (W + 2) - vlen(left) - 1)
    return c("┌" + left + "─" * fill + "┐", LAV)


def bot() -> str:
    return c("└" + "─" * (W + 2) + "┘", LAV)


def row(content: str) -> str:
    return c("│ ", LAV) + fit(content) + c(" │", LAV)


def bar(frac: float, width: int, rgb) -> str:
    frac = max(0.0, min(1.0, frac))
    n = round(frac * width)
    return c("█" * n, rgb) + c("▁" * (width - n), DIM)


def signed_bar(val: float, limit: float, half: int, rgb) -> str:
    """Centered bar for a +/- value, total width 2*half+1."""
    n = round(min(1.0, abs(val) / limit) * half)
    if val >= 0:
        return c("·" * half + "▏", DIM) + c("█" * n, rgb) + c("·" * (half - n), DIM)
    return c("·" * (half - n), DIM) + c("█" * n, rgb) + c("▏" + "·" * half, DIM)


BANNER = [
    "    ╭╮                                  ╭╮",
    " ╭╮ │╰─╮╭─╮╭─╮╭─╮╭─╮╭╮╭─╮ ╭╮╭─╮ ╭╮╭─╮╭─╮│╰─╮",
    " ││ │╭╮││╭╯│╭╯│││││╭╯││││ │││││ ││││││╭╯│╭╮│",
    " ╰╯ ╰╯╰╯╰╯ ╰╯ ╰╯╰╯╰╯ ╰╯╰╯ ╰╯╰╯ ╰╯╰╯╰╯ ╰╯╰╯",
]

CLASSES = ["backpack", "chair", "bicycle", "dog", "bench"]


def frame(t: int, log: list[str]) -> str:
    dx = 0.32 * math.sin(t * 0.18)
    dy = 0.14 * math.sin(t * 0.11 + 1.0)
    fill_frac = 0.40 + 0.10 * math.sin(t * 0.07)
    dist_err = 0.45 - fill_frac
    yaw = 55 * dx
    fwd = 4.0 * dist_err
    vert = -1.2 * dy
    centered = abs(dx) < 0.08 and abs(dy) < 0.08 and abs(dist_err) < 0.08

    alt = 12.4 + 0.6 * math.sin(t * 0.05)
    spd = min(3.0, abs(fwd) + abs(yaw) * 0.01)
    hdg = int((208 + t * 2) % 360)
    batt = max(0, 82 - t // 12)
    fps = 19.0 + random.uniform(-0.6, 0.9)

    out = []
    for ln in BANNER:
        out.append("  " + c(ln, LAV, bold=True))
    out.append("  " + c("live co-pilot", DIM) + c("   ·   ", DIM) + c("follow mode", CYAN))
    out.append("")

    # header
    out.append(top("dronemind"))
    out.append(row(f"{c('●', GREEN)} source  {c('rtmp://…/live/mini3', WHITE)}   "
                   f"{c(f'{fps:4.1f}', CYAN)} fps   {c('1280x720', DIM)}"))
    stages = "  ".join(c("✓ " + s, GREEN) for s in
                       ["ingest", "yolo11", "world", "follow", "virtualstick"])
    out.append(row(f"stages   {stages}"))
    out.append(bot())
    out.append("")

    # tracked objects
    out.append(top("tracked objects"))
    out.append(row(c("  id     label        conf   box                 state", DIM)))
    out.append(row(
        c("▸#3".ljust(7), AMBER, True) + c("person".ljust(13), WHITE)
        + c("0.94", GREEN) + "   " + c("612,140 300x420".ljust(16), DIM)
        + " " + c("◎ LOCKED", AMBER, True)))
    random.seed(7)
    for i, name in enumerate(random.sample(CLASSES, 3)):
        conf = 0.55 + 0.2 * random.random()
        oid = 7 + i * 2
        box = f"{120 + i*90},{300 - i*40} {90 + i*20}x{120 + i*30}"
        out.append(row(
            c(f"#{oid}".rjust(4).ljust(7), DIM) + c(name.ljust(13), WHITE)
            + c(f"{conf:.2f}", GREEN) + "   " + c(box.ljust(16), DIM)))
    out.append(bot())
    out.append("")

    # telemetry + command in one box with an internal divider
    La = 28
    Lb = W - 3 - La
    tele = [
        f"alt   {c(f'{alt:5.1f} m', WHITE)}",
        f"spd   {c(f'{spd:4.1f} m/s', WHITE)}",
        f"hdg   {c(f'{hdg:3d}°', WHITE)}",
        f"batt  {bar(batt / 100, 9, GREEN if batt > 25 else RED)} {batt}%",
    ]
    cmd = [
        f"yaw  {signed_bar(yaw, 55, 5, CYAN)} {c(f'{yaw:+5.0f} deg/s', WHITE)}",
        f"fwd  {signed_bar(fwd, 3, 5, CYAN)} {c(f'{fwd:+4.1f} m/s', WHITE)}",
        f"vert {signed_bar(vert, 3, 5, CYAN)} {c(f'{vert:+4.1f} m/s', WHITE)}",
        (c("◎ holding, on target", GREEN) if centered else c("› correcting framing", AMBER)),
    ]
    out.append(top("telemetry   ·   follow command"))
    for a, b in zip(tele, cmd):
        out.append(row(fit(a, La) + c("│ ", DIM) + fit(b, Lb)))
    out.append(bot())
    out.append("")

    # event log
    out.append("  " + c("events", DIM))
    for line in log[-5:]:
        out.append("   " + line)

    out.append("")
    out.append("  " + c("safety", DIM) + "  " + c("✓ armed", GREEN) + "   "
               + c("✓ speed clamped 3.0 m/s", GREEN) + "   "
               + c("✓ geofence 50 m", GREEN) + "   " + c("↩ RTH ready", CYAN))
    return "\n".join(out)


def stamp(t: int) -> str:
    base = 19 * 3600 + 52 * 60 + 4 + t
    hh, mm, ss = (base // 3600) % 24, (base // 60) % 60, base % 60
    return c(f"{hh:02d}:{mm:02d}:{ss:02d}", DIM)


EVENTS = [
    ("locked onto person #3", GREEN),
    ("subject drifting left, panning to follow", AMBER),
    ("person #3 centered, holding", GREEN),
    ("closing distance, +0.9 m/s forward", CYAN),
    ("backpack entered frame", WHITE),
    ("person #3 re-centered", GREEN),
    ("holding steady on target", GREEN),
]


def main() -> None:
    once = "--once" in sys.argv or not sys.stdout.isatty()
    log: list[str] = []
    if once:
        for k in range(5):
            m, col = EVENTS[k]
            log.append(f"{stamp(k)}  {c(m, col)}")
        print(frame(6, log))
        return
    t = 0
    try:
        while True:
            if t % 3 == 0:
                msg, col = EVENTS[(t // 3) % len(EVENTS)]
                log.append(f"{stamp(t)}  {c(msg, col)}")
            sys.stdout.write("\x1b[H\x1b[2J" + frame(t, log) + "\n")
            sys.stdout.flush()
            time.sleep(0.4)
            t += 1
    except KeyboardInterrupt:
        sys.stdout.write("\x1b[0m\n")


if __name__ == "__main__":
    main()
