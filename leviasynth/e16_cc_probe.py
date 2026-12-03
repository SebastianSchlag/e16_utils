#!/usr/bin/env python3
"""
Test whether the OXI E16 updates its encoder rings from incoming MIDI CC.

The E16 manual documents inbound value tracking only for push destinations
("If connected devices or DAWs send bidirectional MIDI back when a button is
pressed, then the button will be toggled to show the new state", section 2.9).
It never says whether a turn destination does the same. That single fact
decides whether the E16 can be synced from the Leviasynth at all, so measure
it rather than assume it.

Run with the E16 showing the LEVIACC OSC1-4 page:

    python3 e16_cc_probe.py --list
    python3 e16_cc_probe.py --port "E16" --sweep

Watch the top-left encoder (O1Lv, CC 24). If its ring sweeps up and back,
inbound tracking works and a sync bridge is worth building. If it sits still,
the E16 only ever sends, and the stale-ring problem cannot be fixed from the
synth side.

Dependencies:  pip install mido python-rtmidi
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import mido

try:
    from gen_leviasynth_scene import PAGE_CHANNEL
except ImportError:                                   # run from anywhere
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gen_leviasynth_scene import PAGE_CHANNEL

PROBE_CC = 24                   # O1Lv, top-left encoder of the OSC1-4 page
PROBE_CHANNEL = PAGE_CHANNEL    # read from the generator, never restated


def list_ports() -> None:
    print("Outputs (pick the one the E16 listens on):")
    for name in mido.get_output_names():
        print(f"  {name}")
    print("\nInputs:")
    for name in mido.get_input_names():
        print(f"  {name}")


def find_port(fragment: str, available: list[str]) -> str:
    matches = [n for n in available if fragment.lower() in n.lower()]
    if not matches:
        raise SystemExit(f"No MIDI port matches {fragment!r}. "
                         f"Run with --list to see what is available.")
    if len(matches) > 1:
        raise SystemExit(f"Ambiguous port {fragment!r}: {matches}")
    return matches[0]


def sweep(port, channel: int, cc: int, hold: float) -> None:
    """Ramp 0 -> 127 -> 0 slowly enough to watch a ring follow it."""
    for value in list(range(0, 128, 4)) + list(range(127, -1, -4)):
        port.send(mido.Message("control_change", channel=channel,
                               control=cc, value=value))
        time.sleep(hold)


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--list", action="store_true",
                   help="List MIDI ports and exit.")
    p.add_argument("--port", help="E16 MIDI input port name (substring).")
    p.add_argument("--channel", type=int, default=PROBE_CHANNEL,
                   help=f"MIDI channel, 1-16 (default {PROBE_CHANNEL}).")
    p.add_argument("--cc", type=int, default=PROBE_CC,
                   help=f"CC number to move (default {PROBE_CC}, O1Lv).")
    p.add_argument("--value", type=int,
                   help="Send this single value instead of sweeping.")
    p.add_argument("--sweep", action="store_true",
                   help="Ramp the CC up and back down.")
    p.add_argument("--hold", type=float, default=0.03,
                   help="Seconds between steps while sweeping.")
    args = p.parse_args()

    if args.list:
        list_ports()
        return
    if not args.port:
        raise SystemExit("--port is required (or pass --list).")
    if not 1 <= args.channel <= 16:
        raise SystemExit("--channel must be 1-16.")
    if not 0 <= args.cc <= 127:
        raise SystemExit("--cc must be 0-127.")

    name = find_port(args.port, mido.get_output_names())
    channel_idx = args.channel - 1
    print(f"port:    {name}")
    print(f"sending: CC {args.cc} on channel {args.channel}")

    with mido.open_output(name) as port:
        if args.value is not None:
            if not 0 <= args.value <= 127:
                raise SystemExit("--value must be 0-127.")
            port.send(mido.Message("control_change", channel=channel_idx,
                                   control=args.cc, value=args.value))
            print(f"  sent value {args.value}")
        else:
            print("  sweeping 0 -> 127 -> 0, watch the encoder ring...")
            sweep(port, channel_idx, args.cc, args.hold)
            print("  done")

    print("\nRing followed the sweep?  inbound tracking works -- a sync "
          "bridge from the Leviasynth is worth building.")
    print("Ring never moved?         the E16 only sends; the rings cannot be "
          "synced from the synth.")


if __name__ == "__main__":
    main()
