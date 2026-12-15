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


class OrderAPITest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_count(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        self._create_order()
        self._create_order(status="paid")
        self._create_order(status="invoiced")
        self._create_order(status="invoiced", store=store)

        headers = self._login()

        response = self.app.get("/api/orders/count", headers=headers)

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=4))

        response = self.app.get(
            "/api/orders/count",
            query="find_d=status:equals:invoiced",
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=2))

        response = self.app.get(
            "/api/orders/count",
            query="find_d=status:in:paid%3Binvoiced&find_d=store:is_null",
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=2))

        response = self.app.get(
            "/api/orders/count",
            query="find_d=status:equals:canceled",
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=0))

    def test_count_filters(self):
        if not budy.Order._is_mongo():
            self.skipTest("The operators of the filters need MongoDB")

        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        self._create_order(status="paid", paid=True)
        self._create_order(status="invoiced", paid=True, store=store)
        self._create_order(status="sent", paid=True, store=store)
        self._create_order(status="canceled", paid=True)
        self._create_order(status="paid", paid=True, meta=dict(omni_timestamp=1.0))

        headers = self._login()

        response = self.app.get(
            "/api/orders/count",
            query="find_d=status:in:invoiced%3Bsent&find_d=store:not_null",
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=2))

        response = self.app.get(
            "/api/orders/count",
            query="find_d=paid:equals:true&find_d=status:not_equals:canceled"
            + "&find_d=meta.omni_timestamp:is_null",
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=3))

        response = self.app.get(
            "/api/orders/count", query="find_s=bd-00000&find_i=1", headers=headers
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=5))

        response = self.app.get(
            "/api/orders/count", query="find_s=.%2A&find_i=1", headers=headers
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=0))

    def test_count_paging(self):
        self._create_order()
        self._create_order()
        self._create_order()

        headers = self._login()

        response = self.app.get(
            "/api/orders/count",
            query="skip=2&limit=1&sort=id:descending",
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=3))

    def test_count_views(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.save()
        other = budy.Store(name="other", currency_code="EUR")
        other.save()

        self._create_order(store=store)
        self._create_order(store=other)
        self._create_order(store=other)

        # the orders are counted with the views of the roles of the
        # account, as the lists of the admin are, so that an account
        # restricted to a store only counts the orders of that store
        role = appier_extras.admin.Role(
            name="store", tokens=["*"], view_=dict(store=store.id)
        )
        role.save(validate=False)

        headers = self._login(roles=[role])

        response = self.app.get("/api/orders/count", headers=headers)

        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.data.decode("utf-8")), dict(count=1))

        response = self.app.get(
            "/api/admin/models/order", query="limit=0", headers=headers
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(len(json.loads(response.data.decode("utf-8"))), 1)

    def test_count_unauthenticated(self):
        self._create_order()

        response = self.app.get("/api/orders/count")

        self.assertEqual(response.code, 403)
        self.assertNotIn(b"count", response.data)

        headers = self._login(type=appier_extras.admin.Account.USER_TYPE)

        response = self.app.get("/api/orders/count", headers=headers)

        self.assertEqual(response.code, 403)
        self.assertNotIn(b"count", response.data)

    def test_figures(self):
        if not budy.Order._is_mongo():
            self.skipTest("The operators of the figures need MongoDB")

        now = 10000000

        self._create_order(status="paid", paid=True, date=now - 60, total=10.0)
        self._create_order(status="sent", paid=True, date=now - 3600, total=20.0)
        self._create_order(
            status="paid",
            paid=True,
            date=now - 7200,
            total=5.0,
            currency="GBP",
            quantity=2.0,
        )
        self._create_order(status="canceled", paid=True, date=now - 60, total=100.0)
        self._create_order(status="returned", paid=True, date=now - 60, total=100.0)
        self._create_order(status="paid", paid=True, date=now - 86400, total=100.0)
        self._create_order(status="paid", paid=True, date=now + 60, total=100.0)
        self._create_order(status="waiting_payment", total=100.0)

        headers = self._login()

        # the orders of the period that still stand are summed, the
        # canceled and returned ones, the ones paid out of it and the
        # ones not paid being left out, with the sales per currency,
        # the one of the most orders first
        response = self.app.get(
            "/api/orders/figures",
            query="start=%d&end=%d" % (now - 86400, now),
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        figures = json.loads(response.data.decode("utf-8"))
        self.assertEqual(figures["orders"], 3)
        self.assertEqual(figures["units"], 4.0)
        self.assertEqual(
            figures["sales"],
            [
                dict(currency="EUR", total=30.0, orders=2),
                dict(currency="GBP", total=5.0, orders=1),
            ],
        )

        response = self.app.get(
            "/api/orders/figures",
            query="start=%d&end=%d" % (now - 2 * 86400, now - 86400),
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        figures = json.loads(response.data.decode("utf-8"))
        self.assertEqual(figures["orders"], 1)
        self.assertEqual(
            figures["sales"], [dict(currency="EUR", total=100.0, orders=1)]
        )

    def test_figures_views(self):
        if not budy.Order._is_mongo():
            self.skipTest("The operators of the figures need MongoDB")

        now = 10000000

        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        self._create_order(status="paid", paid=True, date=now, total=10.0, store=store)
        self._create_order(status="paid", paid=True, date=now, total=20.0)

        role = appier_extras.admin.Role(
            name="store", tokens=["*"], view_=dict(store=store.id)
        )
        role.save(validate=False)

        headers = self._login(roles=[role])

        response = self.app.get(
            "/api/orders/figures",
            query="start=%d&end=%d" % (now - 86400, now),
            headers=headers,
        )

        self.assertEqual(response.code, 200)
        figures = json.loads(response.data.decode("utf-8"))
        self.assertEqual(figures["orders"], 1)
        self.assertEqual(figures["sales"], [dict(currency="EUR", total=10.0, orders=1)])

    def test_figures_invalid(self):
        headers = self._login()

        # the period must be a valid one, of a month at most, so that
        # a request never sums every order of the store
        for query in (
            "",
            "start=100",
            "start=invalid&end=200",
            "start=200&end=100",
            "start=100&end=100",
            "start=0&end=%d" % (32 * 86400),
        ):
            response = self.app.get("/api/orders/figures", query=query, headers=headers)

            self.assertEqual(response.code, 400, query)
            self.assertNotIn(b"sales", response.data)

    def test_figures_unauthenticated(self):
        response = self.app.get("/api/orders/figures", query="start=0&end=100")

        self.assertEqual(response.code, 403)
        self.assertNotIn(b"sales", response.data)

        headers = self._login(type=appier_extras.admin.Account.USER_TYPE)

        response = self.app.get(
            "/api/orders/figures", query="start=0&end=100", headers=headers
        )

        self.assertEqual(response.code, 403)
        self.assertNotIn(b"sales", response.data)

    def _login(self, type=None, roles=None):
        type = type or appier_extras.admin.Account.ADMIN_TYPE
        account = appier_extras.admin.Account(
            username="admin",
            email="admin@admin.com",
            password=appier_extras.admin.Account.generate("password"),
            type=type,
            enabled=True,
            roles=roles or [],
        )
        account.save(validate=False)
        response = self.app.get(
            "/api/admin/login", query="username=admin&password=password"
        )
        self.assertEqual(response.code, 200)
        session_id = json.loads(response.data.decode("utf-8"))["session_id"]
        return [("X_SESSION_ID", session_id)]

    def _create_order(
        self,
        status=None,
        paid=False,
        store=None,
        meta=None,
        date=None,
        total=None,
        currency="EUR",
        quantity=1.0,
    ):
        order = budy.Order()
        order.save()
        if status:
            order.status = status
        if paid:
            order.paid = paid
        if store:
            order.store = store
        if meta:
            order.meta = meta
        if date:
            order.date = date
        order.save()
        if not total == None:
            order._set_fields(total=total, currency=currency, quantity=quantity)
        return order
