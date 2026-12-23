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

import sys
import json
import time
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

    def test_list(self):
        norte, sul, este = self._create_stores()
        first = self._create_at(norte, sul)
        second = self._create_at(norte, norte)
        third = self._create_at(sul, este, email="other@email.com")

        headers = self._login()

        # the active pickups (the default) are listed oldest first, each
        # with its stage, order, customer and stores
        data = self._get("/api/pickups", headers)

        self.assertEqual(data["total"], 3)
        self.assertEqual(
            [pickup["id"] for pickup in data["pickups"]],
            [first.id, second.id, third.id],
        )
        pickup = data["pickups"][0]
        self.assertEqual(pickup["stage"], "to_dispatch")
        self.assertEqual(pickup["mode"], "transfer")
        self.assertEqual(pickup["order"]["reference"], first.order.reference)
        self.assertEqual(pickup["order"]["customer"], "first name last name")
        self.assertEqual(pickup["store"], dict(id=norte.id, name="norte"))
        self.assertEqual(pickup["source"], dict(id=sul.id, name="sul"))
        self.assertEqual(pickup["overdue"], False)
        self.assertNotIn("code", pickup)

        # the pickups of a stage, of an order or matching a search (the
        # reference or email of the order) are listed by their filter
        data = self._get("/api/pickups?stage=to_prepare", headers)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [second.id])

        # the ones of an active stage oldest first too (as in the board), with
        # the date since when each one waits in it
        data = self._get("/api/pickups?stage=to_dispatch&limit=1", headers)
        self.assertEqual(data["total"], 2)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [first.id])
        self.assertEqual(
            data["pickups"][0]["since"],
            budy.Pickup.get(id=first.id).events[-1]["timestamp"],
        )

        data = self._get("/api/pickups?stage=all&order=%d" % third.order.id, headers)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [third.id])

        data = self._get("/api/pickups?query=%s" % first.order.reference, headers)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [first.id])

        data = self._get("/api/pickups?query=other@email.com", headers)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [third.id])

        data = self._get("/api/pickups?query=UNKNOWN", headers)
        self.assertEqual(data, dict(total=0, pickups=[]))

        # the pickups are paged, the total being the one of every page
        data = self._get("/api/pickups?skip=1&limit=1", headers)
        self.assertEqual(data["total"], 3)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [second.id])

        # the newest first, for the pickups that are not active
        data = self._get("/api/pickups?stage=all", headers)
        self.assertEqual(
            [pickup["id"] for pickup in data["pickups"]],
            [third.id, second.id, first.id],
        )

        response = self.app.get("/api/pickups", query="stage=unknown", headers=headers)
        self.assertEqual(response.code, 400)

        # the pages are bounded, as every pickup of a page is loaded
        self._get("/api/pickups?limit=100", headers)
        for query in ("limit=0", "limit=101", "limit=-1", "skip=-1"):
            response = self.app.get("/api/pickups", query=query, headers=headers)
            self.assertEqual(response.code, 400)

    def test_list_shop(self):
        norte, sul, este = self._create_stores()
        first = self._create_at(norte, sul)
        second = self._create_at(norte, norte)
        third = self._create_at(sul, este)

        # a shop account only lists the pickups of its shop, the ones it
        # hosts and the ones it sends, whatever shop it asks for
        headers = self._login(username="shop-sul", store=sul)
        data = self._get("/api/pickups?store=%d" % norte.id, headers)

        self.assertEqual(
            [pickup["id"] for pickup in data["pickups"]], [first.id, third.id]
        )

        # the pickups of the shop are paged as the other ones, with the
        # total of the ones it hosts and sends (each one counted once)
        data = self._get("/api/pickups?skip=1&limit=1", headers)
        self.assertEqual(data["total"], 2)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [third.id])

        data = self._get("/api/pickups?stage=all&skip=2", headers)
        self.assertEqual(data, dict(total=2, pickups=[]))

        # while the back office views as any shop, or as every shop
        headers = self._login(username="office")
        data = self._get("/api/pickups?store=%d" % norte.id, headers)

        self.assertEqual(
            [pickup["id"] for pickup in data["pickups"]], [first.id, second.id]
        )

    def test_list_overdue(self):
        norte, sul, este = self._create_stores()
        late = self._create_at(norte, norte)
        late.mark_ready_s()
        late = budy.Pickup.get(id=late.id)
        late.deadline = time.time() - 60
        late.save()
        waiting = self._create_at(norte, norte)
        waiting.mark_ready_s()

        headers = self._login()
        data = self._get("/api/pickups?stage=overdue", headers)

        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [late.id])
        self.assertEqual(data["pickups"][0]["overdue"], True)

    def test_list_views(self):
        norte, sul, este = self._create_stores()
        first = self._create_at(norte, sul)
        second = self._create_at(sul, este, email="other@email.com")

        # an account restricted by the view of its role (eg: to the pickups
        # of a store) lists, counts and searches only the ones in its view,
        # whatever shop it asks for
        headers = self._login(username="role-norte", view=dict(store=norte.id))
        for query in ("", "?stage=all", "?store=%d" % sul.id):
            data = self._get("/api/pickups" + query, headers)
            self.assertEqual(data["total"], 1)
            self.assertEqual([pickup["id"] for pickup in data["pickups"]], [first.id])

        for query in ("other@email.com", second.order.reference):
            data = self._get("/api/pickups?query=%s" % query, headers)
            self.assertEqual(data, dict(total=0, pickups=[]))

        data = self._get("/api/pickups/count", headers)
        self.assertEqual((data["to_dispatch"], data["all"]), (1, 1))
        data = self._get("/api/pickups/count?store=%d" % sul.id, headers)
        self.assertEqual((data["to_dispatch"], data["all"]), (1, 1))

        # a shop account whose role has a view of another store is refused, as
        # the view would replace the store of the account, while the view of
        # its own store restricts it to the pickups that it hosts
        for index, view in enumerate((dict(store=norte.id), dict(source=este.id))):
            headers = self._login(username="mixed-%d" % index, store=sul, view=view)
            for path in ("/api/pickups", "/api/pickups/count"):
                response = self.app.get(path, headers=headers)
                self.assertEqual(response.code, 403)

        headers = self._login(username="host-sul", store=sul, view=dict(store=sul.id))
        data = self._get("/api/pickups", headers)
        self.assertEqual([pickup["id"] for pickup in data["pickups"]], [second.id])

    def test_list_unauthenticated(self):
        response = self.app.get("/api/pickups")
        self.assertEqual(response.code, 403)
        response = self.app.post("/api/pickups/scan", data=b"{}")
        self.assertEqual(response.code, 403)

    def test_count(self):
        norte, sul, este = self._create_stores()
        self._create_at(norte, sul)
        ready = self._create_at(norte, norte)
        ready.mark_ready_s()
        self._create_at(sul, este)
        canceled = self._create_at(este, este)
        canceled.cancel_s()

        headers = self._login()
        data = self._get("/api/pickups/count", headers)

        self.assertEqual(
            data,
            dict(
                to_source=0,
                to_dispatch=2,
                in_transit=0,
                to_prepare=0,
                ready=1,
                collected=0,
                closed=1,
                active=3,
                overdue=0,
                all=4,
                shop=None,
            ),
        )

        # the counts of a shop are the ones of the pickups of the shop,
        # a pickup hosted and sent by it being counted once
        headers = self._login(username="shop-este", store=este)
        data = self._get("/api/pickups/count", headers)

        self.assertEqual(data["to_dispatch"], 1)
        self.assertEqual(data["closed"], 1)
        self.assertEqual(data["active"], 1)
        self.assertEqual(data["all"], 2)
        self.assertEqual(data["shop"], dict(id=este.id, name="este"))

    def test_scan(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(norte, sul)
        pickup.dispatch_s()

        # the scan of the tag of a parcel in transit only opens it for the
        # back office, unless it's viewing as its pickup store (as the parcel
        # may be scanned anywhere, eg: at the store that sends it)
        headers = self._login()
        for object in (
            dict(barcode="TRF00001"),
            dict(barcode="TRF00001", store=None),
            dict(barcode="TRF00001", store=sul.id),
        ):
            data = self._post("/api/pickups/scan", object, headers)
            self.assertEqual(data["action"], "opened")
            self.assertEqual(budy.Pickup.get(id=pickup.id).status, "in_transit")

        data = self._post(
            "/api/pickups/scan", dict(barcode="TRF00001", store=norte.id), headers
        )

        self.assertEqual(data["action"], "received")
        self.assertEqual(data["pickup"]["status"], "at_store")
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "at_store")

        # the scan of the order of a pickup that is not in transit opens it
        data = self._post(
            "/api/pickups/scan", dict(barcode=pickup.order.reference), headers
        )
        self.assertEqual(data["action"], "opened")
        self.assertEqual(data["pickup"]["id"], pickup.id)

        # the QR code of the transport slip finds the pickup too
        qr_code = "A:1*B:2*C:PT*D:GT*E:N*F:20261215*G:GT/1*H:ABCD1234-00001*I1:0"
        data = self._post("/api/pickups/scan", dict(barcode=qr_code), headers)
        self.assertEqual(data["pickup"]["id"], pickup.id)

        # an unknown barcode changes nothing
        response = self.app.post(
            "/api/pickups/scan",
            data=json.dumps(dict(barcode="UNKNOWN")).encode("utf-8"),
            headers=headers,
        )
        self.assertEqual(response.code, 404)
        self.assertIn(b"No pickup found for barcode", response.data)

    def test_scan_shop(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(norte, sul)
        pickup.dispatch_s()

        # the shop that sends the parcel only opens it, as the parcel is
        # received by the scan of its pickup store, whatever store it asks for
        headers = self._login(username="shop-sul", store=sul)
        data = self._post(
            "/api/pickups/scan", dict(barcode="TRF00001", store=norte.id), headers
        )

        self.assertEqual(data["action"], "opened")
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "in_transit")

        # and another shop can't scan it at all
        headers = self._login(username="shop-este", store=este)
        response = self.app.post(
            "/api/pickups/scan",
            data=json.dumps(dict(barcode="TRF00001")).encode("utf-8"),
            headers=headers,
        )
        self.assertEqual(response.code, 403)
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "in_transit")

        # while the shop that hosts the pickup receives its parcel
        headers = self._login(username="shop-norte", store=norte)
        data = self._post("/api/pickups/scan", dict(barcode="TRF00001"), headers)

        self.assertEqual(data["action"], "received")
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "at_store")

    def test_print_tags(self):
        norte, sul, este = self._create_stores()
        sul.meta = dict(sul.meta, print_node="node-1")
        sul.save()
        printed = self._create_at(norte, sul)
        unprinted = self._create_at(norte, este)
        jobs = []
        self.app.colony_print_api = appier.MockObject(
            print_default_node=lambda node, **kwargs: jobs.append(node)
            or dict(id="job-%d" % len(jobs))
        )

        # each tag is printed by the printer of the store that packs its
        # parcel, the ones of a store with no printer being reported as
        # so (to be printed from their PDF instead)
        headers = self._login()
        data = self._post(
            "/api/pickups/print", dict(ids=[printed.id, unprinted.id]), headers
        )

        self.assertEqual(jobs, ["node-1"])
        self.assertEqual(
            data["results"],
            [
                dict(id=printed.id, printed=True, job="job-1"),
                dict(
                    id=unprinted.id,
                    printed=False,
                    message="No printer set for store 'este'",
                ),
            ],
        )

        # the pickups to print must be valid and bounded in number, as each
        # one of them creates a print job
        for ids in ([], ["", " "], [printed.id, "x"], list(range(1, 102))):
            response = self.app.post(
                "/api/pickups/print",
                data=json.dumps(dict(ids=ids)).encode("utf-8"),
                headers=headers,
            )
            self.assertEqual(response.code, 400)
        self.assertEqual(jobs, ["node-1"])

        # a shop account can't print the tags of other shops, none of the
        # tags being printed when one of them is of another shop
        headers = self._login(username="shop-este", store=este)
        response = self.app.post(
            "/api/pickups/print",
            data=json.dumps(dict(ids=[unprinted.id, printed.id])).encode("utf-8"),
            headers=headers,
        )
        self.assertEqual(response.code, 403)
        self.assertEqual(jobs, ["node-1"])

    def test_print_tags_logo(self):
        norte, sul, este = self._create_stores()
        sul.meta = dict(sul.meta, print_node="node-1")
        sul.save()
        pickups = [self._create_at(norte, sul) for _index in range(3)]
        jobs, urls = [], []
        self.app.colony_print_api = appier.MockObject(
            print_default_node=lambda node, **kwargs: jobs.append(node) or dict(id="1")
        )

        # the logo of the tags is retrieved once for all the ones printed at
        # once, a logo that fails to be retrieved not being tried again
        def get(url, *args, **kwargs):
            urls.append(url)
            raise appier.OperationalError(message="Not Found")

        headers = self._login()
        _get = appier.get
        appier.get = get
        try:
            appier.conf_s("STORE_LOGO", "https://example.com/logo.png")
            data = self._post(
                "/api/pickups/print",
                dict(ids=[pickup.id for pickup in pickups]),
                headers,
            )
        finally:
            appier.get = _get
            appier.conf_r("STORE_LOGO")

        self.assertEqual([result["printed"] for result in data["results"]], [True] * 3)
        self.assertEqual(len(jobs), 3)
        self.assertEqual(urls, ["https://example.com/logo.png"])

        # with no Pillow to draw the logo (nor the codes) every pickup still
        # has its own result, instead of the whole request failing
        pil = sys.modules.get("PIL", None)
        sys.modules["PIL"] = None
        try:
            appier.conf_s("STORE_LOGO", "https://example.com/logo.png")
            data = self._post("/api/pickups/print", dict(ids=[pickups[0].id]), headers)
        finally:
            appier.conf_r("STORE_LOGO")
            if pil:
                sys.modules["PIL"] = pil
            else:
                del sys.modules["PIL"]

        self.assertEqual(
            [(result["id"], result["printed"]) for result in data["results"]],
            [(pickups[0].id, False)],
        )
        self.assertEqual(len(jobs), 3)

    def test_tags(self):
        norte, sul, este = self._create_stores()
        first = self._create_at(norte, sul)
        second = self._create_at(norte, norte)

        # the tags of several pickups are shown in a single page, one per
        # printed page (as the labels are printed one by one)
        headers = self._login()
        response = self.app.get(
            "/api/pickups/tags",
            query="ids=%d,%d" % (first.id, second.id),
            headers=headers,
        )
        data = response.data.decode("utf-8")

        self.assertEqual(response.code, 200)
        self.assertEqual(data.count('class="tag"'), 2)
        self.assertIn(first.order.reference, data)
        self.assertIn("HOLD IN STORE", data)

        response = self.app.get("/api/pickups/tags", query="ids=", headers=headers)
        self.assertEqual(response.code, 400)

        response = self.app.get(
            "/api/pickups/tags", query="ids=%d,abc" % first.id, headers=headers
        )
        self.assertEqual(response.code, 400)

        # a shop account sees the tags of its own shop only
        headers = self._login(username="shop-este", store=este)
        response = self.app.get(
            "/api/pickups/tags", query="ids=%d" % first.id, headers=headers
        )
        self.assertEqual(response.code, 403)

    def test_tags_views(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(sul, este)

        # an account restricted by the view of its role neither sees nor
        # prints the tags of the pickups that are not in its view
        headers = self._login(username="role-norte", view=dict(store=norte.id))
        for path in ("/api/pickups/tags", "/api/pickups/tags.pdf"):
            response = self.app.get(path, query="ids=%d" % pickup.id, headers=headers)
            self.assertEqual(response.code, 404)
            self.assertNotIn(pickup.order.reference.encode("utf-8"), response.data)

        response = self.app.post(
            "/api/pickups/print",
            data=json.dumps(dict(ids=[pickup.id])).encode("utf-8"),
            headers=headers,
        )
        self.assertEqual(response.code, 404)

    def test_tags_pdf(self):
        norte, sul, este = self._create_stores()
        first = self._create_at(norte, sul)
        second = self._create_at(norte, norte)

        headers = self._login()
        try:
            appier.conf_s("BUDY_HEADLESS_URL", "https://headless.example.com")
            appier.conf_s("BUDY_HEADLESS_KEY", "secret")
            response = self.app.get(
                "/api/pickups/tags.pdf",
                query="ids=%d,%d" % (first.id, second.id),
                headers=headers,
            )
        finally:
            appier.conf_r("BUDY_HEADLESS_URL")
            appier.conf_r("BUDY_HEADLESS_KEY")

        location = response.headers["Location"]
        self.assertEqual(response.code, 303)
        self.assertIn("prefer_css_page_size=1", location)
        self.assertIn(appier.legacy.quote("/api/pickups/tags?", safe=""), location)

        # the parameters of the page of the tags may come in any order (as
        # the dictionaries of the older versions of Python are not ordered)
        self.assertIn(appier.legacy.quote("skey=", safe=""), location)
        self.assertIn(
            appier.legacy.quote("ids=%d%%2C%d" % (first.id, second.id), safe=""),
            location,
        )

    def test_show(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(norte, sul)

        # the pickup shows its items with their stock in the pickup store
        # and in the source one, and the log of its events
        headers = self._login()
        data = self._get("/api/pickups/%d" % pickup.id, headers)

        self.assertEqual(data["id"], pickup.id)
        self.assertEqual(data["status"], "to_dispatch")
        self.assertEqual(len(data["items"]), 1)
        item = data["items"][0]
        self.assertEqual(item["sku"], "0202ARG0003")
        self.assertEqual(item["quantity"], 1.0)
        self.assertEqual(item["stock_here"], 0)
        self.assertEqual(item["stock_source"], 5)
        self.assertEqual([event["status"] for event in data["events"]], ["to_dispatch"])
        self.assertEqual(data["messages"], [])
        self.assertEqual(data["phone"], "912 345 678")
        self.assertEqual(data["printer"], False)
        self.assertNotIn("code", data)

        # a shop account can't see the pickups of other shops
        headers = self._login(username="shop-este", store=este)
        response = self.app.get("/api/pickups/%d" % pickup.id, headers=headers)
        self.assertEqual(response.code, 403)

    def test_act(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(norte, sul)
        headers = self._login()
        path = "/api/pickups/%d/" % pickup.id

        # the actions run the operations of the pickup, answering with it
        data = self._post(path + "dispatch", dict(), headers)
        self.assertEqual(data["status"], "in_transit")
        self.assertEqual(data["transfer_code"], "TRF00001")

        data = self._post(path + "sync", dict(), headers)
        self.assertEqual(data["atcud"], "ABCD1234-00001")

        data = self._post(path + "receive", dict(), headers)
        self.assertEqual(data["status"], "at_store")

        event = appier_extras.admin.Event(name="pickup.*", handler="http")
        event.save()
        self.app.delay = lambda method, kwargs: None

        data = self._post(path + "ready", dict(), headers)
        self.assertEqual(data["status"], "ready")

        data = self._post(path + "remind", dict(last=True), headers)
        self.assertEqual(data["notifications"], ["pickup.ready", "pickup.last_call"])
        self.assertEqual(
            [(message["name"], message["channel"]) for message in data["messages"]],
            [("pickup.ready", "http"), ("pickup.last_call", "http")],
        )

        # a wrong code never hands over the pickup
        code = budy.Pickup.get(id=pickup.id, rules=False).code
        wrong = "%06d" % ((int(code) + 1) % 1000000)
        response = self.app.post(
            path + "confirm",
            data=json.dumps(dict(code=wrong)).encode("utf-8"),
            headers=headers,
        )
        self.assertEqual(response.code, 500)
        self.assertIn(b"Invalid pickup code", response.data)
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "ready")

        data = self._post(path + "confirm", dict(code=code), headers)
        self.assertEqual(data["status"], "collected")

        response = self.app.post(path + "unknown", data=b"{}", headers=headers)
        self.assertEqual(response.code, 400)

    def test_act_source(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(norte, sul)
        headers = self._login()
        path = "/api/pickups/%d/" % pickup.id

        data = self._post(path + "assign", dict(store=este.id), headers)
        self.assertEqual(data["source"], dict(id=este.id, name="este"))

        data = self._post(path + "cancel", dict(), headers)
        self.assertEqual(data["status"], "canceled")

        other = self._create_at(norte, norte)
        self._post("/api/pickups/%d/ready" % other.id, dict(), headers)
        data = self._post("/api/pickups/%d/expire" % other.id, dict(), headers)
        self.assertEqual(data["status"], "expired")

        # a shop account can't act on the pickups of other shops
        headers = self._login(username="shop-sul", store=sul)
        response = self.app.post(
            "/api/pickups/%d/cancel" % other.id, data=b"{}", headers=headers
        )
        self.assertEqual(response.code, 403)

    def test_act_views(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(sul, este)

        # an account restricted by the view of its role neither sees nor acts
        # on the pickups that are not in its view, nor reaches any of them
        # through the models of the admin (as its role has no such token)
        headers = self._login(username="role-norte", view=dict(store=norte.id))
        response = self.app.get("/api/pickups/%d" % pickup.id, headers=headers)
        self.assertEqual(response.code, 404)
        response = self.app.post(
            "/api/pickups/%d/cancel" % pickup.id, data=b"{}", headers=headers
        )
        self.assertEqual(response.code, 404)
        self.assertEqual(budy.Pickup.get(id=pickup.id).status, "to_dispatch")

        response = self.app.get("/api/admin/models/pickups", headers=headers)
        self.assertEqual(response.code, 403)

    def test_tag(self):
        pickup = self._create_pickup()
        pickup.dispatch_s()

        headers = self._login()

        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        # the tag shows the stores, the order with its customer and its
        # transfer (with the ATCUD and the QR code of its transport slip)
        # and the items, the codes being Data Matrix codes
        dot = appier.legacy.unichr(0xB7)
        self.assertEqual(response.code, 200)
        self.assertIn('class="tag tag-slip"', data)
        self.assertIn("STORE PICKUP", data)
        self.assertIn(">SUL<", data)
        self.assertIn(">NORTE<", data)
        self.assertIn("TRANSFER TRF00001 %s ATCUD ABCD1234-00001" % dot, data)
        self.assertIn(pickup.order.reference, data)
        self.assertIn("FIRST NAME LAST NAME", data)
        self.assertIn(self._svg(pickup.order.reference), data)
        self.assertIn(self._svg("SLIP-901"), data)
        self.assertIn("css/tag.css", data)
        self.assertIn("images/tag/arrow.svg", data)

        # the item with a valid UPC-A code is coded by it, the other one by
        # its SKU, with their quantities
        self.assertIn(self._svg("036000291452"), data)
        self.assertIn(self._svg("0202ARG0003"), data)
        self.assertIn("CONTENTS %s 2 ITEMS %s 3 UNITS<" % (dot, dot), data)
        self.assertIn("2" + appier.legacy.unichr(0xD7) + " watch", data)

        # the texts start after their code, further for the larger ones (eg:
        # of 18 modules), so that they never cover it
        self.assertIn('class="tag-text tag-reference" style="left: 17.20mm;"', data)
        self.assertEqual(data.count('tag-item-name" style="left: 6.90mm;"'), 2)

        product = pickup.order.lines[0].product
        product.sku = "ABCDEFGHIJKLMNOP"
        product.save()
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")
        self.assertIn(self._svg("ABCDEFGHIJKLMNOP"), data)
        self.assertEqual(data.count('tag-item-name" style="left: 7.35mm;"'), 1)
        self.assertEqual(data.count('tag-item-value" style="left: 7.35mm;"'), 1)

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
        self.assertIn("STORE PICKUP", data)
        self.assertIn("CARRIED BY THE SHOP", data)
        self.assertNotIn("TRANSFER TRF", data)
        self.assertNotIn("tag-slip", data)
        self.assertIn(self._svg(pickup.order.reference), data)

    def test_tag_reserve(self):
        pickup = self._create_pickup(source=10)

        headers = self._login()

        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        # an in-store reservation gets a hold tag, with no route nor transfer
        self.assertEqual(response.code, 200)
        self.assertIn("HOLD IN STORE", data)
        self.assertIn("Held at the pickup store, no shipping", data)
        self.assertIn("images/tag/store.svg", data)
        self.assertNotIn("images/tag/arrow.svg", data)
        self.assertNotIn("tag-slip", data)
        self.assertIn(self._svg(pickup.order.reference), data)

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
        self.assertIn(self._svg("0202ARG0003-012"), data)
        self.assertIn(self._svg("0202ARG0003-014"), data)
        self.assertNotIn(self._svg("0202ARG0003"), data)

    def test_tag_unencodable(self):
        pickup = self._create_pickup(source=10)
        product = pickup.order.lines[0].product
        product.sku = "ANEL" + appier.legacy.unichr(0x100)
        product.save()

        headers = self._login()

        # a code that can't be encoded (eg: with a letter out of Latin-1)
        # is shown with no code, instead of failing the whole tag
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        self.assertEqual(response.code, 200)
        self.assertIn(product.sku, data)
        self.assertEqual(data.count('class="tag-item-code"'), 1)

    def test_tag_escaped(self):
        pickup = self._create_pickup(source=10)
        product = pickup.order.lines[0].product
        product.short_description = "<b>ring</b>"
        product.save()
        address = pickup.order.billing_address
        address.first_name = "<script>alert(1)</script>"
        address.save()

        headers = self._login()

        # the texts of the customer and of the products are escaped in the
        # page of the tag, never read as markup
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        data = response.data.decode("utf-8")

        self.assertEqual(response.code, 200)
        self.assertIn("&lt;SCRIPT&gt;ALERT(1)&lt;/SCRIPT&gt;", data)
        self.assertIn("&lt;b&gt;ring&lt;/b&gt;", data)
        self.assertNotIn("<script>", data.lower())
        self.assertNotIn("<b>ring", data)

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
                transportation_slip=dict(
                    object_id=901, identifier="TRS00001", atcud="LATE-00001"
                ),
            )

        self.app.omni_api["get_transfer"] = get_transfer
        pickup.dispatch_s()

        headers = self._login()

        # the transport slip not yet issued when the pickup was dispatched
        # is retrieved for the tag (with its QR code), once (as it's then
        # kept)
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        self.assertEqual(response.code, 200)
        self.assertIn("LATE-00001", response.data.decode("utf-8"))
        self.assertIn(self._svg("SLIP-901"), response.data.decode("utf-8"))

        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        self.assertEqual(response.code, 200)
        self.assertEqual(calls, [1, 1])

    def test_tag_invalid(self):
        pickup = self._create_pickup()

        response = self.app.get("/api/pickups/%d/tag" % pickup.id)

        self.assertEqual(response.code, 403)
        self.assertNotIn(b"STORE PICKUP", response.data)

        headers = self._login()

        response = self.app.get("/api/pickups/9999/tag", headers=headers)

        self.assertEqual(response.code, 404)

    def test_tag_locale(self):
        pickup = self._create_pickup(source=10)

        headers = self._login()

        # the tag is in the language set for the tags (eg: Portuguese), the
        # names of the stores, items and customers being as they are
        try:
            appier.conf_s("PICKUP_TAG_LOCALE", "pt_pt")
            response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        finally:
            appier.conf_r("PICKUP_TAG_LOCALE")
        data = response.data.decode("utf-8")

        dot = appier.legacy.unichr(0xB7)
        self.assertEqual(response.code, 200)
        self.assertIn("RESERVA EM LOJA", data)
        self.assertIn("Reservado na loja de levantamento, sem envio", data)
        self.assertIn("LEVANTAR AT" + appier.legacy.unichr(0xC9), data)
        self.assertIn(">MANTER SECO<", data)
        self.assertIn(
            "CONTE"
            + appier.legacy.unichr(0xDA)
            + "DO %s 2 ARTIGOS %s 3 UNIDADES" % (dot, dot),
            data,
        )
        self.assertIn(" watch<", data)
        self.assertNotIn("HOLD IN STORE", data)

    def test_tag_logo(self):
        pickup = self._create_pickup(source=10)

        headers = self._login()

        # the logo set for the tags is shown at their top (by its URL), the
        # tags of no logo showing only the mark of budy
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        self.assertNotIn("tag-logo", response.data.decode("utf-8"))

        try:
            appier.conf_s("STORE_LOGO", "https://example.com/store.png")
            response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        finally:
            appier.conf_r("STORE_LOGO")
        data = response.data.decode("utf-8")

        self.assertEqual(response.code, 200)
        self.assertIn(
            '<img class="tag-logo" src="https://example.com/store.png" alt="" />', data
        )
        self.assertIn("tag-budy", data)

    def test_tag_shop(self):
        norte, sul, este = self._create_stores()
        pickup = self._create_at(norte, sul)

        # the tag of a pickup is the one of the shops of the pickup, as it
        # shows the customer and the items of the order
        headers = self._login(username="shop-sul", store=sul)
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        self.assertEqual(response.code, 200)

        headers = self._login(username="shop-este", store=este)
        response = self.app.get("/api/pickups/%d/tag" % pickup.id, headers=headers)
        self.assertEqual(response.code, 403)
        self.assertNotIn(pickup.order.reference.encode("utf-8"), response.data)

        response = self.app.get("/api/pickups/%d/tag.pdf" % pickup.id, headers=headers)
        self.assertEqual(response.code, 403)

    def test_tag_pdf(self):
        pickup = self._create_pickup()

        headers = self._login()

        # the PDF is rendered by the headless service, from the tag page,
        # with the size of the page of the tag (a 101.6 x 152.4 mm label)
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

    def _login(self, username="admin", store=None, view=None):
        account = appier_extras.admin.Account(
            username=username,
            email="%s@admin.com" % username,
            password=appier_extras.admin.Account.generate("password"),
            type=appier_extras.admin.Account.ADMIN_TYPE,
            enabled=True,
        )
        if view:
            role = appier_extras.admin.Role(name=username, tokens=["admin"], view_=view)
            role.save()
            account.type = appier_extras.admin.Account.USER_TYPE
            account.roles = [role]
        if store:
            account.meta = dict(store=store.id)
        account.save(validate=False)
        response = self.app.get(
            "/api/admin/login", query="username=%s&password=password" % username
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
                transportation_slip=dict(
                    object_id=901, identifier="TRS00001", atcud="ABCD1234-00001"
                ),
            ),
            qr_code_document=lambda object_id: barcode.to_png_matrix(
                barcode.datamatrix("SLIP-%d" % object_id), scale=10
            ),
        )

        return budy.Pickup.create_s(order)

    def _svg(self, value):
        return barcode.to_svg_matrix(barcode.datamatrix(value))

    def _get(self, path, headers):
        response = self.app.get(path, headers=headers)
        self.assertEqual(response.code, 200)
        return json.loads(response.data.decode("utf-8"))

    def _post(self, path, object, headers):
        response = self.app.post(
            path, data=json.dumps(object).encode("utf-8"), headers=headers
        )
        self.assertEqual(response.code, 200)
        return json.loads(response.data.decode("utf-8"))

    def _create_stores(self):
        stores = []
        for name, omni_id in (("norte", 10), ("sul", 20), ("este", 30)):
            store = budy.Store(name=name, currency_code="EUR")
            store.meta = dict(omni_id=omni_id)
            store.save()
            stores.append(store)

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
        return stores

    def _create_at(self, store, source, email="username@email.com"):
        product = budy.Product(
            short_description="ring",
            gender="Female",
            price=10.0,
            quantity_hand=10.0,
            sku="0202ARG0003",
        )
        product.meta = dict(
            object_id=100, stocks=[dict(store_id=source.omni_id, stock_on_hand=5)]
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
            phone_number="912 345 678",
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
        order.email = email
        order.store = store
        order.save()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()
        return budy.Pickup.create_s(order)
