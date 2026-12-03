#!/usr/bin/env python3
"""
Does inbound CC update the E16's STORED value, or only its LED ring?

e16_cc_probe.py showed that sending a CC moves the ring. That is not the
same thing as updating the value the encoder sends next. If inbound CC is
display-only, then syncing the E16 from the synth is purely cosmetic --
turning a knob would still jump from zero -- and a SysEx sync bridge would
be pointless before it was ever written. So measure it.

    python3 e16_value_test.py --port "OXI E16" --cc 56 --seed 100

Seeds CC 56 (D Reso) to 100, then listens. Turn that encoder ONE CLICK
clockwise when prompted.

    first value ~101  -> stored value tracks inbound CC. Sync works, and a
                         bridge that replays a patch would fix the jumping.
    first value ~1    -> inbound CC only paints the ring. The E16 cannot be
                         synced in any useful way, and a bridge is wasted
                         effort.

Dependencies:  pip install mido python-rtmidi
"""

from __future__ import annotations

import argparse
import time

import mido

try:
    from gen_leviasynth_scene import PAGE_CHANNEL
except ImportError:                                   # run from anywhere
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gen_leviasynth_scene import PAGE_CHANNEL


def ports(fragment: str, names: list[str]) -> list[str]:
    hits = [n for n in names if fragment.lower() in n.lower()]
    if not hits:
        raise SystemExit(f"No MIDI port matches {fragment!r}.")
    return hits


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--list", action="store_true", help="List ports and exit.")
    p.add_argument("--port", help="E16 port name fragment, e.g. 'OXI E16'.")
    p.add_argument("--send-port", help="Override the port to seed on.")
    p.add_argument("--cc", type=int, default=56, help="CC to test (default 56).")
    p.add_argument("--seed", type=int, default=100,
                   help="Value to seed the encoder with (default 100).")
    p.add_argument("--channel", type=int, default=PAGE_CHANNEL,
                   help=f"1-16, default {PAGE_CHANNEL}. MUST match the "
                        f"scene's page channel: seeding on the wrong channel "
                        f"invalidates the result.")
    p.add_argument("--seconds", type=float, default=25.0,
                   help="How long to wait for your knob turn.")
    args = p.parse_args()

    if args.list:
        print("Inputs:")
        for n in mido.get_input_names():
            print(f"  {n}")
        print("Outputs:")
        for n in mido.get_output_names():
            print(f"  {n}")
        return
    if not args.port:
        raise SystemExit("--port is required (or pass --list).")
    if not 0 <= args.seed <= 127:
        raise SystemExit("--seed must be 0-127.")

    ch = args.channel - 1
    send_name = ports(args.send_port or args.port, mido.get_output_names())[0]
    listen_names = ports(args.port, mido.get_input_names())

    print(f"seeding  CC {args.cc} = {args.seed} on {send_name} (ch {args.channel})")
    with mido.open_output(send_name) as out:
        out.send(mido.Message("control_change", channel=ch,
                              control=args.cc, value=args.seed))
    time.sleep(0.3)

    print(f"listening on: {', '.join(listen_names)}")
    print(f"\n>>> Now turn the CC {args.cc} encoder ONE CLICK clockwise.\n")

    inputs = [mido.open_input(n) for n in listen_names]
    received: list[int] = []
    try:
        deadline = time.monotonic() + args.seconds
        while time.monotonic() < deadline:
            for port in inputs:
                msg = port.poll()
                while msg is not None:
                    if (msg.type == "control_change"
                            and msg.control == args.cc):
                        received.append(msg.value)
                        print(f"  E16 sent CC {args.cc} = {msg.value}")
                        if len(received) >= 6:
                            deadline = 0
                    msg = port.poll()
            time.sleep(0.002)
    finally:
        for port in inputs:
            port.close()

    print("\n" + "=" * 58)
    if not received:
        print("Nothing received. The E16 may transmit on a different port than")
        print("it listens on -- try --port with each 'OXI E16 Port N' in turn.")
        return
    first = received[0]
    print(f"first value after the turn: {first} (seeded {args.seed})")
    if abs(first - args.seed) <= 4:
        print("\nStored value TRACKS inbound CC. Syncing the E16 from the synth")
        print("works, so a bridge that replays a patch would fix the jumping.")
    elif first <= 4:
        print("\nStored value IGNORES inbound CC -- the ring moved but the")
        print("encoder still counts from zero. The E16 cannot be usefully")
        print("synced, and a SysEx bridge would not help.")
    else:
        print("\nInconclusive: neither near the seed nor near zero. Re-run and")
        print("turn exactly one click.")


if __name__ == "__main__":
    main()
