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
import logging
import unittest

import appier

import budy


class PickupBotTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_tick(self):
        calls = []

        bot = budy.PickupBot(owner=self.app)
        bot.expire_pickups = lambda: calls.append("expire")
        bot.remind_pickups = lambda: calls.append("remind")
        bot.tick()

        self.assertEqual(bot.enabled, False)
        self.assertEqual(calls, [])

        # the expired pickups are expired before the reminders are sent,
        # so that no reminder is sent for a pickup that just expired
        bot.enabled = True
        bot.tick()

        self.assertEqual(calls, ["expire", "remind"])

    def test_expire_pickups(self):
        expired = self._create_ready(days=11)
        waiting = self._create_ready(days=1)

        bot = budy.PickupBot(owner=self.app, enabled=True)
        bot.expire_pickups()

        self.assertEqual(budy.Pickup.get(id=expired.id).status, "expired")
        self.assertEqual(budy.Pickup.get(id=waiting.id).status, "ready")

    def test_expire_pickups_failure(self):
        failed = self._create_ready(days=11)
        expired = self._create_ready(days=11)

        # a pickup that fails to expire (eg: as its order can't be read)
        # doesn't stop the others from expiring
        def expire_s(pickup):
            if pickup.id == failed.id:
                raise appier.OperationalError(message="Order is unavailable")
            return expire_base(pickup)

        expire_base = budy.Pickup.expire_s
        budy.Pickup.expire_s = expire_s
        try:
            bot = budy.PickupBot(owner=self.app, enabled=True)
            bot.expire_pickups()
        finally:
            budy.Pickup.expire_s = expire_base

        self.assertEqual(budy.Pickup.get(id=failed.id).status, "ready")
        self.assertEqual(budy.Pickup.get(id=expired.id).status, "expired")

    def test_expire_pickups_delivered(self):
        delivered = self._create_ready(days=11)
        budy.Order.get(id=delivered.order.id).mark_received_s()

        # a pickup whose order was received in the meantime is left as it
        # is, as its items are with the customer
        bot = budy.PickupBot(owner=self.app, enabled=True)
        bot.expire_pickups()

        self.assertEqual(budy.Pickup.get(id=delivered.id).status, "ready")
        self.assertEqual(budy.Order.get(id=delivered.order.id).status, "received")

    def test_remind_pickups(self):
        first = self._create_ready(days=4)
        last = self._create_ready(days=9)
        recent = self._create_ready(days=1)

        bot = budy.PickupBot(owner=self.app, enabled=True)
        bot.remind_pickups()
        bot.remind_pickups()

        # every due reminder is sent once, and none is sent too early
        self.assertEqual(
            budy.Pickup.get(id=first.id).notifications,
            ["pickup.ready", "pickup.reminder"],
        )
        self.assertEqual(
            budy.Pickup.get(id=last.id).notifications,
            ["pickup.ready", "pickup.last_call"],
        )
        self.assertEqual(budy.Pickup.get(id=recent.id).notifications, ["pickup.ready"])

    def test_remind_pickups_failure(self):
        failed = self._create_ready(days=4)
        reminded = self._create_ready(days=4)

        def notify_s(pickup, name, *args, **kwargs):
            if pickup.id == failed.id:
                raise appier.OperationalError(message="Email is unavailable")
            return notify_base(pickup, name, *args, **kwargs)

        notify_base = budy.Pickup.notify_s
        budy.Pickup.notify_s = notify_s
        try:
            bot = budy.PickupBot(owner=self.app, enabled=True)
            bot.remind_pickups()
        finally:
            budy.Pickup.notify_s = notify_base

        self.assertEqual(budy.Pickup.get(id=failed.id).notifications, ["pickup.ready"])
        self.assertEqual(
            budy.Pickup.get(id=reminded.id).notifications,
            ["pickup.ready", "pickup.reminder"],
        )

    def test_remind_pickups_delivered(self):
        delivered = self._create_ready(days=4)
        budy.Order.get(id=delivered.order.id).mark_received_s()

        # neither is a reminder sent for it
        bot = budy.PickupBot(owner=self.app, enabled=True)
        bot.remind_pickups()

        self.assertEqual(
            budy.Pickup.get(id=delivered.id).notifications, ["pickup.ready"]
        )

    def _create_ready(self, days=0):
        store = budy.Store(name="norte", currency_code="EUR")
        store.meta = dict(omni_id=10)
        store.save()

        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.meta = dict(object_id=100, stocks=[dict(store_id=10, stock_on_hand=1)])
        product.save()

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
        order.store = store
        order.save()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()

        # the pickup is an in-store reservation made ready the given number
        # of days ago, with its deadline (of 10 days) set accordingly
        pickup = budy.Pickup.create_s(order)
        pickup.mark_ready_s()
        pickup.ready_date = time.time() - days * 86400
        pickup.deadline = pickup.ready_date + 10 * 86400
        pickup.save()
        return pickup
