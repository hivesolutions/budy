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
import uuid
import commons
import datetime

import appier
import appier_extras

from . import store
from . import bundle
from . import pickup
from . import product
from . import country
from . import voucher
from . import currency
from . import order_line

COUNTRIES_MAP = dict(ES="Spain", PT="Portugal")
""" Map that associates ISO alpha-2 country codes with
their corresponding full text version to be used in Omni """

GENDERS_MAP = dict(Male=1, Female=2)
""" Map that associates the internal string based gender
enumeration with the Omni's numeric one """

EASYPAY_METHODS_MAP = dict(
    multibanco="mb",
    mbway="mbw",
)
""" Map that associates the internal string based payment
method with the Easypay's one """

OMNI_TIMEOUT = 600
""" The time (in seconds) after which the lock of an import of
an order into Omni is considered stale (eg: as the process that
held it was killed) and may be taken by another import """

NOTIFY_TIMEOUT = 60
""" The time (in seconds) after which the lock of a (once only)
notification of an order is considered stale (eg: as the process
that held it was killed) and may be taken by another one """


class Order(bundle.Bundle):
    STATUS_S = dict(
        created="created",
        waiting_payment="waiting_payment",
        paid="paid",
        invoiced="invoiced",
        ready="ready",
        sent="sent",
        received="received",
        returned="returned",
        canceled="canceled",
        completed="completed",
    )

    STATUS_C = dict(
        created="grey",
        waiting_payment="orange",
        paid="purple",
        invoiced="orange",
        ready="blue",
        sent="blue",
        received="green",
        returned="red",
        canceled="red",
        completed="green",
    )

    status = appier.field(
        initial="created",
        index=True,
        safe=True,
        meta="enum",
        enum=STATUS_S,
        colors=STATUS_C,
    )

    reference = appier.field(index="hashed", default=True, safe=True)

    reference_f = appier.field(index="hashed", safe=True)

    paid = appier.field(type=bool, index="hashed", initial=False, safe=True)

    date = appier.field(type=int, index=True, safe=True, meta="datetime")

    delivery_date = appier.field(type=int, index=True, safe=True, meta="datetime")

    received_date = appier.field(
        type=int,
        index=True,
        safe=True,
        meta="datetime",
        observations="""The date at which the order was received by
        the customer (delivered or picked up in a store), used to ask
        for an opinion on it some days after""",
    )

    email = appier.field(
        index="hashed",
        safe=True,
        observations="""The email of the entity owner of the current
        order, typically a personal email address of the buyer""",
    )

    gift_wrap = appier.field(type=bool, index="hashed", initial=False, safe=True)

    gift_slip = appier.field(type=bool, index="hashed", initial=False, safe=True)

    notes = appier.field(
        safe=True,
        observations="""Free form notes left by the buyer for the
        team that is going to prepare the order""",
    )

    tracking_number = appier.field(
        index="hashed",
    )

    tracking_url = appier.field(index="hashed", meta="url", description="Tracking URL")

    payment_data = appier.field(type=dict)

    cancel_data = appier.field(type=dict)

    discount_data = appier.field(type=dict)

    notifications = appier.field(
        type=list,
        initial=[],
        safe=True,
        observations="""The list of notifications that have
        already been sent for the current order, this is used to
        prevent the same notification from being sent multiple times""",
    )

    notify_lock = appier.field(
        type=float,
        initial=0.0,
        safe=True,
        observations="""The time at which the running (once only)
        notification of the order locked it (zero while none runs),
        so that a single one of them runs at a time""",
    )

    discount_voucher = appier.field(
        type=commons.Decimal,
        index="hashed",
        initial=commons.Decimal(0.0),
        safe=True,
        observations="""The discount value that is related with
        the vouchers to be redeemed (or already redeemed) for the
        current order""",
    )

    discount_used = appier.field(
        type=commons.Decimal,
        index="hashed",
        initial=commons.Decimal(0.0),
        safe=True,
        observations="""The total value already used via the
        redeeming of the vouchers associated with the current order""",
    )

    inventory_decremented = appier.field(
        type=bool,
        observations="""Controls if the inventory stock levels
        have been decrement according to current order's lines""",
    )

    omni_pending = appier.field(
        type=bool,
        index="hashed",
        initial=False,
        safe=True,
        observations="""If the order is waiting to be imported into
        Omni by the Omni bot, set when the order is paid with the
        automatic import enabled and unset once it's imported, it's
        canceled, it's no longer paid or its import is given up""",
    )

    omni_attempts = appier.field(
        type=int,
        initial=0,
        safe=True,
        observations="""The number of failed attempts of the Omni bot
        to import the order into Omni, its automatic import being
        given up once the maximum number of attempts is reached""",
    )

    omni_retry = appier.field(
        type=float,
        initial=0.0,
        safe=True,
        observations="""The time after which a failed import of the order
        into Omni may be retried by the Omni bot, so that its attempts are
        spaced by (at least) an import cycle, even when the payments of
        other orders wake the import in the meantime""",
    )

    omni_lock = appier.field(
        type=float,
        initial=0.0,
        safe=True,
        observations="""The time at which the running import of the
        order into Omni locked it (zero while no import runs), so
        that a single import of the order runs at a time""",
    )

    lines = appier.field(type=appier.references("OrderLine", name="id"), eager=True)

    vouchers = appier.field(type=appier.references("Voucher", name="id"), eager=True)

    account = appier.field(type=appier.reference("BudyAccount", name="id"), eager=True)

    store = appier.field(
        type=appier.reference("Store", name="id"),
        eager=True,
        observations="""If set defines the store in which
        the order should be delivered, in principle the shipping
        address should be set to the address of the store""",
    )

    shipping_address = appier.field(
        type=appier.reference("Address", name="id"), eager=True
    )

    billing_address = appier.field(
        type=appier.reference("Address", name="id"), eager=True
    )

    @classmethod
    def setup(cls):
        super(Order, cls).setup()
        if "easypay" in cls._pproviders():
            cls._get_api_easypay()
        if "easypay_v2" in cls._pproviders():
            cls._get_api_easypay_v2()

    @classmethod
    def validate(cls):
        return super(Order, cls).validate() + [
            appier.string_lt("notes", 2001),
        ]

    @classmethod
    def indexes(cls):
        # indexes the time of the import into Omni (kept in the meta of
        # the order, with no field of its own), so that the paid orders
        # not imported into Omni are listed and counted without going
        # through every order (eg: in the tabs of the admin)
        return super(Order, cls).indexes() + [("meta.omni_timestamp", "hashed")]

    @classmethod
    def list_names(cls):
        return ["reference", "total", "currency", "email", "created", "status"]

    @classmethod
    def line_cls(cls):
        return order_line.OrderLine

    @classmethod
    def is_snapshot(cls):
        return True

    @classmethod
    def get_omni_threshold(cls, api):
        # retrieves the configuration of Omni (granted to the admins only)
        # and the invoice threshold among its settings, none when it's empty
        # (or unknown), meaning that the money sale slip is always issued
        configuration = api.get_configuration()
        for setting in configuration["settings"]:
            if not setting["key"] == "invoice-threshold":
                continue
            value = setting["value"]
            return commons.Decimal(value) if value else None
        return None

    @classmethod
    @appier.link(
        name="Export Complex",
        parameters=(("Start ID", "start", int), ("End ID", "end", int)),
    )
    def complex_csv_url(cls, start=None, end=None, absolute=False):
        return appier.get_app().url_for(
            "order_api.complex_csv", start=start, end=end, absolute=absolute
        )

    @classmethod
    @appier.link(
        name="Export CTT",
        parameters=(("Start ID", "start", int), ("End ID", "end", int)),
    )
    def ctt_csv_url(cls, start=None, end=None, absolute=False):
        return appier.get_app().url_for(
            "order_api.ctt_csv", start=start, end=end, absolute=absolute
        )

    @classmethod
    @appier.link(name="Export CTT Context", context=True)
    def ctt_csv_context_url(cls, view=None, context=None, absolute=False):
        return appier.get_app().url_for(
            "order_api.ctt_csv", view=view, context=context, absolute=absolute
        )

    @classmethod
    @appier.link(
        name="Inventory Report",
        parameters=(("By Product", "by_product", bool, False),),
        context=True,
    )
    def inventory_url(cls, by_product=False, view=None, context=None, absolute=False):
        return appier.get_app().url_for(
            "order_api.inventory",
            by_product=by_product,
            view=view,
            context=context,
            absolute=absolute,
        )

    @classmethod
    @appier.link(
        name="Inventory PDF",
        parameters=(("By Product", "by_product", bool, False),),
        context=True,
    )
    def inventory_pdf_url(
        cls, by_product=False, view=None, context=None, absolute=False
    ):
        return appier.get_app().url_for(
            "order_api.inventory_pdf",
            by_product=by_product,
            view=view,
            context=context,
            absolute=absolute,
        )

    @classmethod
    @appier.operation(
        name="Import CTT",
        parameters=(
            ("CSV File", "file", "file"),
            (
                "Base URL",
                "base_url",
                str,
                "http://www.ctt.pt/feapl_2/app/open/cttexpresso/objectSearch/objectSearch.jspx?objects=%s",
            ),
            ("Force", "force", bool, False),
        ),
    )
    def import_ctt_csv_s(cls, file, base_url, force):
        def callback(line):
            (
                _date,
                _ctt_ref,
                _ctt_id,
                reference,
                tracking_number,
                _quantity,
                _customer,
                _weight,
                _price,
            ) = line

            order = cls.get(reference=reference, raise_e=False)
            if not order:
                return
            if not force and order.tracking_number:
                return
            if not force and order.tracking_url:
                return

            order.set_tracking_s(tracking_number, base_url % tracking_number)

        cls._csv_import(file, callback, header=False, delimiter="+", encoding="Cp1252")

    @classmethod
    @appier.operation(
        name="Generate Dummy",
        parameters=(
            ("Product Description", "short_description", str, "product"),
            ("Product Gender", "gender", str, "Male"),
            ("Product Price", "price", float, 10.0),
            ("Quantity", "quantity", float, 1.0),
            ("Set Account", "set_account", bool, True),
        ),
        devel=True,
    )
    def generate_dummy_s(
        cls,
        short_description="product",
        gender="Male",
        price=10.0,
        quantity=1.0,
        set_account=True,
    ):
        _product = product.Product(
            short_description=short_description, gender=gender, price=price
        )
        _product.save()

        order = cls()
        order.save()

        _order_line = order_line.OrderLine(quantity=quantity)
        _order_line.product = _product
        _order_line.save()
        order.add_line_s(_order_line)

        if not set_account:
            return

        from . import account

        username = str(uuid.uuid4())
        email = "%s@account.com" % username

        _account = account.BudyAccount(
            username=username,
            email=email,
            password="password",
            password_confirm="password",
        )
        _account.save()

        order.set_account_s(_account)

    @classmethod
    @appier.operation(
        name="Multiple Dummy",
        parameters=(("Quantity", "quantity", int, 10),),
        devel=True,
    )
    def multiple_dummy_s(cls, quantity):
        for _index in range(quantity):
            cls.generate_dummy_s()

    @classmethod
    @appier.view(name="Paid")
    def paid_v(cls, *args, **kwargs):
        kwargs["sort"] = kwargs.get("sort", [("id", -1)])
        kwargs.update(paid=True)
        return appier.lazy_dict(
            model=cls,
            kwargs=kwargs,
            entities=appier.lazy(lambda: cls.find(*args, **kwargs)),
            page=appier.lazy(lambda: cls.paginate(*args, **kwargs)),
        )

    @classmethod
    @appier.view(name="Status", parameters=(("Status", "status", str, "paid"),))
    def status_v(cls, status, *args, **kwargs):
        kwargs["sort"] = kwargs.get("sort", [("id", -1)])
        kwargs.update(status=status)
        return appier.lazy_dict(
            model=cls,
            kwargs=kwargs,
            entities=appier.lazy(lambda: cls.find(*args, **kwargs)),
            page=appier.lazy(lambda: cls.paginate(*args, **kwargs)),
        )

    @classmethod
    @appier.view(name="To Store")
    def to_store_v(cls, *args, **kwargs):
        kwargs["sort"] = kwargs.get("sort", [("id", -1)])
        kwargs.update(store={"$ne": None})
        return appier.lazy_dict(
            model=cls,
            kwargs=kwargs,
            entities=appier.lazy(lambda: cls.find(*args, **kwargs)),
            page=appier.lazy(lambda: cls.paginate(*args, **kwargs)),
            names=[
                "reference",
                "store",
                "total",
                "currency",
                "email",
                "created",
                "status",
            ],
        )

    @classmethod
    @appier.view(name="To Store Paid")
    def to_store_paid_v(cls, *args, **kwargs):
        kwargs["sort"] = kwargs.get("sort", [("id", -1)])
        kwargs.update(store={"$ne": None}, paid=True)
        return appier.lazy_dict(
            model=cls,
            kwargs=kwargs,
            entities=appier.lazy(lambda: cls.find(*args, **kwargs)),
            page=appier.lazy(lambda: cls.paginate(*args, **kwargs)),
            names=[
                "reference",
                "store",
                "total",
                "currency",
                "email",
                "created",
                "status",
            ],
        )

    @classmethod
    def _pproviders(cls):
        return appier.conf(
            "BUDY_PAYMENT_PROVIDERS",
            ["stripe", "easypay_v2", "paypal", "stripe_sca"],
            cast=list,
        )

    @classmethod
    def _pmethods(cls):
        methods = dict()
        for engine in cls._pproviders():
            function = getattr(cls, "_pmethods_" + engine)
            engine_m = [(value, engine) for value in function()]
            methods.update(engine_m)
        return methods

    @classmethod
    def _pmethods_stripe(cls):
        return ("visa", "mastercard", "american_express")

    @classmethod
    def _pmethods_easypay(cls):
        return ("multibanco",)

    @classmethod
    def _pmethods_easypay_v2(cls):
        return ("multibanco", "mbway")

    @classmethod
    def _pmethods_paypal(cls):
        return ("paypal",)

    @classmethod
    def _pmethods_stripe_sca(cls):
        return ("stripe_sca",)

    @classmethod
    def _get_api_stripe(cls):
        try:
            import stripe
        except ImportError:
            return None
        return stripe.API.singleton()

    @classmethod
    def _get_api_easypay(cls):
        try:
            import easypay
        except ImportError:
            return None
        return easypay.ShelveAPI.singleton(scallback=cls._on_api_easypay)

    @classmethod
    def _get_api_easypay_v2(cls):
        try:
            import easypay
        except ImportError:
            return None
        return easypay.ShelveAPIv2.singleton(scallback=cls._on_api_easypay_v2)

    @classmethod
    def _get_api_paypal(cls):
        try:
            import paypal
        except ImportError:
            return None
        return paypal.API.singleton()

    @classmethod
    def _on_api_easypay(cls, api):
        api.bind("paid", cls._on_paid_easypay)
        api.bind("canceled", cls._on_canceled_easypay)
        api.start_scheduler()

    @classmethod
    def _on_paid_easypay(cls, reference, details):
        identifier = reference["identifier"]
        order = cls.get(key=identifier, raise_e=False)
        if order.is_payable():
            order.end_pay_s(notify=True)

    @classmethod
    def _on_canceled_easypay(cls, reference):
        identifier = reference["identifier"]
        order = cls.get(key=identifier, raise_e=False)
        order.cancel_s(notify=True)

    @classmethod
    def _on_api_easypay_v2(cls, api):
        api.bind("paid", cls._on_paid_easypay_v2)
        api.bind("canceled", cls._on_canceled_easypay_v2)
        api.start_scheduler()

    @classmethod
    def _on_paid_easypay_v2(cls, payment):
        key = payment["key"]
        order = cls.get(key=key, raise_e=False)
        if order.is_payable():
            order.end_pay_s(notify=True)

    @classmethod
    def _on_canceled_easypay_v2(cls, payment):
        key = payment["key"]
        order = cls.get(key=key, raise_e=False)
        order.cancel_s(notify=True)

    def pre_validate(self):
        bundle.Bundle.pre_validate(self)
        if self.is_open():
            self.try_valid()

    def pre_delete(self):
        bundle.Bundle.pre_delete(self)
        for line in self.lines:
            line.delete()

    def post_create(self):
        bundle.Bundle.post_create(self)
        self.set_reference_s()

    def add_line_s(self, line):
        line.order = self
        return bundle.Bundle.add_line_s(self, line)

    def is_valid(self):
        # in case the current status of the current order is the
        # first one (created) the order is considered to be open
        # and so the validation process must occur
        if self.is_open():
            return bundle.Bundle.is_valid(self)

        # returns the true value on all other cases as the order lines
        # are considered to be valid at all times and don't require
        # constant validation (inventory snapshot frozen)
        return True

    def build_discount(self):
        join = appier.conf("BUDY_JOIN_DISCOUNT", True, cast=bool)
        base_discount = bundle.Bundle.build_discount(self)
        if join:
            return base_discount + self.discount_voucher
        if self.discount_voucher > base_discount:
            return self.discount_voucher
        return base_discount

    def set_account_s(self, account):
        self.verify_base()
        self.verify_open()
        self.account = account
        self.store = self.account.store
        self.save()

    def add_voucher_s(self, voucher):
        join = appier.conf("BUDY_JOIN_DISCOUNT", True, cast=bool)
        appier.verify(voucher.is_valid(currency=self.currency))
        discount = voucher.discount(self.discountable, currency=self.currency)
        base_discount = bundle.Bundle.build_discount(self)
        if not join and discount <= base_discount:
            return
        self.discount_voucher += discount
        self.vouchers.append(voucher)
        self.save()

    def set_voucher_s(self, voucher):
        appier.verify(voucher.is_valid(currency=self.currency))
        self.empty_vouchers_s()
        self.add_voucher_s(voucher)

    def empty_vouchers_s(self):
        self.vouchers = []
        self.discount_voucher = commons.Decimal(0.0)
        self.save()

    def refresh_vouchers_s(self):
        vouchers = self.vouchers
        self.empty_vouchers_s()
        for voucher in vouchers:
            self.add_voucher_s(voucher)

    def set_meta_s(self, name, value):
        self.meta[name] = value
        self.save()

    def refresh_s(self, *args, **kwargs):
        if self.paid:
            return
        refreshed = bundle.Bundle.refresh_s(self, *args, **kwargs)
        if refreshed:
            self.refresh_vouchers_s()

    def wait_payment_s(self, notify=False):
        self.verify_waiting_payment()
        self.mark_waiting_payment_s()
        if notify:
            self._notify_created_s()
            self.notify_s()

    def pay_s(
        self,
        payment_data=None,
        payment_function=None,
        vouchers=True,
        strict=True,
        notify=False,
        ensure_waiting=True,
    ):
        payment_data = payment_data or dict()
        if ensure_waiting:
            self.ensure_waiting_s()
        self.verify_paid()
        result = self._pay(
            payment_data, payment_function=payment_function, strict=strict
        )
        confirmed = result == True
        self.save()
        if vouchers:
            self.use_vouchers_s()
        if confirmed:
            self.end_pay_s()
        if notify:
            self._notify_created_s()
            self.notify_s()
        return result

    def end_pay_s(
        self, payment_data=None, payment_function=None, strict=False, notify=False
    ):
        # joins the payment data passed as parameter and then
        # one currently stored as part of the order, these
        # values are going to be sent for the end pay operation
        payment_data = payment_data or dict()
        payment_data.update(self.payment_data)

        # runs the concrete implementation of the end payment
        # (finish payment) operation return a valid value in case
        # a concrete operation has been executed or an invalid
        # value in case nothing has been done
        result = self._end_pay(
            payment_data, payment_function=payment_function, strict=strict
        )

        # marks the current order as completely paid and in case
        # the notify flag is set notifies the event handlers
        self.mark_paid_s()
        if notify:
            self.notify_s()

        # returns the result value from the end pay operation to
        # the caller method (for post-processing)
        return result

    def cancel_s(
        self,
        cancel_data=None,
        cancel_function=None,
        vouchers=True,
        strict=False,
        notify=False,
    ):
        cancel_data = cancel_data or dict()
        cancel_data.update(self.cancel_data)
        result = self._cancel(
            cancel_data, cancel_function=cancel_function, strict=strict
        )
        self.mark_canceled_s()
        if vouchers:
            self.disuse_vouchers_s()
        if notify:
            self.notify_s()
        return result

    def use_vouchers_s(self, reset=True):
        """
        Runs the use/redeem operation on the vouchers currently associated
        with the order, note that in case the reset flag is set the values
        already applied as discount to the order are reset meaning that even
        if (previous) vouchers have been discounted in the order they will
        be discarded as not relevant.

        :type reset: bool
        :param reset: If previous voucher discount values should be discarded
        before the use/redeem operation is performed.
        """

        # in case the reset flag is set then resets both the discount
        # used count and the discount data (meta-information)
        if reset:
            self.discount_used = commons.Decimal(0.0)
            self.discount_data = dict()

        # calculates the total amount of order value pending to be passive
        # of being discount and in case the value is already lower or equal
        # to zero there's no need to redeem any voucher, as the order total
        # value is already zero
        discount = self.calculate_discount()
        pending = discount - self.discount_base - self.discount_used
        if pending <= 0.0:
            return

        # iterates over the complete set of vouchers currently associated
        # with the order (both value and percentage) to try to retrieve
        # the possible discount value for each of them
        for voucher in self.vouchers:
            # in case there's no more discount pending/allowed to be
            # applied breaks the current loop (no more usage allowed)
            if pending == 0.0:
                break

            # retrieves the "possible" discount value from the voucher
            # according to the order's currency (this value may be calculated
            # as a percentage of the discountable value or a fixed value
            # depending on the nature of the voucher, value vs percentage)
            discount = voucher.discount(self.discountable, currency=self.currency)

            # determines the concrete amount of discount to be used by
            # comparing it with the pending value (lowest wins)
            amount = min(discount, pending)

            # runs the concrete voucher usage operation taking into account
            # the "target" discount amount and the currency and decrements
            # the pending value by the amount one
            voucher.use_s(amount, currency=self.currency)
            pending -= commons.Decimal(amount)

            # updates the discount used and the discount data value according
            # to the new voucher usage operation that has just been executed
            self.discount_used += commons.Decimal(amount)
            self.discount_data[str(voucher.id)] = amount

        # verifies that there's no more pending value to be discounted and
        # then save the current order values
        appier.verify(pending == 0.0)
        self.save()

    def disuse_vouchers_s(self, force=False):
        """
        Disuses the complete set of voucher associated with the current
        order, note that only vouchers set in the discount data will be
        used. This map is typically populated once the order is marked
        as waiting payment.

        :type force: bool
        :param force: If the disuse operation should be forced meaning
        that even if the order is paid the disuse will proceed.
        """

        # in case the order is already paid and the force flag is not
        # set the disuse of the voucher is skipped, otherwise it would
        # "return vouchers" for an already paid order
        if self.paid and not force:
            return

        # in case the discount data is not valid there's no voucher
        # value to be reverted/discounted, should return immediately
        if not self.discount_data:
            return

        # iterates over the complete set of vouchers and associated amount
        # to disuse the associated amount in the related vouchers
        for voucher_id, amount in appier.legacy.items(self.discount_data):
            voucher_id = int(voucher_id)
            _voucher = voucher.Voucher.get(id=voucher_id)
            _voucher.disuse_s(amount, currency=self.currency)

    def ensure_waiting_s(self):
        if not self.status == "created":
            return
        self.mark_waiting_payment_s()

    def close_lines_s(self):
        for line in self.lines:
            line.close_s()

    def get_paypal(self, return_url=None, cancel_url=None):
        items = []
        for line in self.lines:
            items.append(
                dict(
                    name=line.product.short_description,
                    price=currency.Currency.format(line.price, line.currency),
                    currency=line.currency,
                    quantity=line.quantity,
                )
            )
        if self.discount:
            items.append(
                dict(
                    name="Discount",
                    price=currency.Currency.format(self.discount * -1, self.currency),
                    currency=self.currency,
                    quantity=1,
                )
            )
        transaction = dict(
            item_list=dict(
                items=items,
                shipping_address=dict(
                    recipient_name=self.shipping_address.full_name,
                    line1=self.shipping_address.address,
                    line2=self.shipping_address.address_extra,
                    city=self.shipping_address.city,
                    country_code=self.shipping_address.country,
                    postal_code=self.shipping_address.postal_code,
                    state=self.shipping_address.state,
                ),
            ),
            amount=dict(
                total=currency.Currency.format(self.total, self.currency),
                currency=self.currency,
                details=dict(
                    subtotal=currency.Currency.format(
                        self.sub_total - self.discount, self.currency
                    ),
                    shipping=currency.Currency.format(
                        self.shipping_cost, self.currency
                    ),
                ),
            ),
            soft_descriptor=self.reference,
        )
        return dict(
            payer=dict(payment_method="paypal"),
            transactions=[transaction],
            redirect_urls=dict(return_url=return_url, cancel_url=cancel_url),
        )

    def is_payable(self):
        if not self.status in ("waiting_payment",):
            return False
        if self.paid:
            return False
        if self.date:
            return False
        return True

    def is_open(self):
        if not self.status in ("created",):
            return False
        if self.paid:
            return False
        return True

    def is_closed(self):
        return not self.is_open()

    def verify_base(self):
        """
        Series of base verifications that define the basic integrity
        check for the order, if any of these rules fail the order
        is considered to be invalid under any scenario.
        """

        appier.verify(len(self.lines) > 0)

    def verify_open(self):
        """
        Verifies that the current order is considered open,
        meaning that the it is still under the checkout stage.
        """

        appier.verify(self.status == "created")
        appier.verify(self.paid == False)

    def verify_shippable(self):
        appier.verify(not self.shipping_address == None)
        appier.verify(not self.billing_address == None)
        appier.verify(not self.email == None)
        appier.verify(not self.email == "")

    def verify_waiting_payment(self):
        self.verify_base()
        self.verify_shippable()
        appier.verify(self.status == "created")
        appier.verify(self.paid == False)
        appier.verify(self.date == None)
        self.verify_vouchers()

    def verify_paid(self):
        self.verify_base()
        self.verify_shippable()
        appier.verify(self.status == "waiting_payment")
        appier.verify(self.paid == False)
        appier.verify(self.date == None)
        self.verify_vouchers()

    def verify_invoiced(self):
        self.verify_base()
        self.verify_shippable()
        appier.verify(self.status == "paid")
        appier.verify(self.paid == True)
        appier.verify(not self.date == None)

    def verify_sent(self):
        self.verify_base()
        self.verify_shippable()
        appier.verify(self.status in ("paid", "invoiced"))
        appier.verify(self.paid == True)
        appier.verify(not self.date == None)

    def verify_ready(self):
        self.verify_base()
        self.verify_shippable()
        appier.verify(not self.store == None, message="No store is set for order")

        # accepts an order that is already ready while its event was not yet
        # notified (eg: as it failed), so that the operation can be repeated
        is_pending = self.status == "ready" and not "order.ready" in self.notifications
        appier.verify(self.status in ("paid", "invoiced") or is_pending)
        appier.verify(self.paid == True)
        appier.verify(not self.date == None)
        appier.verify(
            not self.omni_pending, message="Order is waiting to be imported into Omni"
        )

    def verify_received(self):
        self.verify_base()
        self.verify_shippable()
        appier.verify(self.status in ("sent", "ready"))
        appier.verify(self.paid == True)
        appier.verify(not self.date == None)

    def verify_canceled(self):
        self.verify_base()
        appier.verify(
            not self.status in ("created", "canceled", "received", "completed")
        )

    def verify_completed(self):
        self.verify_base()
        appier.verify(self.status in ("paid", "invoiced", "ready", "sent", "received"))

    def verify_vouchers(self):
        discount = self.calculate_discount()
        pending = discount - self.discount_base - self.discount_used
        if pending <= 0.0:
            return
        for voucher in self.vouchers:
            if pending == 0.0:
                break
            open_amount = voucher.open_amount_r(currency=self.currency)
            overflows = open_amount > pending
            amount = pending if overflows else pending
            result = voucher.is_valid(amount=amount, currency=self.currency)
            if not result:
                continue
            pending -= commons.Decimal(amount)
        appier.verify(pending == 0.0)

    def verify_account(self, account):
        appier.verify(not account == None)
        appier.verify(self.account.username == account.username)
        appier.verify(self.account.email == account.email)

    def verify_store_account(self, account):
        appier.verify(not account == None)
        appier.verify(not account.store == None)
        appier.verify(not self.store == None)
        appier.verify(self.store.id == account.store.id)

    def verify_store(self):
        """
        Verifies that the store associated with the order contains
        all the required fields for proper handling.

        The raised exception should contain proper english messages.
        """

        appier.verify(not self.store == None, message="No store is set for order")
        appier.verify(
            not self.store.address == None,
            message="Address is not set for order's store",
        )

    @appier.operation(name="Notify")
    def notify_s(self, name=None, *args, **kwargs):
        name = name or "order.%s" % self.status
        order = self.reload(map=True)
        receiver = order.get("email", None)
        receiver = kwargs.get("email", receiver)
        appier_extras.admin.Event.notify_g(
            name,
            arguments=dict(
                params=dict(payload=order, order=order, receiver=receiver, extra=kwargs)
            ),
        )
        exists = name in self.notifications
        if not exists:
            self.notifications.append(name)

        # stores only the notifications of the order (with a targeted update),
        # as the instance may be stale, the order having been changed in the
        # meantime (eg: imported into Omni right after its payment, by the
        # import scheduler that the payment wakes), so that such changes are
        # not overwritten by the (complete) save of the stale instance
        self._set_fields(notifications=self.notifications)

    def notify_once_s(self, name=None, *args, **kwargs):
        """
        Notifies the event with the provided name (the one of the
        current status by default) unless it has already been notified
        for the order, so that events such as `order.created` reach the
        customer only once, even if the operation is repeated.

        With MongoDB the order is locked while it's being notified, so
        that from concurrent notifications (eg: the ones of the Review
        bots of several instances of the app) a single one is sent.

        :type name: String
        :param name: The name of the event to be notified, defaults to
        the one of the current status of the order.
        :rtype: bool
        :return: If the event has been notified, false in case it
        was already notified before.
        """

        name = name or "order.%s" % self.status
        if name in self.notifications:
            return False
        self._lock_field(
            "notify_lock", NOTIFY_TIMEOUT, message="Order already being notified"
        )
        try:
            # retrieves the notifications from the data source, as the instance
            # may be stale, the event having been notified in the meantime
            self.notifications = self.reload().notifications
            if name in self.notifications:
                return False
            self.notify_s(name=name, *args, **kwargs)
        finally:
            self._unlock_field("notify_lock")
        return True

    @appier.operation(name="Mark Waiting Payment")
    def mark_waiting_payment_s(self):
        self.verify_waiting_payment()
        self.status = "waiting_payment"
        self.set_reference_f_s()
        self.save()

    @appier.operation(name="Mark Paid")
    def mark_paid_s(self):
        self.verify_paid()
        self.status = "paid"
        self.paid = True
        self.date = time.time()

        # marks the order to be imported into Omni by the Omni bot in case
        # the automatic import is enabled and the order was never imported,
        # so that only the orders paid from then on are imported
        auto_import = appier.conf("OMNI_BOT_IMPORT", False, cast=bool)
        if auto_import and not self.meta.get("omni_timestamp", None):
            self.omni_pending = True
            self.omni_attempts = 0
            self.omni_retry = 0.0

        self.set_reference_f_s()
        self.decrement_inventory_s()
        self.save()

        # creates the pickup of the order in case it's picked up at a store
        # and the store pickups are run by budy, a failure in its creation
        # (eg: an order that already has a pickup) not failing the payment,
        # as the pickup can then be created by hand
        pickup_enabled = appier.conf("PICKUP_ENABLED", False, cast=bool)
        if pickup_enabled and self.store:
            try:
                self.create_pickup_s()
            except Exception as exception:
                self.logger.warning(
                    "Problem creating pickup of order %s - %s ..."
                    % (self.reference, exception)
                )

        # wakes the import scheduler of the app in case the order is waiting
        # to be imported into Omni, so that it's imported right after its
        # payment, instead of in the next import cycle (that remains as the
        # fallback, eg: in case the scheduler is busy with another import)
        if self.omni_pending:
            scheduler = getattr(self.owner, "import_scheduler", None)
            if scheduler:
                scheduler.awake()

    @appier.operation(name="Unmark Paid")
    def unmark_paid_s(self):
        self.status = "waiting_payment"
        self.paid = False
        self.omni_pending = False
        self.increment_inventory_s()
        self.save()

    @appier.operation(name="Mark Invoiced")
    def mark_invoiced_s(self):
        self.verify_invoiced()
        self.status = "invoiced"
        self.save()

    @appier.operation(name="Mark Ready")
    def mark_ready_s(self):
        self.verify_ready()
        self.status = "ready"
        self.save()
        self.notify_once_s(name="order.ready")

    @appier.operation(name="Mark Sent")
    def mark_sent_s(self):
        self.verify_sent()
        self.status = "sent"
        self.save()

    @appier.operation(name="Mark Received")
    def mark_received_s(self):
        self.verify_received()
        self.status = "received"
        self.received_date = int(time.time())
        self.save()

    @appier.operation(name="Mark Canceled")
    def mark_canceled_s(self):
        self.verify_canceled()
        self.status = "canceled"
        self.omni_pending = False
        self.save()

    @appier.operation(name="Mark Completed")
    def mark_completed_s(self):
        self.verify_completed()
        self.status = "completed"
        self.save()

    @appier.operation(name="Garbage Collect")
    def collect_s(self):
        if self.paid:
            return
        self.delete()

    @appier.operation(
        name="Set Tracking",
        parameters=(
            ("Tracking Number", "tracking_number", str),
            ("Tracking URL", "tracking_url", str),
        ),
    )
    def set_tracking_s(self, tracking_number, tracking_url):
        if not tracking_number and not tracking_url:
            return
        self.tracking_number = tracking_number
        self.tracking_url = tracking_url
        self.save()

    @appier.operation(name="Set Reference")
    def set_reference_s(self, force=False):
        if self.reference and not force:
            return
        prefix = appier.conf("BUDY_ORDER_REF", "BD-%06d")
        self.reference = prefix % self.id
        self.save()

    @appier.operation(name="Set Reference Final")
    def set_reference_f_s(self, force=False):
        if self.reference_f and not force:
            return
        cls = self.__class__
        prefix = appier.conf("BUDY_ORDER_REF_F", "BDF-%06d")
        self.reference_f = prefix % cls._increment("reference_f")
        self.save()

    @appier.operation(name="Fix Orphans")
    def fix_orphans_s(self):
        for line in self.lines:
            line.order = self
            line.save()

    @appier.operation(name="Fix Shipping")
    def fix_shipping_s(self):
        if self.shipping_address:
            return
        if not self.store:
            return
        if not self.store.address:
            return
        address = self.store.address.clone()
        address.save()
        self.shipping_address = address
        self.save()

    @appier.operation(name="Fix Store")
    def fix_store_s(self):
        if self.store:
            return
        if not self.account:
            return
        self.store = self.account.store
        self.save()

    @appier.operation(name="Fix Closed Lines")
    def fix_closed_s(self):
        if not self.is_closed():
            return
        self.close_lines_s()

    @appier.operation(
        name="Decrement Inventory",
        description="""Decrements the inventory stock levels
        according to order lines""",
        parameters=(("Force", "force", bool, False),),
        level=2,
    )
    def decrement_inventory_s(self, force=False):
        if self.inventory_decremented and not force:
            return
        for line in self.lines:
            if line.merchandise.quantity_hand == None:
                continue
            line.merchandise.quantity_hand = max(
                line.merchandise.quantity_hand - line.quantity, 0
            )
            line.merchandise.save()
        self.inventory_decremented = True
        self.save()

    @appier.operation(
        name="Increment Inventory",
        description="""Increments the inventory stock levels
        according to order lines (reverses the decrement stock
        operation, restoring the stock back)""",
        parameters=(("Force", "force", bool, False),),
        level=2,
    )
    def increment_inventory_s(self, force=False):
        if not self.inventory_decremented and not force:
            return
        for line in self.lines:
            if line.merchandise.quantity_hand == None:
                continue
            line.merchandise.quantity_hand += line.quantity
            line.merchandise.save()
        self.inventory_decremented = False
        self.save()

    @appier.operation(
        name="Import Omni",
        parameters=(
            ("Invoice", "invoice", bool, True),
            ("Strict", "strict", bool, True),
            ("Sync Prices", "sync_prices", bool, True),
        ),
        level=2,
    )
    def import_omni_s(
        self,
        invoice=False,
        strict=True,
        sync_prices=True,
        use_discount=True,
        threshold=None,
        read_threshold=True,
    ):
        # locks the order for its import into Omni, so that a single import
        # of it runs at a time (eg: one by the Omni bot and one by hand),
        # releasing the lock whatever the result of the import
        self._lock_omni()
        try:
            self._import_omni(
                invoice=invoice,
                strict=strict,
                sync_prices=sync_prices,
                use_discount=use_discount,
                threshold=threshold,
                read_threshold=read_threshold,
            )
        finally:
            self._unlock_omni()

    def fail_omni_s(self, attempts, delay=0.0):
        """
        Registers a failed automatic import of the order into Omni, the
        order remaining paid, giving up on its automatic import once the
        provided maximum number of attempts is reached, so that it's then
        imported by hand.

        :type attempts: int
        :param attempts: The maximum number of attempts to import the
        order into Omni, before its automatic import is given up.
        :type delay: float
        :param delay: The time (in seconds) before which the import of
        the order is not retried, so that its attempts are spaced.
        :rtype: bool
        :return: If the automatic import of the order was given up.
        """

        omni_attempts = (self.omni_attempts or 0) + 1
        omni_pending = omni_attempts < attempts
        self._set_fields(
            omni_attempts=omni_attempts,
            omni_pending=omni_pending,
            omni_retry=time.time() + delay,
        )
        return not omni_pending

    @appier.operation(name="Create Pickup")
    def create_pickup_s(self):
        """
        Creates the pickup of the paid order at its store, sourcing
        its items, for the orders paid before the store pickups were
        run by budy or whose pickup failed to be created.
        """

        pickup.Pickup.create_s(self)

    @appier.operation(
        name="Import Seeplus",
        description="""Imports the order into Seeplus, allowing internal
        stock movement management and in-store fulfilment""",
        parameters=(
            ("Fulfilment", "fulfilment", str),
            ("Delivery", "delivery", str),
            ("Origin", "origin", str),
            ("Strict", "strict", bool, True),
        ),
        level=2,
    )
    def import_seeplus_s(
        self, fulfilment=None, delivery=None, origin=None, strict=True
    ):
        # defaults the origin value to the one present in the global
        # configuration, expected default behaviour
        origin = origin or appier.conf("SEEPLUS_ORIGIN", "63971c5c62bd0a62b956b4f3")

        # in case there's no fulfilment defined then the default
        # store is used to retrieve the fulfilment identifier
        if not fulfilment:
            fulfilment_id = appier.conf("SEEPLUS_FULFILMENT_ID", None, cast=int)
            appier.verify(
                not fulfilment_id == None, message="No default fulfilment is defined"
            )
            fulfilment_store = store.Store.get(id=fulfilment_id)
            fulfilment = fulfilment_store.meta.get("seeplus_id", None)

        # if no explicit delivery is defined then the store for the
        # delivery is used to obtain the Seeplus identifier
        if not delivery:
            appier.verify(self.store, message="No store defined for order")
            delivery = self.store.meta.get("seeplus_id", None)

        # ensures that the complete set of required parameters for the
        # Seeplus import are defined and valid, otherwise an exception
        # is raised indicating the problem
        appier.verify(fulfilment, message="No fulfilment is set for order")
        appier.verify(delivery, message="No delivery is set for order")
        appier.verify(origin, message="No origin is set for order")

        # obtains the reference to the Seeplus API instance and
        # validates that the order is ready to be imported
        api = self.owner.get_seeplus_api()
        appier.verify(self.paid, message="Order is not yet paid")

        # verifies that the order is not picked up through budy (with a
        # pickup of its own), as an order is run by either Seeplus or the
        # store pickups of budy, so that it's never fulfilled twice
        appier.verify(
            not pickup.Pickup.get(order=self.id, raise_e=False),
            message="Order already has a pickup in budy",
        )

        # verifies if the current order is already "marked" with the
        # Seeplus import timestamp, if that's the case and the strict mode
        # is enabled then an operation error is raised
        seeplus_timestamp = self.meta.get("seeplus_timestamp", None)
        if strict and seeplus_timestamp:
            raise appier.OperationalError(message="Order already imported in Seeplus")

        customer = dict()
        if self.account:
            customer = dict(code=str(self.account.id), name=self.account.full_name)
            if self.account.email:
                customer["email"] = self.account.email
            if self.account.phone_number:
                customer["mobile"] = self.account.phone_number

        products = []

        # iterates over the complete set of order lines to set their
        # values in the product sequence structure for Seeplus
        for line in self.lines:
            products.append(
                dict(
                    product=line.merchandise.product_id,
                    qty=int(line.quantity),
                    comment=line.description or "-",
                )
            )

        order_payload = dict(
            origin=origin,
            code=self.reference,
            orderDate=datetime.datetime.utcfromtimestamp(self.created).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            customer=customer,
            products=products,
            fulfilment=dict(
                location=fulfilment,
                expectedAt=datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
            deliveryPickup=dict(
                location=delivery,
                scheduledAt=datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
            comment=self.description or "-",
        )

        # imports the order into the Seeplus infrastructure and obtains
        # the Seeplus version of the order for reference, in case Seeplus
        # rejects the order the reason it gives is added to the error so
        # that the problem is visible to whoever runs the import
        try:
            order = api.create_order(order_payload)
        except appier.HTTPError as exception:
            reason = appier.legacy.u(
                exception.read(), encoding="utf-8", errors="replace", force=True
            )
            reason = (reason or "").strip()[:1000] or str(exception)
            raise appier.OperationalError(
                message="Seeplus rejected the order: %s" % reason
            )

        # captures the timestamp value that is going to be used in the update
        # operation of the Seeplus system
        status_timestamp = time.time()

        # sets the initial Seeplus updates sequence with the initial
        # status update operation, this will be used as a log
        seeplus_updates = [dict(status=order["status"], timestamp=status_timestamp)]

        # updates the complete set of metadata related with the Seeplus
        # import operation so that the order is properly "marked" and
        # the linking can be properly "explorer"
        self.meta.update(
            seeplus_id=order["id"],
            seeplus_status=order["status"],
            seeplus_timestamp=status_timestamp,
            seeplus_update=status_timestamp,
            seeplus_updates=seeplus_updates,
        )
        self.save()

    @appier.link(name="Report")
    def report_url(self, absolute=False):
        return appier.get_app().url_for(
            "order_api.report", id=self.id, absolute=absolute
        )

    @appier.link(name="Export Lines CSV")
    def lines_csv_url(self, absolute=False):
        return appier.get_app().url_for(
            "order_api.lines_csv", key=self.key, absolute=absolute
        )

    @appier.view(name="Lines")
    def lines_v(self, *args, **kwargs):
        return appier.lazy_dict(
            model=self.lines._target,
            kwargs=kwargs,
            entities=appier.lazy(lambda: self.lines.find(*args, **kwargs)),
            page=appier.lazy(lambda: self.lines.paginate(*args, **kwargs)),
            names=[
                "id",
                "product.product_id",
                "product",
                "size_s",
                "quantity",
                "total",
                "currency",
            ],
        )

    @appier.view(
        name="Lines Currency", parameters=(("Currency", "currency", str, "EUR"),)
    )
    def lines_currency_v(self, currency, *args, **kwargs):
        kwargs.update(currency=currency)
        return appier.lazy_dict(
            model=self.lines._target,
            kwargs=kwargs,
            entities=appier.lazy(lambda: self.lines.find(*args, **kwargs)),
            page=appier.lazy(lambda: self.lines.paginate(*args, **kwargs)),
            names=["id", "product", "quantity", "total", "currency"],
        )

    @property
    def payable(self):
        return self.total

    @property
    def shipping_country(self):
        has_shipping = hasattr(self, "shipping_address")
        if not has_shipping:
            return None
        if not self.shipping_address:
            return None
        return self.shipping_address.country

    @property
    def shipping_currency(self):
        currency = appier.conf("BUDY_CURRENCY", None)
        if currency:
            return currency
        if not self.shipping_country:
            return None
        shipping_country = country.Country.get_by_code(self.shipping_country)
        return shipping_country.currency_code

    @property
    def payment_currency(self):
        currency = appier.conf("BUDY_CURRENCY", None)
        if currency:
            return currency
        has_store_currency = self.store and self.store.currency_code
        if has_store_currency:
            return self.store.currency_code
        return self.shipping_currency

    def _notify_created_s(self):
        # notifies the creation of the order (only once), a failure in it (eg:
        # a badly configured event) not keeping the event of the payment of the
        # order, sent right after it, from being notified
        try:
            self.notify_once_s(name="order.created")
        except Exception as exception:
            self.logger.warning(
                "Problem notifying creation of order %s - %s ..."
                % (self.reference, exception)
            )

    def _pay(self, payment_data, payment_function=None, strict=True):
        cls = self.__class__
        if self.payable == 0.0:
            return True
        methods = cls._pmethods()
        type = payment_data.get("type", None)
        method = methods.get(type, type)
        if not method:
            raise appier.SecurityError(message="No payment method defined")
        has_function = bool(payment_function) or hasattr(self, "_pay_" + method)
        if not has_function and not strict:
            return
        if not has_function:
            raise appier.SecurityError(message="Invalid payment method")
        if self.payment_data and strict:
            raise appier.SecurityError(message="Payment data has already been issued")
        function = payment_function or getattr(self, "_pay_" + method)
        return function(payment_data)

    def _pay_stripe(self, payment_data):
        cls = self.__class__
        api = cls._get_api_stripe()

        stripe_legacy = appier.conf("BUDY_STRIPE_LEGACY", False, cast=bool)
        three_d_enable = appier.conf("BUDY_3D_SECURE", False, cast=bool)
        three_d_ensure = appier.conf("BUDY_3D_ENSURE", False, cast=bool)

        type = payment_data["type"]
        number = payment_data["card_number"]
        exp_month = int(payment_data["expiration_month"])
        exp_year = int(payment_data["expiration_year"])
        cvc = payment_data.get("security_code", None)
        name = payment_data.get("card_name", None)
        return_url = payment_data.get("return_url", None)
        return_url = payment_data.get("stripe_return_url", return_url)
        if number:
            number = number.replace(" ", "")
        if cvc:
            cvc = cvc.replace(" ", "")
        if name:
            name = name.strip()

        token = api.create_token(
            exp_month,
            exp_year,
            number,
            cvc=cvc,
            name=name,
            address_country=self.shipping_address.country,
            address_city=self.shipping_address.city,
            address_zip=self.shipping_address.postal_code,
            address_line1=self.shipping_address.address,
            address_line2=self.shipping_address.address_extra,
        )

        token_id = token["id"]
        card = token.get("card", {})
        three_d_secure = card.get("three_d_secure", {})
        secure_supported = three_d_secure.get("supported", None)

        use_secure = three_d_enable
        use_secure &= secure_supported in ("required", "optional")

        if use_secure:
            if stripe_legacy:
                secure = api.create_3d_secure(
                    int(self.payable * 100), self.currency, return_url, token_id
                )
                redirect = secure.get("redirect_url", None)
            else:
                source = api.create_card_source(
                    exp_month,
                    exp_year,
                    number,
                    cvc=cvc,
                    name=name,
                    address_country=self.shipping_address.country,
                    address_city=self.shipping_address.city,
                    address_zip=self.shipping_address.postal_code,
                    address_line1=self.shipping_address.address,
                    address_line2=self.shipping_address.address_extra,
                )
                source = api.create_3d_secure_source(
                    int(self.payable * 100),
                    self.currency,
                    return_url,
                    card=source["id"],
                )
                redirect = source.get("redirect", {})
                redirect_u = redirect.get("url", None)
                redirect_s = redirect.get("status", "pending")
                redirect = None if redirect_s == "failed" else redirect_u

            redirect_valid = True if redirect else False
            use_secure &= redirect_valid

        if use_secure:
            if stripe_legacy:
                redirect_url = appier.get_app().url_for(
                    "stripe.redirect", redirect_url=redirect, absolute=True
                )
            else:
                redirect_url = redirect

            self.payment_data = dict(
                engine="stripe",
                type=type,
                number="*" * 12 + number[-4:],
                exp_month=exp_month,
                exp_year=exp_year,
                token=token_id,
                redirect=redirect,
                redirect_url=redirect_url,
                secure=True,
            )

            return redirect_url
        else:
            if three_d_ensure:
                raise appier.SecurityError(
                    message="No 3-D Secure enabled for provided card"
                )

            api.create_charge(
                int(self.payable * 100),
                self.currency,
                exp_month,
                exp_year,
                number,
                cvc=cvc,
                name=name,
                description=self.reference,
                address_country=self.shipping_address.country,
                address_city=self.shipping_address.city,
                address_zip=self.shipping_address.postal_code,
                address_line1=self.shipping_address.address,
                address_line2=self.shipping_address.address_extra,
                metadata=dict(
                    order=self.reference,
                    email=self.email,
                    ip_address=self.ip_address,
                    ip_country=self.ip_country,
                    first_name=self.shipping_address.first_name,
                    last_name=self.shipping_address.last_name,
                ),
            )

            self.payment_data = dict(
                engine="stripe",
                type=type,
                number="*" * 12 + number[-4:],
                exp_month=exp_month,
                exp_year=exp_year,
                token=token_id,
                secure=False,
            )

            return True

    def _pay_easypay(self, payment_data, warning_d=None, cancel_d=None):
        cls = self.__class__
        if warning_d == None:
            warning_d = appier.conf("BUDY_MB_WARNING", cast=float, default=172800)
        if cancel_d == None:
            cancel_d = appier.conf("BUDY_MB_CANCEL", cast=float, default=259200)
        api = cls._get_api_easypay()
        type = payment_data["type"]
        mb = api.generate_mb(
            self.payable,
            key=self.key,
            warning=int(time.time() + warning_d) if warning_d else None,
            cancel=int(time.time() + cancel_d) if cancel_d else None,
        )
        entity = mb["entity"]
        reference = mb["reference"]
        cin = mb["cin"]
        identifier = mb["identifier"]
        warning = mb["warning"]
        cancel = mb["cancel"]
        self.payment_data = dict(
            engine="easypay",
            type=type,
            entity=entity,
            reference=reference,
            cin=cin,
            identifier=identifier,
            warning=warning,
            cancel=cancel,
        )
        return False

    def _pay_easypay_v2(self, payment_data, warning_d=None, cancel_d=None):
        cls = self.__class__
        api = cls._get_api_easypay_v2()
        type = payment_data["type"]
        phone = payment_data.get("phone", None)
        method = EASYPAY_METHODS_MAP[type]
        if warning_d == None:
            if type == "multibanco":
                warning_d = appier.conf("BUDY_MB_WARNING", cast=float, default=172800)
        if cancel_d == None:
            if type == "multibanco":
                cancel_d = appier.conf("BUDY_MB_CANCEL", cast=float, default=259200)
            else:
                cancel_d = 300
        payment_entity = appier.conf("BUDY_PAYMENT_ENTITY", None)
        payment_description = (
            "%s - %s" % (payment_entity, self.reference)
            if payment_entity
            else self.reference
        )
        payment = api.generate_payment(
            self.payable,
            method=method,
            key=self.key,
            type="sale" if type == "mbway" else None,
            capture=dict(
                descriptive=payment_description, transaction_key=payment_description
            ),
            customer=(
                dict(
                    name=self.shipping_address.full_name,
                    email=self.email,
                    phone=phone,
                    phone_indicative=(
                        phone.split(" ", 1)[0] if phone.startswith("+") else "+351"
                    ),
                )
                if phone
                else None
            ),
            warning=int(time.time() + warning_d) if warning_d else None,
            cancel=int(time.time() + cancel_d) if cancel_d else None,
        )
        if type == "multibanco":
            entity = payment["entity"]
            reference = payment["reference"]
            identifier = payment["identifier"]
            warning = payment["warning"]
            cancel = payment["cancel"]
            capture = payment.get("capture", None)
            customer = payment.get("customer", None)
            self.payment_data = dict(
                engine="easypay_v2",
                type=type,
                entity=entity,
                reference=reference,
                identifier=identifier,
                capture=capture,
                customer=customer,
                warning=warning,
                cancel=cancel,
            )
        elif type == "mbway":
            identifier = payment["identifier"]
            warning = payment["warning"]
            cancel = payment["cancel"]
            customer = payment.get("customer", None)
            self.payment_data = dict(
                engine="easypay_v2",
                type=type,
                identifier=identifier,
                customer=customer,
                warning=warning,
                cancel=cancel,
            )
        return False

    def _pay_paypal(self, payment_data):
        cls = self.__class__
        api = cls._get_api_paypal()
        return_url = payment_data.get("return_url", None)
        return_url = payment_data.get("paypal_return_url", return_url)
        cancel_url = payment_data.get("cancel_url", None)
        cancel_url = payment_data.get("paypal_cancel_url", cancel_url)
        paypal_order = self.get_paypal(return_url=return_url, cancel_url=cancel_url)
        payment = api.create_payment(**paypal_order)
        payment_id = payment["id"]
        approval_url = api.get_url(payment["links"], "approval_url")
        self.payment_data = dict(
            engine="paypal",
            type="paypal",
            payment_id=payment_id,
            approval_url=approval_url,
        )
        return approval_url

    def _pay_stripe_sca(self, payment_data):
        """
        Starts the payment process for the current order using the
        Stripe SCA (Strong Customer Authentication), this is a 3D Secure
        payment method that is used to verify the identity of the customer
        and ensure that the payment is secure.

        The payment process is as follows:
        1. The customer is redirected to the Stripe SCA payment page
        (may be a page in host system with an iFrame).
        2. The customer enters their payment details and confirms the
        payment in payment page.
        3. The customer is redirected back to the return URL with the
        payment result.

        :type payment_data: dict
        :param payment_data: The payment data received that is going to be used
        to control the payment process.
        :rtype: String
        :return: The payment (secret) URL for the Stripe SCA payment page, the front-end
        should redirect the customer to this URL so that the payment can be completed. This
        URL can be used independently to capture the payment data.
        """

        cls = self.__class__
        api = cls._get_api_stripe()
        pay_url = payment_data.get("pay_url", None)
        pay_url = payment_data.get("stripe_sca_pay_url", pay_url)
        return_url = payment_data.get("return_url", None)
        return_url = payment_data.get("stripe_sca_return_url", return_url)
        intent = api.create_intent(
            int(self.payable * 100),
            self.currency,
            description=self.reference,
            metadata=dict(
                order=self.reference,
                email=self.email,
                ip_address=self.ip_address,
                ip_country=self.ip_country,
                first_name=self.shipping_address.first_name,
                last_name=self.shipping_address.last_name,
            ),
        )
        identifier = intent["id"]
        secret = intent["client_secret"]
        query = "secret=%s&return_url=%s" % (
            appier.quote(secret),
            appier.quote(return_url),
        )
        pay_secret_url = pay_url + ("&" if "?" in pay_url else "?") + query
        self.payment_data = dict(
            engine="stripe_sca",
            type="stripe_sca",
            identifier=identifier,
            secret=secret,
            pay_url=pay_url,
            return_url=return_url,
            pay_secret_url=pay_secret_url,
        )
        return pay_secret_url

    def _pay_stripe_klarna(self, payment_data):
        cls = self.__class__
        api = cls._get_api_stripe()
        pay_url = payment_data.get("pay_url", None)
        pay_url = payment_data.get("stripe_klarna_pay_url", pay_url)
        return_url = payment_data.get("return_url", None)
        return_url = payment_data.get("stripe_klarna_return_url", return_url)
        intent = api.create_intent(
            int(self.payable * 100),
            self.currency,
            description=self.reference,
            payment_method_types=["klarna"],
            payment_method_options=dict(klarna=dict(preferred_locale="en-GB")),
            metadata=dict(
                order=self.reference,
                email=self.email,
                ip_address=self.ip_address,
                ip_country=self.ip_country,
                first_name=self.shipping_address.first_name,
                last_name=self.shipping_address.last_name,
            ),
        )
        identifier = intent["id"]
        secret = intent["client_secret"]
        query = "secret=%s&return_url=%s" % (
            appier.quote(secret),
            appier.quote(return_url),
        )
        pay_secret_url = pay_url + ("&" if "?" in pay_url else "?") + query
        self.payment_data = dict(
            engine="stripe_klarna",
            type="stripe_klarna",
            identifier=identifier,
            secret=secret,
            pay_url=pay_url,
            return_url=return_url,
            pay_secret_url=pay_secret_url,
        )
        return pay_secret_url

    def _end_pay(self, payment_data, payment_function=None, strict=False):
        cls = self.__class__
        if self.payable == 0.0:
            return
        methods = cls._pmethods()
        type = payment_data.get("engine", None)
        type = payment_data.get("type", type)
        method = methods.get(type, type)
        if not method:
            raise appier.SecurityError(message="No payment method defined")
        has_function = payment_function or hasattr(self, "_end_pay_" + method)
        if not has_function and not strict:
            return
        if not has_function:
            raise appier.SecurityError(message="Invalid payment method")
        function = payment_function or getattr(self, "_end_pay_" + method)
        return function(payment_data)

    def _end_pay_stripe(self, payment_data):
        cls = self.__class__

        # retrieves the reference to the Stripe API client
        # to be used for remote operations
        api = cls._get_api_stripe()

        # retrieves the payment data values that are going to be
        # used to complete the Stripe payment work-flow
        secure = payment_data.get("secure", False)
        token_return = payment_data.get("token_return", None)

        # in case the current payment stream is not the (3D) secure
        # one then returns immediately
        if not secure:
            return

        # tries to obtain the source associated with the return
        # so that the proper course of action may be taken
        source = api.get_source(token_return)
        status = source.get("status", "success")

        # in case the current status of the source is failed then
        # the cancel operation is run instead to cancel the current
        # order and a security exception is raised for the failure
        if status == "failed":
            self.cancel_s(notify=True)
            raise appier.SecurityError(message="Security verification failed")

        # (otherwise) runs the charging operation using the token
        # for the source as the source is considered to be valid
        api.create_charge_token(
            int(self.payable * 100),
            self.currency,
            token_return,
            description=self.reference,
            metadata=dict(
                order=self.reference,
                email=self.email,
                ip_address=self.ip_address,
                ip_country=self.ip_country,
                first_name=self.shipping_address.first_name,
                last_name=self.shipping_address.last_name,
            ),
        )

        # returns a valid value to the caller method indicating that
        # the end pay operation has been completed with success
        return True

    def _end_pay_paypal(self, payment_data):
        cls = self.__class__
        api = cls._get_api_paypal()
        payment_id = payment_data["payment_id"]
        payer_id = payment_data["payer_id"]
        api.execute_payment(payment_id, payer_id)
        return True

    def _end_pay_stripe_sca(self, payment_data):
        """
        Ends the payment process for the current order using the
        Stripe SCA (Strong Customer Authentication) payment method.

        This is the part of the process that should be called upon
        URL redirection from Stripe (return URL callback).

        :type payment_data: dict
        :param payment_data: The payment data received (including the Stripe redirect
        URL data), should be a dictionary with structured payment related data.
        :rtype: bool
        :return: True if the payment was successfully processed, False otherwise.
        """

        cls = self.__class__
        api = cls._get_api_stripe()
        identifier = payment_data["identifier"]
        token = payment_data.get("token", None)
        if token:
            api.create_charge_token(
                int(self.payable * 100),
                self.currency,
                token,
                description=self.reference,
                metadata=dict(
                    order=self.reference,
                    email=self.email,
                    ip_address=self.ip_address,
                    ip_country=self.ip_country,
                    first_name=self.shipping_address.first_name,
                    last_name=self.shipping_address.last_name,
                ),
            )
        else:
            charges = api.list_charges(payment_intent=identifier, limit=1)
            items = charges.get("data", [])
            appier.verify(items, message="No valid charge found")
            charge = items[0]
            appier.verify(
                charge.get("status", "succeeded"), message="Charge was not successful"
            )
            appier.verify(
                charge.get("captured", False), message="Charge was not captured"
            )
        return True

    def _end_pay_stripe_klarna(self, payment_data):
        cls = self.__class__
        api = cls._get_api_stripe()
        identifier = payment_data["identifier"]
        charges = api.list_charges(payment_intent=identifier, limit=1)
        items = charges.get("data", [])
        appier.verify(items, message="No valid charge found")
        charge = items[0]
        appier.verify(
            charge.get("status", "succeeded"), message="Charge was not successful"
        )
        appier.verify(charge.get("captured", False), message="Charge was not captured")
        return True

    def _cancel(self, cancel_data, cancel_function=None, strict=False):
        cls = self.__class__
        if self.payable == 0.0:
            return
        methods = cls._pmethods()
        type = cancel_data.get("engine", None)
        type = cancel_data.get("type", type)
        method = methods.get(type, type)
        if not method:
            return
        has_function = cancel_function or hasattr(self, "_cancel_" + method)
        if not has_function and not strict:
            return
        function = cancel_function or getattr(self, "_cancel_" + method)
        return function(cancel_data)

    def _build_notes(self, split="|", separator="="):
        # creates the list of notes that are going to be representing
        # the current order in a text fashion, this should include the gift
        # slip option of the order, the notes left by the buyer and the
        # product attributes for every single order line
        notes_l = []
        notes_l.append("Budy order - %s" % self.reference)
        if self.gift_slip:
            notes_l.append("Gift slip")
        if self.notes and self.notes.strip():
            notes_l.append("Notes - %s" % self.notes.strip())
        for line in self.lines:
            if not line.product:
                continue
            if not line.attributes:
                continue
            try:
                attributes = json.loads(line.attributes)
            except ValueError:
                continue
            except TypeError:
                continue
            if not isinstance(attributes, dict):
                continue
            attributes_l = appier.legacy.items(attributes)
            attributes_l.sort()
            for key, value in attributes_l:
                notes_l.append(
                    "Order line - %s %s %s %s %s"
                    % (
                        line.product.product_id or line.product.short_description,
                        split,
                        key,
                        separator,
                        str(value),
                    )
                )
        notes = "\n".join(notes_l)
        return notes

    def _import_omni(
        self,
        invoice=False,
        strict=True,
        sync_prices=True,
        use_discount=True,
        threshold=None,
        read_threshold=True,
    ):
        api = self.owner.get_omni_api()
        appier.verify(self.paid, message="Order is not yet paid")

        # verifies if the current order is already "marked" with the
        # Omni import timestamp, if that's the case and the strict mode
        # is enabled then an operation error is raised
        omni_timestamp = self.meta.get("omni_timestamp", None)
        if strict and omni_timestamp:
            raise appier.OperationalError(message="Order already imported in Omni")

        # verifies that the current order is "invoiceable" before the sale
        # is created in Omni, so that a refused order leaves no sale behind
        # (that would be refused as a duplicate by any later import)
        if invoice and strict:
            self.verify_invoiced()

        # resumes an import whose sale was already created in Omni (and
        # linked to the order) but that didn't finish (eg: as Omni failed to
        # issue its document), finishing it on that sale instead of failing
        # as a duplicate, otherwise creates the sale of the order in Omni
        sale_id = self.meta.get("omni_sale", None)
        if sale_id and not omni_timestamp:
            sale = api.get_sale(sale_id)
        else:
            sale = self._create_omni_sale(
                api, strict=strict, sync_prices=sync_prices, use_discount=use_discount
            )

        # in case an invoice was requested then a proper fiscal document
        # must be generated for the target sale
        if invoice:
            # reads the invoice threshold of Omni (as its POS issues the
            # invoice above it) in case none was provided, so that an import
            # by hand issues the same document as the automatic one
            if read_threshold and threshold == None:
                threshold = self.__class__.get_omni_threshold(api)

            # issues the invoice in case the total of the sale is above the
            # invoice threshold of Omni (as its POS does) and the money sale
            # slip otherwise (always with no threshold), unless the sale has
            # a document already (a resumed import that issued it), this is
            # an expensive server-to-server operation
            documents = (sale.get("invoice", None), sale.get("money_sale_slip", None))
            if not any(documents):
                total = sale.get("price_vat", None)
                total = self.payable if total == None else total
                metadata = dict(notes=self._build_notes())
                if not threshold == None and total > threshold:
                    api.issue_invoice_sale(sale["object_id"], metadata=metadata)
                else:
                    api.issue_money_sale_slip_sale(sale["object_id"], metadata=metadata)

        # updates the complete set of metadata related with the Omni
        # import operation so that the order is properly "marked" and
        # the linking can be properly "explorer", "marking" the order as
        # invoiced (avoiding any duplicated invoicing operations) and no
        # longer waiting to be imported (eg: imported by hand), with a
        # targeted update so that no change made to the order while it
        # was being imported is overwritten (eg: by an admin)
        meta = dict(self.meta)
        meta.update(
            omni_timestamp=time.time(),
            omni_sale=sale["object_id"],
            omni_sale_identifier=sale["identifier"],
            omni_url=api.base_url + "omni_sam/sales/%s" % sale["object_id"],
        )
        values = dict(meta=meta, omni_pending=False)
        if invoice:
            values["status"] = "invoiced"
        self._set_fields(**values)

    def _create_omni_sale(self, api, strict=True, sync_prices=True, use_discount=True):
        # retrieves via configuration the store from which the
        # sale is going to be performed (affects inventory)
        store_id = appier.conf("OMNI_BOT_STORE", None, cast=int)

        # gather using configuration the object ID of the services
        # that represents the presence of the shipping and gift wrap
        shipping_id = appier.conf("OMNI_BOT_SHIPPING", None, cast=int)
        gift_wrap_id = appier.conf("OMNI_BOT_GIFT_WRAP", None, cast=int)

        # builds the "unique" description of the order from which
        # a duplicates are going to be avoided by explicit checking
        description = "budy:order:%s" % self.reference
        orders = api.list_sales(
            number_records=1, **{"filters[]": ["description:equals:%s" % description]}
        )
        if strict and orders:
            raise appier.OperationalError(
                message="Duplicated order '%s' in Omni" % description
            )

        # tries to obtain at least one of the customers that match
        # the email associated with the order in Omni's data source
        # in case a match then this customer is going to be used as
        # the owner of the sale otherwise a fallback must be performed
        customers = (
            api.list_customers(
                number_records=1,
                **{
                    "filters[]": [
                        "primary_contact_information.email:equals:%s" % self.email
                    ]
                }
            )
            if self.email
            else []
        )

        if customers:
            # "gathers" the first customer of the sequence as the
            # existing customer so that it's contents can be explored
            existing = customers[0]

            # must edit the existing customer information to update
            # its VAT number with the new one, this way a possible
            # invoice for the new sale will be "printed" with the
            # expected new VAT number
            if (
                self.billing_address.vat_number
                and not existing["tax_number"] == self.billing_address.vat_number
            ):
                api.update_person(
                    existing["object_id"],
                    dict(
                        customer_person=dict(tax_number=self.billing_address.vat_number)
                    ),
                )

            # sets the customer as an existing one by referencing its
            # object ID and marking parameters as existing
            customer = dict(
                object_id=existing["object_id"], _parameters=dict(type="existing")
            )
        elif self.account and self.billing_address and self.email:
            # determines if the account name was auto generated, probably
            # due to a social login driven account creation workflow and
            # for those situations the naming coming from the billing address
            # is going to be used instead of the typical name in the account
            auto_generated = self.account.first_name == self.email
            if auto_generated:
                name = self.billing_address.first_name
                surname = self.billing_address.last_name
            else:
                name = self.account.first_name
                surname = self.account.last_name

            # creates the customer structure, populating most of the fields
            # from the appropriate data sources related with the order and
            # the associated account information
            customer = dict(
                name=name,
                surname=surname,
                gender=GENDERS_MAP.get(self.account.gender, None),
                birth_date=self.account.birth_date,
                primary_contact_information=dict(
                    phone_number=self.billing_address.phone_number, email=self.email
                ),
                primary_address=dict(
                    street_name=self.billing_address.address,
                    zip_code=self.billing_address.postal_code,
                    zip_code_name=self.billing_address.city,
                    country=COUNTRIES_MAP.get(self.billing_address.country, None),
                ),
                tax_number=self.billing_address.vat_number,
                observations="created by Budy",
                _parameters=dict(type="new"),
            )
        else:
            customer = dict(_parameters=dict(type="anonymous"))

        # allocates space for both the list that will contain the
        # complete set of sales lines and to the map that will associate
        # the object ID of the merchandise and the associated line,
        # using this map it's possible to merge multiple lines
        sale_lines = []
        sale_lines_m = dict()

        # constructs the complete set of sale lines for the
        # Omni sale taking into consideration to object ID
        # of the stored product (assumes Omni imported product)
        for line in self.lines:
            # makes sure that the object ID is present in the merchandise
            # if there's no ID then that's a sign of an Omni import related
            # issue and an exception should be raised
            appier.verify(
                "object_id" in line.merchandise.meta,
                message="Product was not imported from Omni, no object ID",
            )

            # obtains the object ID of the product that identifies
            # the current line, it's important to keep in mind that
            # Omni does not allow multiple sale lines for the same
            # merchandise object ID
            line_object_id = line.merchandise.meta["object_id"]

            # checks if a sale line for the same merchandise has already
            # been created and if that's the case takes action (merge)
            if line_object_id in sale_lines_m:
                # re-uses the already existing sale line updating its
                # quantity and merging the meta attributes
                sale_line = sale_lines_m[line_object_id]
                sale_line["quantity"] += line.quantity
                if line.attributes:
                    metadata = sale_line.get("metadata", {})
                    try:
                        attributes = json.loads(line.attributes)
                    except ValueError:
                        attributes = dict()
                    except TypeError:
                        attributes = dict()

                    def merger(first, second, separator=" | "):
                        if appier.legacy.is_string(first) and appier.legacy.is_string(
                            second
                        ):
                            return "%s%s%s" % (first, separator, second)
                        return second

                    sale_line["metadata"] = appier.dict_merge(
                        metadata, attributes, recursive=True, callback=merger
                    )
            else:
                # creates the standard sale line structure for the sale line using
                # merchandise object ID (from Omni) and the associated quantity
                sale_line = dict(
                    merchandise=dict(object_id=line_object_id), quantity=line.quantity
                )
                if line.attributes:
                    try:
                        attributes = json.loads(line.attributes)
                    except ValueError:
                        attributes = dict()
                    except TypeError:
                        attributes = dict()
                    sale_line["metadata"] = attributes
                sale_lines.append(sale_line)
                sale_lines_m[line_object_id] = sale_line

            # in case the sync prices flag is set then the price
            # value of the sale line must be cross-checked against
            # the Omni price to see if it's properly synced, in case
            # it's not then a price update operation must be performed
            # in Omni to update it accordingly allowing a proper sale
            # to be performed latter at Omni
            if sync_prices:
                store_merchandise = api.list_store_merchandise(
                    store_id,
                    **{
                        "filters[]": [
                            "object_id:equals:%d" % line.merchandise.meta["object_id"]
                        ]
                    }
                )

                appier.verify(
                    len(store_merchandise) > 0,
                    message="Inventory line not found in Omni",
                )
                store_merchandise = store_merchandise[0]

                appier.verify(
                    line.price <= store_merchandise["retail_price"],
                    message="Trying to sell item at higher value",
                )

                # verifies if the price for which we're trying to sell the
                # product is different than the one store in Omni, and if
                # that's the case takes measures to make it compatible
                is_different = not store_merchandise["retail_price"] == line.price
                if is_different:
                    # in case the discount based approach is used then the sale
                    # line is changed to reflect the delta between the price stored
                    # in Omni and the price for which we're trying to sell the product
                    if use_discount:
                        sale_line["unit_discount_vat"] = (
                            store_merchandise["retail_price"] - line.price
                        )

                    # otherwise other strategy is used where the price of the product
                    # is effectively changed for the store in question (e-commerce store)
                    else:
                        api.prices_merchandise(
                            [
                                dict(
                                    object_id=line.merchandise.meta["object_id"],
                                    retail_price=line.price,
                                    functional_units=[store_id],
                                )
                            ]
                        )

        if self.shipping_cost > 0.0 and shipping_id:
            sale_line = dict(merchandise=dict(object_id=shipping_id), quantity=1)
            sale_lines.append(sale_line)

        if self.gift_wrap and gift_wrap_id:
            sale_line = dict(merchandise=dict(object_id=gift_wrap_id), quantity=1)
            sale_lines.append(sale_line)

        primary_payment = dict(
            payment_lines=[
                dict(
                    payment_method=dict(_class="CardPayment"),
                    amount=dict(value=self.payable),
                )
            ]
        )
        transaction = dict(
            description=description,
            sale_lines=sale_lines,
            primary_payment=primary_payment,
        )
        if store_id:
            transaction["owner"] = dict(object_id=store_id)
        if self.discount:
            transaction["discount_vat"] = self.discount
            transaction["global_discount_vat"] = self.discount

        payload = dict(transaction=transaction, customer=customer)

        try:
            sale = api.create_sale(payload)
        except Exception as exception:
            if hasattr(exception, "error"):
                self.logger.warn(str(exception.error._data))
            raise

        # links the order to the sale right after its creation in Omni, so
        # that an import failing afterwards (eg: as Omni fails to issue its
        # document) is resumed on this sale instead of creating another one
        meta = dict(self.meta)
        meta.update(
            omni_sale=sale["object_id"],
            omni_sale_identifier=sale["identifier"],
            omni_url=api.base_url + "omni_sam/sales/%s" % sale["object_id"],
        )
        self._set_fields(meta=meta)

        return sale

    def _lock_omni(self):
        """
        Locks the order for an import into Omni, refusing the lock while
        another import holds it, unless that lock is stale (older than the
        timeout, eg: as the process that held it was killed).
        """

        self._lock_field(
            "omni_lock",
            OMNI_TIMEOUT,
            message="Order already being imported into Omni",
        )

    def _unlock_omni(self):
        self._unlock_field("omni_lock")
