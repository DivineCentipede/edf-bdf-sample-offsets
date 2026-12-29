"""Phanes Neurotechnology · Cortilume engineering note · mixed-rate seek test v1.0.

Python 3 standard library. No network use. With no arguments the script checks
the published files beside it. Use --write NEW_DIR to generate a fresh copy.
"""
import argparse
import csv
import io
from pathlib import Path

RECORDS, FAST, SLOW = 8, 256, 16
HEADER = 768


def field(value, width):
    raw = str(value).encode("ascii")
    if len(raw) > width:
        raise ValueError("Header field overflow")
    return raw.ljust(width, b" ")


def header(width):
    bdf = width == 3
    version = b"\xffBIOSEMI" if bdf else field("0", 8)
    fixed = [
        ("X X X Synthetic", 80), ("Startdate 01-JAN-2000 X X Synthetic", 80),
        ("01.01.00", 8), ("00.00.00", 8), (HEADER, 8),
        ("24BIT" if bdf else "", 44), (RECORDS, 8), (1, 8), (2, 4),
    ]
    limit = 1 << (width * 8 - 1)
    # Each header field spans both signals before the next field begins.
    signals = [
        (16, "Ramp", "Status"), (80, "", ""), (8, "uV", ""),
        (8, -limit, -limit), (8, limit - 1, limit - 1),
        (8, -limit, -limit), (8, limit - 1, limit - 1),
        (80, "", ""), (8, FAST, SLOW), (32, "", ""),
    ]
    block = version + b"".join(field(x, n) for x, n in fixed)
    block += b"".join(field(a, n) + field(b, n) for n, a, b in signals)
    if len(block) != HEADER:
        raise ValueError("Unexpected header length")
    return block


def fixture(width):
    # Write complete records sequentially, without using the seek formula.
    out = bytearray(header(width))
    step = 1 if width == 2 else 64
    ramp, trigger = -1024 * step, 10000
    for _ in range(RECORDS):
        for _ in range(FAST):
            out.extend(ramp.to_bytes(width, "little", signed=True))
            ramp += step
        for _ in range(SLOW):
            out.extend(trigger.to_bytes(width, "little", signed=True))
            trigger += 1
    return bytes(out)


def digital_at(blob, start, width):
    part = blob[start:start + width]
    if len(part) != width:
        raise ValueError("Incomplete sample")
    return int.from_bytes(part, "little", signed=True)


def examine(blob, width):
    for n in range(FAST * RECORDS):
        record, within = divmod(n, FAST)
        target = (n - 1024) * (1 if width == 2 else 64)
        offset = HEADER + width * (record * (FAST + SLOW) + within)
        flat = HEADER + width * n
        measured = digital_at(blob, offset, width)
        mistaken = digital_at(blob, flat, width)
        if measured != target or (mistaken == target) != (record == 0):
            raise ValueError(f"Unexpected result for sample {n}, width {width}")
        yield offset, target, flat, mistaken


def generate():
    files = {"ramp.edf": fixture(2), "ramp.bdf": fixture(3)}
    text = io.StringIO()
    table = csv.writer(text, lineterminator="\n")
    table.writerow(["sample", "record", "index_in_record"] +
                   [f"{fmt}_{name}" for fmt in ("edf", "bdf")
                    for name in ("byte", "expected", "flat_byte", "flat_value")])
    checked = [list(examine(blob, width))
               for width, blob in enumerate(files.values(), start=2)]
    for n, (edf, bdf) in enumerate(zip(*checked)):
        table.writerow([n, *divmod(n, FAST), *edf, *bdf])
    files["expected.csv"] = text.getvalue().encode("ascii")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, metavar="NEW_DIR",
                        help="Generate files in a new directory without replacing existing files.")
    args = parser.parse_args()
    files = generate()
    folder = args.write or Path(__file__).resolve().parent
    if args.write:
        folder.mkdir(exist_ok=False)
        for name, data in files.items():
            (folder / name).write_bytes(data)
    for name, expected in files.items():
        actual = (folder / name).read_bytes()
        if actual != expected:
            raise SystemExit(f"FAIL: {name} differs from the v1.0 fixture")
        print(f"{name} matches byte for byte ({len(actual)} bytes)")
    for width, name in [(2, "ramp.edf"), (3, "ramp.bdf")]:
        trials = list(examine((folder / name).read_bytes(), width))
        flat_ok = sum(a == b for _, a, _, b in trials)
        print(f"{name} | record-aware {len(trials)}/{len(trials)} | "
              f"flat {flat_ok}/{len(trials)} | flat mismatches {len(trials) - flat_ok}")


if __name__ == "__main__":
    main()
