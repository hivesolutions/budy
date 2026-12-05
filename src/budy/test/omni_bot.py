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

import commons
import logging
import unittest

import appier

import budy


class OmniBotTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_tick(self):
        calls = []

        bot = budy.OmniBot(owner=self.app, enabled=False, auto_import=True)
        bot.sync_products = lambda: calls.append("sync")
        bot.fix_products = lambda: calls.append("fix")
        bot.gc_products = lambda: calls.append("gc")
        bot.import_orders = lambda: calls.append("import")
        bot.tick()

        self.assertEqual(calls, [])

        bot.enabled = True
        bot.tick()

        self.assertEqual(calls, ["sync", "fix", "gc"])

    def test_tick_import(self):
        calls = []

        bot = budy.OmniBot(owner=self.app, enabled=False, auto_import=True)
        bot.sync_products = lambda: calls.append("sync")
        bot.fix_products = lambda: calls.append("fix")
        bot.gc_products = lambda: calls.append("gc")
        bot.import_orders = lambda: calls.append("import")
        bot.tick_import()

        self.assertEqual(calls, [])

        bot.enabled = True
        bot.auto_import = False
        bot.tick_import()

        self.assertEqual(calls, [])

        bot.auto_import = True
        bot.tick_import()

        self.assertEqual(calls, ["import"])

    def test_import_orders(self):
        product = self._create_product()
        api, payloads, invoices, slips = self._build_api(threshold="5")

        bot = budy.OmniBot(owner=self.app, auto_import=True)
        bot.api = api

        # an order paid before the automatic import is enabled is never
        # imported by the bot (no backfill)
        order_before = self._create_order(product)

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)
            order = self._create_order(product)
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

        self.assertEqual(order_before.omni_pending, False)
        self.assertEqual(order.omni_pending, True)

        bot.import_orders()

        order = order.reload()
        order_before = order_before.reload()

        self.assertEqual(len(payloads), 1)
        self.assertEqual(invoices, [1])
        self.assertEqual(slips, [])
        self.assertEqual(order.status, "invoiced")
        self.assertEqual(order.omni_pending, False)
        self.assertEqual(order.meta["omni_sale"], 1)
        self.assertEqual(order_before.status, "paid")
        self.assertEqual(order_before.meta.get("omni_sale", None), None)

        # a new run finds no order waiting to be imported, not even
        # retrieving the configuration of Omni
        api["get_configuration"] = lambda: self.fail("configuration retrieved")
        bot.import_orders()

        self.assertEqual(len(payloads), 1)

    def test_import_orders_failure(self):
        product = self._create_product()
        api, payloads, invoices, slips = self._build_api(threshold=None)

        def create_sale(payload):
            payloads.append(payload)
            raise appier.OperationalError(message="Omni is unavailable")

        api["create_sale"] = create_sale

        bot = budy.OmniBot(
            owner=self.app, auto_import=True, attempts=2, retry_delay=900.0
        )
        bot.api = api

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)
            order = self._create_order(product)
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

        # a failed import leaves the order paid and waiting to be imported,
        # counting the attempt, so that it's tried again in the next run
        bot.import_orders()
        order = order.reload()

        self.assertEqual(len(payloads), 1)
        self.assertEqual(order.status, "paid")
        self.assertEqual(order.paid, True)
        self.assertEqual(order.omni_pending, True)
        self.assertEqual(order.omni_attempts, 1)

        # a run before the retry of the failed import is due (eg: woken by
        # the payment of another order) doesn't try the order again, so that
        # its attempts are spaced by (at least) an import cycle
        bot.import_orders()
        order = order.reload()

        self.assertEqual(len(payloads), 1)
        self.assertEqual(order.omni_pending, True)
        self.assertEqual(order.omni_attempts, 1)

        # the order is tried again once the retry of its import is due
        order.omni_retry = 0.0
        order.save()

        # the import is given up once the maximum number of attempts is
        # reached, the order being left to be imported by hand
        bot.import_orders()
        order = order.reload()

        self.assertEqual(len(payloads), 2)
        self.assertEqual(order.omni_pending, False)
        self.assertEqual(order.omni_attempts, 2)

        bot.import_orders()

        self.assertEqual(len(payloads), 2)
        self.assertEqual(invoices, [])
        self.assertEqual(slips, [])

    def test_import_orders_unavailable(self):
        product = self._create_product()
        api, payloads, invoices, slips = self._build_api(threshold="5")

        def get_configuration():
            raise appier.OperationalError(message="Omni is unavailable")

        api["get_configuration"] = get_configuration

        bot = budy.OmniBot(owner=self.app, auto_import=True, attempts=1)
        bot.api = api

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)
            order = self._create_order(product)
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

        # the import is skipped while the invoice threshold can't be
        # retrieved, with no attempt counted for the order
        bot.import_orders()
        order = order.reload()

        self.assertEqual(len(payloads), 0)
        self.assertEqual(order.omni_pending, True)
        self.assertEqual(order.omni_attempts, 0)

        # the same for a failure that won't go away by itself (eg: an older
        # omni-api with no configuration API), logged as an error
        def get_configuration():
            raise AttributeError("get_configuration")

        api["get_configuration"] = get_configuration
        bot.import_orders()
        order = order.reload()

        self.assertEqual(len(payloads), 0)
        self.assertEqual(order.omni_pending, True)
        self.assertEqual(order.omni_attempts, 0)

    def test_import_orders_locked(self):
        if not budy.Order._is_mongo():
            self.skipTest("The lock of the imports needs MongoDB")

        product = self._create_product()
        api, payloads, invoices, slips = self._build_api(threshold="5")

        bot = budy.OmniBot(owner=self.app, auto_import=True, attempts=1)
        bot.api = api

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)
            order = self._create_order(product)
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

        # an order being imported by another import (eg: by hand) is skipped
        # with no attempt counted, remaining waiting to be imported
        other = order.reload()
        other._lock_omni()
        bot.import_orders()
        order = order.reload()

        self.assertEqual(len(payloads), 0)
        self.assertEqual(order.omni_pending, True)
        self.assertEqual(order.omni_attempts, 0)

        # once the other import releases the lock, the order is imported
        other._unlock_omni()
        bot.import_orders()
        order = order.reload()

        self.assertEqual(len(payloads), 1)
        self.assertEqual(invoices, [1])
        self.assertEqual(order.omni_pending, False)

    def test_import_order_safe(self):
        product = self._create_product()
        api, payloads, invoices, slips = self._build_api(threshold="5")

        bot = budy.OmniBot(owner=self.app, auto_import=True)
        bot.api = api

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)
            order = self._create_order(product)
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

        # an order that changed since it was loaded (eg: no longer paid)
        # is reloaded and skipped, with no sale created in Omni
        other = order.reload()
        other.unmark_paid_s()
        bot.import_order_safe(order, threshold=commons.Decimal("5"))

        self.assertEqual(len(payloads), 0)
        self.assertEqual(order.reload().paid, False)

    def test_get_threshold(self):
        bot = budy.OmniBot(owner=self.app)
        bot.api, _payloads, _invoices, _slips = self._build_api(threshold="1000.50")

        self.assertEqual(bot.get_threshold(), 1000.5)

        bot.api, _payloads, _invoices, _slips = self._build_api(threshold=None)

        self.assertEqual(bot.get_threshold(), None)

    def test_is_permanent(self):
        bot = budy.OmniBot(owner=self.app)

        forbidden = appier.OperationalError(message="Omni refused the request")
        forbidden.error = appier.MockObject(code=403)

        self.assertEqual(bot.is_permanent(AttributeError("get_configuration")), True)
        self.assertEqual(bot.is_permanent(ValueError("1,5")), True)
        self.assertEqual(bot.is_permanent(forbidden), True)
        self.assertEqual(
            bot.is_permanent(appier.OperationalError(message="Not found", code=404)),
            True,
        )
        self.assertEqual(
            bot.is_permanent(appier.OperationalError(message="Omni is unavailable")),
            False,
        )
        self.assertEqual(bot.is_permanent(Exception("timed out")), False)

    def _create_product(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.meta = dict(object_id=100)
        product.save()
        return product

    def _create_order(self, product):
        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=1.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        order.shipping_address = address
        order.billing_address = address
        order.email = "username@email.com"
        order.save()

        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()
        return order

    def _build_api(self, threshold=None):
        payloads = []
        invoices = []
        slips = []

        def create_sale(payload):
            payloads.append(payload)
            return dict(object_id=len(payloads), identifier="1/%d" % len(payloads))

        api = appier.MockObject(
            base_url="http://localhost/",
            get_configuration=lambda: dict(
                flags=[],
                settings=[
                    dict(
                        key="pos-default-payment",
                        type="enum",
                        value="cash",
                        source="default",
                        secret=False,
                    ),
                    dict(
                        key="invoice-threshold",
                        type="decimal",
                        value=threshold,
                        source="setting" if threshold else "default",
                        secret=False,
                    ),
                ],
            ),
            list_sales=lambda *args, **kwargs: [],
            list_customers=lambda *args, **kwargs: [],
            list_store_merchandise=lambda *args, **kwargs: [dict(retail_price=10.0)],
            create_sale=create_sale,
            issue_invoice_sale=lambda object_id, metadata=None: invoices.append(
                object_id
            ),
            issue_money_sale_slip_sale=lambda object_id, metadata=None: slips.append(
                object_id
            ),
        )
        self.app.omni_api = api
        return api, payloads, invoices, slips
