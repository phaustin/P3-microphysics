"""Write the binary copies of the P3 lookup tables as text again.

    tables_to_text.py BINARY_DIR TEXT_DIR

BINARY_DIR has the .bin files made by src/p3_save_tables.f90, whose layout is described in
src/microphy_p3.f90. The text files have the names and the format of the original tables, and
P3 can read them. They differ from the originals in two ways:

- P3 does not use the last two columns of tables 1 and 3, so the binary files do not have
  them. They are written as zeros here.
- Numbers too small for single precision are changed: below 1e-38 they lose digits, and
  below 1e-45 they become zero.

If the number of digits in the original format cannot represent the values exactly, a file is
written with nine digits, which always can.

The rain tables, which P3 calculates, have no original. They are written to p3_rainTables.txt,
one line for each entry of vn_table, vm_table and revap_table, with nine digits.
"""
import struct
import sys
from pathlib import Path

import numpy as np

HEADER = struct.Struct("<8s3i16s")
# dimensions in microphy_p3.f90
DENS, RIM, LIQ, SIZE, SIZE2, RAIN, Z, ZQ = 5, 4, 4, 50, 25, 30, 11, 80


def read_binary(path):
    """Return the header fields and the values of a binary table."""
    raw = Path(path).read_bytes()
    ident, bits, n, text_size, version = HEADER.unpack_from(raw)
    if ident != b"P3TABLE1" or bits != 32 or len(raw) != HEADER.size + 4 * n:
        sys.exit(f"{path} is not a binary P3 table in single precision")
    return version.decode().strip(), text_size, np.frombuffer(raw, "<f4", offset=HEADER.size)


def split(values, *shapes):
    """Cut the values into arrays with these Fortran shapes."""
    ends = np.cumsum([np.prod(shape) for shape in shapes])
    assert ends[-1] == values.size
    return [part.reshape(shape, order="F") for part, shape in zip(np.split(values, ends[:-1]), shapes)]


def fortran_e(values, digits, width):
    """Format like Fortran's Ew.d, which starts with "0.", as an array of bytes."""
    unique, where = np.unique(values.view("<u4"), return_inverse=True)
    text = []
    for x in unique.view("<f4").tolist():
        mantissa, exponent = f"{abs(x):.{digits - 1}e}".split("e")
        exponent = int(exponent) + 1 if x else 0
        sign = "-" if np.signbit(x) else ""
        text.append(f"{sign}0.{mantissa.replace('.', '')}E{exponent:+03d}".rjust(width))
    text = np.array(text, dtype="S")
    if (text.astype("f8").astype("<f4").view("<u4") != unique).any():
        return None
    return text[where].reshape(values.shape)


def integers(shape):
    """The 1-based indices of an array of this shape, one column for each dimension."""
    return np.indices(shape).reshape(len(shape), -1).T + 1


def fixed_width(columns, values, unused, digits):
    """Lines of I5 columns, then E15.5 values, then zeros for the unused columns."""
    text = fortran_e(values, digits, digits + 10)
    if text is None:
        return None
    zeros = np.full((len(values), unused), f"0.{'0' * digits}E+00".rjust(digits + 10).encode())
    numbers = np.array([f"{i:5d}" for i in range(columns.max() + 1)], dtype="S5")[columns]
    parts = [numbers, text, zeros, np.full((len(values), 1), b"\n")]
    return np.hstack([p.view("u1").reshape(len(values), p.shape[1] * p.itemsize) for p in map(np.ascontiguousarray, parts)])


def table_1(values, digits, z):
    """Blocks of SIZE lines for ice, each followed by SIZE x RAIN lines for collisions with rain."""
    outer = (*z, DENS, RIM, LIQ)
    n_ice, n_rain = (29, 3) if z else (19, 2)
    ice, rain = split(values, (*outer, SIZE, n_ice), (*outer, SIZE, RAIN, n_rain))
    ice = fixed_width(integers((*outer, SIZE)), ice.reshape(-1, n_ice), 2, digits)
    index = integers((*outer, SIZE, RAIN))
    # these lines have the ice and rain size indices, then the rime and liquid fractions
    first = len(z)
    index = index[:, [first + 3, first + 4, first + 1, first + 2]]
    rain = fixed_width(index, rain.reshape(-1, n_rain), 0, digits)
    if ice is None or rain is None:
        return None
    blocks = int(np.prod(outer))
    ice, rain = ice.reshape(blocks, -1), rain.reshape(blocks, -1)
    return np.hstack([ice, rain]).tobytes()


def table_2(values, digits):
    shape = (SIZE2, RIM, DENS, SIZE2, RIM, DENS)
    arrays = [a.reshape(-1) for a in split(values, *[shape] * 8)]
    text = fortran_e(np.column_stack(arrays), digits, 0)
    if text is None:
        return None
    return b"".join(b"%d\t%d\t%d\t%d\t%d\t%d\t" % tuple(index) + b"\t".join(row) + b"\n"
                    for index, row in zip(integers(shape).tolist(), text.tolist()))


def table_3(values, digits):
    shape = (ZQ, DENS, RIM, LIQ, SIZE)
    lines = fixed_width(integers(shape), split(values, (*shape, 2))[0].reshape(-1, 2), 2, digits)
    return None if lines is None else lines.tobytes()


def rain_tables(values, digits):
    arrays = [a.T.reshape(-1) for a in split(values, *[(300, 10)] * 3)]
    return fixed_width(integers((10, 300)), np.column_stack(arrays), 0, digits).tobytes()


# first line, its format, and digits in the original
TABLES = {
    "p3_lookupTable_1.dat-v6.9-2momI": (" LOOKUP_TABLE_1-version:  {}\n\n", lambda v, d: table_1(v, d, ()), 5),
    "p3_lookupTable_1.dat-v6.9-3momI": (" LOOKUP_TABLE_1-version:  {}\n\n", lambda v, d: table_1(v, d, (Z,)), 5),
    "p3_lookupTable_2.dat-v6.2": ("LOOKUP_TABLE_2_VERSION: {}\n\n", table_2, 6),
    "p3_lookupTable_3.dat-v1.4": (" LOOKUP_TABLE_3-version:  {}\n\n", table_3, 5),
    "p3_rainTables.dat": (" rain tables of P3 version {}\n   mu   Dm             vn             vm          revap\n", rain_tables, 9),
}


def convert(binary_dir, text_dir):
    """Write every table as text. Return the names of the files that needed nine digits."""
    binary_dir, text_dir = Path(binary_dir), Path(text_dir)
    text_dir.mkdir(parents=True, exist_ok=True)
    longer = []
    for name, (title, layout, digits) in TABLES.items():
        # not p3_rainTables.dat: next to the binary file, P3 would take it for the original
        target = text_dir / name.replace("Tables.dat", "Tables.txt")
        if target.exists():
            sys.exit(f"{target} already exists")
        version, _, values = read_binary(binary_dir / f"{name}.bin")
        body = layout(values, digits)
        if body is None:
            body = layout(values, 9)
            longer.append(name)
        target.write_bytes(title.format(version).encode() + body)
    return longer


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    for name in convert(*sys.argv[1:]):
        print(f"{name}: written with nine digits")
