#!/usr/bin/python
# -*- coding: utf-8 -*-

# Hive Budy
# Copyright (c) 2008-2024 Hive Solutions Lda.
#
# This file is part of Hive Budy.
#
# Hive Budy is free software: you can redistribute it and/or modify
# it under the terms of the Apache License as published by the Apache
# Foundation, either version 2.0 of the License, or (at your option) any
# later version.
#
# Hive Budy is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# Apache License for more details.
#
# You should have received a copy of the Apache License along with
# Hive Budy. If not, see <http://www.apache.org/licenses/>.

__author__ = "João Magalhães <joamag@hive.pt>"
""" The author(s) of the module """

__copyright__ = "Copyright (c) 2008-2024 Hive Solutions Lda."
""" The copyright for the module """

__license__ = "Apache License, Version 2.0"
""" The license for the module """

import appier

CODE128 = (
    "212222",
    "222122",
    "222221",
    "121223",
    "121322",
    "131222",
    "122213",
    "122312",
    "132212",
    "221213",
    "221312",
    "231212",
    "112232",
    "122132",
    "122231",
    "113222",
    "123122",
    "123221",
    "223211",
    "221132",
    "221231",
    "213212",
    "223112",
    "312131",
    "311222",
    "321122",
    "321221",
    "312212",
    "322112",
    "322211",
    "212123",
    "212321",
    "232121",
    "111323",
    "131123",
    "131321",
    "112313",
    "132113",
    "132311",
    "211313",
    "231113",
    "231311",
    "112133",
    "112331",
    "132131",
    "113123",
    "113321",
    "133121",
    "313121",
    "211331",
    "231131",
    "213113",
    "213311",
    "213131",
    "311123",
    "311321",
    "331121",
    "312113",
    "312311",
    "332111",
    "314111",
    "221411",
    "431111",
    "111224",
    "111422",
    "121124",
    "121421",
    "141122",
    "141221",
    "112214",
    "112412",
    "122114",
    "122411",
    "142112",
    "142211",
    "241211",
    "221114",
    "413111",
    "241112",
    "134111",
    "111242",
    "121142",
    "121241",
    "114212",
    "124112",
    "124211",
    "411212",
    "421112",
    "421211",
    "212141",
    "214121",
    "412121",
    "111143",
    "111341",
    "131141",
    "114113",
    "114311",
    "411113",
    "411311",
    "113141",
    "114131",
    "311141",
    "411131",
    "211412",
    "211214",
    "211232",
)
""" The widths (in modules) of the bars and spaces of every
symbol of Code 128, by the value of the symbol, alternating
bars and spaces and starting with a bar """

CODE128_START_B = 104
""" The value of the symbol that starts a Code 128 barcode
in its code set B, the one of the printable ASCII characters """

CODE128_STOP = "2331112"
""" The widths (in modules) of the bars and spaces of the
stop symbol of Code 128, that ends every barcode """

UPCA_L = (
    "0001101",
    "0011001",
    "0010011",
    "0111101",
    "0100011",
    "0110001",
    "0101111",
    "0111011",
    "0110111",
    "0001011",
)
""" The modules of the digits of the left half of an UPC-A
barcode, by the digit, the ones of the right half being
their complement """

QUIET_ZONE = 10
""" The width (in modules) of the blank margin left at both
sides of a barcode, so that readers find where it starts """

DATAMATRIX_SIZES = (
    (10, 8, 3, 5),
    (12, 10, 5, 7),
    (14, 12, 8, 10),
    (16, 14, 12, 12),
    (18, 16, 18, 14),
    (20, 18, 22, 18),
    (22, 20, 30, 20),
    (24, 22, 36, 24),
    (26, 24, 44, 28),
    (32, 14, 62, 36),
    (36, 16, 86, 42),
    (40, 18, 114, 48),
    (44, 20, 144, 56),
    (48, 22, 174, 68),
)
""" The square symbols of Data Matrix (ECC 200) with a single
block of error correction, from the smallest to the largest,
as their size (in modules), the size of their data regions
and their number of data and error correction codewords """

