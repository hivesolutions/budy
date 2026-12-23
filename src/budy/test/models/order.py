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
import time
import commons
import logging
import unittest

import appier
import appier_extras

import budy


class OrderTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_basic(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        self.assertEqual(product.short_description, "product")
        self.assertEqual(product.gender, "Male")
        self.assertEqual(product.price, 10.0)

        order = budy.Order()
        order.save()

        self.assertEqual(type(order.key), appier.legacy.UNICODE)
        self.assertEqual(type(order.total), commons.Decimal)
        self.assertEqual(len(order.lines), 0)
        self.assertEqual(order.id, 1)
        self.assertEqual(order.reference, "BD-000001")
        self.assertEqual(order.currency, None)
        self.assertEqual(order.total >= 0.0, True)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(order.date, None)
        self.assertEqual(order.notifications, [])

        self.assertRaises(appier.AssertionError, order.verify_base)
        self.assertRaises(appier.AssertionError, order.verify_shippable)
        self.assertRaises(appier.AssertionError, order.mark_paid_s)

        order = order.reload()

        self.assertEqual(type(order.key), appier.legacy.UNICODE)
        self.assertEqual(type(order.total), commons.Decimal)
        self.assertEqual(len(order.lines), 0)
        self.assertEqual(len(order.reference), 9)
        self.assertEqual(order.id, 1)
        self.assertEqual(order.reference, "BD-000001")
        self.assertEqual(order.currency, None)
        self.assertEqual(order.total >= 0.0, True)
        self.assertEqual(order.status, "created")
        self.assertEqual(order.paid, False)
        self.assertEqual(order.date, None)
        self.assertEqual(order.notifications, [])
        self.assertEqual(order.reference.startswith("BD-"), True)

        self.assertRaises(appier.AssertionError, order.verify_base)
        self.assertRaises(appier.AssertionError, order.verify_shippable)
        self.assertRaises(appier.AssertionError, order.mark_paid_s)

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)
        order.verify_base()

        self.assertEqual(order_line.quantity, 2.0)
        self.assertEqual(order_line.total, 20.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(len(order.lines), 1)

        self.assertRaises(appier.AssertionError, order.verify_shippable)
        self.assertRaises(appier.AssertionError, order.mark_paid_s)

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
        order.save()

        order.mark_waiting_payment_s()

        self.assertEqual(order.status, "waiting_payment")
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)

        order.mark_paid_s()

        self.assertEqual(order.status, "paid")
        self.assertEqual(order.paid, True)
        self.assertEqual(order.inventory_decremented, True)

        product = product.reload()

        self.assertEqual(product.quantity_hand, 3)

        self.assertRaises(appier.AssertionError, order.mark_paid_s)

    def test_gift_slip(self):
        order = budy.Order()
        order.save()

        self.assertEqual(order.gift_wrap, False)
        self.assertEqual(order.gift_slip, False)

        order = order.reload()

        self.assertEqual(order.gift_wrap, False)
        self.assertEqual(order.gift_slip, False)

        controller = self.app.get_controller("OrderAPIController")

        request = appier.Request("PUT", "/api/orders/%s/gift_slip" % order.key)
        request.set_data(json.dumps(dict(gift_slip=True)).encode("utf-8"))
        self.app._request = request

        self.assertRaises(
            appier.AppierException, lambda: controller.set_gift_slip(order.key)
        )

        order = order.reload()

        self.assertEqual(order.gift_slip, False)

        request.session["username"] = "username"
        request.session["tokens"] = ["user"]

        result = controller.set_gift_slip(order.key)

        self.assertEqual(result["gift_wrap"], False)
        self.assertEqual(result["gift_slip"], True)

        order = order.reload()

        self.assertEqual(order.gift_wrap, False)
        self.assertEqual(order.gift_slip, True)

        self.assertRaises(
            appier.NotFoundError, lambda: controller.set_gift_slip("invalid")
        )

        request = appier.Request("PUT", "/api/orders/%s/gift_slip" % order.key)
        request.set_data(json.dumps(dict(gift_slip=False)).encode("utf-8"))
        request.session["username"] = "username"
        request.session["tokens"] = ["user"]
        self.app._request = request

        result = controller.set_gift_slip(order.key)

        self.assertEqual(result["gift_slip"], False)

        order = order.reload()

        self.assertEqual(order.gift_slip, False)

        request = appier.Request("PUT", "/api/orders/%s/gift_slip" % order.key)
        request.set_data(json.dumps(dict(gift_wrap=True)).encode("utf-8"))
        request.session["username"] = "username"
        request.session["tokens"] = ["user"]
        self.app._request = request

        self.assertRaises(KeyError, lambda: controller.set_gift_slip(order.key))

        order = order.reload()

        self.assertEqual(order.gift_wrap, False)
        self.assertEqual(order.gift_slip, False)

    def test_notes(self):
        order = budy.Order()
        order.save()

        self.assertEqual(order.notes, None)

        order = order.reload()

        self.assertEqual(order.notes, None)

        controller = self.app.get_controller("OrderAPIController")

        request = appier.Request("PUT", "/api/orders/%s/notes" % order.key)
        request.set_data(json.dumps(dict(notes="Wrap separately")).encode("utf-8"))
        self.app._request = request

        self.assertRaises(
            appier.AppierException, lambda: controller.set_notes(order.key)
        )

        order = order.reload()

        self.assertEqual(order.notes, None)

        request.session["username"] = "username"
        request.session["tokens"] = ["user"]

        result = controller.set_notes(order.key)

        self.assertEqual(result["gift_slip"], False)
        self.assertEqual(result["notes"], "Wrap separately")

        order = order.reload()

        self.assertEqual(order.gift_slip, False)
        self.assertEqual(order.notes, "Wrap separately")

        self.assertRaises(appier.NotFoundError, lambda: controller.set_notes("invalid"))

        request = appier.Request("PUT", "/api/orders/%s/notes" % order.key)
        request.set_data(json.dumps(dict(notes="N" * 2000)).encode("utf-8"))
        request.session["username"] = "username"
        request.session["tokens"] = ["user"]
        self.app._request = request

        result = controller.set_notes(order.key)

        self.assertEqual(result["notes"], "N" * 2000)

        order = order.reload()

        self.assertEqual(order.notes, "N" * 2000)

        request = appier.Request("PUT", "/api/orders/%s/notes" % order.key)
        request.set_data(json.dumps(dict(notes="N" * 2001)).encode("utf-8"))
        request.session["username"] = "username"
        request.session["tokens"] = ["user"]
        self.app._request = request

        self.assertRaises(
            appier.ValidationError, lambda: controller.set_notes(order.key)
        )

        order = order.reload()

        self.assertEqual(order.notes, "N" * 2000)

        request = appier.Request("PUT", "/api/orders/%s/notes" % order.key)
        request.set_data(json.dumps(dict(notes="")).encode("utf-8"))
        request.session["username"] = "username"
        request.session["tokens"] = ["user"]
        self.app._request = request

        result = controller.set_notes(order.key)

        self.assertEqual(result["notes"], "")

        order = order.reload()

        self.assertEqual(order.notes, "")

        request = appier.Request("PUT", "/api/orders/%s/notes" % order.key)
        request.set_data(json.dumps(dict(gift_slip=True)).encode("utf-8"))
        request.session["username"] = "username"
        request.session["tokens"] = ["user"]
        self.app._request = request

        self.assertRaises(KeyError, lambda: controller.set_notes(order.key))

        order = order.reload()

        self.assertEqual(order.gift_slip, False)
        self.assertEqual(order.notes, "")

    def test_referral(self):
        order = budy.Order()
        order.save()

        referral = budy.Referral(name="name")
        referral.save()

        order.set_referral_s(referral)

        self.assertEqual(len(order.referrals), 1)
        self.assertEqual(order.referrals[0].name, "name")

    def test_store(self):
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.currency, None)
        self.assertEqual(order.payment_currency, None)

        order.refresh_s(
            currency=order.payment_currency or order.currency,
            country=order.shipping_country or order.country,
        )

        self.assertEqual(order.currency, None)
        self.assertEqual(order.payment_currency, None)

        store = budy.Store(name="store", currency_code="GBP")
        store.save()

        account = budy.BudyAccount(
            username="account",
            email="account@account.com",
            password="password",
            password_confirm="password",
            store=store,
        )
        account.save()

        order.set_account_s(account)

        self.assertEqual(order.account.username, "account")
        self.assertEqual(order.store.name, "store")
        self.assertEqual(order.currency, None)
        self.assertEqual(order.payment_currency, "GBP")

        order.refresh_s(
            currency=order.payment_currency or order.currency,
            country=order.shipping_country or order.country,
        )

        self.assertEqual(order.currency, "GBP")
        self.assertEqual(order.payment_currency, "GBP")

        self.assertRaises(appier.AssertionError, order.verify_store)

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()
        store.address = address
        store.save()

        order = order.reload()

        order.verify_store()

    def test_voucher(self):
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order_line.quantity, 2.0)
        self.assertEqual(order_line.total, 20.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(len(order.lines), 1)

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
        order.save()

        voucher = budy.Voucher(amount=5.0)
        voucher.save()

        order.add_voucher_s(voucher)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 5.0)
        self.assertEqual(order.total, 15.0)
        self.assertEqual(order.payable, 15.0)
        self.assertEqual(order.discountable, 20.0)
        self.assertEqual(isinstance(order.sub_total, commons.Decimal), True)
        self.assertEqual(isinstance(order.discount, commons.Decimal), True)
        self.assertEqual(isinstance(order.total, commons.Decimal), True)
        self.assertEqual(isinstance(order.payable, commons.Decimal), True)
        self.assertEqual(isinstance(order.discountable, commons.Decimal), True)

        order.use_vouchers_s()
        order.verify_vouchers()
        voucher = voucher.reload()

        self.assertEqual(voucher.is_valid(), False)
        self.assertEqual(voucher.used_amount, 5.0)
        self.assertEqual(voucher.open_amount, 0.0)
        self.assertEqual(voucher.usage_count, 1)

        small_voucher = budy.Voucher(amount=1.0)
        small_voucher.save()

        order.set_voucher_s(small_voucher)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 1.0)
        self.assertEqual(order.total, 19.0)
        self.assertEqual(order.payable, 19.0)
        self.assertEqual(order.discountable, 20.0)
        self.assertEqual(isinstance(order.sub_total, commons.Decimal), True)
        self.assertEqual(isinstance(order.discount, commons.Decimal), True)
        self.assertEqual(isinstance(order.total, commons.Decimal), True)
        self.assertEqual(isinstance(order.payable, commons.Decimal), True)

        large_voucher = budy.Voucher(amount=100.0)
        large_voucher.save()

        order.set_voucher_s(large_voucher)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 0.0)
        self.assertEqual(order.payable, 0.0)
        self.assertEqual(order.discountable, 20.0)

        order.use_vouchers_s()
        order.verify_vouchers()
        voucher = large_voucher.reload()

        self.assertEqual(voucher.is_valid(), True)
        self.assertEqual(voucher.used_amount, 20.0)
        self.assertEqual(voucher.open_amount, 80.0)
        self.assertEqual(voucher.usage_count, 1)

        order.unmark_paid_s()

        percent_voucher = budy.Voucher(percentage=10.0)
        percent_voucher.save()

        order.set_voucher_s(percent_voucher)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 2.0)
        self.assertEqual(order.total, 18.0)
        self.assertEqual(order.payable, 18.0)
        self.assertEqual(order.discountable, 20.0)

        order.use_vouchers_s()
        order.verify_vouchers()
        voucher = percent_voucher.reload()

        self.assertEqual(voucher.is_valid(), True)
        self.assertEqual(voucher.percentage, 10.0)
        self.assertEqual(voucher.used_amount, 0.0)
        self.assertEqual(voucher.open_amount, 0.0)
        self.assertEqual(voucher.usage_count, 1)

    def test_duplicate_pay(self):
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order_line.quantity, 2.0)
        self.assertEqual(order_line.total, 20.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(len(order.lines), 1)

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
        order.save()

        def _pay_dummy(payment_data):
            order.payment_data = dict(method="dummy")
            return False

        order.pay_s(payment_data=dict(type="simple"), payment_function=_pay_dummy)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(order.status, "waiting_payment")

        self.assertRaises(
            appier.SecurityError,
            lambda: order.pay_s(
                payment_data=dict(type="simple"), payment_function=_pay_dummy
            ),
        )

    def test_voucher_use(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order_line.quantity, 2.0)
        self.assertEqual(order_line.total, 20.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(len(order.lines), 1)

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
        order.save()

        voucher = budy.Voucher(amount=1.0)
        voucher.save()

        order.set_voucher_s(voucher)

        order.pay_s(payment_data=dict(type="simple"), strict=False)

        self.assertEqual(voucher.is_valid(), False)
        self.assertEqual(voucher.amount, 1.0)
        self.assertEqual(voucher.used_amount, 1.0)
        self.assertEqual(voucher.open_amount, 0.0)
        self.assertEqual(voucher.usage_count, 1)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(order.status, "waiting_payment")

        order.end_pay_s(payment_data=dict(type="simple"), strict=False)

        self.assertEqual(voucher.is_valid(), False)
        self.assertEqual(voucher.amount, 1.0)
        self.assertEqual(voucher.used_amount, 1.0)
        self.assertEqual(voucher.open_amount, 0.0)
        self.assertEqual(voucher.usage_count, 1)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.status, "paid")
        self.assertEqual(order.inventory_decremented, True)

        product = product.reload()

        self.assertEqual(product.quantity_hand, 3.0)

        order.date = None
        order.status = "created"
        order.unmark_paid_s()

        voucher = budy.Voucher(amount=1.0)
        voucher.save()

        order.set_voucher_s(voucher)

        order.pay_s(payment_data=dict(type="simple"), strict=False)

        self.assertEqual(voucher.is_valid(), False)
        self.assertEqual(voucher.amount, 1.0)
        self.assertEqual(voucher.used_amount, 1.0)
        self.assertEqual(voucher.open_amount, 0.0)
        self.assertEqual(voucher.usage_count, 1)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(order.status, "waiting_payment")

        order.cancel_s()

        voucher = voucher.reload()

        self.assertEqual(voucher.is_valid(), True)
        self.assertEqual(voucher.amount, 1.0)
        self.assertEqual(voucher.used_amount, 0.0)
        self.assertEqual(voucher.open_amount, 1.0)
        self.assertEqual(voucher.usage_count, 0)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(order.status, "canceled")

        order.date = None
        order.status = "created"
        order.unmark_paid_s()

        voucher = budy.Voucher(amount=1.0)
        voucher.save()

        order.set_voucher_s(voucher)

        order.pay_s(payment_data=dict(type="simple"), strict=False)

        order.end_pay_s(payment_data=dict(type="simple"), strict=False)

        self.assertEqual(voucher.is_valid(), False)
        self.assertEqual(voucher.amount, 1.0)
        self.assertEqual(voucher.used_amount, 1.0)
        self.assertEqual(voucher.open_amount, 0.0)
        self.assertEqual(voucher.usage_count, 1)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.inventory_decremented, True)
        self.assertEqual(order.status, "paid")

        product = product.reload()

        self.assertEqual(product.quantity_hand, 3.0)

        order.cancel_s()

        voucher = voucher.reload()

        self.assertEqual(voucher.is_valid(), False)
        self.assertEqual(voucher.amount, 1.0)
        self.assertEqual(voucher.used_amount, 1.0)
        self.assertEqual(voucher.open_amount, 0.0)
        self.assertEqual(voucher.usage_count, 1)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.inventory_decremented, True)
        self.assertEqual(order.status, "canceled")

    def test_discount(self):
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(order.payable, 20.0)
        self.assertEqual(order.discountable, 20.0)

        order.discount_fixed = 20.0
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 0.0)
        self.assertEqual(order.payable, 0.0)
        self.assertEqual(order.discountable, 20.0)

        voucher = budy.Voucher(amount=5.0)
        voucher.save()

        order.discount_fixed = 18.0
        order.set_voucher_s(voucher)
        order.use_vouchers_s()
        order.verify_vouchers()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 0.0)
        self.assertEqual(order.payable, 0.0)
        self.assertEqual(order.discountable, 20.0)

        voucher = voucher.reload()

        self.assertEqual(voucher.is_valid(), True)
        self.assertEqual(voucher.used_amount, 2.0)
        self.assertEqual(voucher.open_amount, 3.0)
        self.assertEqual(voucher.usage_count, 1)

    def test_discountable_full(self):
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        order = budy.Order(discountable_full=True, shipping_fixed=10.0)
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 30.0)
        self.assertEqual(order.payable, 30.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 30.0)

        order.discount_fixed = 20.0
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 10.0)
        self.assertEqual(order.payable, 10.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 30.0)

        order.discount_fixed = 30.0
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 30.0)
        self.assertEqual(order.total, 0.0)
        self.assertEqual(order.payable, 0.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 30.0)

        order.discountable_full = False
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 10.0)
        self.assertEqual(order.payable, 10.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 20.0)

        product = budy.Product(
            short_description="product", gender="Male", price=10.0, price_compare=12.0
        )
        product.save()

        order = budy.Order(discountable_full=True, shipping_fixed=10.0)
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 30.0)
        self.assertEqual(order.payable, 30.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 30.0)

        order.discount_fixed = 20.0
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 10.0)
        self.assertEqual(order.payable, 10.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 30.0)

        order.discount_fixed = 30.0
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 30.0)
        self.assertEqual(order.total, 0.0)
        self.assertEqual(order.payable, 0.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 30.0)

        order.discountable_full = False
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 30.0)
        self.assertEqual(order.payable, 30.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 0.0)

    def test_non_discountable(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, discountable=False
        )
        product.save()

        order = budy.Order(shipping_fixed=10.0)
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 30.0)
        self.assertEqual(order.payable, 30.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 0.0)

        order.discount_fixed = 20.0
        order.save()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 30.0)
        self.assertEqual(order.payable, 30.0)
        self.assertEqual(order.shipping_cost, 10.0)
        self.assertEqual(order.discountable, 0.0)

    def test_taxes(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, taxes=3.0
        )
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(order.taxes, 6.0)
        self.assertEqual(order.payable, 20.0)
        self.assertEqual(order.discountable, 20.0)

    def test_quantity(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=1.0
        )
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product

        self.assertRaises(appier.AssertionError, order_line.save)

        product.quantity_hand = 2.0
        product.save()

        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.is_open(), True)
        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)

        product.quantity_hand = 1.0
        product.save()

        self.assertEqual(order.is_open(), True)
        self.assertEqual(order.is_valid(), False)
        self.assertEqual(order_line.is_valid_quantity(), False)
        self.assertRaises(appier.AssertionError, order.save)
        self.assertRaises(appier.AssertionError, order.mark_waiting_payment_s)

        product.quantity_hand = None
        product.save()

        self.assertEqual(order.is_open(), True)
        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)

        product.quantity_hand = 1.0
        product.save()

        order.paid = True

        self.assertEqual(order.is_open(), False)
        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), False)

        order.paid = False

        product.quantity_hand = 2.0
        product.save()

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
        order.save()

        order.save()
        order.mark_waiting_payment_s()
        order.mark_paid_s()

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.status, "paid")

        product.quantity_hand = 0.0
        product.save()

        order.save()

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.status, "paid")

    def test_measurements(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=None
        )
        product.save()

        measurement = budy.Measurement(
            name="size",
            value=12,
            value_s="12",
            price=12.0,
            quantity_hand=None,
            product=product,
        )
        measurement.save()

        product.measurements.append(measurement)
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product

        self.assertRaises(appier.AssertionError, order_line.save)
        self.assertEqual(order_line.is_valid(), False)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order_line.is_valid_price(), True)
        self.assertEqual(order_line.is_valid_size(), False)

        order_line = budy.OrderLine(price=12.0, quantity=2.0, size=12, scale=1)
        order_line.product = product

        self.assertEqual(order_line.is_valid(), True)
        self.assertEqual(order_line.size_s, None)

        order_line.ensure_size_s()

        self.assertEqual(order_line.size_s, "12")

        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order.sub_total, 24.0)
        self.assertEqual(order.discount, 0.0)
        self.assertEqual(order.total, 24.0)
        self.assertEqual(order.payable, 24.0)
        self.assertEqual(order.discountable, 24.0)

    def test_free(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order_line.quantity, 2.0)
        self.assertEqual(order_line.total, 20.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(len(order.lines), 1)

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
        order.save()

        voucher = budy.Voucher(amount=20.0)
        voucher.save()

        order.add_voucher_s(voucher)

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 0.0)
        self.assertEqual(order.payable, 0.0)
        self.assertEqual(order.discountable, 20.0)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(isinstance(order.sub_total, commons.Decimal), True)
        self.assertEqual(isinstance(order.discount, commons.Decimal), True)
        self.assertEqual(isinstance(order.total, commons.Decimal), True)
        self.assertEqual(isinstance(order.payable, commons.Decimal), True)
        self.assertEqual(isinstance(order.discountable, commons.Decimal), True)

        order.pay_s()

        self.assertEqual(order.sub_total, 20.0)
        self.assertEqual(order.discount, 20.0)
        self.assertEqual(order.total, 0.0)
        self.assertEqual(order.payable, 0.0)
        self.assertEqual(order.discountable, 20.0)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.inventory_decremented, True)
        self.assertEqual(order.payment_data, {})
        self.assertEqual(isinstance(order.sub_total, commons.Decimal), True)
        self.assertEqual(isinstance(order.discount, commons.Decimal), True)
        self.assertEqual(isinstance(order.total, commons.Decimal), True)
        self.assertEqual(isinstance(order.payable, commons.Decimal), True)
        self.assertEqual(isinstance(order.discountable, commons.Decimal), True)

        product = product.reload()

        self.assertEqual(product.quantity_hand, 3.0)

    def test_closed(self):
        order = budy.Order()
        order.save()

        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        order_line = budy.OrderLine(quantity=2.0)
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
        order.save()

        self.assertEqual(order.is_open(), True)
        self.assertEqual(order.is_closed(), False)

        order.mark_waiting_payment_s()

        self.assertEqual(order.is_open(), False)
        self.assertEqual(order.is_closed(), True)

    def test_payment_method(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order_line.quantity, 2.0)
        self.assertEqual(order_line.total, 20.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(len(order.lines), 1)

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
        order.save()

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(order.status, "created")

        self.assertRaises(
            appier.SecurityError, lambda: order.pay_s(payment_data=dict(type="simple"))
        )

        order.pay_s(payment_data=dict(type="simple"), strict=False)

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, False)
        self.assertEqual(order.inventory_decremented, False)
        self.assertEqual(order.status, "waiting_payment")

        self.assertRaises(
            appier.SecurityError,
            lambda: order.end_pay_s(payment_data=dict(type="simple"), strict=True),
        )

        order.end_pay_s(payment_data=dict(type="simple"))

        self.assertEqual(order.is_valid(), True)
        self.assertEqual(order_line.is_valid_quantity(), True)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.inventory_decremented, True)
        self.assertEqual(order.status, "paid")

        product = product.reload()

        self.assertEqual(product.quantity_hand, 3.0)

    def test_indexes(self):
        indexes = budy.Order.indexes()

        self.assertIn(("meta.omni_timestamp", "hashed"), indexes)
        self.assertIn(("status", True), indexes)
        self.assertIn(("omni_pending", "hashed"), indexes)
        self.assertEqual(indexes.count(("meta.omni_timestamp", "hashed")), 1)

        if not budy.Order._is_mongo():
            return

        # the paid orders not imported into Omni (a few among the many
        # imported ones) are found through the index of the time of the
        # import (built as in the setup of the model, as the database is
        # dropped by every test), instead of going through every order
        order = budy.Order(paid=True)
        order.save()

        budy.Order._build_indexes()

        collection = budy.Order._collection()._base
        collection.insert_many(
            [
                dict(paid=True, status="completed", meta=dict(omni_timestamp=1.0))
                for _index in range(100)
            ]
        )
        keys = [index["key"] for index in collection.index_information().values()]
        self.assertIn([("meta.omni_timestamp", "hashed")], keys)

        plan = collection.find(
            {"paid": True, "status": {"$ne": "canceled"}, "meta.omni_timestamp": None}
        ).explain()["queryPlanner"]["winningPlan"]
        while "inputStage" in plan:
            plan = plan["inputStage"]
        self.assertEqual(plan["stage"], "IXSCAN")
        self.assertEqual(plan["keyPattern"], {"meta.omni_timestamp": "hashed"})

    def test_get_omni_threshold(self):
        def build_api(value):
            return appier.MockObject(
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
                            value=value,
                            source="setting",
                            secret=False,
                        ),
                    ],
                )
            )

        threshold = budy.Order.get_omni_threshold(build_api("1000.50"))

        self.assertEqual(threshold, 1000.5)
        self.assertEqual(isinstance(threshold, commons.Decimal), True)

        threshold = budy.Order.get_omni_threshold(build_api("0"))

        self.assertEqual(threshold, 0.0)
        self.assertEqual(isinstance(threshold, commons.Decimal), True)

        self.assertEqual(budy.Order.get_omni_threshold(build_api(None)), None)

        api = appier.MockObject(get_configuration=lambda: dict(flags=[], settings=[]))

        self.assertEqual(budy.Order.get_omni_threshold(api), None)

        self.assertRaises(
            ValueError, lambda: budy.Order.get_omni_threshold(build_api("1,5"))
        )

    def test_verify_store_account(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        other = budy.Store(name="other", currency_code="EUR")
        other.save()

        def create_account(username, store=None):
            account = budy.BudyAccount(
                username=username,
                email="%s@account.com" % username,
                password="password",
                password_confirm="password",
                store=store,
            )
            account.save()
            return account

        order = budy.Order()
        order.store = store
        order.save()

        self.assertRaises(
            appier.AssertionError, lambda: order.verify_store_account(None)
        )
        self.assertRaises(
            appier.AssertionError,
            lambda: order.verify_store_account(create_account("customer")),
        )
        self.assertRaises(
            appier.AssertionError,
            lambda: order.verify_store_account(create_account("other", store=other)),
        )

        account = create_account("account", store=store)
        order.verify_store_account(account)

        order.store = None
        order.save()

        self.assertRaises(
            appier.AssertionError, lambda: order.verify_store_account(account)
        )

    def test_wait_payment_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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
            return order

        order = create_order()
        order.wait_payment_s()

        self.assertEqual(order.status, "waiting_payment")
        self.assertEqual(order.reload().notifications, [])

        order = create_order()
        order.wait_payment_s(notify=True)

        self.assertEqual(order.status, "waiting_payment")
        self.assertEqual(
            order.reload().notifications, ["order.created", "order.waiting_payment"]
        )

        # a failure in the event of the creation of the order (eg: a badly
        # configured one) doesn't keep the one of its payment from being sent
        event = appier_extras.admin.Event(name="order.created", handler="invalid")
        event.save()

        order = create_order()
        order.wait_payment_s(notify=True)

        self.assertEqual(order.status, "waiting_payment")
        self.assertEqual(order.reload().notifications, ["order.waiting_payment"])

    def test_pay_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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
            return order

        order = create_order()
        order.pay_s(payment_data=dict(type="simple"), strict=False)

        self.assertEqual(order.status, "waiting_payment")
        self.assertEqual(order.reload().notifications, [])

        order = create_order()
        order.pay_s(payment_data=dict(type="simple"), strict=False, notify=True)

        self.assertEqual(order.status, "waiting_payment")
        self.assertEqual(
            order.reload().notifications, ["order.created", "order.waiting_payment"]
        )

        # verifies that the order is only notified as created once, even
        # if it's notified again (eg: by an operation that is repeated)
        order.mark_paid_s()
        order.notify_once_s(name="order.created")
        order.notify_s()

        self.assertEqual(
            order.reload().notifications,
            ["order.created", "order.waiting_payment", "order.paid"],
        )

        # a failure in the event of the creation of the order (eg: a badly
        # configured one) doesn't keep the one of its payment from being sent,
        # being notified by the next operation once the event is fixed
        event = appier_extras.admin.Event(name="order.created", handler="invalid")
        event.save()

        order = create_order()
        order.pay_s(payment_data=dict(type="simple"), strict=False, notify=True)

        self.assertEqual(order.status, "waiting_payment")
        self.assertEqual(order.reload().notifications, ["order.waiting_payment"])

        event.delete()
        order.pay_s(payment_data=dict(type="simple"), strict=False, notify=True)

        self.assertEqual(
            order.reload().notifications, ["order.waiting_payment", "order.created"]
        )

    def test_notify_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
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
        order.save()

        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()

        # changes the order behind the instance, as its import into Omni
        # does right after its payment, so that the notification of the (now
        # stale) instance is verified not to overwrite those changes
        other = order.reload()
        meta = dict(other.meta)
        meta.update(omni_sale=1, omni_timestamp=1.0)
        other._set_fields(status="invoiced", omni_pending=False, meta=meta)

        order.notify_s()

        self.assertEqual(order.notifications, ["order.paid"])

        order = order.reload()

        self.assertEqual(order.notifications, ["order.paid"])
        self.assertEqual(order.status, "invoiced")
        self.assertEqual(order.omni_pending, False)
        self.assertEqual(order.meta["omni_sale"], 1)
        self.assertEqual(order.meta["omni_timestamp"], 1.0)

        order.notify_s()

        self.assertEqual(order.reload().notifications, ["order.paid", "order.invoiced"])

    def test_notify_once_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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
            return order

        order = create_order()
        order.pay_s(payment_data=dict(type="simple"), strict=False)

        result = order.notify_once_s()

        self.assertEqual(result, True)
        self.assertEqual(order.reload().notifications, ["order.waiting_payment"])

        result = order.notify_once_s()

        self.assertEqual(result, False)
        self.assertEqual(order.reload().notifications, ["order.waiting_payment"])

        result = order.notify_once_s(name="order.review")

        self.assertEqual(result, True)
        self.assertEqual(
            order.reload().notifications, ["order.waiting_payment", "order.review"]
        )

        # an event already notified through another instance of the order is
        # not notified again, the notifications of both of them being kept
        other = order.reload()
        order.notify_once_s(name="order.created")
        result = other.notify_once_s(name="order.created")

        self.assertEqual(result, False)
        self.assertEqual(
            order.reload().notifications,
            ["order.waiting_payment", "order.review", "order.created"],
        )
        self.assertEqual(other.notifications, order.notifications)

        # an event that fails to be notified is not recorded, being notified
        # when the operation is repeated
        event = appier_extras.admin.Event(name="order.ready", handler="invalid")
        event.save()

        order = create_order()

        self.assertRaises(
            AttributeError, lambda: order.notify_once_s(name="order.ready")
        )
        self.assertEqual(order.reload().notifications, [])

        event.delete()
        result = order.notify_once_s(name="order.ready")

        self.assertEqual(result, True)
        self.assertEqual(order.reload().notifications, ["order.ready"])

    def test_notify_once_s_lock(self):
        if not budy.Order._is_mongo():
            self.skipTest("The lock of the notifications needs MongoDB")

        order = budy.Order()
        order.save()
        other = order.reload()

        calls = []
        errors = []

        def notify_g(cls, name, *args, **kwargs):
            # notifies the same event through another instance of the order
            # (eg: the Review bot of another instance of the app) while it's
            # still being notified by the first one
            calls.append(name)
            try:
                other.notify_once_s(name="order.review")
            except appier.OperationalError as exception:
                errors.append(exception)

        notify_g_base = appier_extras.admin.Event.__dict__["notify_g"]
        appier_extras.admin.Event.notify_g = classmethod(notify_g)
        try:
            result = order.notify_once_s(name="order.review")

            self.assertEqual(result, True)
            self.assertEqual(calls, ["order.review"])
            self.assertEqual([error.code for error in errors], [409])
            self.assertEqual(order.reload().notify_lock, 0.0)
            self.assertEqual(other.notify_once_s(name="order.review"), False)
            self.assertEqual(calls, ["order.review"])
        finally:
            appier_extras.admin.Event.notify_g = notify_g_base

        # a stale lock (eg: as the process that held it was killed) is taken
        # by another notification
        order._set_fields(
            notify_lock=time.time() - budy.models.order.NOTIFY_TIMEOUT - 1.0
        )
        result = order.notify_once_s(name="order.created")

        self.assertEqual(result, True)
        self.assertEqual(order.reload().notify_lock, 0.0)

    def test_mark_paid_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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
            return order

        # replaces the waking of the import scheduler, so that the orders
        # that wake it (the ones waiting to be imported) are recorded
        awakes = []
        self.app.import_scheduler.awake = lambda: awakes.append(True)

        order = create_order()
        order.mark_paid_s()

        self.assertEqual(order.paid, True)
        self.assertEqual(order.status, "paid")
        self.assertEqual(order.omni_pending, False)
        self.assertEqual(awakes, [])

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)

            order = create_order()
            order.omni_attempts = 3
            order.omni_retry = 1.0
            order.mark_paid_s()

            self.assertEqual(order.paid, True)
            self.assertEqual(order.omni_pending, True)
            self.assertEqual(order.omni_attempts, 0)
            self.assertEqual(order.omni_retry, 0.0)
            self.assertEqual(order.reload().omni_pending, True)
            self.assertEqual(awakes, [True])

            order.unmark_paid_s()

            self.assertEqual(order.paid, False)
            self.assertEqual(order.omni_pending, False)

            order = create_order()
            order.meta["omni_timestamp"] = 1.0
            order.save()
            order.mark_paid_s()

            self.assertEqual(order.paid, True)
            self.assertEqual(order.omni_pending, False)
            self.assertEqual(awakes, [True])

            # verifies that an app with no import scheduler (eg: one that
            # runs no bots) still marks the order to be imported
            del self.app.import_scheduler

            order = create_order()
            order.mark_paid_s()

            self.assertEqual(order.paid, True)
            self.assertEqual(order.omni_pending, True)
            self.assertEqual(awakes, [True])
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

    def test_mark_paid_s_pickup(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.meta = dict(omni_id=10)
        store.save()

        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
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

        def create_order(store=None):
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
            return order

        # the store pickups are not run by budy unless enabled, so that
        # the orders paid until then get no pickup
        order = create_order(store=store)
        order.mark_paid_s()

        self.assertEqual(budy.Pickup.count(order=order.id), 0)

        try:
            appier.conf_s("PICKUP_ENABLED", True)

            order = create_order(store=store)
            order.mark_paid_s()

            pickup = budy.Pickup.get(order=order.id)
            self.assertEqual(pickup.store.id, store.id)
            self.assertEqual(pickup.status, "reserved")

            # an order delivered at home has no pickup
            order = create_order()
            order.mark_paid_s()

            self.assertEqual(budy.Pickup.count(order=order.id), 0)

            # a pickup that fails to be created doesn't fail the payment,
            # as it can then be created by hand
            def create_s(cls, order):
                raise appier.OperationalError(message="Pickup failed")

            create_base = budy.Pickup.__dict__["create_s"]
            budy.Pickup.create_s = classmethod(create_s)
            try:
                order = create_order(store=store)
                order.mark_paid_s()
            finally:
                budy.Pickup.create_s = create_base

            self.assertEqual(order.paid, True)
            self.assertEqual(order.reload().status, "paid")
            self.assertEqual(budy.Pickup.count(order=order.id), 0)
        finally:
            appier.conf_r("PICKUP_ENABLED")

    def test_mark_ready_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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
            return order

        store = budy.Store(name="store", address=address)
        store.save()

        order = create_order()
        order.pay_s(payment_data=dict(type="simple"), strict=False)

        self.assertRaises(appier.AssertionError, order.mark_ready_s)

        order.mark_paid_s()

        self.assertRaises(appier.AssertionError, order.mark_ready_s)
        self.assertEqual(order.reload().notifications, [])

        order.store = store
        order.omni_pending = True
        order.save()

        self.assertRaises(appier.AssertionError, order.mark_ready_s)

        order.omni_pending = False
        order.save()
        order.mark_ready_s()

        self.assertEqual(order.status, "ready")
        self.assertEqual(order.reload().status, "ready")
        self.assertEqual(order.reload().notifications, ["order.ready"])

        self.assertRaises(appier.AssertionError, order.mark_ready_s)
        self.assertEqual(order.reload().notifications, ["order.ready"])

        order = create_order()
        order.store = store
        order.save()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()
        order.mark_invoiced_s()
        order.mark_ready_s()

        self.assertEqual(order.status, "ready")

        order.mark_received_s()

        self.assertEqual(order.status, "received")
        self.assertEqual(order.reload().notifications, ["order.ready"])

        order = create_order()
        order.store = store
        order.save()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()
        order.mark_sent_s()

        self.assertRaises(appier.AssertionError, order.mark_ready_s)

        # an order whose event fails to be notified is ready, the operation
        # being repeated (only) until the event is notified
        event = appier_extras.admin.Event(name="order.ready", handler="invalid")
        event.save()

        order = create_order()
        order.store = store
        order.save()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()

        self.assertRaises(AttributeError, order.mark_ready_s)

        order = order.reload()
        self.assertEqual(order.status, "ready")
        self.assertEqual(order.notifications, [])

        event.delete()
        order.mark_ready_s()

        self.assertEqual(order.reload().status, "ready")
        self.assertEqual(order.reload().notifications, ["order.ready"])
        self.assertRaises(appier.AssertionError, order.mark_ready_s)

    def test_mark_received_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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
            return order

        order = create_order()
        order.pay_s(payment_data=dict(type="simple"), strict=False)
        order.mark_paid_s()

        self.assertRaises(appier.AssertionError, order.mark_received_s)
        self.assertEqual(order.received_date, None)

        order.mark_sent_s()
        before = int(time.time())
        order.mark_received_s()

        self.assertEqual(order.status, "received")
        self.assertTrue(order.received_date >= before)
        self.assertTrue(order.received_date <= int(time.time()))
        self.assertEqual(order.reload().received_date, order.received_date)

        order.mark_completed_s()

        self.assertEqual(order.status, "completed")

    def test_mark_canceled_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.meta = dict(object_id=100)
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)
            order = create_order()
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

        self.assertEqual(order.omni_pending, True)

        order.mark_canceled_s()

        self.assertEqual(order.status, "canceled")
        self.assertEqual(order.paid, True)
        self.assertEqual(order.omni_pending, False)
        self.assertEqual(order.reload().omni_pending, False)

    def test_import_omni_s(self):
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.meta = dict(object_id=100)
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        payloads = []
        slips = []

        def create_sale(payload):
            payloads.append(payload)
            return dict(object_id=len(payloads), identifier="1/%d" % len(payloads))

        self.app.omni_api = appier.MockObject(
            base_url="http://localhost/",
            list_sales=lambda *args, **kwargs: [],
            list_customers=lambda *args, **kwargs: [],
            create_sale=create_sale,
            get_configuration=lambda: dict(flags=[], settings=[]),
            issue_money_sale_slip_sale=lambda object_id, metadata=None: slips.append(
                (object_id, metadata)
            ),
        )

        self.assertRaises(
            appier.AssertionError, lambda: order.import_omni_s(sync_prices=False)
        )
        self.assertEqual(len(payloads), 0)

        order.paid = True
        order.gift_wrap = True
        order.gift_slip = True
        order.notes = "Wrap separately"
        order.save()

        order.import_omni_s(sync_prices=False)

        self.assertEqual(len(payloads), 1)
        self.assertEqual(
            payloads[0]["transaction"]["sale_lines"],
            [dict(merchandise=dict(object_id=100), quantity=2.0)],
        )
        self.assertEqual(len(slips), 0)
        self.assertEqual(order.meta["omni_sale"], 1)

        self.assertRaises(
            appier.OperationalError, lambda: order.import_omni_s(sync_prices=False)
        )
        self.assertEqual(len(payloads), 1)

        try:
            appier.conf_s("OMNI_BOT_GIFT_WRAP", 200)

            order.import_omni_s(invoice=True, strict=False, sync_prices=False)
        finally:
            appier.conf_r("OMNI_BOT_GIFT_WRAP")

        self.assertEqual(len(payloads), 2)
        self.assertEqual(
            payloads[1]["transaction"]["sale_lines"],
            [
                dict(merchandise=dict(object_id=100), quantity=2.0),
                dict(merchandise=dict(object_id=200), quantity=1),
            ],
        )
        self.assertEqual(
            slips,
            [
                (
                    2,
                    dict(
                        notes="Budy order - BD-000001\nGift slip\nNotes - Wrap separately"
                    ),
                )
            ],
        )
        self.assertEqual(order.status, "invoiced")

        order.gift_wrap = False
        order.gift_slip = False
        order.notes = None
        order.save()

        try:
            appier.conf_s("OMNI_BOT_GIFT_WRAP", 200)

            order.import_omni_s(invoice=True, strict=False, sync_prices=False)
        finally:
            appier.conf_r("OMNI_BOT_GIFT_WRAP")

        self.assertEqual(len(payloads), 3)
        self.assertEqual(
            payloads[2]["transaction"]["sale_lines"],
            [dict(merchandise=dict(object_id=100), quantity=2.0)],
        )
        self.assertEqual(len(slips), 2)
        self.assertEqual(slips[1], (3, dict(notes="Budy order - BD-000001")))

    def test_import_omni_s_threshold(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.meta = dict(object_id=100)
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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

        payloads = []
        totals = []
        thresholds = [None]
        invoices = []
        slips = []

        def create_sale(payload):
            payloads.append(payload)
            return dict(
                object_id=len(payloads),
                identifier="1/%d" % len(payloads),
                price_vat=totals.pop(0) if totals else None,
            )

        self.app.omni_api = appier.MockObject(
            base_url="http://localhost/",
            list_sales=lambda *args, **kwargs: [],
            list_customers=lambda *args, **kwargs: [],
            create_sale=create_sale,
            get_configuration=lambda: dict(
                flags=[],
                settings=[
                    dict(
                        key="invoice-threshold",
                        type="decimal",
                        value=thresholds[0],
                        source="setting",
                        secret=False,
                    )
                ],
            ),
            issue_invoice_sale=lambda object_id, metadata=None: invoices.append(
                object_id
            ),
            issue_money_sale_slip_sale=lambda object_id, metadata=None: slips.append(
                object_id
            ),
        )

        # an order above the provided threshold is invoiced, the order being
        # unmarked as waiting to be imported into Omni
        order = create_order()
        order.omni_pending = True
        order.save()
        order.import_omni_s(
            invoice=True,
            sync_prices=False,
            threshold=commons.Decimal("5"),
            read_threshold=False,
        )

        self.assertEqual(order.payable, 10.0)
        self.assertEqual(invoices, [1])
        self.assertEqual(slips, [])
        self.assertEqual(order.status, "invoiced")
        self.assertEqual(order.omni_pending, False)
        self.assertEqual(order.reload().status, "invoiced")
        self.assertEqual(order.reload().omni_pending, False)

        # an order not above the threshold, or with no threshold (an empty
        # one in Omni), gets the money sale slip
        order = create_order()
        order.import_omni_s(
            invoice=True,
            sync_prices=False,
            threshold=commons.Decimal("10"),
            read_threshold=False,
        )
        order = create_order()
        order.import_omni_s(invoice=True, sync_prices=False, read_threshold=False)

        self.assertEqual(invoices, [1])
        self.assertEqual(slips, [2, 3])

        # a zero threshold invoices every order with a total
        order = create_order()
        order.import_omni_s(
            invoice=True,
            sync_prices=False,
            threshold=commons.Decimal("0"),
            read_threshold=False,
        )

        self.assertEqual(invoices, [1, 4])

        # the threshold of Omni is read in case none is provided (as by an
        # import by hand), so that it issues the same document
        thresholds[0] = "5"
        order = create_order()
        order.import_omni_s(invoice=True, sync_prices=False)
        thresholds[0] = None
        order = create_order()
        order.import_omni_s(invoice=True, sync_prices=False)

        self.assertEqual(invoices, [1, 4, 5])
        self.assertEqual(slips, [2, 3, 6])

        # the total of the sale in Omni is the one compared (as its POS does)
        # instead of the one of the order, when Omni returns it
        totals.extend([20.0, 5.0])
        order = create_order()
        order.import_omni_s(
            invoice=True,
            sync_prices=False,
            threshold=commons.Decimal("15"),
            read_threshold=False,
        )
        order = create_order()
        order.import_omni_s(
            invoice=True,
            sync_prices=False,
            threshold=commons.Decimal("8"),
            read_threshold=False,
        )

        self.assertEqual(invoices, [1, 4, 5, 7])
        self.assertEqual(slips, [2, 3, 6, 8])

        # an order that can't be invoiced (eg: already sent) is refused before
        # its sale is created in Omni, leaving no sale behind
        order = create_order()
        order.mark_sent_s()

        self.assertRaises(
            appier.AssertionError,
            lambda: order.import_omni_s(invoice=True, sync_prices=False),
        )
        self.assertEqual(len(payloads), 8)
        self.assertEqual(order.meta.get("omni_sale", None), None)

    def test_import_omni_s_resume(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.meta = dict(object_id=100)
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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

        payloads = []
        sales = dict()
        failures = [True]
        slips = []

        def create_sale(payload):
            payloads.append(payload)
            sale = dict(object_id=len(payloads), identifier="1/%d" % len(payloads))
            sales[sale["object_id"]] = sale
            return dict(sale)

        def issue_money_sale_slip_sale(object_id, metadata=None):
            if failures:
                failures.pop()
                raise appier.OperationalError(message="Problem issuing the document")
            slips.append(object_id)
            sales[object_id]["money_sale_slip"] = dict(identifier="MS/%d" % object_id)

        self.app.omni_api = appier.MockObject(
            base_url="http://localhost/",
            list_sales=lambda *args, **kwargs: [],
            list_customers=lambda *args, **kwargs: [],
            create_sale=create_sale,
            get_sale=lambda object_id: dict(sales[object_id]),
            get_configuration=lambda: dict(flags=[], settings=[]),
            issue_money_sale_slip_sale=issue_money_sale_slip_sale,
        )

        # a failure to issue the document leaves the order paid and linked
        # to its sale in Omni, with its lock released
        order = create_order()

        self.assertRaises(
            appier.OperationalError,
            lambda: order.import_omni_s(invoice=True, sync_prices=False),
        )

        order = order.reload()

        self.assertEqual(len(payloads), 1)
        self.assertEqual(order.status, "paid")
        self.assertEqual(order.meta["omni_sale"], 1)
        self.assertEqual(order.meta.get("omni_timestamp", None), None)
        self.assertEqual(order.omni_lock, 0.0)

        # the import is resumed on that sale, issuing its document with no
        # other sale created in Omni
        order.import_omni_s(invoice=True, sync_prices=False)

        self.assertEqual(len(payloads), 1)
        self.assertEqual(slips, [1])
        self.assertEqual(order.status, "invoiced")
        self.assertNotEqual(order.meta.get("omni_timestamp", None), None)

        # a resumed import whose document was already issued (but not
        # recorded) issues no other document
        order = create_order()
        sale = create_sale(dict())
        sales[sale["object_id"]]["money_sale_slip"] = dict(identifier="MS/2")
        order.meta["omni_sale"] = sale["object_id"]
        order.save()
        order.import_omni_s(invoice=True, sync_prices=False)

        self.assertEqual(len(payloads), 2)
        self.assertEqual(slips, [1])
        self.assertEqual(order.status, "invoiced")
        self.assertEqual(order.meta["omni_sale_identifier"], "1/2")

    def test_import_omni_s_lock(self):
        if not budy.Order._is_mongo():
            self.skipTest("The lock of the imports needs MongoDB")

        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.meta = dict(object_id=100)
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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

        payloads = []

        def create_sale(payload):
            payloads.append(payload)
            return dict(object_id=len(payloads), identifier="1/%d" % len(payloads))

        self.app.omni_api = appier.MockObject(
            base_url="http://localhost/",
            list_sales=lambda *args, **kwargs: [],
            list_customers=lambda *args, **kwargs: [],
            create_sale=create_sale,
        )

        # an order locked by another import of it (another instance of it,
        # eg: of the Omni bot) is refused, with no sale created in Omni
        order = create_order()
        other = order.reload()
        other._lock_omni()

        try:
            order.import_omni_s(sync_prices=False)
        except appier.OperationalError as exception:
            self.assertEqual(exception.code, 409)
        else:
            self.fail("import of a locked order not refused")

        self.assertEqual(len(payloads), 0)

        # once the lock is released the order is imported, releasing its
        # own lock, and keeping the changes made to the order meanwhile by
        # another instance of it (eg: by an admin)
        other._unlock_omni()
        other.tracking_number = "TRACK"
        other.save()
        order.import_omni_s(sync_prices=False)
        order = order.reload()

        self.assertEqual(len(payloads), 1)
        self.assertEqual(order.omni_lock, 0.0)
        self.assertEqual(order.tracking_number, "TRACK")
        self.assertEqual(order.meta["omni_sale"], 1)

        # a stale lock (eg: as the process that held it was killed) is taken
        # by another import
        order = create_order()
        order._set_fields(omni_lock=time.time() - budy.models.order.OMNI_TIMEOUT - 1.0)
        order.import_omni_s(sync_prices=False)

        self.assertEqual(len(payloads), 2)
        self.assertEqual(order.reload().omni_lock, 0.0)

        # a lock taken by another import between the reading of the lock and
        # its setting (a race between two imports) is refused
        order = create_order()
        store = order._get_store()
        find_one = store.find_one

        def find_one_race(*args, **kwargs):
            model = find_one(*args, **kwargs)
            store.find_and_modify(
                {"_id": order._id, "omni_lock": 0.0},
                {"$set": {"omni_lock": time.time()}},
            )
            return model

        store.find_one = find_one_race
        budy.Order._get_store = lambda self: store
        try:
            self.assertRaises(
                appier.OperationalError, lambda: order.import_omni_s(sync_prices=False)
            )
        finally:
            del budy.Order._get_store
            store.find_one = find_one

        self.assertEqual(len(payloads), 2)
        self.assertNotEqual(order.reload().omni_lock, 0.0)

        # an import whose (stale) lock was taken by another import doesn't
        # release the lock of that other import
        order = create_order()
        order._lock_omni()
        order._set_fields(omni_lock=time.time() - budy.models.order.OMNI_TIMEOUT - 1.0)
        other = order.reload()
        other._lock_omni()
        order._unlock_omni()

        self.assertEqual(order.reload().omni_lock, other.omni_lock)

    def test_fail_omni_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=10.0
        )
        product.meta = dict(object_id=100)
        product.save()

        address = budy.Address(
            first_name="first name",
            last_name="last name",
            address="address",
            city="city",
        )
        address.save()

        def create_order():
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

        try:
            appier.conf_s("OMNI_BOT_IMPORT", True)
            order = create_order()
        finally:
            appier.conf_r("OMNI_BOT_IMPORT")

        other = order.reload()
        other.tracking_number = "TRACK"
        other.save()

        self.assertEqual(order.fail_omni_s(3), False)
        self.assertEqual(order.omni_attempts, 1)
        self.assertEqual(order.omni_pending, True)
        self.assertEqual(order.omni_retry <= time.time(), True)
        self.assertEqual(order.fail_omni_s(3, delay=900.0), False)
        self.assertEqual(order.omni_retry > time.time() + 800.0, True)
        self.assertEqual(order.fail_omni_s(3), True)

        order = order.reload()

        self.assertEqual(order.omni_attempts, 3)
        self.assertEqual(order.omni_pending, False)
        self.assertEqual(order.paid, True)
        self.assertEqual(order.tracking_number, "TRACK")

    def test_create_pickup_s(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        product = budy.Product(
            short_description="product", gender="Male", price=10.0, quantity_hand=5.0
        )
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

        # the pickup of an order paid before the store pickups were run
        # by budy is created by hand, a single time
        order.create_pickup_s()

        pickup = budy.Pickup.get(order=order.id)
        self.assertEqual(pickup.store.id, store.id)
        self.assertEqual(pickup.status, "to_source")

        self.assertRaises(appier.AssertionError, order.create_pickup_s)
        self.assertEqual(budy.Pickup.count(order=order.id), 1)

    def test_import_seeplus_s(self):
        product = budy.Product(
            short_description="product", gender="Male", price=10.0, product_id="P100"
        )
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        order.paid = True
        order.save()

        payloads = []

        def create_order_rejected(payload):
            payloads.append(payload)
            raise appier.HTTPError(
                appier.legacy.BytesIO(b'{"message": "Unknown product P100"}'),
                code=400,
                message="HTTP retrieval problem",
            )

        self.app.seeplus_api = appier.MockObject(create_order=create_order_rejected)

        with self.assertRaises(appier.OperationalError) as context:
            order.import_seeplus_s(fulfilment="F1", delivery="D1", origin="O1")

        self.assertEqual(
            context.exception.message,
            'Seeplus rejected the order: {"message": "Unknown product P100"}',
        )
        self.assertEqual(len(payloads), 1)
        self.assertEqual(
            payloads[0]["products"], [dict(product="P100", qty=2, comment="-")]
        )
        self.assertEqual(order.meta.get("seeplus_timestamp", None), None)

        def create_order_empty(payload):
            raise appier.HTTPError(
                appier.legacy.BytesIO(b""), code=400, message="HTTP retrieval problem"
            )

        self.app.seeplus_api = appier.MockObject(create_order=create_order_empty)

        with self.assertRaises(appier.OperationalError) as context:
            order.import_seeplus_s(fulfilment="F1", delivery="D1", origin="O1")

        self.assertEqual(
            context.exception.message,
            "Seeplus rejected the order: [400] HTTP retrieval problem",
        )

        def create_order_long(payload):
            raise appier.HTTPError(
                appier.legacy.BytesIO(b"\xc3\xa9" * 2000),
                code=400,
                message="HTTP retrieval problem",
            )

        self.app.seeplus_api = appier.MockObject(create_order=create_order_long)

        with self.assertRaises(appier.OperationalError) as context:
            order.import_seeplus_s(fulfilment="F1", delivery="D1", origin="O1")

        self.assertEqual(
            context.exception.message,
            "Seeplus rejected the order: " + b"\xc3\xa9".decode("utf-8") * 1000,
        )

        def create_order_binary(payload):
            raise appier.HTTPError(
                appier.legacy.BytesIO(b"\xff\xfe invalid"),
                code=400,
                message="HTTP retrieval problem",
            )

        self.app.seeplus_api = appier.MockObject(create_order=create_order_binary)

        with self.assertRaises(appier.OperationalError) as context:
            order.import_seeplus_s(fulfilment="F1", delivery="D1", origin="O1")

        self.assertEqual(
            context.exception.message,
            "Seeplus rejected the order: "
            + b"\xef\xbf\xbd\xef\xbf\xbd invalid".decode("utf-8"),
        )
        self.assertEqual(order.meta.get("seeplus_timestamp", None), None)

        self.app.seeplus_api = appier.MockObject(
            create_order=lambda payload: dict(id="S1", status="created")
        )

        order.import_seeplus_s(fulfilment="F1", delivery="D1", origin="O1")

        self.assertEqual(order.meta["seeplus_id"], "S1")
        self.assertEqual(order.meta["seeplus_status"], "created")
        self.assertNotEqual(order.meta.get("seeplus_timestamp", None), None)

        self.assertRaises(
            appier.OperationalError,
            lambda: order.import_seeplus_s(fulfilment="F1", delivery="D1", origin="O1"),
        )

    def test_import_seeplus_s_pickup(self):
        store = budy.Store(name="store", currency_code="EUR")
        store.save()

        product = budy.Product(
            short_description="product",
            gender="Male",
            price=10.0,
            quantity_hand=5.0,
            product_id="P100",
        )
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
        order.create_pickup_s()

        payloads = []
        self.app.seeplus_api = appier.MockObject(
            create_order=lambda payload: payloads.append(payload)
            or dict(id="S1", status="created")
        )

        # an order picked up through budy is never imported into Seeplus,
        # as it would then be fulfilled twice
        with self.assertRaises(appier.AssertionError) as context:
            order.import_seeplus_s(fulfilment="F1", delivery="D1", origin="O1")

        self.assertEqual(
            context.exception.message, "Order already has a pickup in budy"
        )
        self.assertEqual(payloads, [])
        self.assertEqual(order.meta.get("seeplus_timestamp", None), None)

    def test__build_notes(self):
        product = budy.Product(short_description="product", gender="Male", price=10.0)
        product.save()

        order = budy.Order()
        order.save()

        order_line = budy.OrderLine(quantity=2.0)
        order_line.product = product
        order_line.save()
        order.add_line_s(order_line)

        self.assertEqual(order_line.quantity, 2.0)
        self.assertEqual(order_line.total, 20.0)
        self.assertEqual(order.total, 20.0)
        self.assertEqual(len(order.lines), 1)

        notes = order._build_notes()

        self.assertEqual(notes, "Budy order - BD-000001")

        order.gift_wrap = True
        order.save()
        notes = order._build_notes()

        self.assertEqual(notes, "Budy order - BD-000001")

        order.gift_slip = True
        order.save()
        notes = order._build_notes()

        self.assertEqual(notes, "Budy order - BD-000001\nGift slip")

        order.gift_wrap = False
        order.gift_slip = False
        order.save()

        order_line.attributes = json.dumps(dict(initials="IN"))
        order_line.save()

        order = order.reload()
        notes = order._build_notes()

        self.assertEqual(
            notes, "Budy order - BD-000001\nOrder line - product | initials = IN"
        )

        order_line.attributes = json.dumps(dict(initials="IN", engraving="gold"))
        order_line.save()

        order = order.reload()
        notes = order._build_notes()

        self.assertEqual(
            notes,
            "Budy order - BD-000001\nOrder line - product | engraving = gold\nOrder line - product | initials = IN",
        )

        order_line.attributes = "INVALID STRING"
        order_line.save()

        order = order.reload()
        notes = order._build_notes()

        self.assertEqual(notes, "Budy order - BD-000001")

        order_line.attributes = None
        order_line.save()

        order = order.reload()
        notes = order._build_notes()

        self.assertEqual(notes, "Budy order - BD-000001")

        order_line.attributes = 12345
        order_line.save()

        order = order.reload()
        notes = order._build_notes()

        self.assertEqual(notes, "Budy order - BD-000001")

        order_line.attributes = json.dumps(dict(initials="IN"))
        order_line.save()

        order = order.reload()
        order.gift_slip = True
        order.save()
        notes = order._build_notes()

        self.assertEqual(
            notes,
            "Budy order - BD-000001\nGift slip\nOrder line - product | initials = IN",
        )

        order.notes = "Wrap separately"
        order.save()
        notes = order._build_notes()

        self.assertEqual(
            notes,
            "Budy order - BD-000001\nGift slip\nNotes - Wrap separately\nOrder line - product | initials = IN",
        )

        order.notes = "  Wrap separately\n"
        order.save()
        notes = order._build_notes()

        self.assertEqual(
            notes,
            "Budy order - BD-000001\nGift slip\nNotes - Wrap separately\nOrder line - product | initials = IN",
        )

        order.notes = "Wrap separately\nThe earrings in a box"
        order.save()
        notes = order._build_notes()

        self.assertEqual(
            notes,
            "Budy order - BD-000001\nGift slip\nNotes - Wrap separately\nThe earrings in a box\nOrder line - product | initials = IN",
        )

        order.notes = "   "
        order.save()
        notes = order._build_notes()

        self.assertEqual(
            notes,
            "Budy order - BD-000001\nGift slip\nOrder line - product | initials = IN",
        )

        order.notes = ""
        order.save()
        notes = order._build_notes()

        self.assertEqual(
            notes,
            "Budy order - BD-000001\nGift slip\nOrder line - product | initials = IN",
        )
