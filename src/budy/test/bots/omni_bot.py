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
import time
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

    def test_sync_products_store(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        product = budy.Product.get(product_id="P1")

        self.assertEqual(budy.Product.count(), 2)
        self.assertEqual(product.short_description, "product")
        self.assertEqual(product.quantity_hand, 5.0)
        self.assertEqual(product.price, 20.0)
        self.assertEqual(product.meta["stocks"][0]["store_name"], "other")
        self.assertEqual(len(product.measurements), 1)
        self.assertEqual(product.measurements[0].quantity_hand, 5.0)

        # a product synced by hand after the listing of the store is not
        # overwritten with the (older) data of that listing, neither are its
        # measurements, the remaining products being synced as usual
        list_inventory_lines = api["list_inventory_lines"]

        def list_inventory_lines_race(*args, **kwargs):
            api["list_inventory_lines"] = list_inventory_lines
            catalogue["products"][100]["name"] = "by hand"
            catalogue["store"][200]["stock_on_hand"] = 7.0
            bot.sync_product_single(budy.Product.get(product_id="P1"))
            return list_inventory_lines(*args, **kwargs)

        catalogue["products"][101]["name"] = "other changed"
        api["list_inventory_lines"] = list_inventory_lines_race
        bot.sync_products_store()

        product = budy.Product.get(product_id="P1")
        other = budy.Product.get(product_id="P2")

        self.assertEqual(product.short_description, "by hand")
        self.assertEqual(product.quantity_hand, 7.0)
        self.assertEqual(other.short_description, "other changed")

        # the next run, with a new listing, syncs the product again
        catalogue["products"][100]["name"] = "changed"
        bot.sync_products_store()

        product = budy.Product.get(product_id="P1")

        self.assertEqual(product.short_description, "changed")

    def test_fix_products_db(self):
        api, _catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a product that changed since the start of the run (eg: synced by
        # hand) is not overwritten with its previous values by its fix, and
        # one deleted in the meantime is not created again
        products = budy.Product.find(sort=[("id", 1)])
        product = budy.Product.get(product_id="P1")
        product.short_description = "by hand"
        product.save()
        budy.Product.get(product_id="P2").delete()

        budy.Product.find = classmethod(lambda cls, *args, **kwargs: products)
        try:
            bot.fix_products_db()
        finally:
            del budy.Product.find

        self.assertEqual(budy.Product.count(), 1)
        self.assertEqual(product.reload().short_description, "by hand")

    def test_fix_products_db_locked(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        api, _catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a product being synced by hand is skipped, keeping its lock, while
        # the other ones are fixed and have their locks released
        fixed = []
        product = budy.Product.get(product_id="P1")
        product._lock_omni()
        fix_s = budy.Product.fix_s
        budy.Product.fix_s = lambda self: fixed.append(self.product_id)
        try:
            bot.fix_products_db()
        finally:
            budy.Product.fix_s = fix_s

        self.assertEqual(fixed, ["P2"])
        self.assertEqual(self._get_lock("P1"), product.omni_lock)
        self.assertEqual(self._get_lock("P2"), 0.0)

    def test_fix_measurements_db(self):
        api, _catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a measurement that changed since the start of the run is not
        # overwritten with its previous values by its fix
        measurements = budy.Measurement.find()
        measurement = budy.Measurement.get(id=measurements[0].id)
        measurement.quantity_hand = 9.0
        measurement.save()

        budy.Measurement.find = classmethod(lambda cls, *args, **kwargs: measurements)
        try:
            bot.fix_measurements_db()

            self.assertEqual(measurement.reload().quantity_hand, 9.0)

            # one deleted in the meantime is not created again
            measurement.delete()
            bot.fix_measurements_db()
        finally:
            del budy.Measurement.find

        self.assertEqual(len(measurements), 1)
        self.assertEqual(budy.Measurement.count(), 0)

    def test_sync_product_single(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        for product in catalogue["products"].values():
            product["name"] = "changed"
        for merchandise in catalogue["store"].values():
            merchandise.update(stock_on_hand=8.0, retail_price=30.0, price=24.0)
        catalogue["media"][100] = [self._create_media(1), self._create_media(2)]
        del catalogue["calls"][:]

        product = budy.Product.get(product_id="P1")
        bot.sync_product_single(product)
        product = product.reload()

        self.assertEqual(product.short_description, "changed")
        self.assertEqual(product.quantity_hand, 8.0)
        self.assertEqual(product.price, 30.0)
        self.assertEqual(product.taxes, 6.0)
        self.assertEqual(len(product.images), 10)
        self.assertNotEqual(product.image_url, None)
        self.assertEqual(product.measurements[0].quantity_hand, 8.0)
        self.assertEqual(product.measurements[0].price, 30.0)

        # no other product is changed, nor even requested to Omni, and no
        # listing of the complete catalogue is retrieved
        other = budy.Product.get(product_id="P2")

        self.assertEqual(budy.Product.count(), 2)
        self.assertEqual(budy.Measurement.count(), 1)
        self.assertEqual(other.short_description, "other")
        self.assertEqual(other.quantity_hand, 5.0)
        self.assertEqual(set(catalogue["calls"]), set([100, 200]))

        # the lock is released at the end of the sync, that may be repeated
        # with the same result
        self.assertEqual(self._get_lock("P1") or 0.0, 0.0)

        bot.sync_product_single(product)

        self.assertEqual(len(product.reload().images), 10)
        self.assertEqual(len(product.reload().measurements), 1)

        # a measurement created by hand (unknown to Omni) is left as it is
        measurement = budy.Measurement(
            name="size", value=99, quantity_hand=3.0, price=30.0, product=product
        )
        measurement.save()
        product = product.reload()
        product.measurements.append(measurement)
        product.save()
        bot.sync_product_single(product)

        self.assertEqual(measurement.reload().quantity_hand, 3.0)
        self.assertEqual(product.reload().quantity_hand, 11.0)

    def test_sync_product_single_no_measurements(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        catalogue["products"][100]["name"] = "changed"
        for merchandise in catalogue["store"].values():
            merchandise.update(stock_on_hand=8.0, retail_price=30.0, price=24.0)
        del catalogue["calls"][:]

        # the stock and the prices of a product with measurements remain the
        # ones of its measurements, that are not even requested to Omni
        product = budy.Product.get(product_id="P1")
        bot.sync_product_single(product, measurements=False)
        product = product.reload()

        self.assertEqual(product.short_description, "changed")
        self.assertEqual(product.quantity_hand, 5.0)
        self.assertEqual(product.price, 20.0)
        self.assertEqual(product.measurements[0].quantity_hand, 5.0)
        self.assertEqual(set(catalogue["calls"]), set([100]))

        # a product with no measurements gets the ones of the store
        product = budy.Product.get(product_id="P2")
        bot.sync_product_single(product, measurements=False)
        product = product.reload()

        self.assertEqual(product.quantity_hand, 8.0)
        self.assertEqual(product.price, 30.0)

    def test_sync_product_single_unlisted(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a product no longer listed by the store keeps its stock and prices,
        # instead of the ones that Omni returns out of the store (or zero)
        catalogue["store"].clear()
        catalogue["products"][101]["name"] = "changed"

        product = budy.Product.get(product_id="P2")
        bot.sync_product_single(product)
        product = product.reload()

        self.assertEqual(product.short_description, "changed")
        self.assertEqual(product.quantity_hand, 5.0)
        self.assertEqual(product.price, 20.0)
        self.assertEqual(product.meta["stocks"][0]["store_name"], "other")

    def test_sync_product_single_invalid(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a product that was not imported from Omni is refused
        product = budy.Product(short_description="local", gender="Male", price=1.0)
        product.save()

        self.assertRaises(
            appier.AssertionError, lambda: bot.sync_product_single(product)
        )

        # a product whose code changed in Omni is refused, as a new product
        # would be created with the new code
        product = budy.Product.get(product_id="P2")
        catalogue["products"][101]["company_product_code"] = "P3"

        self.assertRaises(
            appier.AssertionError, lambda: bot.sync_product_single(product)
        )
        self.assertEqual(budy.Product.count(), 3)
        self.assertEqual(budy.Product.get(product_id="P3", raise_e=False), None)

        # a failure in the retrieval of a measurement is raised, with the
        # product (retrieved before it) kept as it was and with no lock
        product = budy.Product.get(product_id="P1")
        catalogue["products"][100]["name"] = "changed"
        sub_product = catalogue["sub_products"].pop(200)

        self.assertRaises(
            appier.OperationalError, lambda: bot.sync_product_single(product)
        )
        self.assertEqual(product.reload().short_description, "product")
        self.assertEqual(self._get_lock("P1") or 0.0, 0.0)

        catalogue["sub_products"][200] = sub_product
        bot.sync_product_single(product)

        self.assertEqual(product.reload().short_description, "changed")

    def test_sync_product_single_locked(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a product locked by another sync of it is refused with a conflict,
        # with no request made to Omni and the other lock kept
        catalogue["products"][100]["name"] = "changed"
        del catalogue["calls"][:]
        product = budy.Product.get(product_id="P1")
        other = product.reload()
        other._lock_omni()

        try:
            bot.sync_product_single(product)
        except appier.OperationalError as exception:
            self.assertEqual(exception.code, 409)
        else:
            self.fail("sync of a locked product not refused")

        self.assertEqual(catalogue["calls"], [])
        self.assertEqual(product.reload().short_description, "product")
        self.assertEqual(self._get_lock("P1"), other.omni_lock)

        # the save of an instance loaded before (or while) the product was
        # locked changes nothing in its lock
        product.save()

        self.assertEqual(self._get_lock("P1"), other.omni_lock)

        other._unlock_omni()
        bot.sync_product_single(product)

        self.assertEqual(product.reload().short_description, "changed")
        self.assertEqual(self._get_lock("P1"), 0.0)

    def test_sync_product_safe(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a failure in the sync of a product is only logged, its lock being
        # released, so that the following runs are able to sync it
        merchandise = catalogue["products"][101]
        merchandise["name"] = "changed"
        info_media_entity = api["info_media_entity"]
        api["info_media_entity"] = lambda *args, **kwargs: self._fail()
        self.app.logger.disabled = True
        try:
            bot.sync_product_safe(merchandise)
        finally:
            self.app.logger.disabled = False
            api["info_media_entity"] = info_media_entity

        self.assertEqual(self._get_lock("P2") or 0.0, 0.0)

        # data retrieved before the last sync by hand of the product is not
        # used, while the one retrieved after it is
        merchandise["name"] = "newer"
        product = budy.Product.get(product_id="P2")
        product._set_fields(omni_sync=100.0)
        bot.sync_product_safe(merchandise, timestamp=100.0)

        self.assertEqual(product.reload().short_description, "changed")

        bot.sync_product_safe(merchandise, timestamp=101.0)

        self.assertEqual(product.reload().short_description, "newer")

    def test_sync_product_safe_locked(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a product being synced by hand is skipped, with its lock kept
        product = budy.Product.get(product_id="P2")
        product._lock_omni()
        merchandise = catalogue["products"][101]
        merchandise["name"] = "changed"
        bot.sync_product_safe(merchandise)

        self.assertEqual(product.reload().short_description, "other")
        self.assertEqual(self._get_lock("P2"), product.omni_lock)

        product._unlock_omni()
        bot.sync_product_safe(merchandise)

        self.assertEqual(product.reload().short_description, "changed")
        self.assertEqual(self._get_lock("P2"), 0.0)

    def test_sync_product(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        catalogue["media"][101] = [self._create_media(1)]
        bot.sync_products_store()

        product = budy.Product.get(product_id="P2")

        self.assertEqual(len(product.images), 5)

        # a failure in one of the images keeps the previous ones, instead of
        # leaving the product with only some of the new ones
        image_url = product.image_url
        catalogue["media"][101] = [
            self._create_media(2),
            dict(object_id=3, modify_date=1, secret="secret", dimensions="original"),
        ]
        api["get_media_url"] = lambda secret: self._fail()

        self.assertRaises(
            appier.OperationalError,
            lambda: bot.sync_product(catalogue["products"][101]),
        )

        product = product.reload()

        self.assertEqual(len(product.images), 5)
        self.assertEqual(product.image_url, image_url)

        # the new images replace the previous ones once all of them are
        # available, while a product with no images in Omni keeps its own
        catalogue["media"][101].pop()
        bot.sync_product(catalogue["products"][101])
        product = product.reload()

        self.assertEqual(len(product.images), 5)
        self.assertNotEqual(product.image_url, image_url)

        catalogue["media"][101] = []
        bot.sync_product(catalogue["products"][101])

        self.assertEqual(len(product.reload().images), 5)

    def test_sync_sub_product_safe(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # data retrieved before the last sync by hand of the product is not
        # used for its measurements, while the one retrieved after it is
        merchandise = dict(catalogue["sub_products"][200], stock_on_hand=8.0)
        product = budy.Product.get(product_id="P1")
        product._set_fields(omni_sync=100.0)
        bot.sync_sub_product_safe(merchandise, timestamp=100.0)

        self.assertEqual(product.reload().measurements[0].quantity_hand, 5.0)

        bot.sync_sub_product_safe(merchandise, timestamp=101.0)

        self.assertEqual(product.reload().measurements[0].quantity_hand, 8.0)
        self.assertEqual(self._get_lock("P1") or 0.0, 0.0)

    def test_sync_sub_product_safe_locked(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a measurement whose product is being synced by hand is skipped
        merchandise = dict(catalogue["sub_products"][200], stock_on_hand=8.0)
        product = budy.Product.get(product_id="P1")
        product._lock_omni()
        bot.sync_sub_product_safe(merchandise)

        self.assertEqual(product.reload().measurements[0].quantity_hand, 5.0)
        self.assertEqual(self._get_lock("P1"), product.omni_lock)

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

    def test_get_store_merchandise(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        entity = api.get_product(100)

        merchandise, inventory_line, inventory_lines = bot.get_store_merchandise(entity)

        self.assertEqual(merchandise["stock_on_hand"], 5.0)
        self.assertEqual(merchandise["retail_price"], 20.0)
        self.assertEqual(inventory_line["functional_unit"]["name"], "store")
        self.assertEqual(len(inventory_lines), 1)

        # with no store set there's no stock nor prices to be used, and the
        # provided entity is not changed
        bot.store = None
        merchandise, inventory_line, inventory_lines = bot.get_store_merchandise(entity)

        self.assertEqual(merchandise["object_id"], 100)
        self.assertEqual("stock_on_hand" in merchandise, False)
        self.assertEqual("retail_price" in merchandise, False)
        self.assertEqual("price" in merchandise, False)
        self.assertEqual(inventory_line, None)
        self.assertEqual(inventory_lines, None)
        self.assertEqual(entity["stock_on_hand"], 1.0)

    def test_lock_product(self):
        api, _catalogue = self._build_catalogue()
        bot = self._build_bot(api)

        # a product that doesn't exist yet has nothing to be locked
        self.assertEqual(bot.lock_product("P1"), None)

        bot.sync_products_store()

        product = bot.lock_product("P1", timestamp=time.time())
        product._unlock_omni()

        self.assertEqual(product.product_id, "P1")

        product._set_fields(omni_sync=time.time() + 60.0)

        try:
            bot.lock_product("P1", timestamp=time.time())
        except appier.OperationalError as exception:
            self.assertEqual(exception.code, 409)
        else:
            self.fail("lock with data older than the sync by hand not refused")

        self.assertEqual(self._get_lock("P1") or 0.0, 0.0)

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

    def _create_media(self, object_id):
        # creates the original media and its resized versions as already
        # stored, so that no contents are retrieved from Omni nor resized
        unique = "%d-1" % object_id
        for suffix in (None, "thumbnail", "thumbnail_2x", "large", "large_2x"):
            media = budy.Media(
                description="original",
                label="label",
                order=object_id,
                size=suffix or "original",
                unique="%s-%s" % (unique, suffix) if suffix else unique,
                file=appier.File(("label.png", None, b"contents")),
            )
            media.save()
        return dict(object_id=object_id, modify_date=1, dimensions="original")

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

    def _build_bot(self, api):
        bot = budy.OmniBot(owner=self.app, store=1)
        bot.api = api
        return bot

    def _build_catalogue(self):
        # builds a product with a sub product (its size) and another one with
        # none, whose stock and prices in the store are different from the ones
        # returned out of it, registering the identifiers requested one by one
        def build(_class, object_id, code, name, **kwargs):
            return dict(
                _class=_class,
                object_id=object_id,
                modify_date=1,
                company_product_code=code,
                upc=code,
                ean=None,
                weight=None,
                metadata=dict(),
                name=name,
                description="description",
                stock_on_hand=1.0,
                retail_price=1.0,
                price=1.0,
                **kwargs
            )

        product = build("Product", 100, "P1", "product")
        catalogue = dict(
            products={100: product, 101: build("Product", 101, "P2", "other")},
            sub_products={
                200: build("SubProduct", 200, "P1-10", "product", product=product)
            },
            store=dict(
                (object_id, dict(stock_on_hand=5.0, retail_price=20.0, price=16.0))
                for object_id in (100, 101, 200)
            ),
            media=dict(),
            calls=[],
        )

        def get_entity(name, object_id):
            catalogue["calls"].append(object_id)
            if not object_id in catalogue[name]:
                self._fail()
            return dict(catalogue[name][object_id])

        def get_object_id(kwargs):
            filters = [
                value.split(":")
                for value in kwargs["filters[]"]
                if value.startswith("object_id:")
            ]
            return int(filters[0][2]) if filters else None

        def list_store_merchandise(store_id=None, start_record=0, **kwargs):
            object_id = get_object_id(kwargs)
            if object_id:
                catalogue["calls"].append(object_id)
            entities = dict(catalogue["products"])
            entities.update(catalogue["sub_products"])
            merchandise = [
                dict(entities[_object_id], **catalogue["store"][_object_id])
                for _object_id in sorted(catalogue["store"])
                if object_id in (None, _object_id)
            ]
            return merchandise[start_record:]

        def list_inventory_lines(store_id=None, **kwargs):
            is_store = "functional_unit:equals:1" in kwargs["filters[]"]
            return [
                dict(
                    modify_date=1,
                    stock_on_hand=2.0,
                    retail_price=dict(value=20.0),
                    functional_unit=dict(
                        object_id=1 if is_store else 2,
                        name="store" if is_store else "other",
                        status=1,
                    ),
                )
            ]

        api = appier.MockObject(
            get_product=lambda object_id: get_entity("products", object_id),
            get_sub_product=lambda object_id: get_entity("sub_products", object_id),
            list_store_merchandise=list_store_merchandise,
            list_inventory_lines=list_inventory_lines,
            info_media_entity=lambda object_id, dimensions=None: catalogue["media"].get(
                object_id, []
            ),
        )
        return api, catalogue

    def _get_lock(self, product_id):
        product = budy.Product.get(product_id=product_id, rules=False)
        return getattr(product, "omni_lock", None)

    def _fail(self):
        raise appier.OperationalError(message="Omni is unavailable")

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
