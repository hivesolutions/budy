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

import unittest

import appier

from budy import barcode

try:
    from PIL import Image
except ImportError:
    Image = None


class BarcodeTest(unittest.TestCase):
    def test_code128(self):
        modules = barcode.code128("BD-1")

        # the barcode starts with the start symbol of the code set B, has
        # a symbol per character and the checksum one, and ends with the
        # stop symbol, of 11 modules each (13 for the stop symbol)
        self.assertEqual(
            modules,
            "11010010000"
            "10001011000"
            "10110001000"
            "10011011100"
            "10011100110"
            "10001100100"
            "1100011101011",
        )
        self.assertEqual(len(barcode.code128("TRFLJNS00357")), (12 + 3) * 11 + 2)

        # every symbol has the 11 modules of its widths
        for pattern in barcode.CODE128:
            self.assertEqual(sum(int(width) for width in pattern), 11)
        self.assertEqual(len(set(barcode.CODE128)), 106)

        # the printable ASCII characters are encoded, the others are not
        self.assertEqual(len(barcode.code128(" ~")), (2 + 3) * 11 + 2)
        self.assertRaises(ValueError, barcode.code128, "\x7f")
        self.assertRaises(ValueError, barcode.code128, "\n")
        self.assertRaises(ValueError, barcode.code128, "\xe7")

    def test_upca(self):
        modules = barcode.upca("036000291452")

        # the barcode has the guards around and between its halves, the
        # digits of the right half being the complement of the left ones
        self.assertEqual(
            modules,
            "101"
            "0001101"
            "0111101"
            "0101111"
            "0001101"
            "0001101"
            "0001101"
            "01010"
            "1101100"
            "1110100"
            "1100110"
            "1011100"
            "1001110"
            "1101100"
            "101",
        )
        self.assertEqual(len(modules), 95)

        self.assertRaises(ValueError, barcode.upca, "036000291453")
        self.assertRaises(ValueError, barcode.upca, "OJBMSL03G")

    def test_is_upca(self):
        self.assertEqual(barcode.is_upca("036000291452"), True)
        self.assertEqual(barcode.is_upca("012345678905"), True)
        self.assertEqual(barcode.is_upca("036000291453"), False)
        self.assertEqual(barcode.is_upca("03600029145"), False)
        self.assertEqual(barcode.is_upca("0360002914520"), False)
        self.assertEqual(barcode.is_upca("03600029145a"), False)
        self.assertEqual(barcode.is_upca(""), False)
        self.assertEqual(barcode.is_upca(None), False)

    def test_datamatrix(self):
        rows = barcode.datamatrix("123456")

        # the example of the standard (ISO/IEC 16022), the pairs of digits
        # packed in a single codeword each, filling the smallest symbol,
        # with its solid left and bottom edges and its dotted top and right
        # ones (the finder pattern)
        self.assertEqual(
            rows,
            [
                "1010101010",
                "1100101101",
                "1100000100",
                "1100011101",
                "1100001000",
                "1000001111",
                "1110110000",
                "1111011001",
                "1001110100",
                "1111111111",
            ],
        )

        # the unused data codewords are filled with padding ones, the first
        # one as it is and the others randomised by their position
        rows = barcode.datamatrix("036000291452")
        self.assertEqual(
            rows,
            [
                "10101010101010",
                "11001001100111",
                "11111011101100",
                "11100100111101",
                "10100001010000",
                "11110100001111",
                "10110000001110",
                "10010000010101",
                "10110010011000",
                "10110011110101",
                "11111010011010",
                "10111111011101",
                "10010110001000",
                "11111111111111",
            ],
        )

        # the error correction is the one of the standard also when its
        # division meets a null factor, as with these codewords
        self.assertEqual(
            barcode.datamatrix("BC"),
            [
                "1010101010",
                "1010011111",
                "1000111010",
                "1100010011",
                "1000110000",
                "1101000011",
                "1110111100",
                "1111000001",
                "1000000110",
                "1111111111",
            ],
        )

        # the symbol is the smallest one that holds the value, the larger
        # ones being split in data regions, each with its own edges (the
        # alignment patterns)
        self.assertEqual(len(barcode.datamatrix("")), 10)
        self.assertEqual(len(barcode.datamatrix("LDJ-27008")), 14)
        self.assertEqual(len(barcode.datamatrix("A" * 44)), 26)
        rows = barcode.datamatrix("A" * 45)
        self.assertEqual(len(rows), 32)
        self.assertEqual(set(len(row) for row in rows), set([32]))
        self.assertEqual(rows[15], "1" * 32)
        self.assertEqual(rows[16], "10" * 16)
        self.assertEqual("".join(row[15] for row in rows[:16]), "01" * 8)
        self.assertEqual("".join(row[16] for row in rows), "1" * 32)

        # the letters of Latin-1 are encoded (shifted, in two codewords),
        # the others and the values too long for a symbol are not
        self.assertEqual(
            len(barcode.datamatrix("A" + appier.legacy.unichr(0xE7) + "o")), 12
        )
        self.assertRaises(
            ValueError, barcode.datamatrix, "A" + appier.legacy.unichr(0x100)
        )
        self.assertRaises(ValueError, barcode.datamatrix, "A" * 175)
        self.assertEqual(len(barcode.datamatrix("A" * 174)), 48)

    def test_to_svg(self):
        svg = barcode.to_svg("1101", height=5)

        # every run of bars is a single rect, after the blank margin
        self.assertEqual(
            svg,
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 5" '
            'preserveAspectRatio="none" shape-rendering="crispEdges">'
            '<rect x="10" y="0" width="2" height="5" />'
            '<rect x="13" y="0" width="1" height="5" />'
            "</svg>",
        )

        # a Code 128 barcode has three bars per symbol (the start one, one
        # per character and the checksum one) and four in the stop symbol
        svg = barcode.to_svg(barcode.code128("BD-1"))
        self.assertEqual(svg.count("<rect "), 3 * 6 + 4)

    def test_to_png(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        modules = barcode.code128("BD-1")
        data = barcode.to_png(modules, height=40, scale=2)

        # the image is an opaque PNG (as the printing documents use its
        # alpha as the mask) with two pixels per module (and its blank
        # margin) of width, and the bars in black on white
        image = Image.open(appier.legacy.BytesIO(data))
        white, black = (255, 255, 255, 255), (0, 0, 0, 255)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.size, ((len(modules) + 20) * 2, 40))
        self.assertEqual(image.getpixel((0, 0)), white)
        self.assertEqual(image.getpixel((20, 20)), black)
        self.assertEqual(image.getpixel((21, 20)), black)
        self.assertEqual(image.getpixel((22, 20)), black)
        self.assertEqual(image.getpixel((24, 20)), white)

        # every column follows its module, bars and spaces alike
        columns = "".join(
            "1" if image.getpixel((20 + index * 2, 0)) == black else "0"
            for index in range(len(modules))
        )
        self.assertEqual(columns, modules)

    def test_to_svg_matrix(self):
        svg = barcode.to_svg_matrix(["110", "011"])

        # every run of dark modules of a row is a single rect, with no
        # blank margin around the code
        self.assertEqual(
            svg,
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3 2" '
            'shape-rendering="crispEdges">'
            '<rect x="0" y="0" width="2" height="1" />'
            '<rect x="1" y="1" width="2" height="1" />'
            "</svg>",
        )

        # the bottom edge of a Data Matrix code is a single rect
        svg = barcode.to_svg_matrix(barcode.datamatrix("LDJ-27008"))
        self.assertIn('viewBox="0 0 14 14"', svg)
        self.assertIn('<rect x="0" y="13" width="14" height="1" />', svg)

    def test_to_png_matrix(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        rows = barcode.datamatrix("LDJ-27008")
        data = barcode.to_png_matrix(rows, scale=4)

        # the image is an opaque PNG (as the printing documents use its
        # alpha as the mask) with four pixels per module, with no blank
        # margin, and the modules in black on white
        image = Image.open(appier.legacy.BytesIO(data))
        white, black = (255, 255, 255, 255), (0, 0, 0, 255)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.size, (56, 56))
        self.assertEqual(image.getpixel((0, 0)), black)
        self.assertEqual(image.getpixel((3, 3)), black)
        self.assertEqual(image.getpixel((4, 0)), white)
        self.assertEqual(image.getpixel((55, 55)), black)

        # every module is a square of pixels, dark and light alike
        modules = [
            "".join(
                "1" if image.getpixel((x * 4 + 2, y * 4 + 2)) == black else "0"
                for x in range(14)
            )
            for y in range(14)
        ]
        self.assertEqual(modules, rows)

    def test_from_png_matrix(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        # the modules are read back from the image of a code, whatever the
        # size of its modules (eg: the ten pixels of the QR codes of Omni)
        rows = barcode.datamatrix("LDJ-27008")
        self.assertEqual(barcode.from_png_matrix(barcode.to_png_matrix(rows)), rows)
        data = barcode.to_png_matrix(rows, scale=10)
        self.assertEqual(barcode.from_png_matrix(data), rows)

        # an image that is not of whole modules (eg: with a margin of
        # another size) is not read, as its modules would be wrong
        image = Image.open(appier.legacy.BytesIO(data))
        cropped = image.crop((0, 0, 137, 140))
        buffer = appier.legacy.BytesIO()
        cropped.save(buffer, "PNG")
        self.assertRaises(ValueError, barcode.from_png_matrix, buffer.getvalue())

        # the images larger than any 2D code, in pixels or in modules, are
        # not read (as their reading would take too long), nor the ones of
        # fewer modules than any (eg: a blank one), the largest QR code (of
        # 177 modules) and the smallest Data Matrix code being read
        buffer = appier.legacy.BytesIO()
        Image.new("L", (4100, 2), 255).save(buffer, "PNG")
        self.assertRaises(ValueError, barcode.from_png_matrix, buffer.getvalue())

        buffer = appier.legacy.BytesIO()
        Image.new("L", (100, 100), 255).save(buffer, "PNG")
        self.assertRaises(ValueError, barcode.from_png_matrix, buffer.getvalue())

        rows = barcode.datamatrix("1")
        self.assertEqual(barcode.from_png_matrix(barcode.to_png_matrix(rows)), rows)

        rows = ["10" * 89] * 178
        data = barcode.to_png_matrix(rows)
        self.assertRaises(ValueError, barcode.from_png_matrix, data)

        rows = ["10" * 88 + "1"] * 177
        self.assertEqual(barcode.from_png_matrix(barcode.to_png_matrix(rows)), rows)
