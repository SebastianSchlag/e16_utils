#!/usr/bin/env python3
"""
Does the Leviasynth accept RELATIVE CC?

If it does, the stale-value problem disappears completely. The E16 can set a
destination to CC Rel1 or Rel2 (manual section 2.9), which sends "nudge up"
and "nudge down" instead of an absolute value. The synth would then move its
parameter from wherever it already is, so no sync, no bridge, and no jump to
zero -- ever.

The Leviasynth manual only ever says Parameter Rx can be Off, NRPN or CC, and
never mentions relative or endless CC input, so this probably fails. It costs
a minute to rule out, against days of decoding SysEx.

    python3 levia_relative_test.py --port "Leviasynth DR" --cc 56

Watch the synth's Digital Filter Resonance while it runs. First set that
parameter to something middling, around 60, by hand.

    climbs in small steps   -> relative CC works. Set the E16 encoders to
                               CC Rel1 and the whole problem is solved.
    jumps to 1 and sits     -> absolute only, as expected. Relative is out.

Dependencies:  pip install mido python-rtmidi
"""

from __future__ import annotations

import argparse
import time

import mido

REL1_UP = 1      # CC Rel1: 1 increments, 127 decrements
REL2_UP = 63     # CC Rel2: 63 increments, 65 decrements


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--list", action="store_true", help="List ports and exit.")
    p.add_argument("--port", help="Leviasynth MIDI input port (substring).")
    p.add_argument("--cc", type=int, default=56,
                   help="CC to nudge (default 56, Digital Filter Resonance).")
    p.add_argument("--channel", type=int, default=1, help="1-16, default 1.")
    p.add_argument("--steps", type=int, default=20, help="Nudges to send.")
    p.add_argument("--mode", choices=("rel1", "rel2", "both"), default="both")
    args = p.parse_args()

    if args.list:
        for n in mido.get_output_names():
            print(f"  {n}")
        return
    if not args.port:
        raise SystemExit("--port is required (or pass --list).")

    matches = [n for n in mido.get_output_names()
               if args.port.lower() in n.lower()]
    if not matches:
        raise SystemExit(f"No MIDI port matches {args.port!r}.")
    name, ch = matches[0], args.channel - 1

    modes = [("Rel1", REL1_UP)] if args.mode == "rel1" else \
            [("Rel2", REL2_UP)] if args.mode == "rel2" else \
            [("Rel1", REL1_UP), ("Rel2", REL2_UP)]

    print(f"port: {name}   CC {args.cc}   channel {args.channel}")
    print("Set the parameter to roughly 60 on the synth first, then watch it.\n")

    with mido.open_output(name) as out:
        for label, value in modes:
            input(f"  [enter] to send {args.steps} x {label} increments "
                  f"(CC {args.cc} = {value}) ...")
            for _ in range(args.steps):
                out.send(mido.Message("control_change", channel=ch,
                                      control=args.cc, value=value))
                time.sleep(0.05)
            print(f"    sent. Did the value climb by ~{args.steps}, "
                  f"or jump to {value}?\n")

    print("=" * 58)
    print("Climbed in small steps -> relative CC works. Switch the encoders")
    print("  to CC Rel1 (or Rel2) and the stale-value problem is gone.")
    print("Jumped to the sent value -> absolute only. Relative is ruled out,")
    print("  and a SysEx sync bridge is the remaining option.")


if __name__ == "__main__":
    main()
