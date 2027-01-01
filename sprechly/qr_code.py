"""A small QR code encoder (ISO/IEC 18004): byte mode, error correction level M, versions 1 to 6."""

# Version: data and error correction codewords of one block, and the number of blocks.
_BLOCKS = {1: (16, 10, 1), 2: (28, 16, 1), 3: (44, 26, 1), 4: (32, 18, 2), 5: (43, 24, 2), 6: (27, 16, 4)}
_MASKS = (
    lambda row, column: (row + column) % 2 == 0,
    lambda row, column: row % 2 == 0,
    lambda row, column: column % 3 == 0,
    lambda row, column: (row + column) % 3 == 0,
    lambda row, column: (row // 2 + column // 3) % 2 == 0,
    lambda row, column: row * column % 2 + row * column % 3 == 0,
    lambda row, column: (row * column % 2 + row * column % 3) % 2 == 0,
    lambda row, column: ((row + column) % 2 + row * column % 3) % 2 == 0,
)
_FINDER_LIKE = ((1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0), (0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1))

_EXP = [1]
while len(_EXP) < 255:
    _EXP.append(_EXP[-1] << 1 ^ (0x11D if _EXP[-1] & 0x80 else 0))
_LOG = {value: power for power, value in enumerate(_EXP)}


def _times(a, b):
    return _EXP[(_LOG[a] + _LOG[b]) % 255] if a and b else 0


def error_correction(data, count):
    """The Reed-Solomon codewords that belong to one block of data codewords."""
    generator = [1]
    for power in range(count):
        generator = [a ^ _times(b, _EXP[power]) for a, b in zip([*generator, 0], [0, *generator])]
    remainder = [*data, *[0] * count]
    for start in range(len(data)):
        factor = remainder[start]
        for offset, coefficient in enumerate(generator):
            remainder[start + offset] ^= _times(coefficient, factor)
    return remainder[-count:]


def format_bits(mask):
    """The 15 bits that tell a reader the level (M is 00) and the mask."""
    remainder = mask << 10
    for shift in range(4, -1, -1):
        if remainder >> shift + 10 & 1:
            remainder ^= 0b10100110111 << shift
    return (mask << 10 | remainder) ^ 0b101010000010010


def _codewords(data, version):
    size, correction, count = _BLOCKS[version]
    capacity = size * count * 8
    bits = f"0100{len(data):08b}" + "".join(f"{byte:08b}" for byte in data)
    bits += "0" * min(4, capacity - len(bits))
    bits += "0" * (-len(bits) % 8)
    bits += "1110110000010001" * capacity
    words = [int(bits[start:start + 8], 2) for start in range(0, capacity, 8)]
    blocks = [words[start:start + size] for start in range(0, len(words), size)]
    corrections = [error_correction(block, correction) for block in blocks]
    return [word for part in (blocks, corrections) for column in zip(*part) for word in column]


def _set_format(modules, mask):
    size = len(modules)
    for index in range(15):
        dark = format_bits(mask) >> index & 1
        # Around the top left square, then split between the other two.
        if index < 8:
            modules[index + (index > 5)][8] = modules[8][size - 1 - index] = dark
        else:
            modules[8][15 - index - (index > 8)] = modules[size - 15 + index][8] = dark


def _empty_code(version):
    """The fixed patterns; None marks the modules that are left for data."""
    size = 17 + 4 * version
    modules = [[None] * size for _ in range(size)]

    def draw_square(center_row, center_column, radius, light):
        for row in range(max(0, center_row - radius), min(size, center_row + radius + 1)):
            for column in range(max(0, center_column - radius), min(size, center_column + radius + 1)):
                modules[row][column] = int(max(abs(row - center_row), abs(column - center_column)) not in light)

    for row, column in ((3, 3), (3, size - 4), (size - 4, 3)):
        draw_square(row, column, 4, (2, 4))
    if version > 1:
        draw_square(size - 7, size - 7, 2, (1,))
    for index in range(8, size - 8):
        modules[6][index] = modules[index][6] = int(index % 2 == 0)
    modules[size - 8][8] = 1
    _set_format(modules, 0)
    return modules


def _data_places(modules):
    size = len(modules)
    rows = range(size - 1, -1, -1)
    for right in (*range(size - 1, 6, -2), 5, 3, 1):
        for row in rows:
            for column in (right, right - 1):
                if modules[row][column] is None:
                    yield row, column
        rows = rows[::-1]


def _penalty(modules):
    size = len(modules)
    total = 0
    for line in (*modules, *zip(*modules)):
        run = 0
        for index, dark in enumerate(line):
            run = run + 1 if index and dark == line[index - 1] else 1
            total += 3 if run == 5 else run > 5
        total += 40 * sum(tuple(line[start:start + 11]) in _FINDER_LIKE for start in range(size - 10))
    for upper, lower in zip(modules, modules[1:]):
        for column in range(size - 1):
            total += 3 * (upper[column] == upper[column + 1] == lower[column] == lower[column + 1])
    return total + 10 * int(abs(sum(map(sum, modules)) * 20 / size**2 - 10))


def qr_modules(text, mask=None):
    """Rows of 1 (dark) and 0 (light), without the light border a reader needs around them."""
    data = text.encode("ascii")
    version = next((number for number, (size, _, count) in _BLOCKS.items() if len(data) + 2 <= size * count), None)
    if version is None:
        raise ValueError("The text is too long for this QR code.")
    empty = _empty_code(version)
    places = list(_data_places(empty))
    bits = "".join(f"{word:08b}" for word in _codewords(data, version)).ljust(len(places), "0")

    def masked(number):
        modules = [list(row) for row in empty]
        for (row, column), bit in zip(places, bits):
            modules[row][column] = int(bit) ^ _MASKS[number](row, column)
        _set_format(modules, number)
        return modules

    return masked(mask) if mask is not None else min(map(masked, range(8)), key=_penalty)


def qr_path(modules):
    """The dark modules as the `d` of one SVG path, with a module as the unit."""
    path = []
    for row, line in enumerate(modules):
        column = 0
        while column < len(line):
            end = column
            while end < len(line) and line[end]:
                end += 1
            if end > column:
                path.append(f"M{column} {row}h{end - column}v1h{column - end}z")
            column = end + 1
    return "".join(path)
