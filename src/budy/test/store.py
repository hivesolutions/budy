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

import logging
import unittest

import appier

import budy


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_omni_id(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        self.assertEqual(store.omni_id, None)

        # the Omni store is set in the meta of the store, as a number or
        # as the text of one (eg: as typed in the admin)
        store.meta = dict(omni_id="57825730")
        store.save()

        self.assertEqual(budy.Store.get(id=store.id).omni_id, 57825730)

        store.meta = dict(omni_id=57825730, seeplus_id="S1")
        store.save()

        self.assertEqual(budy.Store.get(id=store.id).omni_id, 57825730)

        store.meta = dict(omni_id="")
        self.assertEqual(store.omni_id, None)

    def test_print_node(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        self.assertEqual(store.print_node, None)
        self.assertEqual(store.print_printer, None)

        # the Colony Print node (and printer) of the tags of the store are
        # set in its meta, the default printer of the node being used when
        # no printer is set (or an empty one)
        store.meta = dict(print_node="node-1", print_printer="")
        store.save()

        store = budy.Store.get(id=store.id)
        self.assertEqual(store.print_node, "node-1")
        self.assertEqual(store.print_printer, None)

        store.meta = dict(print_node="node-1", print_printer="Zebra ZD421")
        self.assertEqual(store.print_printer, "Zebra ZD421")

    def test_code(self):
        store = budy.Store(name="09-NorteShopping", currency_code="EUR")
        store.save()

        self.assertEqual(store.code, None)

        # the code of the store is set in its meta, an empty one being the
        # same as none
        store.meta = dict(code="NSH")
        store.save()

        self.assertEqual(budy.Store.get(id=store.id).code, "NSH")

        store.meta = dict(code="")
        self.assertEqual(store.code, None)

    def test_number(self):
        # the number is the start of the name, whatever separates it from
        # the rest of the name (if anything)
        for name, number in (
            ("09-NorteShopping", "09"),
            ("09 - NorteShopping", "09"),
            ("12 Colombo", "12"),
            ("7. Porto", "7"),
            ("09", "09"),
        ):
            store = budy.Store(name=name, currency_code="EUR")
            self.assertEqual(store.number, number)

        for name in ("NorteShopping", "Porto 09", ""):
            store = budy.Store(name=name, currency_code="EUR")
            self.assertEqual(store.number, None)

        store = budy.Store(currency_code="EUR")
        self.assertEqual(store.number, None)

    def test_short_name(self):
        # the short name is the name without its number, the complete name
        # when it has no number (or nothing else)
        for name, short_name in (
            ("09-NorteShopping", "NorteShopping"),
            ("09 - Lugar da Joia NS", "Lugar da Joia NS"),
            ("NorteShopping", "NorteShopping"),
            ("Porto 09", "Porto 09"),
            ("09", "09"),
        ):
            store = budy.Store(name=name, currency_code="EUR")
            self.assertEqual(store.short_name, short_name)
