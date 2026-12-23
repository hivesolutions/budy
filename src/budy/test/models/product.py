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
import time
import unittest

import appier

import budy


class ProductTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_create_names(self):
        # the fields that control the sync from Omni are not part of the forms
        # of the admin, that would set them to the values of when it was opened
        for names in (budy.Product.create_names(), budy.Product.update_names()):
            self.assertEqual("short_description" in names, True)
            self.assertEqual("omni_lock" in names, False)
            self.assertEqual("omni_sync" in names, False)
            self.assertEqual("omni_sync_measurements" in names, False)

    def test_add_remove_images(self):
        file = appier.typesf.ImageFile(dict(name="name", data="data", mime="mime"))

        media_1 = budy.Media(
            description="description", label="label", order=1, file=file
        )
        media_1.save()

        media_2 = budy.Media(
            description="description", label="label", order=1, file=file
        )
        media_2.save()

        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        self.assertEqual(len(product.images), 0)

        product.add_image_s(media_1)

        self.assertEqual(len(product.images), 1)
        self.assertEqual(product.images[0].id, media_1.id)

        product.add_image_s(media_1)

        self.assertEqual(len(product.images), 1)
        self.assertEqual(product.images[0].id, media_1.id)

        product.add_image_s(media_2)

        self.assertEqual(len(product.images), 2)
        self.assertEqual(product.images[0].id, media_1.id)
        self.assertEqual(product.images[1].id, media_2.id)

        product = product.reload()

        self.assertEqual(len(product.images), 2)
        self.assertEqual(product.images[0].id, media_1.id)
        self.assertEqual(product.images[1].id, media_2.id)

        product.remove_image_s(media_1)

        self.assertEqual(len(product.images), 1)
        self.assertEqual(product.images[0].id, media_2.id)

        product.remove_image_s(media_1)

        self.assertEqual(len(product.images), 1)
        self.assertEqual(product.images[0].id, media_2.id)

        product.remove_image_s(media_2)

        self.assertEqual(len(product.images), 0)

        product = product.reload()

        self.assertEqual(len(product.images), 0)

    def test_measurements(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=None
        )
        product.save()

        measurement = budy.Measurement(
            name="size",
            value=12,
            value_s="12",
            price=None,
            quantity_hand=2.0,
            product=product,
        )
        measurement.save()

        self.assertEqual(product.quantity_hand, None)
        self.assertEqual(measurement.product.id, 1)
        self.assertEqual(measurement.product.id, product.id)

        product.measurements.append(measurement)
        product.save()

        self.assertEqual(product.quantity_hand, 2.0)
        self.assertEqual(len(product.measurements), 1)

        measurement = measurement.reload()

        self.assertEqual(measurement.product.id, 1)
        self.assertEqual(measurement.product.id, product.id)
        self.assertEqual(len(measurement.product.measurements), 1)

        result = product.get_measurement(12, name="size")

        self.assertEqual(result.id, 1)
        self.assertEqual(result.name, "size")
        self.assertEqual(result.value, 12)
        self.assertEqual(result.value_s, "12")
        self.assertEqual(result.price, None)
        self.assertEqual(result.quantity_hand, 2.0)
        self.assertEqual(result.product.id, 1)
        self.assertEqual(result.product.short_description, "product")
        self.assertEqual(result.product.quantity_hand, 2.0)
        self.assertEqual(len(result.product.measurements), 1)

        measurement.delete()

        product = product.reload()

        self.assertEqual(len(product.measurements), 0)

    def test_labels(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=None
        )
        product.save()

        collection = budy.Collection(name="collection", new_in=True)
        collection.save()

        self.assertEqual(product.labels, [])
        self.assertEqual(len(product.collections), 0)
        self.assertEqual(collection.new_in, True)
        self.assertEqual(collection.labels, ["new_in"])

        product.add_collection_s(collection)

        self.assertEqual(product.labels, ["new_in"])
        self.assertEqual(len(product.collections), 1)
        self.assertEqual(product.collections[0].id, collection.id)

        product.save()

        self.assertEqual(product.labels, ["new_in"])
        self.assertEqual(len(product.collections), 1)
        self.assertEqual(product.collections[0].id, collection.id)

        collection.labels.append("extra")
        collection.save()

        self.assertEqual(product.labels, ["new_in"])
        self.assertEqual(len(product.collections), 1)
        self.assertEqual(product.collections[0].id, collection.id)
        self.assertEqual(collection.new_in, True)
        self.assertEqual(collection.labels, ["new_in", "extra"])

        product = product.reload()
        product.save()

        self.assertEqual(product.labels, ["new_in", "extra"])
        self.assertEqual(len(product.collections), 1)
        self.assertEqual(product.collections[0].id, collection.id)

        collection.labels.remove("extra")
        collection.save()

        product = product.reload()
        product.save()

        self.assertEqual(product.labels, ["new_in"])
        self.assertEqual(len(product.collections), 1)
        self.assertEqual(product.collections[0].id, collection.id)

        collection.exclusive = True
        collection.save()

        self.assertEqual(product.labels, ["new_in"])
        self.assertEqual(len(product.collections), 1)
        self.assertEqual(product.collections[0].id, collection.id)
        self.assertEqual(collection.new_in, True)
        self.assertEqual(collection.exclusive, True)
        self.assertEqual(collection.labels, ["new_in", "exclusive"])

        product = product.reload()
        product.save()

        self.assertEqual(product.labels, ["new_in", "exclusive"])
        self.assertEqual(len(product.collections), 1)
        self.assertEqual(product.collections[0].id, collection.id)

    def test_sync_omni_s(self):
        product = budy.Product(
            short_description="product",
            product_id="P1",
            gender="Male",
            price=10.0,
            quantity_hand=10.0,
        )
        product.meta = dict(object_id=100)
        product.save()

        calls = []

        def get_product(object_id):
            calls.append(object_id)
            return dict(
                _class="Product",
                object_id=100,
                modify_date=1,
                company_product_code="P1",
                upc="P1",
                ean=None,
                weight=None,
                metadata=dict(),
                name="changed",
                description="description",
                stock_on_hand=0.0,
                retail_price=0.0,
                price=0.0,
            )

        self.app.omni_api = appier.MockObject(
            get_product=get_product,
            info_media_entity=lambda object_id, dimensions=None: [],
        )

        # the operation is available in the admin, with the sync of the sizes
        # as an option (set by default), and uses the client of the application
        operation = budy.Product.operation("sync_omni_s")

        self.assertEqual(operation["name"], "Sync Omni")
        self.assertEqual(operation["level"], 2)
        self.assertEqual(
            operation["parameters"], (("Sizes", "measurements", bool, True),)
        )

        # with no store set the stock and the prices are kept
        product.sync_omni_s()
        product = product.reload()

        self.assertEqual(calls, [100])
        self.assertEqual(product.short_description, "changed")
        self.assertEqual(product.quantity_hand, 10.0)
        self.assertEqual(product.price, 10.0)

        # the fields that control the sync are private, so that they are not
        # part of the product returned by the API
        product = budy.Product.get(id=product.id, map=True)

        self.assertEqual("omni_lock" in product, False)
        self.assertEqual("omni_sync" in product, False)

        # neither are they set from the data of a request, that would be able
        # to keep the product out of the sync of the catalogue
        product = budy.Product.new(
            dict(short_description="product", omni_lock=1.0, omni_sync=1.0),
            build=False,
            fill=False,
        )

        self.assertEqual(product.short_description, "product")
        self.assertEqual("omni_lock" in product.model, False)
        self.assertEqual("omni_sync" in product.model, False)

    def test_discount(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=None
        )
        product.save()

        self.assertEqual(product.price, 10.0)
        self.assertEqual(product.price_compare, 0.0)
        self.assertEqual(product.discount, 0.0)
        self.assertEqual(product.discount_percent, 0.0)
        self.assertEqual(product.is_discounted, False)

        product.price_compare = 16.0
        product.save()

        product = product.reload()

        self.assertEqual(product.price, 10.0)
        self.assertEqual(product.price_compare, 16.0)
        self.assertEqual(product.discount, 6.0)
        self.assertEqual(product.discount_percent, 37.5)
        self.assertEqual(product.is_discounted, True)

        product.price_compare = 20.0
        product.save()

        product = product.reload()

        self.assertEqual(product.price, 10.0)
        self.assertEqual(product.price_compare, 20.0)
        self.assertEqual(product.discount, 10.0)
        self.assertEqual(product.discount_percent, 50.0)
        self.assertEqual(product.is_discounted, True)

    def test_lock_omni(self):
        if not budy.Product._is_mongo():
            self.skipTest("The lock of the syncs needs MongoDB")

        # a product stored before the lock existed (with no value for it) is
        # locked, a second lock of it being refused until it's released
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()
        store = product._get_store()
        store.update({"_id": product._id}, {"$unset": dict(omni_lock=1)})
        product = product.reload()
        other = product.reload()
        product._lock_omni()

        self.assertRaises(appier.OperationalError, other._lock_omni)

        product._unlock_omni()
        other._lock_omni()

        self.assertRaises(appier.OperationalError, product._lock_omni)

        # a stale lock (eg: as the process that held it was killed) is taken
        # by another sync, and is not released by the one that lost it
        timeout = budy.models.product.OMNI_TIMEOUT
        other._set_fields(omni_lock=time.time() - timeout - 1.0)
        product._lock_omni()
        other._unlock_omni()

        self.assertRaises(appier.OperationalError, other._lock_omni)
