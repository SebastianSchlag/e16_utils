#!/usr/bin/env python3
"""
Compare Leviasynth SysEx patch dumps to locate a parameter's bytes.

The Leviasynth's patch dump format is not documented anywhere, so it has to
be mapped by experiment: dump a patch, change exactly one parameter, dump it
again, and see which bytes moved. Point this at two or more .syx files and it
reports the structure and every difference.

    python3 syx_diff.py patchA-1.syx patchB-1.syx

With more than two files it shows each byte that differs anywhere, with that
byte's value in every file side by side -- useful when you capture one dump
per value of the same parameter (0, 32, 64, 96, 128) and want to see which
offset tracks it linearly.

    python3 syx_diff.py reso-*.syx --values 0 32 64 96 128

Dependencies: none.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def load(path: Path) -> bytes:
    raw = path.read_bytes()
    if not raw.startswith(b"\xf0"):
        raise SystemExit(f"{path}: does not start with F0, not a SysEx dump.")
    if not raw.endswith(b"\xf7"):
        raise SystemExit(f"{path}: does not end with F7, truncated capture?")
    return raw


def describe(paths: list[Path], dumps: list[bytes]) -> None:
    print("files")
    for path, raw in zip(paths, dumps):
        print(f"  {path.name:<28} {len(raw):>6} bytes")
    sizes = {len(d) for d in dumps}
    if len(sizes) > 1:
        print("\n  Sizes differ. A patch dump should be a fixed length, so "
              "these\n  may not all be the same kind of message.")

    head = dumps[0][:12]
    print(f"\nheader  {' '.join(f'{b:02X}' for b in head)}")
    print("  F0 then the manufacturer ID: one byte, or three starting with 00.")
    if dumps[0][1] == 0x00:
        mid = dumps[0][1:4]
        print(f"  manufacturer ID (3-byte): "
              f"{' '.join(f'{b:02X}' for b in mid)}")
    else:
        print(f"  manufacturer ID (1-byte): {dumps[0][1]:02X}")

    body = dumps[0][1:-1]
    if any(b > 0x7F for b in body):
        hi = sum(1 for b in body if b > 0x7F)
        print(f"\n  WARNING: {hi} body bytes exceed 0x7F. SysEx data must be "
              f"7-bit,\n  so this capture is probably corrupt.")
    else:
        print("\n  All body bytes are 7-bit, as SysEx requires. Values above "
              "127\n  are therefore split across bytes somehow -- watch for "
              "pairs that\n  move together.")


def diff(paths: list[Path], dumps: list[bytes],
         values: list[str] | None) -> None:
    n = min(len(d) for d in dumps)
    changed = [i for i in range(n)
               if len({d[i] for d in dumps}) > 1]

    print(f"\n{len(changed)} of {n} byte positions differ")
    if not changed:
        print("  Nothing moved. Either the parameter was not actually changed,"
              "\n  or it is not carried in this message.")
        return

    label = values or [p.stem for p in paths]
    width = max(len(str(x)) for x in label)
    print(f"\n  offset   " + "  ".join(f"{str(x):>{width}}" for x in label))
    print("  " + "-" * (8 + (width + 2) * len(dumps)))
    for i in changed:
        cells = "  ".join(f"{d[i]:>{width}}" for d in dumps)
        print(f"  {i:>6}   {cells}")

    HEADER = 12   # F0 + manufacturer + model/command/counter fields
    body_changed = [i for i in changed if i >= HEADER]

    if not body_changed:
        print(f"\n  Every difference is inside the first {HEADER} bytes, so "
              f"this is\n  header housekeeping -- a message counter, a "
              f"sequence index --\n  and NOT the parameter. The patch bodies "
              f"are identical, meaning\n  the dump did not capture the change "
              f"you made.")
    elif len(body_changed) <= 4:
        print("\n  Few enough body bytes moved that these are very likely the"
              "\n  parameter itself. If two adjacent offsets move together, "
              "it is\n  probably a 7-bit pair holding a value above 127.")
    else:
        print("\n  Many body bytes moved. Something else changed too -- a "
              "checksum,\n  a patch name, an edit counter -- or more than one "
              "parameter was\n  touched between dumps.")


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", type=Path, nargs="+", help="Two or more .syx files.")
    p.add_argument("--values", nargs="+",
                   help="Label each file with the parameter value it holds.")
    args = p.parse_args()

    if len(args.files) < 2:
        raise SystemExit("Give at least two .syx files to compare.")
    if args.values and len(args.values) != len(args.files):
        raise SystemExit(f"--values has {len(args.values)} labels for "
                         f"{len(args.files)} files.")
    for f in args.files:
        if not f.is_file():
            raise SystemExit(f"No such file: {f}")

    dumps = [load(f) for f in args.files]
    describe(args.files, dumps)
    diff(args.files, dumps, args.values)


if __name__ == "__main__":
    main()
