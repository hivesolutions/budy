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


def _modules(pattern):
    modules = []
    for index, width in enumerate(pattern):
        modules.append(("1" if index % 2 == 0 else "0") * int(width))
    return "".join(modules)


def _complement(modules):
    return "".join(["0" if module == "1" else "1" for module in modules])