DATAMATRIX_POLY = 301
""" The primitive polynomial (x^8 + x^5 + x^3 + x^2 + 1) of the
Galois field of the error correction of Data Matrix """

MATRIX_PIXELS = 4096
""" The largest width (or height) in pixels of an image of a 2D
code that is read, bounding the work and memory of its reading """

MATRIX_MODULES = (10, 177)
""" The smallest and the largest number of modules of a side of a
2D code that is read, the ones of the smallest Data Matrix codes
and of the largest QR codes (of version 40) """


def code128(value):
    """
    Encodes the provided value as a Code 128 barcode, in its
    code set B (that holds every printable ASCII character),
    returning the modules of the barcode (with its checksum).

    :type value: String
    :param value: The value to be encoded in the barcode, made
    of printable ASCII characters only.
    :rtype: String
    :return: The modules of the barcode, as a string with a one
    for every module of a bar and a zero for every module of a
    space, from left to right.
    """

    codes = [CODE128_START_B]
    for char in value:
        code = ord(char) - 32
        if code < 0 or code > 94:
            raise ValueError("Invalid character for Code 128: %r" % char)
        codes.append(code)
    checksum = sum([index * code for index, code in enumerate(codes)])
    checksum += CODE128_START_B
    codes.append(checksum % 103)
    patterns = [CODE128[code] for code in codes] + [CODE128_STOP]
    return "".join([_modules(pattern) for pattern in patterns])


def upca(value):
    """
    Encodes the provided 12 digit value as an UPC-A barcode,
    the last digit of the value being its check digit.

    :type value: String
    :param value: The 12 digits of the UPC-A barcode, with its
    check digit, that must be valid.
    :rtype: String
    :return: The modules of the barcode, as a string with a one
    for every module of a bar and a zero for every module of a
    space, from left to right.
    """

    if not is_upca(value):
        raise ValueError("Invalid UPC-A value: %r" % value)
    digits = [int(char) for char in value]
    left = "".join([UPCA_L[digit] for digit in digits[:6]])
    right = "".join([_complement(UPCA_L[digit]) for digit in digits[6:]])
    return "101" + left + "01010" + right + "101"


def is_upca(value):
    """
    Verifies if the provided value is a valid UPC-A code, made
    of 12 digits with the last one as their check digit.

    :type value: String
    :param value: The value to be verified as an UPC-A code.
    :rtype: bool
    :return: If the value is a valid UPC-A code.
    """

    if not value or not len(value) == 12:
        return False
    if not all([char in "0123456789" for char in value]):
        return False
    digits = [int(char) for char in value]
    total = sum(digits[0:11:2]) * 3 + sum(digits[1:11:2])
    return (10 - total % 10) % 10 == digits[11]


