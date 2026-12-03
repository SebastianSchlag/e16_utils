#!/usr/bin/env python3
"""
Listen to what the Leviasynth actually transmits, and report it against the
106 parameters the LEVIACC scene maps.

Two questions this answers, in order of how much work they save:

1. Does loading a patch emit CC for every parameter?  If so, no bridge is
   needed at all: wire Leviasynth MIDI Out -> E16 MIDI In, set Parameter
   TX = CC, and reloading the patch syncs every encoder ring by itself.

2. If not, what does the SysEx patch dump look like?  --save-sysex writes
   each dump to its own file, which is the raw material for decoding the
   format (dump a patch, change one parameter, dump again, diff).

Usage:

    python3 levia_monitor.py --list
    # set MIDI Parameters page 3 > Parameter TX = CC on the synth, then:
    python3 levia_monitor.py --port "Leviasynth" --seconds 20
    # now LOAD A DIFFERENT PATCH while it listens, and touch nothing else.
    # Turning knobs instead only proves TX = CC works, which is not the
    # question -- the question is whether a patch load transmits all 106.

    # or capture a dump: SysEx Data = Patch, then Send SysEx...
    python3 levia_monitor.py --port "Leviasynth" --seconds 30 \
        --save-sysex /tmp/patchA

Dependencies:  pip install mido python-rtmidi
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import mido

try:
    from gen_leviasynth_scene import PARAMS
except ImportError:                                   # run from anywhere
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gen_leviasynth_scene import PARAMS

CC_NAME = {cc: name for cc, _key, name, _abbr, _kind in PARAMS}


def list_ports() -> None:
    print("Inputs (pick the Leviasynth's output):")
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


def report(seen: Counter, unmapped: Counter, dumps: list[bytes]) -> None:
    print("\n" + "=" * 62)
    mapped = sorted(seen)
    print(f"CC messages:  {sum(seen.values())} total, "
          f"{len(mapped)} distinct mapped CCs of {len(CC_NAME)}")

    if mapped:
        missing = sorted(set(CC_NAME) - set(mapped))
        print("\n  seen:")
        for cc in mapped:
            print(f"    CC {cc:>3}  {CC_NAME[cc]:<10} x{seen[cc]}")
        if missing:
            print(f"\n  not seen ({len(missing)}): "
                  + ", ".join(str(c) for c in missing[:24])
                  + (" ..." if len(missing) > 24 else ""))
        else:
            print("\n  every mapped parameter was transmitted.")

    if unmapped:
        print(f"\n  CCs outside the scene's map: "
              + ", ".join(f"{cc}(x{n})" for cc, n in sorted(unmapped.items())))

    if dumps:
        print(f"\nSysEx: {len(dumps)} message(s)")
        for i, raw in enumerate(dumps, 1):
            head = " ".join(f"{b:02X}" for b in raw[:10])
            print(f"  #{i}  {len(raw)} bytes   {head} ...")

    print("\n" + "=" * 62)
    if len(mapped) == len(CC_NAME):
        print("All 106 parameters arrived. No bridge needed -- wire the synth's")
        print("MIDI Out straight to the E16's MIDI In and reload the patch.")
    elif mapped:
        print(f"{len(mapped)} of {len(CC_NAME)} parameters arrived. What that")
        print("means depends on what you did during the window:")
        print()
        print("  - Loaded a patch?  Then patch loads do NOT bulk-transmit, and")
        print("    syncing needs the SysEx dump decoded.")
        print("  - Only turned knobs?  Then this just confirms Parameter")
        print(f"    TX = CC works ({len(mapped)} knobs moved, {len(mapped)} CCs sent).")
        print("    The patch-load test still needs running -- re-run this and")
        print("    load a different patch without touching anything else.")
    elif dumps:
        print("No CC traffic, but SysEx arrived. Decoding the dump is the way")
        print("in: capture a second one with a single parameter changed, then")
        print("diff the two files to locate that parameter's byte.")
    elif unmapped:
        print("The link works -- traffic arrived -- but not one parameter CC.")
        print("If you loaded a patch, that settles it: patch loads do not")
        print("transmit parameters, so the SysEx dump is the only way to read")
        print("the current values. CC 123 is All Notes Off, which the synth")
        print("sends on patch change and from the [HOME] shortcut.")
    else:
        print("Nothing received at all. Check the cable, the port, and that")
        print("Parameter TX = CC on MIDI Parameters page 3.")


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--list", action="store_true",
                   help="List MIDI input ports and exit.")
    p.add_argument("--port", help="Leviasynth MIDI output port (substring).")
    p.add_argument("--seconds", type=float, default=20.0,
                   help="How long to listen (default 20).")
    p.add_argument("--save-sysex", type=Path,
                   help="Write each SysEx dump to PREFIX-1.syx, -2.syx, ...")
    p.add_argument("-q", "--quiet", action="store_true",
                   help="Summary only, no live log.")
    args = p.parse_args()

    if args.list:
        list_ports()
        return
    if not args.port:
        raise SystemExit("--port is required (or pass --list).")

    name = find_port(args.port, mido.get_input_names())
    print(f"listening on: {name}  for {args.seconds:g}s")
    print("(load a patch, move a knob, or send a SysEx dump now)\n")

    seen: Counter = Counter()
    unmapped: Counter = Counter()
    dumps: list[bytes] = []

    with mido.open_input(name) as port:
        deadline = time.monotonic() + args.seconds
        while time.monotonic() < deadline:
            msg = port.poll()
            if msg is None:
                time.sleep(0.002)
                continue
            if msg.type == "control_change":
                if msg.control in CC_NAME:
                    seen[msg.control] += 1
                    label = CC_NAME[msg.control]
                else:
                    unmapped[msg.control] += 1
                    label = "unmapped"
                if not args.quiet:
                    print(f"  CC {msg.control:>3} = {msg.value:>3}  "
                          f"ch{msg.channel + 1:<3} {label}")
            elif msg.type == "sysex":
                raw = bytes([0xF0]) + bytes(msg.data) + bytes([0xF7])
                dumps.append(raw)
                if not args.quiet:
                    print(f"  SysEx {len(raw)} bytes")
                if args.save_sysex:
                    out = args.save_sysex.with_name(
                        f"{args.save_sysex.name}-{len(dumps)}.syx")
                    out.write_bytes(raw)
                    print(f"    saved {out}")

    report(seen, unmapped, dumps)


if __name__ == "__main__":
    main()
