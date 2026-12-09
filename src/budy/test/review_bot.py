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


class ReviewBotTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_init(self):
        bot = budy.ReviewBot(owner=self.app)

        self.assertEqual(bot.enabled, False)
        self.assertEqual(bot.days, 5)
        self.assertEqual(bot.window, 14 * 86400)

        try:
            appier.conf_s("REVIEW_BOT_ENABLED", True)
            appier.conf_s("REVIEW_BOT_DAYS", 3)
            appier.conf_s("REVIEW_BOT_WINDOW", 86400)

            bot = budy.ReviewBot(owner=self.app)

            self.assertEqual(bot.enabled, True)
            self.assertEqual(bot.days, 3)
            self.assertEqual(bot.window, 86400)

            bot = budy.ReviewBot(owner=self.app, enabled=False, days=7)

            self.assertEqual(bot.enabled, False)
            self.assertEqual(bot.days, 7)
        finally:
            appier.conf_r("REVIEW_BOT_ENABLED")
            appier.conf_r("REVIEW_BOT_DAYS")
            appier.conf_r("REVIEW_BOT_WINDOW")

    def test_tick(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order(days=None, status="received"):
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
            order.mark_sent_s()
            if status == "received":
                order.mark_received_s()
            if not days == None:
                order.received_date = int(time.time() - days * 86400)
                order.save()
            return order

        # replaces the retrieval of the orders with one that ignores the range
        # of received dates, as the tiny adapter does not support ranges, so
        # that the bot is the one filtering the orders by their dates
        find_e = budy.Order.find_e

        def find_range(*args, **kwargs):
            kwargs.pop("received_date", None)
            return find_e(*args, **kwargs)

        budy.Order.find_e = staticmethod(find_range)

        try:
            due = create_order(days=6)
            recent = create_order(days=2)
            old = create_order(days=30)
            legacy = create_order(days=6)
            legacy._set_fields(received_date=None)
            sent = create_order(status="sent")

            bot = budy.ReviewBot(owner=self.app)
            bot.tick()

            self.assertEqual(due.reload().notifications, [])

            bot = budy.ReviewBot(owner=self.app, enabled=True)
            bot.tick()

            self.assertEqual(due.reload().notifications, ["order.review"])
            self.assertEqual(recent.reload().notifications, [])
            self.assertEqual(old.reload().notifications, [])
            self.assertEqual(legacy.reload().notifications, [])
            self.assertEqual(sent.reload().notifications, [])

            bot.tick()

            self.assertEqual(due.reload().notifications, ["order.review"])

            bot = budy.ReviewBot(owner=self.app, enabled=True, days=1)
            bot.tick()

            self.assertEqual(due.reload().notifications, ["order.review"])
            self.assertEqual(recent.reload().notifications, ["order.review"])
            self.assertEqual(old.reload().notifications, [])

            # verifies that an order that fails to be notified does not stop
            # the others from being asked for their opinion
            failing = create_order(days=6)
            other = create_order(days=6)
            notify_once_s = budy.Order.notify_once_s

            def fail(order, *args, **kwargs):
                if order.id == failing.id:
                    raise appier.OperationalError(message="Failure")
                return notify_once_s(order, *args, **kwargs)

            budy.Order.notify_once_s = fail
            try:
                bot.tick()
            finally:
                budy.Order.notify_once_s = notify_once_s

            self.assertEqual(failing.reload().notifications, [])
            self.assertEqual(other.reload().notifications, ["order.review"])
        finally:
            del budy.Order.find_e