def datamatrix(value):
    """
    Encodes the provided value as a square Data Matrix (ECC 200)
    code, in its ASCII encodation (with the pairs of digits packed
    in a single codeword), using the smallest symbol that holds it.

    :type value: String
    :param value: The value to be encoded in the code, made of
    characters of the Latin-1 (ISO 8859-1) range only.
    :rtype: list
    :return: The modules of the code, as a list of its rows from
    top to bottom, each a string with a one for every dark module
    and a zero for every light one, from left to right.
    """

    codewords = _datamatrix_codewords(value)
    for size, region, data_size, error_size in DATAMATRIX_SIZES:
        if len(codewords) <= data_size:
            break
    else:
        raise ValueError("Value too long for Data Matrix: %r" % value)

    # fills the symbol with padding codewords (the first one as it is,
    # the others randomised by their position) and appends the error
    # correction codewords of the complete data
    count = len(codewords)
    for position in range(count + 1, data_size + 1):
        pad = 129 + (149 * position) % 253 + 1
        is_first = position == count + 1
        codewords.append(129 if is_first else pad if pad <= 254 else pad - 254)
    codewords += _reed_solomon(codewords, error_size)

    # places the codewords in the data regions and then draws the symbol,
    # each data region with its solid left and bottom edges and its dotted
    # top and right ones (the finder and alignment patterns)
    regions = size // (region + 2)
    matrix = _datamatrix_place(regions * region, codewords)
    block = region + 2
    rows = []
    for row in range(size):
        modules = []
        for col in range(size):
            y, x = row % block, col % block
            if y == block - 1 or x == 0:
                is_dark = True
            elif y == 0:
                is_dark = x % 2 == 0
            elif x == block - 1:
                is_dark = y % 2 == 1
            else:
                is_dark = matrix[(row // block) * region + y - 1][
                    (col // block) * region + x - 1
                ]
            modules.append("1" if is_dark else "0")
        rows.append("".join(modules))
    return rows


def to_svg(modules, height=50):
    """
    Converts the modules of a barcode into an SVG image of it,
    with a bar for every run of bar modules and the blank margin
    that the readers need around it.

    The image is drawn with a module per unit of its view box,
    being stretched to the size it's given in the page.

    :type modules: String
    :param modules: The modules of the barcode, as returned by
    the encoding functions.
    :type height: int
    :param height: The height of the barcode, in modules.
    :rtype: String
    :return: The SVG image of the barcode, to be inlined in a page.
    """

    width = len(modules) + QUIET_ZONE * 2
    rects = []
    start = None
    for index, module in enumerate(modules + "0"):
        if module == "1" and start == None:
            start = index
        elif module == "0" and not start == None:
            rects.append(
                '<rect x="%d" y="0" width="%d" height="%d" />'
                % (start + QUIET_ZONE, index - start, height)
            )
            start = None
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
        'preserveAspectRatio="none" shape-rendering="crispEdges">%s</svg>'
        % (width, height, "".join(rects))
    )


def to_png(modules, height=60, scale=2):
    """
    Converts the modules of a barcode into a PNG image of it, with
    the provided number of pixels per module and the blank margin
    that the readers need around it, to be printed as it is (eg:
    inline in a printing document, at the resolution of the printer).

    The image is an opaque RGBA one, as the printing documents draw
    their images through their alpha channel (as a mask).

    :type modules: String
    :param modules: The modules of the barcode, as returned by
    the encoding functions.
    :type height: int
    :param height: The height of the barcode, in pixels.
    :type scale: int
    :param scale: The width of each module, in pixels.
    :rtype: String
    :return: The binary contents of the PNG image of the barcode.
    """

    from PIL import Image, ImageDraw

    width = (len(modules) + QUIET_ZONE * 2) * scale
    image = Image.new("RGBA", (width, height), (255, 255, 255, 255))
    draw = ImageDraw.Draw(image)
    for index, module in enumerate(modules):
        if not module == "1":
            continue
        left = (index + QUIET_ZONE) * scale
        draw.rectangle((left, 0, left + scale - 1, height - 1), fill=(0, 0, 0, 255))
    buffer = appier.legacy.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def to_svg_matrix(rows):
    """
    Converts the modules of a 2D code (eg: Data Matrix) into an SVG
    image of it, with a rect for every run of dark modules of a row,
    with no blank margin around it (left to the layout).

    The image is drawn with a module per unit of its view box,
    being stretched to the size it's given in the page.

    :type rows: list
    :param rows: The modules of the code, as the rows returned by
    the encoding functions.
    :rtype: String
    :return: The SVG image of the code, to be inlined in a page.
    """

    rects = []
    for y, row in enumerate(rows):
        start = None
        for x, module in enumerate(row + "0"):
            if module == "1" and start == None:
                start = x
            elif module == "0" and not start == None:
                rects.append(
                    '<rect x="%d" y="%d" width="%d" height="1" />'
                    % (start, y, x - start)
                )
                start = None
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
        'shape-rendering="crispEdges">%s</svg>'
        % (len(rows[0]), len(rows), "".join(rects))
    )


