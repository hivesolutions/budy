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

import time
import base64
import logging
import unittest

import appier
import appier_extras

import budy

from budy import barcode

try:
    from PIL import Image
except ImportError:
    Image = None


class PickupTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)
        appier.conf_s("PICKUP_TRANSFER", True)
        self._create_event("http")
        self.notifications = []
        self.handlers = []
        self._notify_g = appier_extras.admin.Event.__dict__.get("notify_g", None)
        appier_extras.admin.Event.notify_g = classmethod(
            lambda cls, name, handlers=None, arguments=None: (
                self.notifications.append((name, arguments["params"])),
                self.handlers.extend(handlers),
            )
        )

    def tearDown(self):
        appier.conf_r("PICKUP_TRANSFER")
        if self._notify_g == None:
            del appier_extras.admin.Event.notify_g
        else:
            appier_extras.admin.Event.notify_g = self._notify_g
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_create(self):
        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 2})
        order = self._create_order(norte, [(product, 1.0)])

        pickup = budy.Pickup.create_s(order)
        pickup = budy.Pickup.get(id=pickup.id, rules=False)

        # the pickup store holds every item, so they're reserved there,
        # with no transfer, and the customer gets a 6 digit code
        self.assertEqual(pickup.order.id, order.id)
        self.assertEqual(pickup.store.id, norte.id)
        self.assertEqual(pickup.source.id, norte.id)
        self.assertEqual(pickup.mode, "reserve")
        self.assertEqual(pickup.status, "reserved")
        self.assertEqual(len(pickup.code), 6)
        self.assertEqual(pickup.code.isdigit(), True)
        self.assertEqual([event["status"] for event in pickup.events], ["reserved"])

        # the code is a secret, not returned by the regular retrieval
        pickup = budy.Pickup.get(id=pickup.id)
        self.assertRaises(AttributeError, getattr, pickup, "code")

    def test_create_fulfilment(self):
        norte = self._create_store("norte", 10)
        fulfilment = self._create_store("fulfilment", 20)
        other = self._create_store("other", 30)
        first = self._create_product(100, {10: 1, 20: 1, 30: 9})
        second = self._create_product(101, {20: 2, 30: 9})
        order = self._create_order(norte, [(first, 1.0), (second, 2.0)])

        # the fulfilment store holds every item, being preferred to the
        # store with the most stock
        try:
            appier.conf_s("PICKUP_FULFILMENT_STORE", fulfilment.id)
            pickup = budy.Pickup.create_s(order)
        finally:
            appier.conf_r("PICKUP_FULFILMENT_STORE")

        self.assertEqual(pickup.source.id, fulfilment.id)
        self.assertEqual(pickup.mode, "transfer")
        self.assertEqual(pickup.status, "to_dispatch")
        self.assertNotEqual(pickup.source.id, other.id)

    def test_create_stock(self):
        norte = self._create_store("norte", 10)
        fulfilment = self._create_store("fulfilment", 20)
        small = self._create_store("small", 30)
        large = self._create_store("large", 40)
        reserved = self._create_store("reserved", 50)
        self._create_store("unmapped", None)
        first = self._create_product(
            100,
            {10: 1, 20: 0, 30: 1, 40: 5, 50: (9, 9)},
        )
        second = self._create_product(101, {10: 0, 30: 2, 40: 3, 50: (9, 8)})
        order = self._create_order(norte, [(first, 1.0), (second, 1.0), (second, 1.0)])

        # the fulfilment store doesn't hold every item, so the store with
        # the most stock (on hand and not reserved) of them dispatches
        # them, the lines of the same product being summed
        try:
            appier.conf_s("PICKUP_FULFILMENT_STORE", fulfilment.id)
            pickup = budy.Pickup.create_s(order)
        finally:
            appier.conf_r("PICKUP_FULFILMENT_STORE")

        self.assertEqual(pickup.source.id, large.id)
        self.assertEqual(pickup.mode, "transfer")
        self.assertEqual(pickup.status, "to_dispatch")
        self.assertNotEqual(pickup.source.id, small.id)
        self.assertNotEqual(pickup.source.id, reserved.id)

    def test_create_source(self):
        norte = self._create_store("norte", 10)
        self._create_store("sul", 20)
        first = self._create_product(100, {10: 1})
        second = self._create_product(101, {20: 1})
        order = self._create_order(norte, [(first, 1.0), (second, 1.0)])

        # no single store holds every item, so the pickup waits for a
        # source to be assigned (by hand), as an order is never split
        pickup = budy.Pickup.create_s(order)

        self.assertEqual(pickup.source, None)
        self.assertEqual(pickup.mode, None)
        self.assertEqual(pickup.status, "to_source")

        # a product not imported from Omni (with no object ID nor stock)
        # can't be sourced, the pickup also waiting for a source
        unknown = self._create_product(None, None)
        order = self._create_order(norte, [(unknown, 1.0)])
        pickup = budy.Pickup.create_s(order)

        self.assertEqual(pickup.status, "to_source")

    def test_create_disabled(self):
        norte = self._create_store("norte", 10)
        sul = self._create_store("sul", 20)
        este = self._create_store("este", 30)
        este.enabled = False
        este.save()
        product = self._create_product(100, {20: 1, 30: 5})
        order = self._create_order(norte, [(product, 1.0)])

        # a disabled store is never a source, even with the most stock or
        # as the fulfilment store
        try:
            appier.conf_s("PICKUP_FULFILMENT_STORE", este.id)
            pickup = budy.Pickup.create_s(order)
        finally:
            appier.conf_r("PICKUP_FULFILMENT_STORE")

        self.assertEqual(pickup.source.id, sul.id)
        self.assertEqual(pickup.status, "to_dispatch")

    def test_create_bot_store(self):
        norte = self._create_store("norte", 10)
        warehouse = self._create_store("warehouse", 50)
        product = self._create_product(100, {20: 1})

        # the store into which the sales are imported holds the stock on hand
        # of the product (not in its per-store stocks), every unit of it being
        # available, the units of the order itself (decremented by it) too
        try:
            appier.conf_s("OMNI_BOT_STORE", 50)
            appier.conf_s("PICKUP_FULFILMENT_STORE", warehouse.id)
            other = self._create_order(norte, [(product, 1.0)])
            other.inventory_decremented = False
            other.save()
            order = self._create_order(norte, [(product, 9.0)])
            pickup = budy.Pickup.create_s(order)

            self.assertEqual(budy.Product.get(id=product.id).quantity_hand, 0.0)
            self.assertEqual(pickup.source.id, warehouse.id)
            self.assertEqual(pickup.status, "to_dispatch")

            # while an order whose units are not decremented from the stock on
            # hand finds none of them left there
            pickup = budy.Pickup.create_s(budy.Order.get(id=other.id))

            self.assertEqual(pickup.source, None)
            self.assertEqual(pickup.status, "to_source")
        finally:
            appier.conf_r("OMNI_BOT_STORE")
            appier.conf_r("PICKUP_FULFILMENT_STORE")

    def test_create_invalid(self):
        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 1})

        order = self._create_order(norte, [(product, 1.0)], paid=False)
        self.assertRaises(appier.AssertionError, budy.Pickup.create_s, order)

        order = self._create_order(None, [(product, 1.0)])
        self.assertRaises(appier.AssertionError, budy.Pickup.create_s, order)

        # an order has a single pickup, a new one being refused
        order = self._create_order(norte, [(product, 1.0)])
        budy.Pickup.create_s(order)
        self.assertRaises(appier.AssertionError, budy.Pickup.create_s, order)
        self.assertEqual(budy.Pickup.count(order=order.id), 1)

        # an order imported into Seeplus is run by it, with no pickup, even
        # when imported through another (more recent) instance of the order
        order = self._create_order(norte, [(product, 1.0)])
        imported = budy.Order.get(id=order.id)
        imported.meta.update(seeplus_id="S1", seeplus_timestamp=time.time())
        imported.save()
        self.assertEqual(order.meta.get("seeplus_timestamp", None), None)
        self.assertRaises(appier.AssertionError, budy.Pickup.create_s, order)
        self.assertEqual(budy.Pickup.count(order=order.id), 0)

        # and so are a canceled order and one already delivered
        order = self._create_order(norte, [(product, 1.0)])
        order.mark_canceled_s()
        self.assertRaises(appier.AssertionError, budy.Pickup.create_s, order)

        order = self._create_order(norte, [(product, 1.0)])
        order.mark_sent_s()
        order.mark_received_s()
        self.assertRaises(appier.AssertionError, budy.Pickup.create_s, order)
        self.assertEqual(budy.Pickup.count(order=order.id), 0)

    def test_scan(self):
        pickup = self._create_dispatched()
        order = pickup.order

        # the barcode of the transfer receives the pickup at the store
        pickup = budy.Pickup.scan_s(" TRF00001 ")

        self.assertEqual(pickup.status, "at_store")
        self.assertNotEqual(pickup.receive_date, None)

        # the barcode of the order also finds its pickup, already received
        self.assertRaises(appier.AssertionError, budy.Pickup.scan_s, order.reference)

        # an unknown barcode changes nothing
        self.assertRaises(appier.OperationalError, budy.Pickup.scan_s, "UNKNOWN")
        self.assertRaises(appier.OperationalError, budy.Pickup.scan_s, "")
        self.assertRaises(appier.OperationalError, budy.Pickup.scan_s, None)

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.status, "at_store")

    def test_scan_order(self):
        pickup = self._create_dispatched()

        pickup = budy.Pickup.scan_s(pickup.order.reference)

        self.assertEqual(pickup.status, "at_store")

        # an order with no pickup has nothing to receive
        product = self._create_product(100, {10: 1})
        order = self._create_order(None, [(product, 1.0)])
        self.assertRaises(appier.OperationalError, budy.Pickup.scan_s, order.reference)

    def test_scan_views(self):
        pickup = self._create_dispatched()
        este = self._create_store("este", 30)

        # an account restricted to another store (by the views of its roles)
        # can't receive the pickup, by its transfer nor by its order
        self.app.session["views"] = [dict(store=este.id)]
        try:
            self.assertRaises(appier.OperationalError, budy.Pickup.scan_s, "TRF00001")
            self.assertRaises(
                appier.OperationalError, budy.Pickup.scan_s, pickup.order.reference
            )
            self.assertEqual(budy.Pickup.get(id=pickup.id).status, "in_transit")

            # while the pickup store receives it
            self.app.session["views"] = [dict(store=pickup.store.id)]
            budy.Pickup.scan_s("TRF00001")
        finally:
            del self.app.session["views"]

        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "at_store")

    def test_find_barcode(self):
        pickup = self._create_dispatched()
        budy.Pickup.get(id=pickup.id).sync_transfer_s()

        # a pickup is found by the reference of its order (the code printed
        # in its tag), by the identifier of its transfer and by the QR code of
        # its transport slip (with its ATCUD), as printed in the tag and in
        # the slip according to AT rules
        qr_code = (
            "A:123456789*B:999999990*C:PT*D:GT*E:N*F:20261215*G:GT TRS/00001"
            "*H:ABCD1234-00001*I1:0*N:0.00*O:0.00*Q:abcd*R:0000"
        )
        self.assertEqual(budy.Pickup.find_barcode("TRF00001").id, pickup.id)
        self.assertEqual(budy.Pickup.find_barcode(" TRF00001 ").id, pickup.id)
        self.assertEqual(budy.Pickup.find_barcode(pickup.order.reference).id, pickup.id)
        self.assertEqual(budy.Pickup.find_barcode(qr_code).id, pickup.id)

        # an unknown barcode, QR code (of another document) or order with
        # no pickup finds nothing
        self.assertEqual(budy.Pickup.find_barcode("UNKNOWN"), None)
        self.assertEqual(budy.Pickup.find_barcode(""), None)
        self.assertEqual(budy.Pickup.find_barcode(None), None)
        self.assertEqual(
            budy.Pickup.find_barcode(qr_code.replace("ABCD1234-00001", "WXYZ-1")), None
        )
        product = self._create_product(100, {10: 1})
        order = self._create_order(None, [(product, 1.0)])
        self.assertEqual(budy.Pickup.find_barcode(order.reference), None)

    def test_statuses(self):
        self.assertEqual(budy.Pickup.statuses("to_prepare"), ("at_store", "reserved"))
        self.assertEqual(budy.Pickup.statuses("closed"), ("expired", "canceled"))
        self.assertEqual(budy.Pickup.statuses("ready"), ("ready",))
        self.assertEqual(budy.Pickup.statuses("unknown"), ())

    def test_assign_source(self):
        norte = self._create_store("norte", 10)
        sul = self._create_store("sul", 20)
        product = self._create_product(100, {})
        order = self._create_order(norte, [(product, 1.0)])
        pickup = budy.Pickup.create_s(order)

        self.assertEqual(pickup.status, "to_source")

        pickup.assign_source_s(sul)

        self.assertEqual(pickup.source.id, sul.id)
        self.assertEqual(pickup.mode, "transfer")
        self.assertEqual(pickup.status, "to_dispatch")

        # the pickup store as the source reserves the items there, as
        # picked in the admin (a reference to the store)
        reference = appier.reference("Store", name="id")
        pickup.assign_source_s(reference(norte.id))

        self.assertEqual(pickup.source.id, norte.id)
        self.assertEqual(pickup.mode, "reserve")
        self.assertEqual(pickup.status, "reserved")
        self.assertEqual(
            [event["status"] for event in pickup.events],
            ["to_source", "to_dispatch", "reserved"],
        )

        # an unknown store (or none) is refused, the source being kept
        self.assertRaises(
            appier.AssertionError, pickup.assign_source_s, reference(9999)
        )
        self.assertRaises(appier.AssertionError, pickup.assign_source_s, None)
        self.assertEqual(budy.Pickup.get(id=pickup.id).source.id, norte.id)

    def test_assign_source_invalid(self):
        pickup = self._create_dispatched()

        self.assertRaises(appier.AssertionError, pickup.assign_source_s, pickup.store)

    def test_dispatch(self):
        norte = self._create_store("norte", 10)
        sul = self._create_store("sul", 20)
        first = self._create_product(100, {20: 5})
        second = self._create_product(101, {20: 5})
        order = self._create_order(norte, [(first, 1.0), (second, 2.0), (first, 1.0)])
        api, payloads = self._build_api()

        pickup = budy.Pickup.create_s(order)
        pickup.dispatch_s()
        pickup = budy.Pickup.get(id=pickup.id)

        # the transfer goes from the source to the pickup store, with
        # a line per product (the lines of the same product summed) and
        # the reference of the order in its description
        self.assertEqual(len(payloads), 1)
        transfer = payloads[0]["transfer"]
        self.assertEqual(transfer["origin"], dict(object_id=20))
        self.assertEqual(transfer["destination"], dict(object_id=10))
        self.assertEqual(transfer["description"], "budy:pickup:%s" % order.reference)
        self.assertEqual(
            sorted(
                [
                    (line["merchandise"]["object_id"], line["quantity"])
                    for line in transfer["transfer_lines"]
                ]
            ),
            [(100, 2.0), (101, 2.0)],
        )

        # the transfer, its transport slip and ATCUD are kept for the tag
        self.assertEqual(pickup.source.id, sul.id)
        self.assertEqual(pickup.status, "in_transit")
        self.assertEqual(pickup.transfer_id, 1)
        self.assertEqual(pickup.transfer_code, "TRF00001")
        self.assertEqual(pickup.transport_slip, "TRS00001")
        self.assertEqual(pickup.atcud, "ABCD1234-00001")
        self.assertNotEqual(pickup.dispatch_date, None)

        # a dispatched pickup is never dispatched again
        self.assertRaises(appier.AssertionError, pickup.dispatch_s)
        self.assertEqual(len(payloads), 1)

    def test_dispatch_carried(self):
        appier.conf_s("PICKUP_TRANSFER", False)
        api, payloads = self._build_api()

        # with the pickups not transferring their stock (the default) the
        # items are just carried to the pickup store, as the sale of the
        # order already takes their stock, with no Omni transfer
        pickup = self._create_dispatched(api=api)

        self.assertEqual(payloads, [])
        self.assertEqual(pickup.status, "in_transit")
        self.assertNotEqual(pickup.dispatch_date, None)
        self.assertEqual(pickup.transfer_id, None)
        self.assertEqual(pickup.transfer_code, None)
        self.assertEqual(pickup.transport_slip, None)
        self.assertRaises(appier.AssertionError, pickup.sync_transfer_s)

        # the parcel is received by the barcode of its order, and nothing
        # is returned when the pickup expires, as nothing was transferred
        pickup = budy.Pickup.scan_s(pickup.order.reference)
        pickup.mark_ready_s()
        pickup.expire_s()

        self.assertEqual(payloads, [])
        self.assertEqual(pickup.status, "expired")
        self.assertEqual(pickup.return_id, None)
        self.assertEqual(budy.Order.get(id=pickup.order.id).status, "canceled")

    def test_dispatch_pending(self):
        api, payloads = self._build_api()

        def get_transfer(object_id):
            raise appier.OperationalError(message="Omni is unavailable")

        api["get_transfer"] = get_transfer

        # a transport slip not yet issued (or not retrieved) doesn't
        # fail the dispatch, the transfer having been created
        pickup = self._create_dispatched(api=api)

        self.assertEqual(pickup.status, "in_transit")
        self.assertEqual(pickup.transfer_code, "TRF00001")
        self.assertEqual(pickup.transport_slip, None)
        self.assertEqual(pickup.atcud, None)

    def test_dispatch_failure(self):
        norte = self._create_store("norte", 10)
        self._create_store("sul", 20)
        product = self._create_product(100, {20: 1})
        order = self._create_order(norte, [(product, 1.0)])
        api, payloads = self._build_api()
        create_transfer = api["create_transfer"]

        def create_transfer_failure(payload):
            raise appier.OperationalError(message="Omni is unavailable")

        # a transfer that Omni fails to create leaves the pickup to dispatch,
        # as it was, to be dispatched again
        api["create_transfer"] = create_transfer_failure
        pickup = budy.Pickup.create_s(order)
        self.assertRaises(appier.OperationalError, pickup.dispatch_s)

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.status, "to_dispatch")
        self.assertEqual(pickup.transfer_id, None)
        self.assertEqual(pickup.dispatch_date, None)
        self.assertEqual(budy.Order.get(id=order.id).status, "paid")

        api["create_transfer"] = create_transfer
        pickup.dispatch_s()

        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "in_transit")
        self.assertEqual(len(payloads), 1)

    def test_dispatch_invalid(self):
        norte = self._create_store("norte", 10)
        unmapped = self._create_store("unmapped", None)
        product = self._create_product(100, {})
        order = self._create_order(norte, [(product, 1.0)])
        api, payloads = self._build_api()

        pickup = budy.Pickup.create_s(order)

        # a pickup with no source is not dispatched
        self.assertRaises(appier.AssertionError, pickup.dispatch_s)

        # neither is one whose source is not mapped to an Omni store
        pickup.assign_source_s(unmapped)
        self.assertRaises(appier.AssertionError, pickup.dispatch_s)

        self.assertEqual(payloads, [])
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "to_dispatch")

    def test_dispatch_unknown(self):
        norte = self._create_store("norte", 10)
        sul = self._create_store("sul", 20)
        product = self._create_product(None, None)
        order = self._create_order(norte, [(product, 1.0)])
        api, payloads = self._build_api()

        # a product not imported from Omni can't be transferred
        pickup = budy.Pickup.create_s(order)
        pickup.assign_source_s(sul)
        self.assertRaises(appier.AssertionError, pickup.dispatch_s)
        self.assertEqual(payloads, [])

    def test_sync_transfer(self):
        api, payloads = self._build_api()
        api["get_transfer"] = lambda object_id: dict(
            object_id=object_id, identifier="TRF00001", document_code="TRS00009"
        )
        pickup = self._create_dispatched(api=api)

        # a transfer with no transport slip in it uses its document code
        self.assertEqual(pickup.transport_slip, "TRS00009")
        self.assertEqual(pickup.transport_slip_id, None)
        self.assertEqual(pickup.atcud, None)

        api["get_transfer"] = lambda object_id: dict(
            object_id=object_id,
            identifier="TRF00001",
            document_code="TRS00009",
            transportation_slip=dict(
                object_id=909, identifier="TRS00009", atcud="WXYZ9876-00009"
            ),
        )
        pickup.sync_transfer_s()

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.atcud, "WXYZ9876-00009")
        self.assertEqual(pickup.transport_slip_id, 909)

        # a pickup with no transfer has nothing to retrieve
        norte = self._create_store("norte2", 11)
        product = self._create_product(102, {11: 1})
        order = self._create_order(norte, [(product, 1.0)])
        pickup = budy.Pickup.create_s(order)
        self.assertRaises(appier.AssertionError, pickup.sync_transfer_s)

    def test_sync_transfer_stale(self):
        pickup = self._create_dispatched()
        stale = budy.Pickup.get(id=pickup.id)

        # the transfer retrieved by a stale pickup keeps the changes made to
        # the pickup in the meantime (eg: received at the store)
        budy.Pickup.get(id=pickup.id).receive_s()
        stale.sync_transfer_s()

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.status, "at_store")
        self.assertEqual(pickup.atcud, "ABCD1234-00001")

    def test_receive(self):
        pickup = self._create_dispatched()

        pickup.receive_s()

        self.assertEqual(pickup.status, "at_store")
        self.assertRaises(appier.AssertionError, pickup.receive_s)

    def test_mark_ready(self):
        self._create_event("nexmo", name="pickup.ready")
        pickup = self._create_dispatched()
        pickup.receive_s()

        pickup.mark_ready_s()
        pickup = budy.Pickup.get(id=pickup.id)
        order = budy.Order.get(id=pickup.order.id)

        # the pickup waits for the customer (10 days by default, until the end
        # of the last one) and the order is sent, the customer being notified
        # with the code
        self.assertEqual(pickup.status, "ready")
        day = pickup.ready_date // 86400
        self.assertEqual(pickup.deadline, (day + 11) * 86400 - 1)
        self.assertEqual(order.status, "sent")
        self.assertEqual(pickup.notifications, ["pickup.ready"])
        self.assertEqual(self.handlers, ["http", "nexmo"])
        name, params = self.notifications[0]
        code = budy.Pickup.get(id=pickup.id, rules=False).code
        self.assertEqual(name, "pickup.ready")
        self.assertEqual(params["code"], code)
        self.assertEqual(params["receiver"], "username@email.com")
        self.assertEqual(params["pickup"]["id"], pickup.id)
        self.assertEqual(params["order"]["reference"], order.reference)
        self.assertNotIn("code", params["pickup"])

        # the values of the SMS are ready to be used in its text, as the
        # name of the store with neither its number nor accents
        self.assertEqual(params["phone"], "351912345678")
        self.assertEqual(params["store"], "norte")
        self.assertEqual(
            params["deadline"],
            time.strftime("%d/%m/%Y", time.gmtime(pickup.deadline)),
        )

        self.assertRaises(appier.AssertionError, pickup.mark_ready_s)

    def test_mark_ready_reserved(self):
        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 1})
        order = self._create_order(norte, [(product, 1.0)])
        order.mark_invoiced_s()

        try:
            appier.conf_s("PICKUP_WINDOW_DAYS", 2)
            pickup = budy.Pickup.create_s(order)
            pickup.mark_ready_s()
        finally:
            appier.conf_r("PICKUP_WINDOW_DAYS")

        self.assertEqual(pickup.status, "ready")
        day = int(pickup.ready_date) // 86400
        self.assertEqual(pickup.deadline, (day + 3) * 86400 - 1)
        self.assertEqual(budy.Order.get(id=order.id).status, "sent")

    def test_mark_ready_invalid(self):
        pickup = self._create_dispatched()
        pickup.receive_s()
        order = budy.Order.get(id=pickup.order.id)

        # an order still waiting for its Omni import is not ready, as it's
        # invoiced first, and neither is a canceled one
        order.omni_pending = True
        order.save()
        self.assertRaises(appier.AssertionError, pickup.mark_ready_s)

        order.omni_pending = False
        order.mark_canceled_s()
        self.assertRaises(appier.AssertionError, pickup.mark_ready_s)

        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "at_store")
        self.assertEqual(self.notifications, [])

    def test_remind(self):
        pickup = self._create_ready()

        pickup.remind_s()
        pickup.remind_s(last=True)

        self.assertEqual(
            [name for name, _params in self.notifications],
            ["pickup.ready", "pickup.reminder", "pickup.last_call"],
        )
        self.assertEqual(
            budy.Pickup.get(id=pickup.id).notifications,
            ["pickup.ready", "pickup.reminder", "pickup.last_call"],
        )

        pickup.confirm_s(self._code(pickup))
        self.assertRaises(appier.AssertionError, pickup.remind_s)

    def test_confirm(self):
        pickup = self._create_ready()
        code = self._code(pickup)
        wrong = "%06d" % ((int(code) + 1) % 1000000)

        # a wrong (or no) code never hands over the pickup
        self.assertRaises(appier.OperationalError, pickup.confirm_s, wrong)
        self.assertRaises(appier.OperationalError, pickup.confirm_s, "")
        self.assertRaises(appier.OperationalError, pickup.confirm_s, None)
        self.assertRaises(appier.OperationalError, pickup.confirm_s, code[:5])

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.status, "ready")
        self.assertEqual(budy.Order.get(id=pickup.order.id).status, "sent")

        # the right code (as typed, with spaces) marks the order received
        pickup.confirm_s(" %s " % code)
        pickup = budy.Pickup.get(id=pickup.id)

        self.assertEqual(pickup.status, "collected")
        self.assertNotEqual(pickup.collect_date, None)
        self.assertEqual(budy.Order.get(id=pickup.order.id).status, "received")
        self.assertEqual(self.notifications[-1][0], "pickup.collected")

        self.assertRaises(appier.AssertionError, pickup.confirm_s, code)

    def test_confirm_canceled(self):
        pickup = self._create_ready()

        # the pickup of a canceled order is never handed over, even with
        # the right code
        budy.Order.get(id=pickup.order.id).mark_canceled_s()
        self.assertRaises(appier.AssertionError, pickup.confirm_s, self._code(pickup))

        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "ready")

    def test_expire(self):
        pickup = self._create_ready()
        api = self.app.omni_api
        payloads = api["payloads"]

        pickup.expire_s()
        pickup = budy.Pickup.get(id=pickup.id)
        order = budy.Order.get(id=pickup.order.id)

        # the items go back to the source store, and the order is canceled
        # and marked to be refunded (by hand)
        self.assertEqual(pickup.status, "expired")
        self.assertEqual(len(payloads), 2)
        transfer = payloads[1]["transfer"]
        self.assertEqual(transfer["origin"], dict(object_id=10))
        self.assertEqual(transfer["destination"], dict(object_id=20))
        self.assertEqual(
            transfer["description"], "budy:pickup:%s:return" % order.reference
        )
        self.assertEqual(pickup.return_id, 2)
        self.assertEqual(pickup.return_code, "TRF00002")
        self.assertEqual(order.status, "canceled")
        self.assertEqual(order.meta["refund_pending"], True)
        self.assertEqual(order.meta["refund_reason"], "pickup expired")

        self.assertRaises(appier.AssertionError, pickup.expire_s)

    def test_expire_reserved(self):
        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 1})
        order = self._create_order(norte, [(product, 1.0)])
        api, payloads = self._build_api()

        # the items of an in-store reservation never left the store
        pickup = budy.Pickup.create_s(order)
        pickup.mark_ready_s()
        pickup.expire_s()

        self.assertEqual(pickup.status, "expired")
        self.assertEqual(pickup.return_id, None)
        self.assertEqual(payloads, [])
        self.assertEqual(budy.Order.get(id=order.id).status, "canceled")

    def test_expire_delivered(self):
        pickup = self._create_ready()
        payloads = self.app.omni_api["payloads"]

        # the items of an order received in the meantime are with the
        # customer, so they're neither returned nor the pickup closed
        budy.Order.get(id=pickup.order.id).mark_received_s()
        self.assertRaises(appier.AssertionError, pickup.expire_s)
        self.assertRaises(appier.AssertionError, pickup.cancel_s)

        pickup = budy.Pickup.get(id=pickup.id)
        order = budy.Order.get(id=pickup.order.id)
        self.assertEqual(pickup.status, "ready")
        self.assertEqual(pickup.return_id, None)
        self.assertEqual(len(payloads), 1)
        self.assertEqual(order.status, "received")
        self.assertEqual(order.meta.get("refund_pending", None), None)

    def test_expire_failure(self):
        pickup = self._create_ready()

        def create_transfer(payload):
            raise appier.OperationalError(message="Omni is unavailable")

        # a return transfer that Omni fails to create leaves the pickup
        # ready and the order as it was, to be expired again
        self.app.omni_api["create_transfer"] = create_transfer
        self.assertRaises(appier.OperationalError, pickup.expire_s)

        pickup = budy.Pickup.get(id=pickup.id)
        order = budy.Order.get(id=pickup.order.id)
        self.assertEqual(pickup.status, "ready")
        self.assertEqual(pickup.return_id, None)
        self.assertEqual(order.status, "sent")
        self.assertEqual(order.meta.get("refund_pending", None), None)

    def test_cancel(self):
        norte = self._create_store("norte", 10)
        self._create_store("sul", 20)
        product = self._create_product(100, {20: 1})
        order = self._create_order(norte, [(product, 1.0)])
        api, payloads = self._build_api()

        # a pickup not yet dispatched has nothing to return
        pickup = budy.Pickup.create_s(order)
        pickup.cancel_s()
        order = budy.Order.get(id=order.id)

        self.assertEqual(pickup.status, "canceled")
        self.assertEqual(payloads, [])
        self.assertEqual(order.status, "canceled")
        self.assertEqual(order.meta["refund_reason"], "pickup canceled")

        self.assertRaises(appier.AssertionError, pickup.cancel_s)

    def test_cancel_dispatched(self):
        pickup = self._create_dispatched()
        payloads = self.app.omni_api["payloads"]

        # the items of a dispatched pickup are returned, and an order
        # already canceled (eg: by hand) is left as it is
        order = budy.Order.get(id=pickup.order.id)
        order.mark_canceled_s()

        pickup.cancel_s()

        self.assertEqual(pickup.status, "canceled")
        self.assertEqual(len(payloads), 2)
        self.assertEqual(pickup.return_code, "TRF00002")
        self.assertEqual(budy.Order.get(id=order.id).meta.get("refund_pending"), None)

    def test_cancel_collected(self):
        pickup = self._create_ready()
        pickup.confirm_s(self._code(pickup))

        self.assertRaises(appier.AssertionError, pickup.cancel_s)
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "collected")

    def test_print_tag(self):
        pickup = self._create_dispatched()
        jobs = []

        def print_default_node(node, **kwargs):
            jobs.append(("default", node, None, kwargs))
            return dict(id="job-1")

        def print_printer_node(node, printer=None, **kwargs):
            jobs.append(("printer", node, printer, kwargs))
            return dict(id="job-2")

        self.app.colony_print_api = appier.MockObject(
            print_default_node=print_default_node,
            print_printer_node=print_printer_node,
        )

        # a store with no printer set can't print the tags it packs
        self.assertRaises(appier.AssertionError, pickup.print_tag_s)
        self.assertEqual(jobs, [])

        # the tag is printed in the default printer of the node of the
        # store that packs the parcel (its source), as an XMPL document
        source = pickup.source
        source.meta = dict(source.meta, print_node="node-1")
        source.save()
        pickup = budy.Pickup.get(id=pickup.id)
        job = pickup.print_tag_s()

        self.assertEqual(job, dict(id="job-1"))
        kind, node, printer, kwargs = jobs[0]
        self.assertEqual((kind, node), ("default", "node-1"))
        self.assertEqual(kwargs["format"], "xmpl")
        self.assertEqual(kwargs["name"], "pickup %s" % pickup.order.reference)
        self.assertIn(b"<printing_document", base64.b64decode(kwargs["data_b64"]))
        self.assertNotEqual(budy.Pickup.get(id=pickup.id).print_date, None)

        # or in its named printer, when the store sets one
        source.meta = dict(source.meta, print_printer="Zebra ZD421")
        source.save()
        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.print_tag_s(), dict(id="job-2"))
        self.assertEqual(jobs[1][:3], ("printer", "node-1", "Zebra ZD421"))

        # a change made to the pickup while its tag is being printed (eg: its
        # reception at the store) is kept, only the date being stored
        def print_received(node, printer=None, **kwargs):
            budy.Pickup.get(id=pickup.id).receive_s()
            return dict(id="job-3")

        self.app.colony_print_api["print_printer_node"] = print_received
        pickup.print_date = 1
        pickup.save()
        pickup.print_tag_s()
        printed = budy.Pickup.get(id=pickup.id)
        self.assertEqual(printed.status, "at_store")
        self.assertEqual(printed.events[-1]["status"], "at_store")
        self.assertEqual(printed.print_date > 1, True)

        # a pickup with no source (to be assigned) can't print its tag
        product = self._create_product(None, None)
        order = self._create_order(budy.Store.get(id=pickup.store.id), [(product, 1.0)])
        pickup = budy.Pickup.create_s(order)
        self.assertRaises(appier.AssertionError, pickup.print_tag_s)

    def test_tag_items(self):
        norte = self._create_store("norte", 10)
        ring = self._create_product(100, {10: 2})
        ring.sku = "0202ARG0003"
        ring.upc = "OJBMSL03G"
        ring.save()
        watch = self._create_product(101, {10: 2})
        watch.upc = "036000291452"
        watch.save()
        order = self._create_order(norte, [(ring, 2.0), (watch, 1.0)])
        pickup = budy.Pickup.create_s(order)

        # the items are coded by their UPC-A code when valid, by their SKU
        # otherwise (both encoded as Data Matrix codes)
        items = pickup.tag_items()

        self.assertEqual(
            [(item["description"], item["quantity"], item["code"]) for item in items],
            [("product", 2.0, "0202ARG0003"), ("product", 1.0, "036000291452")],
        )

    def test_tag_slip(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        pickup = self._create_dispatched()
        qr_code_document = self.app.omni_api["qr_code_document"]
        calls = []

        # an image that fails to be retrieved (or read) leaves the tag with
        # no QR code, as it's printed with the ATCUD of the slip anyway, and
        # nothing is kept, for the image to be retrieved again
        def unavailable(object_id):
            raise appier.OperationalError(message="Omni is unavailable")

        self.app.omni_api["qr_code_document"] = unavailable
        self.assertEqual(pickup.tag_slip(), None)

        self.app.omni_api["qr_code_document"] = lambda object_id: b"invalid"
        self.assertEqual(pickup.tag_slip(), None)
        self.assertEqual(budy.Pickup.get(id=pickup.id).transport_slip_qr or None, None)

        # the QR code of the transport slip is read from its image, as Omni
        # draws it, so that the tag draws it again at its own size, and then
        # kept, the tag being printed again with no request to Omni
        def counted(object_id):
            calls.append(object_id)
            return qr_code_document(object_id)

        self.app.omni_api["qr_code_document"] = counted
        self.assertEqual(pickup.transport_slip_id, 901)
        self.assertEqual(pickup.tag_slip(), barcode.datamatrix("SLIP-901"))
        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(
            pickup.transport_slip_qr,
            dict(id=901, rows=barcode.datamatrix("SLIP-901")),
        )
        self.assertEqual(pickup.tag_slip(), barcode.datamatrix("SLIP-901"))
        self.assertEqual(calls, [901])

        # the slip synced again keeps its QR code, a slip issued again (with
        # another ID) having its own one read
        pickup.sync_transfer_s()
        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.tag_slip(), barcode.datamatrix("SLIP-901"))
        self.assertEqual(calls, [901])

        self.app.omni_api["get_transfer"] = lambda object_id: dict(
            object_id=object_id,
            identifier="TRF00001",
            transportation_slip=dict(
                object_id=902, identifier="TRS00002", atcud="ABCD1234-00002"
            ),
        )
        stale = budy.Pickup.get(id=pickup.id)
        pickup.sync_transfer_s()
        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.tag_slip(), barcode.datamatrix("SLIP-902"))
        self.assertEqual(calls, [901, 902])

        # the QR code of the former slip kept by a stale pickup (its tag being
        # printed meanwhile) is never taken as the one of the current slip
        stale.transport_slip_qr = None
        self.assertEqual(stale.tag_slip(), barcode.datamatrix("SLIP-901"))
        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.transport_slip_id, 902)
        self.assertEqual(pickup.tag_slip(), barcode.datamatrix("SLIP-902"))
        self.assertEqual(calls, [901, 902, 901, 902])

        # a pickup with no transport slip (eg: carried with no transfer, or
        # reserved in its store) has no QR code to print
        norte = self._create_store("norte2", 11)
        product = self._create_product(102, {11: 1})
        order = self._create_order(norte, [(product, 1.0)])
        self.assertEqual(budy.Pickup.create_s(order).tag_slip(), None)

    def test_tag_data(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        pickup = self._create_dispatched()
        data = pickup.tag_data()

        # the stores with no code nor number are shown by the start of their
        # name, the items and the QR code of the slip being the ones of the
        # tag, with no logo and in English (the defaults)
        self.assertEqual(data["store"], dict(code="NOR", number=None, name="norte"))
        self.assertEqual(data["source"], dict(code="SUL", number=None, name="sul"))
        self.assertEqual(
            data["items"],
            [dict(description="product", size=None, quantity=1, code=None, rows=None)],
        )
        self.assertEqual((data["count"], data["more"], data["units"]), (1, 0, 1))
        self.assertEqual(data["rows"], barcode.datamatrix(pickup.order.reference))
        self.assertEqual(data["slip"], barcode.datamatrix("SLIP-901"))
        self.assertEqual(data["logo"], None)
        self.assertEqual(data["locale"], "en_us")

        # the stores are shown by their code (as set in their meta), by their
        # number (from their name) otherwise, with their number and name
        store, source = pickup.store, pickup.source
        store.name = "09-NorteShopping"
        store.meta = dict(store.meta, code="NSH")
        store.save()
        source.name = "01-Porto"
        source.save()

        data = budy.Pickup.get(id=pickup.id).tag_data()
        self.assertEqual(
            data["store"], dict(code="NSH", number="09", name="NorteShopping")
        )
        self.assertEqual(data["source"], dict(code="01", number="01", name="Porto"))

        source.name = "01"
        source.save()

        data = budy.Pickup.get(id=pickup.id).tag_data()
        self.assertEqual(data["source"], dict(code="01", number=None, name="01"))

        # the logo of the tags is the one of the store (as the brand), unless
        # one is set for the tags, the language being set for the tags
        try:
            appier.conf_s("STORE_LOGO", "https://example.com/store.png")
            appier.conf_s("PICKUP_TAG_LOCALE", "pt_pt")
            data = pickup.tag_data()
            self.assertEqual(data["logo"], "https://example.com/store.png")
            self.assertEqual(data["locale"], "pt_pt")

            appier.conf_s("PICKUP_TAG_LOGO", "https://example.com/tag.png")
            self.assertEqual(pickup.tag_data()["logo"], "https://example.com/tag.png")
        finally:
            appier.conf_r("STORE_LOGO")
            appier.conf_r("PICKUP_TAG_LOGO")
            appier.conf_r("PICKUP_TAG_LOCALE")

        # an in-store reservation has no source (and route) in its tag, and
        # an order with more items than the grid of the tag lists the first
        # ones, the last place counting the ones left out
        norte = self._create_store("norte2", 11)
        products = [self._create_product(200 + index, {11: 2}) for index in range(13)]
        quantities = [2.0] + [1.0] * 12
        order = self._create_order(norte, list(zip(products, quantities)))
        data = budy.Pickup.create_s(order).tag_data()

        self.assertEqual(data["source"], None)
        self.assertEqual(len(data["items"]), 11)
        self.assertEqual((data["count"], data["more"], data["units"]), (13, 2, 14))
        self.assertEqual(data["slip"], None)

        # the quantities that are not whole are kept, and the codes that can't
        # be encoded or don't fit the tag are left out (shown as text only)
        for product, sku in zip(
            products[:3], ("A" * 22, "A" * 23, "A" + appier.legacy.unichr(0x100))
        ):
            product.sku = sku
            product.save()
        order = self._create_order(
            norte, [(products[0], 1.5), (products[1], 1.0), (products[2], 1.0)]
        )
        data = budy.Pickup.create_s(order).tag_data()

        self.assertEqual(
            [float(item["quantity"]) for item in data["items"]], [1.5, 1, 1]
        )
        self.assertEqual(float(data["units"]), 3.5)
        self.assertEqual(
            [item["rows"] for item in data["items"]],
            [barcode.datamatrix("A" * 22), None, None],
        )

    def test_tag_pictures(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        # the static images of the tags are loaded by their name, with no logo
        # when there's none set
        pictures = budy.Pickup.tag_pictures()

        self.assertEqual(pictures["logo"], None)
        self.assertEqual(len(pictures["images"]), 9)
        for source in pictures["images"].values():
            self.assertEqual(base64.b64decode(source)[:4], b"\x89PNG")

    def test_tag_xmpl(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        pickup = self._create_dispatched()
        product = pickup.order.lines[0].product
        product.short_description = "Argola & Prata"
        product.sku = "0202ARG0003"
        product.save()

        # the tag is a 101.6 x 152.4 mm (4 x 6 in) XMPL document, declaring
        # its fonts, with the stores, the order (with its customer and its
        # transfer) and the items, the codes and pictures being images (PNG,
        # base64 encoded), the texts escaped
        data = budy.Pickup.get(id=pickup.id).tag_xmpl()
        text = data.decode("utf-8")
        dot, times = appier.legacy.unichr(0xB7), appier.legacy.unichr(0xD7)

        self.assertEqual(
            text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), True
        )
        self.assertIn('width="1016" height="1524"', text)
        self.assertIn('<font name="Montserrat" style="bold" url="', text)
        self.assertIn("/static/fonts/liberation-mono-bold.ttf", text)
        self.assertIn("S T O R E   P I C K U P", text)
        self.assertIn(">NOR</text>", text)
        self.assertIn(">SUL</text>", text)
        self.assertIn(">NORTE</text>", text)
        self.assertIn(pickup.order.reference, text)
        self.assertIn("FIRST NAME LAST NAME", text)
        self.assertIn("TRANSFER TRF00001 %s ATCUD ABCD1234-00001" % dot, text)
        self.assertIn("CONTENTS %s 1 ITEM" % dot, text)
        self.assertIn("1%s Argola &amp; Prata" % times, text)
        self.assertIn(">0202ARG0003</text>", text)

        # the images are the mark of budy, the arrow of the route, the two
        # rules, the codes of the order, of the slip and of the item, the
        # date boxes and the four handling hints
        self.assertEqual(text.count("<image "), 12)
        sources = [value.split('"')[0] for value in text.split('source="')[1:]]
        for source in sources:
            self.assertEqual(base64.b64decode(source)[:4], b"\x89PNG")
        for rows, scale in (
            (barcode.datamatrix(pickup.order.reference), 4),
            (barcode.datamatrix("SLIP-901"), 2),
            (barcode.datamatrix("0202ARG0003"), 2),
        ):
            data = barcode.to_png_matrix(rows, scale=scale)
            self.assertIn(appier.legacy.str(base64.b64encode(data)), sources)

        # the quantities that are not whole are printed as they are, and the
        # texts start after their code, further for the larger ones
        self.assertIn('<block x="618" y="5794"', text)
        product.sku = "ABCDEFGHIJKLMNOP"
        product.save()
        line = pickup.order.lines[0]
        line.quantity = 2.5
        line.save()
        text = budy.Pickup.get(id=pickup.id).tag_xmpl().decode("utf-8")
        self.assertIn("2.5%s Argola &amp; Prata" % times, text)
        self.assertIn('<block x="227" y="5805" width="360" height="360">', text)
        self.assertIn('<block x="644" y="5794" width="2179"', text)

    def test_tag_xmpl_reserve(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 1})
        order = self._create_order(norte, [(product, 1.0)])

        # an in-store reservation has a hold tag, with no route nor transfer,
        # its item with no code (no SKU nor product ID) having no Data Matrix
        # code, as the other images (the mark, the storefront, the rules, the
        # code of the order, the date boxes and the hints) are printed
        text = budy.Pickup.create_s(order).tag_xmpl().decode("utf-8")
        dot = appier.legacy.unichr(0xB7)

        self.assertIn("H O L D   I N   S T O R E", text)
        self.assertIn("Held at the pickup store, no shipping", text)
        self.assertIn("HELD IN STORE %s NO SHIPPING" % dot, text)
        self.assertNotIn("TRANSFER", text)
        self.assertIn('font_size="6">-</text>', text)
        self.assertEqual(text.count("<image "), 10)

    def test_tag_xmpl_carried(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        appier.conf_s("PICKUP_TRANSFER", False)
        pickup = self._create_dispatched()

        # a pickup carried with no Omni transfer has no transfer (nor QR code
        # of its slip) in its tag, and a source still to be assigned is shown
        # with no code, the order of the tag listing the items it can hold
        text = pickup.tag_xmpl().decode("utf-8")
        dot = appier.legacy.unichr(0xB7)

        self.assertIn("CARRIED BY THE SHOP %s NO TRANSFER" % dot, text)
        self.assertEqual(text.count("<image "), 10)

        norte = budy.Store.get(id=pickup.store.id)
        products = [self._create_product(200 + index, None) for index in range(13)]
        for index, product in enumerate(products):
            product.sku = "0202ARG%04d" % index
            product.save()
        order = self._create_order(norte, [(product, 1.0) for product in products])
        text = budy.Pickup.create_s(order).tag_xmpl().decode("utf-8")

        self.assertIn(">-</text>", text)
        self.assertIn("CONTENTS %s 13 ITEMS %s 13 UNITS" % (dot, dot), text)
        self.assertIn("and 2 more items, in the order", text)
        self.assertEqual(text.count("<image "), 10 + 11)

    def test_tag_xmpl_locale(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 1})
        order = self._create_order(norte, [(product, 1.0)])
        pickup = budy.Pickup.create_s(order)
        dot = appier.legacy.unichr(0xB7)

        # the texts of the tag are in the language set for the tags, the
        # languages with no translation keeping them in English
        try:
            appier.conf_s("PICKUP_TAG_LOCALE", "pt_pt")
            text = pickup.tag_xmpl().decode("utf-8")
            appier.conf_s("PICKUP_TAG_LOCALE", "fr_fr")
            other = pickup.tag_xmpl().decode("utf-8")
        finally:
            appier.conf_r("PICKUP_TAG_LOCALE")

        self.assertIn("R E S E R V A   E M   L O J A", text)
        self.assertIn("Reservado na loja de levantamento, sem envio", text)
        self.assertIn("RESERVADO EM LOJA %s SEM ENVIO" % dot, text)
        self.assertIn("LEVANTAR AT" + appier.legacy.unichr(0xC9), text)
        self.assertIn(">VALIOSO<", text)
        self.assertIn(">PARA CIMA<", text)
        self.assertIn(
            "CONTE" + appier.legacy.unichr(0xDA) + "DO %s 1 ARTIGO" % dot, text
        )
        self.assertNotIn("HOLD", text)

        self.assertIn("H O L D   I N   S T O R E", other)
        self.assertIn(">THIS WAY UP<", other)

    def test_tag_xmpl_logo(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 1})
        order = self._create_order(norte, [(product, 1.0)])
        pickup = budy.Pickup.create_s(order)

        # a logo in a light color (half of it, the other half transparent)
        # as most logos of brands are drawn
        image = Image.new("RGBA", (40, 10), (0, 0, 0, 0))
        image.paste((150, 120, 210, 255), (0, 0, 20, 10))
        buffer = appier.legacy.BytesIO()
        image.save(buffer, "PNG")
        urls = []

        def get(url, *args, **kwargs):
            urls.append(url)
            if url.endswith("/broken.png"):
                raise appier.OperationalError(message="Not Found")
            return buffer.getvalue()

        _get = appier.get
        appier.get = get
        try:
            text = pickup.tag_xmpl().decode("utf-8")
            appier.conf_s("STORE_LOGO", "https://example.com/store.png")
            logo = pickup.tag_xmpl().decode("utf-8")
            appier.conf_s("PICKUP_TAG_LOGO", "https://example.com/broken.png")
            broken = pickup.tag_xmpl().decode("utf-8")
        finally:
            appier.get = _get
            appier.conf_r("STORE_LOGO")
            appier.conf_r("PICKUP_TAG_LOGO")

        # the logo of the store is printed at the top left, at the height of
        # the logo of the tag (24 pixels), in black where it's not white
        self.assertEqual(
            urls, ["https://example.com/store.png", "https://example.com/broken.png"]
        )
        self.assertEqual(logo.count("<image "), text.count("<image ") + 1)
        block = logo.split('<block x="227" y="227" width="960" height="240">')[1]
        source = block.split('source="')[1].split('"')[0]
        image = Image.open(appier.legacy.BytesIO(base64.b64decode(source)))
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.size, (96, 24))
        self.assertEqual(image.getpixel((10, 12)), (0, 0, 0, 255))
        self.assertEqual(image.getpixel((80, 12)), (255, 255, 255, 255))

        # a logo that fails to be retrieved leaves the tag with no logo, as
        # it's printed anyway
        self.assertEqual(broken, text)

    def test_tag_xmpl_sync(self):
        if Image == None:
            self.skipTest("Pillow is not available")

        api, _payloads = self._build_api()
        get_transfer = api["get_transfer"]
        api["get_transfer"] = lambda object_id: dict(
            object_id=object_id, identifier="TRF%05d" % object_id
        )
        pickup = self._create_dispatched(api=api)
        dot = appier.legacy.unichr(0xB7)

        self.assertEqual(pickup.atcud, None)
        self.assertEqual(pickup.transport_slip_id, None)

        # the transport slip not yet issued when the pickup was dispatched is
        # retrieved for the tag, with its ATCUD and its QR code, and kept
        api["get_transfer"] = get_transfer
        text = pickup.tag_xmpl().decode("utf-8")

        self.assertIn("TRANSFER TRF00001 %s ATCUD ABCD1234-00001" % dot, text)
        data = barcode.to_png_matrix(barcode.datamatrix("SLIP-901"), scale=2)
        self.assertIn(appier.legacy.str(base64.b64encode(data)), text)
        self.assertEqual(budy.Pickup.get(id=pickup.id).transport_slip_id, 901)

    def test_notify(self):
        self._create_event("nexmo", name="pickup.ready")
        pickup = self._create_ready()

        # a notification sent again is recorded once, to the email given
        pickup.notify_s("pickup.ready", email="other@email.com")

        self.assertEqual(budy.Pickup.get(id=pickup.id).notifications, ["pickup.ready"])
        self.assertEqual(self.notifications[-1][1]["receiver"], "other@email.com")
        self.assertEqual(
            self.notifications[-1][1]["extra"], dict(email="other@email.com")
        )

        # every message sent is recorded, by its handler
        messages = budy.Pickup.get(id=pickup.id).messages
        self.assertEqual(
            [(message["name"], message["channel"]) for message in messages],
            [("pickup.ready", "http"), ("pickup.ready", "nexmo")] * 2,
        )
        self.assertEqual(messages[0]["timestamp"], messages[1]["timestamp"])
        self.assertTrue(messages[2]["timestamp"] > messages[1]["timestamp"])

        # the name of the store has no accents, that would make the SMS longer
        store = budy.Store.get(id=pickup.store.id)
        store.name = appier.legacy.u("09-São João")
        store.save()
        budy.Pickup.get(id=pickup.id).notify_s("pickup.reminder")

        self.assertEqual(self.notifications[-1][1]["store"], "Sao Joao")

        # a pickup that is not ready yet has no deadline
        pickup = self._create_dispatched()
        pickup.notify_s("pickup.custom")

        self.assertEqual(self.notifications[-1][1]["deadline"], None)

    def test_notify_phone_stale(self):
        self._create_event("nexmo")
        self._create_ready()
        stale = budy.Pickup.find_e(status="ready")[0]
        self.assertEqual(stale.mobile, "351912345678")

        # the number is the one that the order has when it's notified, even
        # through an instance loaded before its change (eg: by the bot)
        address = budy.Address.get(id=stale.order.billing_address.id)
        address.phone_number = "933 333 333"
        address.save()
        stale.notify_s("pickup.reminder")

        self.assertEqual(self.notifications[-1][1]["phone"], "351933333333")

        address.phone_number = None
        address.save()
        stale.notify_s("pickup.last_call")

        self.assertEqual(self.notifications[-1][1]["phone"], None)
        self.assertEqual(self.handlers[-3:], ["http", "nexmo", "http"])

    def test_notify_no_phone(self):
        self._create_event("nexmo")
        pickup = self._create_ready()
        address = pickup.order.billing_address
        address.phone_number = None
        address.save()

        # a customer with no phone number gets the email only
        pickup = budy.Pickup.get(id=pickup.id)
        pickup.notify_s("pickup.reminder")

        self.assertEqual(self.handlers, ["http", "nexmo", "http"])
        self.assertEqual(self.notifications[-1][1]["phone"], None)
        messages = budy.Pickup.get(id=pickup.id).messages
        self.assertEqual(
            [(message["name"], message["channel"]) for message in messages[2:]],
            [("pickup.reminder", "http")],
        )

    def test_notify_no_events(self):
        appier_extras.admin.Event.get(handler="http").delete()
        event = self._create_event("nexmo")
        pickup = self._create_ready()
        address = pickup.order.billing_address
        address.phone_number = None
        address.save()

        # with only the SMS set, nothing is sent to a customer with no phone
        # number, the reminder being still recorded so that it's not repeated
        pickup = budy.Pickup.get(id=pickup.id)
        pickup.notify_s("pickup.reminder")

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(self.handlers, ["nexmo"])
        self.assertEqual(len(pickup.messages), 1)
        self.assertEqual(pickup.notifications, ["pickup.ready", "pickup.reminder"])

        # neither is with its only event disabled, nor with no event at all, to
        # a customer that has one
        address.phone_number = "912 345 678"
        address.save()
        event.enabled = False
        event.save()
        budy.Pickup.get(id=pickup.id).notify_s("pickup.last_call")
        event.delete()
        budy.Pickup.get(id=pickup.id).notify_s("pickup.last_call")

        self.assertEqual(self.handlers, ["nexmo"])
        self.assertEqual(len(budy.Pickup.get(id=pickup.id).messages), 1)

    def test_notify_failure(self):
        calls = []
        appier_extras.admin.Event.notify_g = self._notify_g
        self.app.delay = lambda method, kwargs: calls.append(
            kwargs["arguments"]["handler"]
        )
        self._create_event("invalid", name="pickup.ready")
        self._create_event("nexmo")

        # an event that fails (eg: with a handler that doesn't exist) keeps
        # neither the other ones from being sent nor the pickup from being ready,
        # only the ones that were sent being recorded
        pickup = self._create_ready()

        self.assertEqual(pickup.status, "ready")
        self.assertEqual(calls, ["http", "nexmo"])
        self.assertEqual(pickup.notifications, ["pickup.ready"])
        self.assertEqual(
            [message["channel"] for message in pickup.messages], ["http", "nexmo"]
        )

        # a notification that fails in every handler is not recorded, so that
        # the bot sends it once its event is fixed
        for event in appier_extras.admin.Event.find():
            event.delete()
        event = self._create_event("invalid")
        pickup.ready_date = time.time() - 4 * 86400
        pickup.save()
        pickup.notify_s("pickup.reminder")

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(calls, ["http", "nexmo"])
        self.assertEqual(pickup.notifications, ["pickup.ready"])
        self.assertEqual(len(pickup.messages), 2)
        self.assertEqual(pickup.reminder, "pickup.reminder")

        event.handler = "nexmo"
        event.save()
        pickup.notify_s("pickup.reminder")

        self.assertEqual(calls, ["http", "nexmo", "nexmo"])
        self.assertEqual(budy.Pickup.get(id=pickup.id).reminder, None)

    def test_notify_concurrent(self):
        pickup = self._create_ready()
        other = budy.Pickup.get(id=pickup.id)
        notify_g = appier_extras.admin.Event.notify_g

        def notify_other(cls, name, handlers=None, arguments=None):
            # notifies the pickup through another instance of it (eg: the one
            # of the bot) while it's still being notified
            appier_extras.admin.Event.notify_g = notify_g
            other.notify_s("pickup.reminder")

        # the notifications of both of them are recorded
        appier_extras.admin.Event.notify_g = classmethod(notify_other)
        pickup.notify_s("pickup.last_call")

        pickup = budy.Pickup.get(id=pickup.id)
        names = ["pickup.ready", "pickup.reminder", "pickup.last_call"]
        self.assertEqual(pickup.notifications, names)
        self.assertEqual([message["name"] for message in pickup.messages], names)

    def test_notify_stale(self):
        pickup = self._create_ready()
        stale = budy.Pickup.get(id=pickup.id)

        # the reminder sent by a stale pickup (eg: of the bot) keeps the
        # changes made in the meantime, as its collection
        budy.Pickup.get(id=pickup.id).confirm_s(self._code(pickup))
        stale.notify_s("pickup.reminder")

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.status, "collected")
        self.assertEqual(
            pickup.notifications,
            ["pickup.ready", "pickup.collected", "pickup.reminder"],
        )

    def test_tag_url(self):
        pickup = self._create_ready()

        self.assertEqual(pickup.tag_url(), "/api/pickups/%d/tag" % pickup.id)
        self.assertEqual(pickup.tag_pdf_url(), "/api/pickups/%d/tag.pdf" % pickup.id)

    def test_stage(self):
        pickup = self._create_dispatched()

        self.assertEqual(pickup.stage, "in_transit")
        pickup.receive_s()
        self.assertEqual(pickup.stage, "to_prepare")
        pickup.mark_ready_s()
        self.assertEqual(pickup.stage, "ready")
        pickup.expire_s()
        self.assertEqual(pickup.stage, "closed")
        pickup.status = "unknown"
        self.assertEqual(pickup.stage, None)

    def test_since(self):
        pickup = self._create_dispatched()

        # a pickup is in its status since its last change of status, or since
        # its creation when it has none
        self.assertEqual(pickup.since, pickup.events[-1]["timestamp"])
        pickup.receive_s()
        self.assertEqual(pickup.since, pickup.events[-1]["timestamp"])
        self.assertEqual(pickup.events[-1]["status"], "at_store")
        pickup.events = []
        self.assertEqual(pickup.since, pickup.created)

    def test_packer(self):
        pickup = self._create_dispatched()

        # the parcel is packed by the store that sends it, the pickup
        # store itself for an in-store reservation
        self.assertEqual(pickup.packer.name, "sul")
        norte = budy.Store.get(id=pickup.store.id)
        product = self._create_product(100, {norte.omni_id: 1})
        order = self._create_order(norte, [(product, 1.0)])
        self.assertEqual(budy.Pickup.create_s(order).packer.name, "norte")

    def test_reminder(self):
        pickup = self._create_ready()

        self.assertEqual(pickup.reminder, None)

        pickup.ready_date = time.time() - 4 * 86400
        self.assertEqual(pickup.reminder, "pickup.reminder")

        pickup.notifications.append("pickup.reminder")
        self.assertEqual(pickup.reminder, None)

        # after a long time only the last reminder is due, even with an
        # earlier one not sent (eg: as the bot was not running)
        pickup.ready_date = time.time() - 9 * 86400
        self.assertEqual(pickup.reminder, "pickup.last_call")
        pickup.notifications = ["pickup.ready"]
        self.assertEqual(pickup.reminder, "pickup.last_call")

        # the days of the reminders are set as a list of the configuration
        try:
            appier.conf_s("PICKUP_REMINDER_DAYS", "1;2")
            pickup.ready_date = time.time() - 1.5 * 86400
            self.assertEqual(pickup.reminder, "pickup.reminder")
        finally:
            appier.conf_r("PICKUP_REMINDER_DAYS")

        pickup.status = "collected"
        self.assertEqual(pickup.reminder, None)

    def test_is_expired(self):
        pickup = self._create_ready()

        self.assertEqual(pickup.is_expired, False)

        pickup.deadline = time.time() - 1
        self.assertEqual(pickup.is_expired, True)

        pickup.status = "collected"
        self.assertEqual(pickup.is_expired, False)

    def test_is_delivered(self):
        pickup = self._create_ready()

        self.assertEqual(pickup.is_delivered, False)

        budy.Order.get(id=pickup.order.id).mark_received_s()
        self.assertEqual(budy.Pickup.get(id=pickup.id).is_delivered, True)

    def test_customer(self):
        norte = self._create_store("norte", 10)
        product = self._create_product(100, {10: 1})
        order = self._create_order(norte, [(product, 1.0)])
        pickup = budy.Pickup.create_s(order)

        # the customer is named by the billing address of the order, with
        # the names it has (if any)
        self.assertEqual(pickup.customer, "first name last name")

        address = order.billing_address
        address.last_name = ""
        address.save(validate=False)
        self.assertEqual(budy.Pickup.get(id=pickup.id).customer, "first name")

        address.first_name = ""
        address.save(validate=False)
        self.assertEqual(budy.Pickup.get(id=pickup.id).customer, None)

        order.billing_address = None
        order.save()
        self.assertEqual(budy.Pickup.get(id=pickup.id).customer, None)

    def test_phone(self):
        pickup = self._create_dispatched()

        # the phone number is the one of the billing address of the order, as
        # the shipping one is a copy of the address of the store
        order = pickup.order
        shipping = budy.Address(
            first_name="Loja",
            last_name="Norte",
            address="address",
            city="city",
            phone_number="220 167 355",
        )
        shipping.save()
        order.shipping_address = shipping
        order.save()

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.phone, "912 345 678")
        self.assertEqual(pickup.mobile, "351912345678")

        order.billing_address = None
        order.save()

        pickup = budy.Pickup.get(id=pickup.id)
        self.assertEqual(pickup.phone, None)
        self.assertEqual(pickup.mobile, None)

    def test_mobile(self):
        pickup = self._create_dispatched()
        address = pickup.order.billing_address

        for phone, country, expected in (
            ("912 345 678", "PT", "351912345678"),
            ("912-345-678", "pt", "351912345678"),
            ("+351 912 345 678", "PT", "351912345678"),
            ("(+351) 912 345 678", None, "351912345678"),
            ("00351912345678", "ES", "351912345678"),
            ("351912345678", "PT", "351912345678"),
            ("+34 612 345 678", "PT", "34612345678"),
            ("0034612345678", "ES", "34612345678"),
            ("+33 (0)6 12 34 56 78", "FR", "33612345678"),
            ("+44 (0) 7911 123456", None, "447911123456"),
            ("+351 (0)912 345 678", "PT", "351912345678"),
            # a number with no dial prefix is not guessed for other countries,
            # as the code would be sent to the number of someone else
            ("912 345 678", "ES", None),
            ("612 345 678", "ES", None),
            ("912 345 678", None, None),
            # the numbers that can't receive an SMS
            ("220 167 355", "PT", None),
            ("+351 220 167 355", "PT", None),
            ("91234567", "PT", None),
            ("9123456789", "PT", None),
            ("+351 912 345 678 / 220 167 355", "PT", None),
            ("+0 912 345 678", "PT", None),
            ("+12", "PT", None),
            ("n/a", "PT", None),
            ("+", "PT", None),
            ("", "PT", None),
            (None, "PT", None),
        ):
            address.phone_number = phone
            address.country = country
            self.assertEqual(pickup.mobile, expected, phone)

    def _create_event(self, handler, name="pickup.*"):
        event = appier_extras.admin.Event(name=name, handler=handler)
        event.save()
        return event

    def _create_store(self, name, omni_id):
        store = budy.Store(name=name, currency_code="EUR")
        if omni_id:
            store.meta = dict(omni_id=str(omni_id))
        store.save()
        return store

    def _create_product(self, object_id, stocks):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        meta = dict()
        if object_id:
            meta["object_id"] = object_id
        if not stocks == None:
            meta["stocks"] = [
                dict(
                    store_id=store_id,
                    store_name="store %d" % store_id,
                    stock_on_hand=stock[0] if isinstance(stock, tuple) else stock,
                    stock_reserved=stock[1] if isinstance(stock, tuple) else 0,
                    stock_in_transit=0,
                )
                for store_id, stock in stocks.items()
            ]
        product.meta = meta
        product.save()
        return product

    def _create_order(self, store, lines, paid=True):
        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
            country="PT",
            phone_number="912 345 678",
        )
        address.save()

        order = budy.Order()
        order.save()

        for product, quantity in lines:
            order_line = budy.OrderLine(quantity=quantity)
            order_line.product = product
            order_line.save()
            order.add_line_s(order_line)

        order.shipping_address = address
        order.billing_address = address
        order.email = "username@email.com"
        order.store = store
        order.save()

        if paid:
            order.pay_s(payment_data=dict(type="simple"), strict=False)
            order.mark_paid_s()
        return order

    def _create_dispatched(self, api=None):
        norte = self._create_store("norte", 10)
        self._create_store("sul", 20)
        product = self._create_product(100, {20: 1})
        order = self._create_order(norte, [(product, 1.0)])
        if not api:
            api, _payloads = self._build_api()
        pickup = budy.Pickup.create_s(order)
        pickup.dispatch_s()
        return budy.Pickup.get(id=pickup.id)

    def _create_ready(self):
        pickup = self._create_dispatched()
        pickup.receive_s()
        pickup.mark_ready_s()
        return budy.Pickup.get(id=pickup.id)

    def _code(self, pickup):
        return budy.Pickup.get(id=pickup.id, rules=False).code

    def _build_api(self):
        payloads = []

        def create_transfer(payload):
            payloads.append(payload)
            return dict(object_id=len(payloads), identifier="TRF%05d" % len(payloads))

        def get_transfer(object_id):
            return dict(
                object_id=object_id,
                identifier="TRF%05d" % object_id,
                document_code="TRS%05d" % object_id,
                transportation_slip=dict(
                    object_id=900 + object_id,
                    identifier="TRS%05d" % object_id,
                    atcud="ABCD1234-%05d" % object_id,
                ),
            )

        def qr_code_document(object_id):
            # the image of the QR code of the slip, as Omni draws it (ten
            # pixels per module), as the one of a Data Matrix code here
            rows = barcode.datamatrix("SLIP-%d" % object_id)
            return barcode.to_png_matrix(rows, scale=10)

        api = appier.MockObject(
            payloads=payloads,
            create_transfer=create_transfer,
            get_transfer=get_transfer,
            qr_code_document=qr_code_document,
        )
        self.app.omni_api = api
        return api, payloads
