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
import threading
import time
import unittest

import appier

import budy

try:
    from PIL import Image
except ImportError:
    Image = None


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

    def test_tick_catalogue(self):
        api, catalogue = self._build_catalogue()
        catalogue["media"][101] = [self._create_media(1), self._create_media(2)]
        bot = self._build_bot(api)
        exception, _called = self._run(bot, catalogue)
        product = budy.Product.get(product_id="P2")

        self.assertEqual(exception, None)
        self.assertEqual(len(product.images), 10)
        self._verify(catalogue)

        # a new run with nothing changed in Omni creates nothing, the products
        # being the same ones, while one with everything changed updates them
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self.assertEqual(budy.Product.get(product_id="P2").id, product.id)
        self.assertEqual(budy.Media.count(), 10)
        self._verify(catalogue)

        self._change_catalogue(catalogue, 1)
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self._verify(catalogue)

    def test_tick_pages(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)

        # every page of the listing is synced, whatever its size, until the
        # (empty) one after the last merchandise
        for index, (records, count) in enumerate(((1, 4), (2, 3), (3, 2), (100, 2))):
            bot.records = records
            self._change_catalogue(catalogue, index)
            exception, _called = self._run(bot, catalogue)

            self.assertEqual(exception, None)
            self.assertEqual(
                catalogue["requests"].count("list_store_merchandise"), count
            )
            self._verify(catalogue)

    def test_tick_failure(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        self._run(bot, catalogue)
        requests = list(catalogue["requests"])

        # fails each one of the requests of a run in turn, that is only stopped
        # by the ones of the listing, with no product left locked, the next run
        # leaving every product as in Omni whatever the request that failed
        self.app.logger.disabled = True
        try:
            for index in self._indexes(len(requests)):
                self._change_catalogue(catalogue, index)
                exception, called = self._run(
                    bot, catalogue, hook=self._fail, index=index
                )
                is_stopped = requests[index] == "list_store_merchandise"

                self.assertEqual(called, [index])
                self.assertEqual(not exception == None, is_stopped)
                self.assertEqual(self._get_lock("P1") or 0.0, 0.0)
                self.assertEqual(self._get_lock("P2") or 0.0, 0.0)

                exception, _called = self._run(bot, catalogue)

                self.assertEqual(exception, None)
                self._verify(catalogue)
        finally:
            self.app.logger.disabled = False

    def test_tick_failure_skipped(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        self._run(bot, catalogue)

        # a product whose stock can't be retrieved is the only one skipped, the
        # remaining ones and its own measurements being synced in the same run
        self._change_catalogue(catalogue, 1)
        index = catalogue["requests"].index("list_inventory_lines")
        self.app.logger.disabled = True
        try:
            exception, _called = self._run(
                bot, catalogue, hook=self._fail, index=index + 3
            )
        finally:
            self.app.logger.disabled = False

        self.assertEqual(exception, None)
        self.assertEqual(budy.Product.get(product_id="P2").quantity_hand, 5.0)
        self._verify(catalogue, names=("P1",))

    def test_tick_failure_changed(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        self._run(bot, catalogue)
        sub_product = catalogue["sub_products"][200]

        # changes the code of a size in Omni before each one of the requests of
        # a run is failed in turn, the previous size being kept until the new
        # one is created, that never happens with no stock and prices
        self.app.logger.disabled = True
        try:
            for index in self._indexes(len(catalogue["requests"])):
                sub_product.update(
                    company_product_code="P1-%d" % (20 + index), modify_date=index + 2
                )
                self._run(bot, catalogue, hook=self._fail, index=index)
                product = budy.Product.get(product_id="P1")

                self.assertEqual(product.quantity_hand > 0.0, True)
                self.assertEqual(product.price, 20.0)
                for measurement in budy.Measurement.find():
                    self.assertEqual(measurement.quantity_hand, 5.0)
                    self.assertEqual(measurement.price, 20.0)

                exception, _called = self._run(bot, catalogue)

                self.assertEqual(exception, None)
                self._verify(catalogue)
        finally:
            self.app.logger.disabled = False

    def test_tick_unavailable(self):
        api, catalogue = self._build_catalogue()
        for index in range(6):
            product = dict(
                catalogue["products"][101],
                object_id=110 + index,
                company_product_code="Q%d" % index,
            )
            catalogue["products"][110 + index] = product
            catalogue["store"][110 + index] = dict(catalogue["store"][101])
        bot = self._build_bot(api)
        self._run(bot, catalogue)

        # the run is stopped once too many products in a row fail, as Omni is
        # then unavailable, instead of trying every product of the catalogue
        failures = budy.bots.omni_bot.FAILURES
        self.app.logger.disabled = True
        try:
            for name in ("list_inventory_lines", "get_product"):
                failed = []
                method = api[name]

                def method_failure(*args, **kwargs):
                    failed.append(name)
                    self._fail()

                api[name] = method_failure
                exception, _called = self._run(bot, catalogue)
                api[name] = method

                self.assertNotEqual(exception, None)
                self.assertEqual(len(failed), failures)

            # the ones that fail with others in between never stop it, however
            # many they are, as Omni is available
            for name in ("list_inventory_lines", "get_product"):
                failed = []
                method = api[name]

                def method_alternate(*args, **kwargs):
                    object_id = (
                        args[0] if args else int(kwargs["filters[]"][1].split(":")[2])
                    )
                    if not object_id % 4 == 0:
                        failed.append(object_id)
                        self._fail()
                    return method(*args, **kwargs)

                api[name] = method_alternate
                exception, _called = self._run(bot, catalogue)
                api[name] = method

                self.assertEqual(exception, None)
                self.assertEqual(len(failed) > failures, True)
        finally:
            self.app.logger.disabled = False

        self._change_catalogue(catalogue, 1)
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self._verify(catalogue)

    def test_tick_interrupted(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        class Killed(BaseException):
            pass

        def kill():
            # prevents the locks from being released from now on, as nothing
            # else runs in a process that is killed
            budy.Product._unlock_omni = lambda self: None
            raise Killed()

        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        self._run(bot, catalogue)
        count = len(catalogue["requests"])
        timeout = budy.models.product.OMNI_TIMEOUT
        _unlock_omni = budy.Product._unlock_omni

        # kills the process in each one of the requests of a run in turn, the
        # next run skipping the product that was left locked (if any), that is
        # synced once its lock is stale
        locked = []
        for index in range(count):
            self._change_catalogue(catalogue, index)
            try:
                self.assertRaises(
                    Killed,
                    lambda: self._run(bot, catalogue, hook=kill, index=index),
                )
            finally:
                budy.Product._unlock_omni = _unlock_omni

            products = budy.Product.find(rules=False)
            names = [
                product.product_id
                for product in products
                if getattr(product, "omni_lock", None)
            ]
            locked.extend(names)
            free = [name for name in ("P1", "P2") if not name in names]
            exception, _called = self._run(bot, catalogue)

            self.assertEqual(exception, None)
            if free:
                self._verify(catalogue, names=free)

            for product in products:
                if product.product_id in names:
                    product._set_fields(omni_lock=time.time() - timeout - 1.0)
            exception, _called = self._run(bot, catalogue)

            self.assertEqual(exception, None)
            self._verify(catalogue)

        self.assertEqual(set(locked), set(["P1", "P2"]))

    def test_tick_single(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot_single = self._build_bot(api)
        self._run(bot, catalogue)
        count = len(catalogue["requests"])

        # syncs the products by hand, right after being changed in Omni, in each
        # one of the requests of a run in turn, whose older data never replaces
        # the one of the sync by hand, that is only refused while the run has
        # the product locked
        refused = []

        def sync_single():
            self._change_catalogue(catalogue, index + 100)
            for name in ("P1", "P2"):
                product = budy.Product.get(product_id=name)
                try:
                    bot_single.sync_product_single(product)
                except appier.OperationalError as exception:
                    self.assertEqual(exception.code, 409)
                    refused.append((name, index))

        for index in self._indexes(count):
            self._change_catalogue(catalogue, index)
            exception, called = self._run(bot, catalogue, hook=sync_single, index=index)

            self.assertEqual(exception, None)
            self.assertEqual(called, [index])
            names = [name for name in ("P1", "P2") if not (name, index) in refused]
            self.assertNotEqual(names, [])
            self._verify(catalogue, names=names)

        # the next run leaves every product as in Omni, including the ones of
        # the syncs by hand that were refused
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self._verify(catalogue)

    def test_tick_twice(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot_other = self._build_bot(api)
        self._run(bot, catalogue)
        count = len(catalogue["requests"])

        # runs a complete cycle of another process in each one of the requests
        # of a run in turn, none of them being stopped by the other one, with
        # nothing duplicated and every product as in Omni at the end
        exceptions = []

        def tick_other():
            exceptions.append(self._run(bot_other, catalogue)[0])

        for index in self._indexes(count):
            self._change_catalogue(catalogue, index)
            exception, called = self._run(bot, catalogue, hook=tick_other, index=index)

            self.assertEqual(exception, None)
            self.assertEqual(called, [index])
            self._verify(catalogue)

        self.assertEqual(exceptions, [None] * len(self._indexes(count)))

    def test_tick_order(self):
        catalogue_api, catalogue = self._build_catalogue()
        catalogue["media"][101] = [self._create_media(1)]
        bot = self._build_bot(catalogue_api)
        self._run(bot, catalogue)

        # an order paid while the images of its product are being retrieved,
        # after the save of its stock, doesn't have that stock put back
        product = budy.Product.get(product_id="P2")
        requests = catalogue["requests"]
        indexes = [i for i, name in enumerate(requests) if name == "info_media_entity"]
        exception, called = self._run(
            bot, catalogue, hook=lambda: self._create_order(product), index=indexes[1]
        )

        self.assertEqual(exception, None)
        self.assertEqual(called, [indexes[1]])
        self.assertEqual(product.reload().quantity_hand, 4.0)
        self.assertEqual(len(product.reload().images), 5)

    def test_tick_import_order(self):
        catalogue_api, catalogue = self._build_catalogue()
        bot = self._build_bot(catalogue_api)
        self._run(bot, catalogue)
        count = len(catalogue["requests"])

        # an order paid and imported into Omni in any of the requests of a run,
        # by the bot of the import scheduler, is imported a single time and
        # keeps neither the run nor the products from being synced
        api, payloads, invoices, _slips = self._build_api(threshold="5")
        api["list_store_merchandise"] = lambda *args, **kwargs: [
            dict(retail_price=100.0)
        ]
        bot_import = budy.OmniBot(owner=self.app, enabled=True, auto_import=True)
        bot_import.api = api
        orders = []

        def import_order():
            orders.append(self._create_order(budy.Product.get(product_id="P2")))
            bot_import.tick_import()

        appier.conf_s("OMNI_BOT_IMPORT", True)
        try:
            for index in range(0, count, 6):
                self._change_catalogue(catalogue, index)
                exception, called = self._run(
                    bot, catalogue, hook=import_order, index=index
                )
                bot_import.tick_import()
                order = orders[-1].reload()

                self.assertEqual(exception, None)
                self.assertEqual(called, [index])
                self.assertEqual(order.status, "invoiced")
                self.assertEqual(order.omni_pending, False)
                self.assertEqual(len(payloads), len(orders))
                self.assertEqual(len(invoices), len(orders))
                self._verify(catalogue, names=("P1",))
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

    def test_tick_sub_products(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        self._run(bot, catalogue)
        products, sub_products = catalogue["products"], catalogue["sub_products"]

        # a size that is new in Omni is added to its product, and one whose
        # code changed there replaces the previous one, with no stock counted
        # twice at the end of the run
        sub_products[201] = dict(
            sub_products[200], object_id=201, company_product_code="P1-12"
        )
        catalogue["store"][201] = dict(catalogue["store"][200])
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self._verify(catalogue)

        sub_products[201].update(company_product_code="P1-14", modify_date=2)
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self._verify(catalogue)

        # one moved to another product leaves the previous one, that stops
        # having its stock
        sub_products[201].update(
            product=products[101], company_product_code="P2-14", modify_date=3
        )
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self._verify(catalogue)

    def test_tick_sub_product_first(self):
        api, catalogue = self._build_catalogue()

        # a size listed before its (new) product creates it, with the product
        # then being synced with the data of the store in the same run
        catalogue["store"][90] = catalogue["store"].pop(200)
        catalogue["sub_products"][90] = dict(
            catalogue["sub_products"].pop(200), object_id=90
        )
        bot = self._build_bot(api)
        exception, _called = self._run(bot, catalogue)

        self.assertEqual(exception, None)
        self._verify(catalogue)

    def test_tick_sub_product_skipped(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)

        # a (new) product skipped as its stock can't be retrieved is created by
        # its size, with the data of the store and not the one out of it
        index = 1
        self.app.logger.disabled = True
        try:
            exception, called = self._run(bot, catalogue, hook=self._fail, index=index)
        finally:
            self.app.logger.disabled = False

        product = budy.Product.get(product_id="P1")

        self.assertEqual(exception, None)
        self.assertEqual(called, [index])
        self.assertEqual(product.meta["retail_price"], 20.0)
        self.assertEqual(product.meta["stocks"][0]["store_name"], "other")
        self._verify(catalogue)

    def test_tick_changed(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        self._run(bot, catalogue)

        # a product and a size whose codes changed in Omni, no longer being
        # listed by the store, are kept as they are, instead of being replaced
        # by ones with no stock and prices, that can only come from the store
        store = dict(catalogue["store"])
        catalogue["store"].clear()
        catalogue["products"][101]["company_product_code"] = "P3"
        catalogue["sub_products"][200].update(
            company_product_code="P1-11", modify_date=2
        )
        exception, _called = self._run(bot, catalogue)
        measurement = budy.Measurement.get()

        self.assertEqual(exception, None)
        self.assertEqual(budy.Product.count(), 2)
        self.assertEqual(budy.Product.get(product_id="P2").quantity_hand, 5.0)
        self.assertEqual(budy.Measurement.count(), 1)
        self.assertEqual(measurement.value, 10)
        self.assertEqual(measurement.quantity_hand, 5.0)
        self.assertEqual(measurement.price, 20.0)

        # once the store lists them again both are created with its data
        catalogue["store"].update(store)
        exception, _called = self._run(bot, catalogue)
        product = budy.Product.get(product_id="P3")

        self.assertEqual(exception, None)
        self.assertEqual(product.quantity_hand, 5.0)
        self.assertEqual(product.price, 20.0)
        self._verify_product(catalogue, budy.Product.get(product_id="P1"), 100)

    def test_tick_products(self):
        api, catalogue = self._build_catalogue()
        catalogue["media"][101] = [self._create_media(1)]
        bot = self._build_bot(api)
        self._run(bot, catalogue)

        # a photo and a discount changed in Omni replace the previous ones
        product = budy.Product.get(product_id="P2")
        image_url = product.image_url
        catalogue["media"][101] = [self._create_media(2)]
        catalogue["products"][101]["metadata"] = dict(discount=10.0)
        self._run(bot, catalogue)
        product = product.reload()

        self.assertEqual(len(product.images), 5)
        self.assertNotEqual(product.image_url, image_url)
        self.assertEqual(product.price, 18.0)
        self.assertEqual(product.price_compare, 20.0)

        # one that is no longer listed by the store is kept with its stock and
        # prices, its information still being the one of Omni, and one that no
        # longer exists there is left as it is, none of them stopping the run
        del catalogue["store"][101]
        catalogue["products"][101]["name"] = "unlisted"
        exception, _called = self._run(bot, catalogue)
        product = product.reload()

        self.assertEqual(exception, None)
        self.assertEqual(product.short_description, "unlisted")
        self.assertEqual(product.quantity_hand, 5.0)
        self.assertEqual(product.price, 18.0)

        del catalogue["products"][101]
        self.app.logger.disabled = True
        try:
            exception, _called = self._run(bot, catalogue)
        finally:
            self.app.logger.disabled = False

        self.assertEqual(exception, None)
        self.assertEqual(product.reload().short_description, "unlisted")

    def test_tick_by_hand(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)

        # the products and the measurements that were created by hand, being
        # unknown to Omni, are left as they are by the complete cycle
        product = budy.Product(short_description="local", gender="Male", price=1.0)
        product.save()
        for value in range(3):
            measurement = budy.Measurement(
                name="size", value=value, quantity_hand=1.0, price=1.0, product=product
            )
            measurement.save()
            product.measurements.append(measurement)
        product.save()
        exception, _called = self._run(bot, catalogue)
        product = product.reload()

        self.assertEqual(exception, None)
        self.assertEqual(budy.Product.count(), 3)
        self.assertEqual(budy.Measurement.count(), 4)
        self.assertEqual(product.short_description, "local")
        self.assertEqual(product.quantity_hand, 3.0)
        self.assertEqual(len(product.measurements), 3)

    def test_tick_thread(self):
        if not budy.Product._is_mongo():
            self.skipTest("The concurrent use of the data source needs MongoDB")

        api, catalogue = self._build_catalogue()
        scheduler = self._build_scheduler(api)
        started, resume = threading.Event(), threading.Event()

        def hook(index):
            if not started.is_set():
                started.set()
                resume.wait(10.0)

        # blocks the run of the scheduler, in its own thread, with the listing
        # of the store already read, while a product is synced by hand in this
        # one, whose data is not replaced by the older one of the listing
        self._run(self._build_bot(api), catalogue)
        self._change_catalogue(catalogue, 1)
        del catalogue["requests"][:]
        catalogue["hook"] = hook
        scheduler.start()
        try:
            self.assertEqual(started.wait(10.0), True)

            catalogue["hook"] = None
            self._change_catalogue(catalogue, 2)
            product = budy.Product.get(product_id="P1")
            self._build_bot(api).sync_product_single(product)
            resume.set()
            self._wait(lambda: len(scheduler.ended) == 1)

            self._verify(catalogue, names=("P1",))

            # a run that fails doesn't stop the scheduler, that runs again as
            # soon as it's awaken (eg: by hand, in the admin)
            self.app.logger.disabled = True
            self._change_catalogue(catalogue, 3)
            catalogue["hook"] = lambda index: self._fail()
            self._awake(scheduler)
            catalogue["hook"] = None
            self._awake(scheduler)

            self._verify(catalogue)
        finally:
            self.app.logger.disabled = False
            resume.set()
            scheduler.stop()
            scheduler.join(10.0)

        self.assertEqual(scheduler.is_alive(), False)

    def test_tick_threads(self):
        if not budy.Product._is_mongo():
            self.skipTest("The concurrent use of the data source needs MongoDB")

        api, catalogue = self._build_catalogue()
        self._run(self._build_bot(api), catalogue)
        problems = []

        def tick():
            self._build_bot(api).tick()

        def sync_single():
            product = budy.Product.get(product_id="P1")
            try:
                self._build_bot(api).sync_product_single(product)
            except appier.OperationalError as exception:
                if not exception.code == 409:
                    raise

        def run(method):
            try:
                for _index in range(3):
                    method()
            except Exception as exception:
                problems.append(exception)

        # runs complete cycles and syncs by hand all at the same time, with no
        # control of their order, none of them failing (other than the syncs by
        # hand that are refused), every product being as in Omni at the end
        for index in range(3):
            self._change_catalogue(catalogue, index)
            threads = [
                threading.Thread(target=run, args=(method,))
                for method in (tick, tick, sync_single, sync_single)
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(20.0)

            self.assertEqual([thread.is_alive() for thread in threads], [False] * 4)
            self.assertEqual(problems, [])
            self._verify(catalogue)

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

    def test_sync_products_db(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a product synced by hand while its data is being retrieved is not
        # overwritten with the (older) data of that retrieval
        self._race(bot, "get_product", "P1")
        catalogue["products"][100]["name"] = "older"
        bot.sync_products_db()

        product = budy.Product.get(product_id="P1")

        self.assertEqual(product.short_description, "by hand")

        catalogue["products"][100]["name"] = "changed"
        bot.sync_products_db()

        self.assertEqual(product.reload().short_description, "changed")

    def test_sync_measurements_db(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # the same applies to the measurements of a product synced by hand
        # while the data of one of them is being retrieved
        self._race(bot, "get_sub_product", "P1")
        catalogue["sub_products"][200]["weight"] = 2.0
        bot.sync_measurements_db()

        measurement = budy.Measurement.get(value=10)

        self.assertEqual(measurement.weight, 3.0)

        catalogue["sub_products"][200]["weight"] = 4.0
        bot.sync_measurements_db()

        self.assertEqual(measurement.reload().weight, 4.0)

        # the pass is stopped once too many measurements in a row fail, as Omni
        # is then unavailable, instead of trying every one of them
        product = budy.Product.get(product_id="P1")
        for index in range(6):
            measurement = budy.Measurement(
                name="size", value=20 + index, price=1.0, product=product
            )
            measurement.meta = dict(object_id=300 + index)
            measurement.save()

        failed = []

        def get_sub_product(object_id):
            failed.append(object_id)
            self._fail()

        api["get_sub_product"] = get_sub_product
        self.app.logger.disabled = True
        try:
            self.assertRaises(appier.OperationalError, bot.sync_measurements_db)
        finally:
            self.app.logger.disabled = False

        self.assertEqual(len(failed), budy.bots.omni_bot.FAILURES)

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

    def test_fix_measurements_db_locked(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        api, _catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # the measurements of a product being synced by hand are skipped, being
        # fixed once its lock is released
        fixed = []
        product = budy.Product.get(product_id="P1")
        product._lock_omni()
        fix_s = budy.Measurement.fix_s
        budy.Measurement.fix_s = lambda self: fixed.append(self.value)
        try:
            bot.fix_measurements_db()

            self.assertEqual(fixed, [])
            self.assertEqual(self._get_lock("P1"), product.omni_lock)

            product._unlock_omni()
            bot.fix_measurements_db()
        finally:
            budy.Measurement.fix_s = fix_s

        self.assertEqual(fixed, [10])
        self.assertEqual(self._get_lock("P1"), 0.0)

    def test_gc_measurements_db(self):
        api, _catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a duplicated measurement is removed from the current values of its
        # product, the same way as one with no product to be locked
        product = budy.Product.get(product_id="P1")
        duplicated = self._create_duplicated(product)
        orphan = self._create_duplicated(product, orphan=True)
        product = product.reload()
        product.short_description = "by hand"
        product.save()
        bot.gc_measurements_db()
        product = product.reload()

        self.assertEqual(budy.Measurement.count(), 1)
        self.assertEqual(duplicated.exists(), False)
        self.assertEqual(orphan.exists(), False)
        self.assertEqual(len(product.measurements), 1)
        self.assertEqual(product.short_description, "by hand")
        self.assertEqual(self._get_lock("P1") or 0.0, 0.0)

    def test_gc_measurements_db_locked(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        api, _catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a duplicated measurement of a product being synced by hand is kept
        # until the next run
        product = budy.Product.get(product_id="P1")
        duplicated = self._create_duplicated(product)
        product._lock_omni()
        bot.gc_measurements_db()

        self.assertEqual(duplicated.exists(), True)

        product._unlock_omni()
        bot.gc_measurements_db()

        self.assertEqual(duplicated.exists(), False)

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

        # the time of the sync is the one of its end, as data was retrieved
        # until then, and is also the one of the sync of the measurements
        product_r = product.reload(rules=False)

        self.assertEqual(product_r.omni_sync >= catalogue["time"], True)
        self.assertEqual(product_r.omni_sync_measurements, product_r.omni_sync)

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

        # as they were not synced, the sync of the catalogue that was already
        # running still syncs them, while skipping the product
        merchandise = dict(catalogue["sub_products"][200], stock_on_hand=8.0)
        product_r = product.reload(rules=False)
        timestamp = product_r.omni_sync
        catalogue["products"][100]["name"] = "older"
        bot.sync_product_safe(catalogue["products"][100], timestamp=timestamp)
        bot.sync_sub_product_safe(merchandise, timestamp=timestamp)
        product = product.reload()

        self.assertEqual(product.short_description, "changed")
        self.assertEqual(product.measurements[0].quantity_hand, 8.0)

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

        # the same happens with a failure in the retrieval of an image
        info_media_entity = api["info_media_entity"]
        api["info_media_entity"] = lambda *args, **kwargs: self._fail()

        self.assertRaises(
            appier.OperationalError, lambda: bot.sync_product_single(product)
        )
        self.assertEqual(product.reload().short_description, "product")

        api["info_media_entity"] = info_media_entity
        bot.sync_product_single(product)

        self.assertEqual(product.reload().short_description, "changed")

    def test_sync_product_single_measurement(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # a measurement whose code changed in Omni is refused, as it would be
        # created again with the new code and its stock counted twice, and so
        # is one moved to another product, that would be changed by the sync
        product = budy.Product.get(product_id="P1")
        catalogue["products"][100]["name"] = "changed"
        sub_product = dict(catalogue["sub_products"][200])
        for values in (
            dict(company_product_code="P1-11"),
            dict(product=catalogue["products"][101], company_product_code="P2-10"),
            dict(product=catalogue["products"][101]),
        ):
            catalogue["sub_products"][200] = dict(sub_product, **values)

            try:
                bot.sync_product_single(product)
            except appier.OperationalError as exception:
                self.assertEqual(exception.code, 409)
            else:
                self.fail("sync of a changed measurement not refused")

            product = product.reload()

            self.assertEqual(product.short_description, "product")
            self.assertEqual(product.quantity_hand, 5.0)
            self.assertEqual(budy.Measurement.count(), 1)

        self.assertEqual(self._get_lock("P1") or 0.0, 0.0)

        # one that no longer exists (still referenced by the product) doesn't
        # keep the product and the remaining ones from being synced
        catalogue["sub_products"][200] = sub_product
        measurement = budy.Measurement(
            name="size", value=99, quantity_hand=3.0, price=30.0, product=product
        )
        measurement.save()
        product.measurements.append(measurement)
        product.save()
        measurement._get_store().remove({"_id": measurement._id})
        bot.sync_product_single(product.reload())
        product = product.reload()

        self.assertEqual(product.short_description, "changed")
        self.assertEqual(product.quantity_hand, 5.0)

    def test_sync_product_single_failure(self):
        api, catalogue = self._build_catalogue()
        catalogue["sub_products"][201] = dict(
            catalogue["sub_products"][200],
            object_id=201,
            company_product_code="P1-12",
        )
        catalogue["store"][201] = dict(catalogue["store"][200])
        bot = self._build_bot(api)
        bot.sync_products_store()

        product = budy.Product.get(product_id="P1")

        self.assertEqual(product.quantity_hand, 10.0)

        # a failure halfway through the measurements is raised, with the stock
        # of the product being the one of its (partly synced) measurements and
        # the data already changed not overwritten with an older one
        for merchandise in catalogue["store"].values():
            merchandise["stock_on_hand"] = 8.0
        sync_sub_product = bot.sync_sub_product

        def sync_sub_product_failure(merchandise, **kwargs):
            if merchandise["object_id"] == 201:
                self._fail()
            sync_sub_product(merchandise, **kwargs)

        bot.sync_sub_product = sync_sub_product_failure
        timestamp = time.time()

        self.assertRaises(
            appier.OperationalError, lambda: bot.sync_product_single(product)
        )

        product = product.reload(rules=False)

        self.assertEqual(product.quantity_hand, 13.0)
        self.assertEqual(product.omni_sync >= timestamp, True)
        self.assertEqual(product.omni_sync_measurements >= timestamp, True)
        self.assertEqual(self._get_lock("P1") or 0.0, 0.0)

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
        messages = []
        merchandise["name"] = "newer"
        product = budy.Product.get(product_id="P2")
        product._set_fields(omni_sync=100.0)
        bot.owner = appier.MockObject(
            logger=appier.MockObject(
                info=lambda message: messages.append(("info", message)),
                warn=lambda message: messages.append(("warn", message)),
            )
        )
        bot.sync_product_safe(merchandise, timestamp=100.0)

        self.assertEqual(product.reload().short_description, "changed")
        self.assertEqual(
            messages,
            [
                (
                    "info",
                    "Skipping product 101 - Product synced by hand in the meantime ...",
                )
            ],
        )

        bot.sync_product_safe(merchandise, timestamp=101.0)

        self.assertEqual(product.reload().short_description, "newer")

        # a conflict that is not the one of the lock (eg: of a request) is not
        # taken for it, being logged as any other problem
        def info_media_entity_conflict(*args, **kwargs):
            raise appier.HTTPError(None, code=409, message="Conflict")

        del messages[:]
        api["info_media_entity"] = info_media_entity_conflict
        bot.sync_product_safe(merchandise)

        self.assertEqual(messages[0][0], "warn")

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

    def test_sync_images(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        buffer = appier.legacy.BytesIO()
        Image.new("RGB", (32, 32), "white").save(buffer, format="png")
        contents = buffer.getvalue()

        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        media = [
            dict(
                object_id=index,
                modify_date=1,
                secret="secret-%d" % index,
                label="label.png",
                position=index,
                dimensions="original",
            )
            for index in (1, 2)
        ]
        catalogue["media"][101] = media
        api["get_media_url"] = lambda secret: secret

        urls = []

        def get(url):
            urls.append(url)
            return contents

        thumbnail_s = budy.Media.thumbnail_s

        def thumbnail_failure(self, *args, **kwargs):
            if kwargs["suffix"] == "large":
                raise appier.OperationalError(message="Problem resizing")
            return thumbnail_s(self, *args, **kwargs)

        _get = appier.get
        appier.get = get
        try:
            # a failure while an image is being resized is raised, with the
            # following sync using what was already stored, downloading again
            # none of the originals and leaving nothing duplicated
            budy.Media.thumbnail_s = thumbnail_failure
            try:
                self.assertRaises(appier.OperationalError, lambda: bot.sync_images(101))
            finally:
                budy.Media.thumbnail_s = thumbnail_s

            images = bot.sync_images(101)

            self.assertEqual(urls, ["secret-1", "secret-2"])
            self.assertEqual(len(images), 10)
            self.assertEqual(budy.Media.count(), 10)
            self.assertEqual([image.order for image in images], [1] * 5 + [2] * 5)
            self.assertEqual(
                [image.size for image in images[:5]],
                ["thumbnail", "thumbnail_2x", "large", "large_2x", "original"],
            )
            for image, size in zip(images, (260, 540, 540, 1080, 32)):
                buffer = appier.legacy.BytesIO(image.reload(rules=False).file.data)
                self.assertEqual(Image.open(buffer).size, (size, size))

            # only an original that changed in Omni is downloaded again
            media[1]["modify_date"] = 2
            bot.sync_images(101)

            self.assertEqual(urls, ["secret-1", "secret-2", "secret-2"])
            self.assertEqual(budy.Media.count(), 15)
        finally:
            appier.get = _get

        # one with no images in Omni has nothing to be synced
        self.assertEqual(bot.sync_images(100), [])

    def test_sync_sub_product_safe(self):
        api, catalogue = self._build_catalogue()
        bot = self._build_bot(api)
        bot.sync_products_store()

        # data retrieved before the last sync by hand of the product is not
        # used for its measurements, while the one retrieved after it is
        merchandise = dict(catalogue["sub_products"][200], stock_on_hand=8.0)
        product = budy.Product.get(product_id="P1")
        product._set_fields(omni_sync_measurements=100.0)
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

        # a sync by hand that ends right before the lock is taken is noticed,
        # as its time is only verified once the product is locked
        timestamp = time.time()
        product._set_fields(omni_sync=0.0)
        _lock_omni = budy.Product._lock_omni

        def _lock_omni_race(self):
            self._set_fields(omni_sync=timestamp + 1.0)
            _lock_omni(self)

        budy.Product._lock_omni = _lock_omni_race
        try:
            self.assertRaises(
                appier.OperationalError,
                lambda: bot.lock_product("P1", timestamp=timestamp),
            )
        finally:
            budy.Product._lock_omni = _lock_omni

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

    def _create_duplicated(self, product, orphan=False):
        # creates a measurement with the same Omni identifier of the one of the
        # product, being the oldest one, that is removed from its product (in
        # the data source, as it's not valid without one) if it's an orphan
        measurement = budy.Measurement(
            name="size", value=99, quantity_hand=3.0, price=30.0, product=product
        )
        measurement.meta = dict(object_id=200, modify_date=0)
        measurement.save()
        if orphan:
            store = measurement._get_store()
            store.update({"_id": measurement._id}, {"$set": dict(product=None)})
        else:
            product.measurements.append(measurement)
            product.save()
        return measurement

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
        bot = budy.OmniBot(owner=self.app, enabled=True, store=1)
        bot.api = api
        return bot

    def _build_scheduler(self, api):
        # builds a scheduler (with a thread of its own) that only runs the bot
        # of the sync, registering the start and the end of each one of its runs
        scheduler = budy.Scheduler(self.app)
        scheduler.omni_bot = self._build_bot(api)
        scheduler.tracking_bot.enabled = False
        scheduler.pickup_bot.enabled = False
        scheduler.started, scheduler.ended = [], []
        tick = scheduler.tick

        def _tick():
            scheduler.started.append(time.time())
            try:
                tick()
            finally:
                scheduler.ended.append(time.time())

        scheduler.tick = _tick
        return scheduler

    def _awake(self, scheduler):
        # awakes the scheduler until another run starts, as the request to awake
        # it is lost while it's not idle, and waits for the end of that run
        count = len(scheduler.started) + 1
        self._wait(lambda: scheduler.awake() or len(scheduler.started) >= count)
        self._wait(lambda: len(scheduler.ended) >= count)

    def _wait(self, condition):
        # waits for the condition to be met, failing in case it takes too long
        limit = time.time() + 10.0
        while not condition():
            self.assertEqual(time.time() < limit, True)
            time.sleep(0.001)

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
            requests=[],
            hook=None,
        )

        def get_entity(name, object_id):
            catalogue["calls"].append(object_id)
            catalogue["time"] = time.time()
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

        def list_store_merchandise(
            store_id=None, start_record=0, number_records=100, **kwargs
        ):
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
            return merchandise[start_record : start_record + number_records]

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

        def register(name, method):
            # runs the hook of the catalogue (if any) in every request, once its
            # result is ready, so that it's able to fail the request or to run
            # something else before its (then older) result is received
            def _method(*args, **kwargs):
                result = method(*args, **kwargs)
                catalogue["requests"].append(name)
                if catalogue["hook"]:
                    catalogue["hook"](len(catalogue["requests"]) - 1)
                return result

            return _method

        methods = dict(
            get_product=lambda object_id: get_entity("products", object_id),
            get_sub_product=lambda object_id: get_entity("sub_products", object_id),
            list_store_merchandise=list_store_merchandise,
            list_inventory_lines=list_inventory_lines,
            info_media_entity=lambda object_id, dimensions=None: catalogue["media"].get(
                object_id, []
            ),
        )
        api = appier.MockObject(
            **dict((name, register(name, method)) for name, method in methods.items())
        )
        return api, catalogue

    def _change_catalogue(self, catalogue, index):
        # changes every product of the catalogue, with values that are not the
        # ones of any other index, so that the ones of each change are known
        for product in catalogue["products"].values():
            product["name"] = "product %d" % index
        for merchandise in catalogue["store"].values():
            merchandise.update(
                stock_on_hand=10.0 + index, retail_price=20.0 + index, price=16.0
            )

    def _run(self, bot, catalogue, hook=None, index=None):
        # runs a complete cycle of the bot, with the hook only called in the
        # request with the provided index (the first one being zero), returning
        # the exception that stopped it (if any) and if the hook was called
        called = []

        def _hook(_index):
            if not _index == index:
                return
            called.append(_index)
            catalogue["hook"] = None
            hook()

        del catalogue["requests"][:]
        catalogue["hook"] = _hook if hook else None
        try:
            bot.tick()
        except Exception as exception:
            return exception, called
        finally:
            catalogue["hook"] = None
        return None, called

    def _indexes(self, count):
        # retrieves the indexes of the requests of a run to be tested, every
        # one of them with MongoDB and only some with any other engine (eg:
        # TinyDB, that stores the complete data in every save), as much slower
        return range(count) if budy.Product._is_mongo() else range(0, count, 4)

    def _verify(self, catalogue, names=None):
        # verifies that the products in the data source are the ones of the
        # catalogue, with none of them duplicated, missing or left locked, the
        # stock of a product with sub products being the sum of theirs
        products = dict(
            (product.product_id, product) for product in budy.Product.find()
        )

        self.assertEqual(budy.Product.count(), len(catalogue["products"]))
        self.assertEqual(budy.Measurement.count(), len(catalogue["sub_products"]))

        for object_id, entity in catalogue["products"].items():
            code = entity["company_product_code"]
            if names and not code in names:
                continue
            self._verify_product(catalogue, products[code], object_id)

    def _verify_product(self, catalogue, product, object_id):
        store = catalogue["store"]
        sub_products = dict(
            (int(sub_product["company_product_code"].split("-")[1]), _object_id)
            for _object_id, sub_product in catalogue["sub_products"].items()
            if sub_product["product"]["company_product_code"] == product.product_id
        )
        measurements = dict(
            (measurement.value, measurement) for measurement in product.measurements
        )
        stocks = [
            store[_object_id]["stock_on_hand"]
            for _object_id in sub_products.values() or [object_id]
        ]
        name = catalogue["products"][object_id]["name"]

        self.assertEqual(product.short_description, name)
        self.assertEqual(product.quantity_hand, sum(stocks))
        self.assertEqual(product.price, store[object_id]["retail_price"])
        self.assertEqual(self._get_lock(product.product_id) or 0.0, 0.0)
        self.assertEqual(len(product.measurements), len(sub_products))
        self.assertEqual(set(measurements), set(sub_products))
        for value, _object_id in sub_products.items():
            measurement = measurements[value]

            self.assertEqual(
                measurement.quantity_hand, store[_object_id]["stock_on_hand"]
            )
            self.assertEqual(measurement.price, store[_object_id]["retail_price"])

    def _race(self, bot, name, product_id):
        # syncs the product by hand, with newer data, while the next request of
        # the provided method is running, once its (older) result is ready
        method = bot.api[name]

        def method_race(object_id):
            result = method(object_id)
            bot.api[name] = method
            product = budy.Product.get(product_id=product_id)
            entity = method(object_id)
            values = dict(entity, name="by hand", weight=3.0)
            bot.api[name] = lambda object_id: dict(values)
            bot.store, store = None, bot.store
            try:
                bot.sync_product_single(product)
            finally:
                bot.api[name], bot.store = method, store
            return result

        bot.api[name] = method_race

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