def to_png_matrix(rows, scale=2):
    """
    Converts the modules of a 2D code (eg: Data Matrix) into a PNG
    image of it, with the provided number of pixels per module and
    with no blank margin around it (left to the layout), to be printed
    as it is (eg: inline in a printing document).

    The image is an opaque RGBA one, as the printing documents draw
    their images through their alpha channel (as a mask).

    :type rows: list
    :param rows: The modules of the code, as the rows returned by
    the encoding functions.
    :type scale: int
    :param scale: The width (and height) of each module, in pixels.
    :rtype: String
    :return: The binary contents of the PNG image of the code.
    """

    from PIL import Image, ImageDraw

    size = (len(rows[0]) * scale, len(rows) * scale)
    image = Image.new("RGBA", size, (255, 255, 255, 255))
    draw = ImageDraw.Draw(image)
    for y, row in enumerate(rows):
        for x, module in enumerate(row):
            if not module == "1":
                continue
            left, top = x * scale, y * scale
            draw.rectangle(
                (left, top, left + scale - 1, top + scale - 1), fill=(0, 0, 0, 255)
            )
    buffer = appier.legacy.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def from_png_matrix(data):
    """
    Reads the modules of a 2D code (eg: a QR code) from a PNG image
    of it with no blank margin around it, as Omni draws the QR codes
    of its documents, so that the code is drawn again at the size
    of the layout, with sharp modules.

    The size of a module is found as the greatest common divisor of
    the runs of a sample of the rows of the image, the modules being
    read at their centers, an image whose modules are not squares of
    whole pixels (of at least two), as one scaled or cropped, being
    refused, instead of its modules being read wrong, as well as an
    image smaller than any 2D code (eg: a blank one) or larger than any
    of them (that would take too long to read).

    :type data: String
    :param data: The binary contents of the PNG image of the code.
    :rtype: list
    :return: The modules of the code, as a list of its rows from
    top to bottom, as returned by the encoding functions.
    """

    from PIL import Image

    image = Image.open(appier.legacy.BytesIO(data))
    width, height = image.size
    if max(width, height) > MATRIX_PIXELS:
        raise ValueError("Image of 2D code too large")
    image = image.convert("L")
    pixels = image.load()

    size = 0
    for y in range(0, height, max(height // 64, 1)):
        start = 0
        for x in range(1, width + 1):
            if x < width and (pixels[x, y] < 128) == (pixels[x - 1, y] < 128):
                continue
            size = _gcd(size, x - start)
            start = x
    if size < 2 or width % size or height % size:
        raise ValueError("Invalid image of 2D code")
    smallest, largest = MATRIX_MODULES
    if min(width, height) // size < smallest or max(width, height) // size > largest:
        raise ValueError("Invalid size of 2D code")

    return [
        "".join(
            "1" if pixels[x + size // 2, y + size // 2] < 128 else "0"
            for x in range(0, width, size)
        )
        for y in range(0, height, size)
    ]


def _modules(pattern):
    modules = []
    for index, width in enumerate(pattern):
        modules.append(("1" if index % 2 == 0 else "0") * int(width))
    return "".join(modules)


def _complement(modules):
    return "".join(["0" if module == "1" else "1" for module in modules])


def _datamatrix_codewords(value):
    codewords = []
    index = 0
    while index < len(value):
        pair = value[index : index + 2]
        if len(pair) == 2 and all([char in "0123456789" for char in pair]):
            codewords.append(130 + int(pair))
            index += 2
            continue
        char = value[index]
        code = ord(char)
        if code > 255:
            raise ValueError("Invalid character for Data Matrix: %r" % char)
        if code > 127:
            codewords += [235, code - 127]
        else:
            codewords.append(code + 1)
        index += 1
    return codewords


def _datamatrix_place(size, codewords):
    # places the bits of the codewords in the data modules of the symbol
    # (without its finder and alignment patterns), in diagonal "utah" shaped
    # groups of eight, as specified by ISO/IEC 16022 (annex F), wrapping the
    # modules that fall outside the edges and filling the corners as so, the
    # square symbols using only the first two of its four corner patterns
    # (the other two being the ones of the rectangular symbols)
    matrix = [[None] * size for _index in range(size)]

    def module(row, col, index, bit):
        if row < 0:
            row += size
            col += 4 - ((size + 4) % 8)
        if col < 0:
            col += size
            row += 4 - ((size + 4) % 8)
        matrix[row][col] = (codewords[index] >> (8 - bit)) & 1 == 1

    def utah(row, col, index):
        positions = (
            (row - 2, col - 2),
            (row - 2, col - 1),
            (row - 1, col - 2),
            (row - 1, col - 1),
            (row - 1, col),
            (row, col - 2),
            (row, col - 1),
            (row, col),
        )
        for bit, (_row, _col) in enumerate(positions):
            module(_row, _col, index, bit + 1)

    def corner(positions, index):
        for bit, (_row, _col) in enumerate(positions):
            module(_row, _col, index, bit + 1)

    last = size - 1
    corners = (
        ((last, 0), (last, 1), (last, 2), (0, last - 1), (0, last))
        + ((1, last), (2, last), (3, last)),
        ((last - 2, 0), (last - 1, 0), (last, 0), (0, last - 3), (0, last - 2))
        + ((0, last - 1), (0, last), (1, last)),
    )

    index, row, col = 0, 4, 0
    while True:
        if row == size and col == 0:
            corner(corners[0], index)
            index += 1
        if row == size - 2 and col == 0 and size % 4:
            corner(corners[1], index)
            index += 1
        while True:
            if row < size and col >= 0 and matrix[row][col] == None:
                utah(row, col, index)
                index += 1
            row, col = row - 2, col + 2
            if row < 0 or col >= size:
                break
        row, col = row + 1, col + 3
        while True:
            if row >= 0 and col < size and matrix[row][col] == None:
                utah(row, col, index)
                index += 1
            row, col = row + 2, col - 2
            if row >= size or col < 0:
                break
        row, col = row + 3, col + 1
        if row >= size and col >= size:
            break

    # the bottom right corner left unfilled by some sizes is a fixed
    # pattern of two dark modules (in its diagonal) and two light ones
    if matrix[last][last] == None:
        matrix[last][last] = matrix[last - 1][last - 1] = True
        matrix[last][last - 1] = matrix[last - 1][last] = False
    return matrix


def _reed_solomon(codewords, size):
    # builds the tables of the exponents and logarithms of the elements of
    # the Galois field, used for its multiplications
    exp, log = [0] * 255, [0] * 256
    value = 1
    for index in range(255):
        exp[index] = value
        log[value] = index
        value <<= 1
        if value & 0x100:
            value ^= DATAMATRIX_POLY

    def multiply(first, second):
        if not first or not second:
            return 0
        return exp[(log[first] + log[second]) % 255]

    # builds the generator polynomial, as the product of (x - 2^i) for
    # i from 1 to the number of error correction codewords, with its
    # coefficients from the highest degree to the lowest
    generator = [1]
    for index in range(1, size + 1):
        generator = [
            (generator[_index] if _index < len(generator) else 0)
            ^ (multiply(generator[_index - 1], exp[index]) if _index else 0)
            for _index in range(len(generator) + 1)
        ]

    # the error correction codewords are the remainder of the division
    # of the data codewords (shifted by their number) by the generator
    remainder = [0] * size
    for codeword in codewords:
        factor = codeword ^ remainder[0]
        remainder = remainder[1:] + [0]
        for index in range(size):
            remainder[index] ^= multiply(generator[index + 1], factor)
    return remainder


def _gcd(first, second):
    while second:
        first, second = second, first % second
    return first
