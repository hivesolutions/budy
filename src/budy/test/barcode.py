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

from budy import barcode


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
