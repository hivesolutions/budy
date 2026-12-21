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

import json
import logging
import unittest

import appier
import appier_extras

import budy

from budy import barcode


class PickupAPITest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)
        appier.conf_s("PICKUP_TRANSFER", True)

    def tearDown(self):
        appier.conf_r("PICKUP_TRANSFER")
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_tag(self):
        pickup = self._create_pickup()
        pickup.dispatch_s()

        headers = self._login()

        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        # the tag shows the stores, the transfer with its transport slip
        # and ATCUD, the order and the items, with their barcodes
        self.assertEqual(response.code, 200)
        self.assertIn("Store pickup", data)
        self.assertIn("sul", data)
        self.assertIn("norte", data)
        self.assertIn("TRF00001", data)
        self.assertIn("TRS00001", data)
        self.assertIn("ABCD1234-00001", data)
        self.assertIn(pickup.order.reference, data)
        self.assertIn(barcode.to_svg(barcode.code128("TRF00001")), data)
        self.assertIn(barcode.to_svg(barcode.code128(pickup.order.reference)), data)

        # the item with a valid UPC-A code is encoded as so, the other one
        # as a Code 128 of its SKU
        self.assertIn(barcode.to_svg(barcode.upca("036000291452")), data)
        self.assertIn(barcode.to_svg(barcode.code128("0202ARG0003")), data)
        self.assertIn("Contents " + appier.legacy.unichr(0xB7) + " 3<", data)

    def test_tag_carried(self):
        appier.conf_s("PICKUP_TRANSFER", False)
        pickup = self._create_pickup()
        pickup.dispatch_s()

        headers = self._login()

        # a pickup carried with no Omni transfer has a tag with the stores
        # and its order (scanned on arrival), with no transfer nor slip
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        self.assertEqual(response.code, 200)
        self.assertIn("Store pickup", data)
        self.assertNotIn("Transport Slip", data)
        self.assertIn(barcode.to_svg(barcode.code128(pickup.order.reference)), data)

    def test_tag_reserve(self):
        pickup = self._create_pickup(source=10)

        headers = self._login()

        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        # an in-store reservation gets a hold tag, with no transfer
        self.assertEqual(response.code, 200)
        self.assertIn("Hold in store", data)
        self.assertNotIn("Transport Slip", data)
        self.assertIn(barcode.to_svg(barcode.code128(pickup.order.reference)), data)

    def test_tag_size(self):
        norte = budy.Store(name="norte", currency_code="EUR")
        norte.meta = dict(omni_id=10)
        norte.save()

        product = budy.Product(
            short_description="ring",
            gender="Female",
            price=10.0,
            sku="0202ARG0003",
        )
        product.save()
        for value, object_id in ((12, 900), (14, 901)):
            measurement = budy.Measurement(
                name="size",
                value=value,
                value_s=str(value),
                price=10.0,
                quantity_hand=5.0,
                product=product,
            )
            measurement.meta = dict(
                object_id=object_id,
                company_product_code="0202ARG0003-%03d" % value,
                stocks=[dict(store_id=10, stock_on_hand=5)],
            )
            measurement.save()
            product.measurements.append(measurement)
        product.save()

        order = budy.Order()
        order.save()
        for value in (12, 14):
            order_line = budy.OrderLine(quantity=1.0, size=value, scale=1)
            order_line.product = product
            order_line.save()
            order.add_line_s(order_line)
        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()
        order.shipping_address = address
        order.billing_address = address
        order.email = "username@email.com"
        order.store = norte
        order.save()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()
        pickup = budy.Pickup.create_s(order)

        headers = self._login()

        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        # each size has the code of its own (as sourced and sent), not the
        # one of the product, shared by its sizes
        self.assertEqual(response.code, 200)
        self.assertIn(barcode.to_svg(barcode.code128("0202ARG0003-012")), data)
        self.assertIn(barcode.to_svg(barcode.code128("0202ARG0003-014")), data)
        self.assertNotIn(barcode.to_svg(barcode.code128("0202ARG0003")), data)

    def test_tag_unencodable(self):
        pickup = self._create_pickup(source=10)
        product = pickup.order.lines[0].product
        product.sku = "ANEL" + appier.legacy.unichr(0xC9)
        product.save()

        headers = self._login()

        # a code that can't be encoded (eg: with an accented letter) is
        # shown with no barcode, instead of failing the whole tag
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        self.assertEqual(response.code, 200)
        self.assertIn(product.sku, data)
        self.assertEqual(data.count('class="tag-item-barcode"'), 1)

    def test_tag_sync(self):
        pickup = self._create_pickup()
        calls = []

        def get_transfer(object_id):
            calls.append(object_id)
            if len(calls) == 1:
                raise appier.OperationalError(message="Omni is unavailable")
            return dict(
                object_id=object_id,
                identifier="TRF00001",
                transportation_slip=dict(identifier="TRS00001", atcud="LATE-00001"),
            )

        self.app.omni_api["get_transfer"] = get_transfer
        pickup.dispatch_s()

        headers = self._login()

        # the transport slip not yet issued when the pickup was dispatched
        # is retrieved for the tag, once (as it's then kept)
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        self.assertEqual(response.code, 200)
        self.assertIn("LATE-00001", response.data.decode("utf-8"))

        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        self.assertEqual(response.code, 200)
        self.assertEqual(calls, [1, 1])

    def test_tag_invalid(self):
        pickup = self._create_pickup()

        response = self.app.get("/api/pickups/%d/tag" % pickup.id)

        self.assertEqual(response.code, 403)
        self.assertNotIn(b"Store pickup", response.data)

        headers = self._login()

        response = self.app.get("/api/pickups/9999/tag", headers=headers)

        self.assertEqual(response.code, 404)

    def test_tag_pdf(self):
        pickup = self._create_pickup()

        headers = self._login()

        # the PDF is rendered by the headless service, from the tag page,
        # with the size of the page of the tag (a 100 x 150 mm label)
        try:
            appier.conf_s("BUDY_HEADLESS_URL", "https://headless.example.com")
            appier.conf_s("BUDY_HEADLESS_KEY", "secret")
            response = self.app.get(
                "/api/pickups/%d/tag.pdf" % pickup.id, headers=headers
            )
        finally:
            appier.conf_r("BUDY_HEADLESS_URL")
            appier.conf_r("BUDY_HEADLESS_KEY")

        location = response.headers["Location"]
        self.assertEqual(response.code, 303)
        self.assertEqual(location.startswith("https://headless.example.com?"), True)
        self.assertIn("prefer_css_page_size=1", location)
        self.assertIn("format=pdf", location)
        self.assertIn("key=secret", location)
        self.assertIn(
            appier.legacy.quote("/api/pickups/%d/tag?skey=" % pickup.id, safe=""),
            location,
        )

        # with no key for the headless service there's no PDF
        response = self.app.get("/api/pickups/%d/tag.pdf" % pickup.id, headers=headers)
        self.assertNotEqual(response.code, 303)

    def _login(self):
        account = appier_extras.admin.Account(
            username="admin",
            email="admin@admin.com",
            password=appier_extras.admin.Account.generate("password"),
            type=appier_extras.admin.Account.ADMIN_TYPE,
            enabled=True,
        )
        account.save(validate=False)
        response = self.app.get(
            "/api/admin/login", query="username=admin&password=password"
        )
        self.assertEqual(response.code, 200)
        session_id = json.loads(response.data.decode("utf-8"))["session_id"]
        return [("X_SESSION_ID", session_id)]

    def _create_pickup(self, source=20):
        norte = budy.Store(name="norte", currency_code="EUR")
        norte.meta = dict(omni_id=10)
        norte.save()
        sul = budy.Store(name="sul", currency_code="EUR")
        sul.meta = dict(omni_id=20)
        sul.save()

        first = budy.Product(
            short_description="ring",
            gender="Female",
            price=10.0,
            quantity_hand=10.0,
            sku="0202ARG0003",
            upc="OJBMSL03G",
        )
        first.meta = dict(
            object_id=100, stocks=[dict(store_id=source, stock_on_hand=5)]
        )
        first.save()
        second = budy.Product(
            short_description="watch",
            gender="Female",
            price=10.0,
            quantity_hand=10.0,
            sku="OSW4197BL61L",
            upc="036000291452",
        )
        second.meta = dict(
            object_id=101, stocks=[dict(store_id=source, stock_on_hand=5)]
        )
        second.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        order = budy.Order()
        order.save()
        for product, quantity in ((first, 1.0), (second, 2.0)):
            order_line = budy.OrderLine(quantity=quantity)
            order_line.product = product
            order_line.save()
            order.add_line_s(order_line)
        order.shipping_address = address
        order.billing_address = address
        order.email = "username@email.com"
        order.store = norte
        order.save()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()

        def create_transfer(payload):
            return dict(object_id=1, identifier="TRF00001")

        self.app.omni_api = appier.MockObject(
            create_transfer=create_transfer,
            get_transfer=lambda object_id: dict(
                object_id=object_id,
                identifier="TRF00001",
                transportation_slip=dict(identifier="TRS00001", atcud="ABCD1234-00001"),
            ),
        )

        return budy.Pickup.create_s(order)
