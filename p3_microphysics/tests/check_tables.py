"""Check the binary copies of the lookup tables by a round trip through text.

    check_tables.py SAVE_TABLES DATA_DIR

1. Write the binary tables as text (tables_to_text.py) and compare that with the original
   text tables. The only differences allowed are in the columns that P3 does not use, and
   in numbers too small for single precision.
2. Have P3 read that text and make binary tables of it (SAVE_TABLES, built from
   src/p3_save_tables.f90). They must be identical to the first ones, byte for byte.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tables_to_text import TABLES, convert

SMALLEST = 1.17549435e-38  # smaller numbers do not have all their digits in single precision
UNUSED = {25: 2, 36: 2, 9: 2}  # number of columns of a line: how many at its end P3 does not use


def compare(new, original):
    """Return a list of unexpected differences, and the number of allowed ones."""
    new, original = new.read_bytes().split(b"\n"), original.read_bytes().replace(b"\r\n", b"\n").split(b"\n")
    if len(new) != len(original):
        return [f"{len(new)} lines instead of {len(original)}"], 0
    problems, small = [], 0
    for number, (a, b) in enumerate(zip(new, original), 1):
        if a == b:
            continue
        a, b = a.split(), b.split()
        used = len(b) - UNUSED.get(len(b), 0)
        if len(a) != len(b):
            problems.append(f"line {number}: {len(a)} columns instead of {len(b)}")
            continue
        for column, (x, y) in enumerate(zip(a[:used], b[:used]), 1):
            if x != y:
                if abs(float(y)) < SMALLEST and abs(float(x) - float(y)) < 1e-44:
                    small += 1
                else:
                    problems.append(f"line {number}, column {column}: {x.decode()} instead of {y.decode()}")
    return problems, small


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    save_tables, tables = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() / "lookup_tables"
    failed = False
    with tempfile.TemporaryDirectory() as tmp:
        longer = convert(tables, tmp)
        for name in TABLES:
            if not (tables / name).exists():  # the rain tables
                continue
            if name in longer:
                print(f"{name}: the binary values do not have the original's number of digits")
                failed = True
                continue
            problems, small = compare(Path(tmp, name), tables / name)
            print(f"{name}: text {'differs' if problems else 'matches the original'}"
                  f" ({small} numbers too small for single precision)")
            for problem in problems[:5]:
                print(f"  {problem}")
            failed |= bool(problems)

        runs = [subprocess.Popen([save_tables, tmp, moments], stdout=subprocess.DEVNULL) for moments in ("2mom", "3mom")]
        if any([run.wait() for run in runs]):
            sys.exit("p3_save_tables failed")
        for name in TABLES:
            same = Path(tmp, f"{name}.bin").read_bytes() == (tables / f"{name}.bin").read_bytes()
            print(f"{name}.bin: {'identical' if same else 'DIFFERENT'} after the round trip")
            failed |= not same
    print("FAILED" if failed else "passed")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
