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

import os
import re
import hmac
import time
import base64
import random
import datetime
import unicodedata

import appier
import appier_extras

from . import base
from . import store

WINDOW_DAYS = 10.0
""" The default number of days a pickup waits to be collected
at the store, once ready, before it expires (at the end of the
last one of them) """

REMINDER_DAYS = [3.0, 8.0]
""" The default number of days after which the reminders
of a ready pickup are sent, a regular reminder and then
the last call, before the pickup expires """

REMINDER_NAMES = ["pickup.reminder", "pickup.last_call"]
""" The names of the notifications of the reminders of a
ready pickup, by the order in which they're sent """

SMS_HANDLERS = ("nexmo",)
""" The handlers of the events that send an SMS, used only with
a customer that has a phone number to receive it """

MOBILE_REGEX = re.compile(r"^\+(3519\d{8}|(?!351)[1-9]\d{7,14})$")
""" The regular expression that matches the phone numbers (in their
international form) to which an SMS is sent, only the mobile ones for
the numbers of Portugal, capturing their digits """

QR_CODE_REGEX = re.compile(
    r"^A:[^*]*\*B:[^*]*\*C:[^*]*\*D:[^*]*\*E:[^*]*\*F:[^*]*\*G:[^*]*\*H:([^*]+)"
)
""" The regular expression that matches the QR codes printed in the
documents according to the AT rules (eg: the transport slip of an Omni
transfer), capturing the ATCUD of the document (its H field) """

CANCELED_STATUSES = ("canceled", "returned")
""" The statuses of an order that is no longer to be fulfilled,
whose pickup is then never made ready nor handed over """

DELIVERED_STATUSES = ("received", "completed")
""" The statuses of an order whose items are already with the
customer, whose pickup is then never made ready nor closed """

TAG_ITEMS = 12
""" The number of items listed in the tag of a pickup (in its two
columns of six), the last one giving way to the count of the items
left out when there are more """

TAG_MODULES = dict(order=26, item=20)
""" The largest number of modules of a side of the Data Matrix codes
that fit in the tag of a pickup, the one of its order and the ones of
its items, the larger ones (of longer codes) being left out """

LOGO_TIMEOUT = 10
""" The time (in seconds) waited for the logo of the tags, that are
printed without it when it takes longer to be retrieved """

TAG_IMAGES = (
    "arrow",
    "budy",
    "date",
    "dry",
    "fragile",
    "rule",
    "store",
    "up",
    "valuable",
)
""" The images of the tag of a pickup (the static ones), as the PNG
images of its XMPL document, the HTML page using their SVG ones """


class Pickup(base.BudyBase):
    """
    Represents the pickup of a paid order at a store, run by
    budy, from the sourcing of its items (in the store itself
    or in another shop that sends them, through an Omni transfer
    when the pickups transfer their stock) to their hand-over to
    the customer, with a pickup code.
    """

    STATUS_S = dict(
        to_source="to_source",
        to_dispatch="to_dispatch",
        in_transit="in_transit",
        at_store="at_store",
        reserved="reserved",
        ready="ready",
        collected="collected",
        expired="expired",
        canceled="canceled",
    )

    STATUS_C = dict(
        to_source="red",
        to_dispatch="orange",
        in_transit="blue",
        at_store="purple",
        reserved="purple",
        ready="orange",
        collected="green",
        expired="red",
        canceled="red",
    )

    MODE_S = dict(transfer="transfer", reserve="reserve")

    STAGES = (
        ("to_source", ("to_source",)),
        ("to_dispatch", ("to_dispatch",)),
        ("in_transit", ("in_transit",)),
        ("to_prepare", ("at_store", "reserved")),
        ("ready", ("ready",)),
        ("collected", ("collected",)),
        ("closed", ("expired", "canceled")),
    )
    """ The stages of the pickups, by the order of their flow, each
    with the statuses of the pickups in it, as worked by the stores
    (eg: the pickups at the store and the ones reserved in it are
    both to be prepared by the store) """

    ACTIVE_STAGES = ("to_source", "to_dispatch", "in_transit", "to_prepare", "ready")
    """ The stages of the pickups that still need work, from their
    sourcing to their hand-over to the customer """

    status = appier.field(
        initial="to_source",
        index=True,
        safe=True,
        meta="enum",
        enum=STATUS_S,
        colors=STATUS_C,
    )

    mode = appier.field(
        index=True,
        safe=True,
        meta="enum",
        enum=MODE_S,
        observations="""How the items reach the pickup store, either
        reserved in the store itself (that holds every item) or sent
        from the source store (through an Omni transfer when the
        pickups transfer their stock)""",
    )

    code = appier.field(
        safe=True,
        private=True,
        meta="secret",
        observations="""The 6 digit code that the customer gives at
        the store to collect the order, checked at the hand-over""",
    )

    deadline = appier.field(
        type=int,
        index=True,
        safe=True,
        meta="datetime",
        observations="""The time until which the ready pickup waits
        to be collected at the store, before it expires""",
    )

    dispatch_date = appier.field(type=int, index=True, safe=True, meta="datetime")

    receive_date = appier.field(type=int, index=True, safe=True, meta="datetime")

    ready_date = appier.field(type=int, index=True, safe=True, meta="datetime")

    collect_date = appier.field(type=int, index=True, safe=True, meta="datetime")

    transfer_id = appier.field(
        type=int,
        index="hashed",
        safe=True,
        description="Transfer ID",
        observations="""The object ID of the Omni transfer that sends
        the items from the source store to the pickup store""",
    )

    transfer_code = appier.field(
        index="hashed",
        safe=True,
        observations="""The identifier of the Omni transfer (eg:
        TRFLJNO00353), printed (as text) in the tag of the pickup, that
        finds it when typed by hand at the pickup store""",
    )

    transport_slip = appier.field(
        index="hashed",
        safe=True,
        observations="""The identifier of the transport slip that Omni
        issues for the transfer (eg: TRSLJNO00353), that travels with
        the parcel""",
    )

    transport_slip_id = appier.field(
        type=int,
        index="hashed",
        safe=True,
        description="Transport Slip ID",
        observations="""The object ID of the transport slip that Omni
        issues for the transfer, whose QR code (as required by AT) is
        printed in the tag of the pickup""",
    )

    transport_slip_qr = appier.field(
        type=dict,
        safe=True,
        description="Transport Slip QR",
        observations="""The QR code of the transport slip, read once from
        the image that Omni draws, as the tag of the pickup is printed and
        printed again, with the object ID of its slip (`id`) and the rows
        of its modules, as ones and zeros (`rows`)""",
    )

    atcud = appier.field(
        index="hashed",
        safe=True,
        description="ATCUD",
        observations="""The ATCUD of the transport slip, as communicated
        to the tax authority (AT), that travels with the parcel""",
    )

    return_id = appier.field(
        type=int,
        index="hashed",
        safe=True,
        description="Return ID",
        observations="""The object ID of the Omni transfer that returns
        the items to the source store, once the pickup expires or it's
        canceled after being sent""",
    )

    return_code = appier.field(index="hashed", safe=True)

    print_date = appier.field(
        type=int,
        safe=True,
        meta="datetime",
        observations="""The time of the last print of the tag of the
        pickup, through Colony Print""",
    )

    notifications = appier.field(
        type=list,
        initial=[],
        safe=True,
        observations="""The list of notifications that have
        already been sent for the current pickup, this is used to
        prevent the same notification from being sent multiple times""",
    )

    messages = appier.field(
        type=list,
        initial=[],
        safe=True,
        observations="""The log of the notifications of the pickup, each
        with its event (`name`), the handler that sent it (`channel`, eg:
        `nexmo` for an SMS) and the time at which it was sent""",
    )

    events = appier.field(
        type=list,
        initial=[],
        safe=True,
        observations="""The log of the changes of status of the pickup,
        each with its status and the time of the change""",
    )

    order = appier.field(
        type=appier.reference("Order", name="id"),
        index=True,
        eager=True,
        observations="""The paid order whose items are picked up""",
    )

    store = appier.field(
        type=appier.reference("Store", name="id"),
        index=True,
        eager=True,
        observations="""The store at which the order is picked up""",
    )

    source = appier.field(
        type=appier.reference("Store", name="id"),
        index=True,
        eager=True,
        observations="""The store that holds the items of the order,
        the pickup store itself for an in-store reservation""",
    )

    @classmethod
    def validate(cls):
        return super(Pickup, cls).validate() + [
            appier.not_null("order"),
            appier.not_null("store"),
        ]

    @classmethod
    def list_names(cls):
        return [
            "id",
            "order",
            "store",
            "source",
            "status",
            "transfer_code",
            "deadline",
        ]

    @classmethod
    def order_name(cls):
        return ["id", -1]

    @classmethod
    def create_s(cls, order):
        """
        Creates the pickup of the provided paid order, at the store
        of the order, sourcing its items from the per-store stock
        of the products (as synced from Omni).

        An order imported into Seeplus has no pickup in budy, as it's
        run by Seeplus, so that it's never fulfilled twice.

        :type order: Order
        :param order: The paid order, with a store, whose pickup is
        going to be created.
        :rtype: Pickup
        :return: The pickup created for the order.
        """

        appier.verify(order.paid, message="Order is not yet paid")
        appier.verify(order.store, message="No store defined for order")

        # verifies the state of the order as it's stored, not the one of the
        # provided instance, that may be stale, the order having been changed
        # in the meantime (eg: imported into Seeplus through another instance)
        stored = order.reload()
        appier.verify(
            not stored.status in CANCELED_STATUSES + DELIVERED_STATUSES,
            message="Order is %s" % stored.status,
        )
        appier.verify(
            not cls.get(order=order.id, raise_e=False),
            message="Order already has a pickup",
        )
        appier.verify(
            not (stored.meta or dict()).get("seeplus_timestamp", None),
            message="Order already imported in Seeplus",
        )
        pickup = cls(code=cls._generate_code())
        pickup.order = order
        pickup.store = order.store
        pickup._source()
        pickup.save()
        return pickup

    @classmethod
    @appier.operation(
        name="Scan to Receive",
        parameters=(("Barcode", "barcode", str),),
    )
    def scan_s(cls, barcode):
        """
        Receives at the pickup store the pickup of the provided
        barcode, as scanned from its tag when the parcel arrives,
        either the code of its order or the QR code of its transport
        slip, or as the identifier of its Omni transfer.

        An unknown barcode changes nothing, raising an error, and so
        does the barcode of a pickup that is not in the views of the
        account (eg: of another store, for a store account).

        :type barcode: String
        :param barcode: The barcode scanned from the tag, either the
        reference of the order or the QR code of the transport slip, or
        the identifier of the Omni transfer.
        :rtype: Pickup
        :return: The pickup that was received.
        """

        pickup = cls.find_barcode(barcode)
        if not pickup:
            raise appier.OperationalError(
                message="No pickup found for barcode '%s'" % (barcode or "").strip()
            )
        pickup.receive_s()
        return pickup

    @classmethod
    def find_barcode(cls, barcode):
        """
        Finds the pickup of the provided barcode, as scanned from its
        tag or a document of it, either the identifier of its Omni
        transfer, the reference of its order or the QR code of the
        transport slip of its transfer (by its ATCUD).

        :type barcode: String
        :param barcode: The scanned barcode (or QR code).
        :rtype: Pickup
        :return: The pickup of the barcode, or none in case no pickup
        is found for it (or it's not in the views of the account, eg: of
        another store, for a store account).
        """

        from . import order

        barcode = (barcode or "").strip()
        if not barcode:
            return None
        match = QR_CODE_REGEX.match(barcode)
        if match:
            return cls.get_v(atcud=match.group(1), raise_e=False)
        pickup = cls.get_v(transfer_code=barcode, raise_e=False)
        if pickup:
            return pickup
        _order = order.Order.get_v(reference=barcode, raise_e=False)
        return cls.get_v(order=_order.id, raise_e=False) if _order else None

    @classmethod
    def statuses(cls, stage):
        """
        The statuses of the pickups of the provided stage, none in case
        the stage is not a known one.

        :type stage: String
        :param stage: The name of the stage (eg: to_prepare).
        :rtype: tuple
        :return: The statuses of the pickups of the stage.
        """

        return dict(cls.STAGES).get(stage, ())

    @classmethod
    def _generate_code(cls):
        return "%06d" % random.SystemRandom().randint(0, 999999)

    @appier.operation(
        name="Assign Source",
        parameters=(("Store", "store", appier.reference("Store", name="id")),),
    )
    def assign_source_s(self, store):
        """
        Assigns the store that holds the items of the pickup, by
        hand, as when no single store holds every item.

        The pickup store itself reserves the items, with no transfer,
        any other store is then asked to dispatch them.

        :type store: Store
        :param store: The store that holds the items, or a reference
        to it (as picked in the admin).
        """

        self._verify_status("to_source", "to_dispatch", "reserved")
        source = store.resolve() if isinstance(store, appier.Reference) else store
        appier.verify(source, message="No store found for the source")
        is_reserve = source.id == self.store.id
        self.source = source
        self.mode = "reserve" if is_reserve else "transfer"
        self._set_status("reserved" if is_reserve else "to_dispatch")
        self.save()

    @appier.operation(name="Dispatch", level=2)
    def dispatch_s(self):
        """
        Dispatches the items of the pickup from the source store to
        the pickup store, creating the Omni transfer between both in
        case the pickups transfer their stock (`PICKUP_TRANSFER`),
        whose identifier, transport slip and ATCUD are kept for the
        tag of the pickup.

        Otherwise the items are just carried to the pickup store, as
        the sale of the order (imported into Omni once it's paid)
        already takes their stock.
        """

        self._verify_status("to_dispatch")
        appier.verify(
            not self.transfer_id, message="Pickup already has an Omni transfer"
        )
        transfer_enabled = appier.conf("PICKUP_TRANSFER", False, cast=bool)
        if transfer_enabled:
            transfer = self._transfer(self.source, self.store)
            self.transfer_id = transfer["object_id"]
            self.transfer_code = transfer.get("identifier", None)
        self.dispatch_date = time.time()
        self._set_status("in_transit")
        self.save()

        # tries to retrieve the transport slip of the transfer right away,
        # as Omni issues it (and communicates it to AT) right after the
        # transfer, the tag retrying in case it's not yet issued
        if self.transfer_id:
            self._sync_transfer()

    @appier.operation(name="Sync Transfer")
    def sync_transfer_s(self):
        """
        Retrieves from Omni the transport slip of the transfer of the
        pickup and its ATCUD, as issued (and communicated to AT) by
        Omni right after the transfer is created.
        """

        appier.verify(self.transfer_id, message="Pickup has no Omni transfer")
        api = self.owner.get_omni_api()
        transfer = api.get_transfer(self.transfer_id)
        slip = transfer.get("transportation_slip", None) or dict()

        # stores only the values of the transfer (with a targeted update), as
        # the instance may be stale, the pickup having been changed while Omni
        # was being asked (eg: expired by the bot), so that such changes are
        # not overwritten by the (complete) save of the stale instance
        self._set_fields(
            transfer_code=transfer.get("identifier", self.transfer_code),
            transport_slip=slip.get("identifier", None)
            or transfer.get("document_code", None),
            transport_slip_id=slip.get("object_id", None),
            atcud=slip.get("atcud", None),
        )

    @appier.operation(name="Receive")
    def receive_s(self):
        """
        Receives the parcel of the pickup at the pickup store, as
        sent from the source store.
        """

        self._verify_status("in_transit")
        self.receive_date = time.time()
        self._set_status("at_store")
        self.save()

    @appier.operation(name="Mark Ready")
    def mark_ready_s(self):
        """
        Marks the pickup as ready to be collected at the store, from
        then on waiting for the customer until its deadline, marking
        the order as sent and notifying the customer.

        An order still waiting for its Omni import (eg: during an Omni
        outage) is refused, as the import invoices a paid order only,
        so that the invoice always exists before the hand-over.
        """

        self._verify_status("at_store", "reserved")
        order = self.order.reload()
        appier.verify(
            not order.status in CANCELED_STATUSES + DELIVERED_STATUSES,
            message="Order is %s" % order.status,
        )
        appier.verify(
            not order.omni_pending,
            message="Order is waiting for its Omni import",
        )
        window = appier.conf("PICKUP_WINDOW_DAYS", WINDOW_DAYS, cast=float)
        self.ready_date = time.time()

        # the pickup waits until the end of the (UTC) day of its deadline, as
        # that day is the one that the customer is told
        deadline = self.ready_date + window * 86400
        self.deadline = deadline - deadline % 86400 + 86399
        self._set_status("ready")
        self.save()
        order = self.order.reload()
        if order.status in ("paid", "invoiced"):
            order.mark_sent_s()
        self.notify_s("pickup.ready")

    @appier.operation(
        name="Send Reminder",
        parameters=(("Last Call", "last", bool, False),),
    )
    def remind_s(self, last=False):
        """
        Reminds the customer that the ready pickup waits to be
        collected, either with a regular reminder or the last call
        before the pickup expires.

        :type last: bool
        :param last: If the reminder is the last call, sent shortly
        before the pickup expires.
        """

        self._verify_status("ready")
        self.notify_s(REMINDER_NAMES[1] if last else REMINDER_NAMES[0])

    @appier.operation(
        name="Confirm Pickup",
        parameters=(("Code", "code", str),),
    )
    def confirm_s(self, code):
        """
        Confirms the hand-over of the pickup to the customer, that
        gives its pickup code at the store, a wrong code changing
        nothing, marking the order as received.

        :type code: String
        :param code: The pickup code given by the customer.
        """

        self._verify_status("ready")
        order = self.order.reload()
        appier.verify(
            not order.status in CANCELED_STATUSES,
            message="Order is %s" % order.status,
        )
        expected = getattr(self.reload(rules=False), "code", None) or ""
        code = (code or "").strip()
        is_valid = hmac.compare_digest(
            appier.legacy.bytes(code, encoding="utf-8", force=True),
            appier.legacy.bytes(expected, encoding="utf-8", force=True),
        )
        if not code or not is_valid:
            raise appier.OperationalError(message="Invalid pickup code")
        self.collect_date = time.time()
        self._set_status("collected")
        self.save()
        order = self.order.reload()
        if order.status == "sent":
            order.mark_received_s()
        self.notify_s("pickup.collected")

    @appier.operation(name="Expire", level=2)
    def expire_s(self):
        """
        Expires the ready pickup not collected until its deadline,
        returning its items to the source store, canceling the order
        and marking it as to be refunded (by hand).
        """

        self._verify_status("ready")
        self._close("expired")

    @appier.operation(name="Cancel", level=2)
    def cancel_s(self):
        """
        Cancels the pickup before its hand-over, returning its items
        to the source store in case they were already sent, canceling
        the order and marking it as to be refunded (by hand).
        """

        self._verify_status(
            "to_source", "to_dispatch", "in_transit", "at_store", "reserved", "ready"
        )
        self._close("canceled")

    @appier.operation(name="Print Tag")
    def print_tag_s(self, pictures=None):
        """
        Prints the tag of the pickup through Colony Print, in the label
        printer of the store that packs its parcel (the source store, or
        the pickup store itself for an in-store reservation), as set in
        the meta of the store (`print_node` and `print_printer`).

        :type pictures: Dictionary
        :param pictures: The pictures of the tag, in case they're already
        loaded (eg: for several tags printed at once).
        :rtype: Dictionary
        :return: The print job, as created by Colony Print.
        """

        _store = self.packer
        appier.verify(_store, message="No source store defined for pickup")
        appier.verify(
            _store.print_node, message="No printer set for store '%s'" % _store.name
        )
        data = self.tag_xmpl(pictures=pictures)
        data_b64 = appier.legacy.str(base64.b64encode(data))
        name = "pickup %s" % self.order.reference
        api = self.owner.get_colony_print_api()
        if _store.print_printer:
            job = api.print_printer_node(
                _store.print_node,
                printer=_store.print_printer,
                data_b64=data_b64,
                name=name,
                format="xmpl",
            )
        else:
            job = api.print_default_node(
                _store.print_node, data_b64=data_b64, name=name, format="xmpl"
            )

        # stores only the date of the print (with a targeted update), as the
        # pickup may have been changed while its tag was being printed (eg:
        # handed over), so that such changes are not overwritten
        self._set_fields(print_date=int(time.time()))
        return job

    def tag_items(self):
        """
        The items of the tag of the pickup, one per line of its order,
        each with the code of its Data Matrix code: its UPC-A code when
        valid, its SKU (or product ID) otherwise, the code of a size being
        its own one (its product ID), as the sizes of a product share the
        codes of the product.

        :rtype: list
        :return: The items of the tag, each with its description, size,
        quantity and code.
        """

        from .. import barcode

        items = []
        for line in self.order.lines:
            product = line.product
            is_upca = barcode.is_upca(product.upc)
            code = product.upc if is_upca else product.sku or product.product_id
            size_code = line.merchandise.product_id if line.size else None
            if size_code and not size_code == product.product_id:
                code = size_code
            items.append(
                dict(
                    description=product.short_description,
                    size=line.size_s,
                    quantity=line.quantity,
                    code=code,
                )
            )
        return items

    def tag_slip(self):
        """
        The modules of the QR code of the transport slip of the transfer
        of the pickup, as Omni draws it (according to the AT rules), read
        from its image so that the tag draws it again at its own size.

        The modules are read from Omni once and then kept in the pickup,
        so that the tag is printed (and printed again, or with the tags
        of other pickups) with no request to Omni, along with the ID of
        their slip, as the ones of a former slip (eg: voided and issued
        again) are not the ones of the current one.

        :rtype: list
        :return: The rows of the modules of the QR code, or none in case
        the pickup has no transport slip or its QR code is not available
        (eg: Omni failing), the tag being printed without it.
        """

        from .. import barcode

        slip_id = self.transport_slip_id
        if not slip_id:
            return None
        qr_code = self.transport_slip_qr or dict()
        if qr_code.get("id", None) == slip_id:
            return qr_code["rows"]
        api = self.owner.get_omni_api()
        try:
            data = api.qr_code_document(slip_id)
            rows = barcode.from_png_matrix(data)
        except Exception as exception:
            self.logger.warning(
                "Problem retrieving QR code of pickup %s - %s ..."
                % (self.id, exception)
            )
            return None
        self._set_fields(transport_slip_qr=dict(id=slip_id, rows=rows))
        return rows

    def tag_data(self):
        """
        The values of the tag of the pickup, shared by its XMPL document
        (printed by Colony Print) and its HTML page (printed as a PDF):
        its stores, its items (as many as its grid lists), the modules
        of its codes (the ones of its order, items and transport slip),
        the logo and the language of the tag.

        :rtype: Dictionary
        :return: The values of the tag of the pickup.
        """

        # retrieves the transport slip of the transfer in case it was not
        # yet issued by Omni when the pickup was dispatched, so that the
        # tag shows it (its ATCUD and QR code) to travel with the parcel
        if self.transfer_id and not (self.atcud and self.transport_slip_id):
            self._sync_transfer()

        items = self.tag_items()
        units = sum(item["quantity"] for item in items)
        shown = items if len(items) <= TAG_ITEMS else items[: TAG_ITEMS - 1]
        for item in shown:
            item["quantity"] = self._format_quantity(item["quantity"])
            item["rows"] = self._tag_rows(item["code"], TAG_MODULES["item"])
        return dict(
            store=self._tag_store(self.store),
            source=None if self.mode == "reserve" else self._tag_store(self.source),
            rows=self._tag_rows(self.order.reference, TAG_MODULES["order"]),
            items=shown,
            count=len(items),
            more=len(items) - len(shown),
            units=self._format_quantity(units),
            slip=self.tag_slip(),
            logo=self._logo_url(),
            locale=appier.conf("PICKUP_TAG_LOCALE", "en_us"),
        )

    @classmethod
    def tag_pictures(cls):
        """
        The pictures of the XMPL document of a tag, the logo and the
        static images, the same ones for every tag, so that they're
        loaded once for the tags printed at once.

        :rtype: Dictionary
        :return: The logo (none in case there's none) and the static
        images by their name, all of them as PNG images (base64 encoded).
        """

        return dict(logo=cls._tag_logo(cls._logo_url()), images=cls._tag_images())

    def tag_xmpl(self, pictures=None):
        """
        Builds the tag of the pickup as an XMPL document, the format
        that Colony Print nodes print on any printer (converted into
        Binie), a 101.6 x 152.4 mm (4 x 6 in) label with its codes and
        pictures as (black and white) images, declaring its fonts for
        the nodes to install them on demand.

        :type pictures: Dictionary
        :param pictures: The pictures of the tag, loaded in case they're
        not provided.
        :rtype: String
        :return: The XMPL document of the tag, encoded in UTF-8.
        """

        pictures = pictures or self.tag_pictures()
        data = self.tag_data()
        for item in data["items"]:
            item["barcode"] = self._matrix_png(item["rows"])
        data.update(
            pickup=self,
            order=self.order,
            order_barcode=self._matrix_png(data["rows"], scale=4),
            slip_barcode=self._matrix_png(data["slip"]),
            logo_image=pictures["logo"],
            images=pictures["images"],
        )
        contents = self.owner.template("report/tag.xml.tpl", **data)
        return appier.legacy.bytes(contents, encoding="utf-8", force=True)

    def notify_s(self, name, *args, **kwargs):
        """
        Notifies the customer of the provided event, through the
        handlers set for it (eg: `http` or `mailme` for the email and
        `nexmo` for the SMS), recording it in the pickup.

        No SMS is sent to a customer with no (valid) mobile number in
        the order, that still gets the other notifications, as it does
        when one of the handlers fails (eg: as it doesn't exist).

        :type name: String
        :param name: The name of the event (eg: `pickup.ready`).
        """

        pickup = self.reload(map=True)
        order = self.order.reload(map=True)
        receiver = order.get("email", None)
        receiver = kwargs.get("email", receiver)
        code = getattr(self.reload(rules=False), "code", None)

        # retrieves the number from the current address of the order, as the
        # instance may be stale (eg: the ones loaded by the bot), so that the
        # pickup code is never sent to a number that was changed in the meantime
        phone = self.reload().mobile
        arguments = dict(
            params=dict(
                payload=pickup,
                pickup=pickup,
                order=order,
                code=code,
                receiver=receiver,
                phone=phone,
                store=self._ascii(self.store.short_name),
                deadline=self._day(self.deadline),
                extra=kwargs,
            )
        )

        # notifies through each handler on its own, so that the failure of one
        # (eg: a badly typed handler) neither keeps the other ones from being
        # sent nor makes the bot send them again in every tick
        timestamp = time.time()
        messages = []
        handlers = self._handlers(name, sms=bool(phone))
        for handler in handlers:
            try:
                appier_extras.admin.Event.notify_g(
                    name, handlers=[handler], arguments=arguments
                )
            except Exception as exception:
                self.logger.warning(
                    "Problem notifying %s of pickup %s through %s - %s ..."
                    % (name, self.id, handler, exception)
                )
                continue
            messages.append(dict(name=name, channel=handler, timestamp=timestamp))

        # leaves out of the record a notification that failed in every handler,
        # so that it's sent (eg: by the bot) once its events are fixed
        if handlers and not messages:
            return

        # stores only the notifications of the pickup (with a targeted update,
        # that appends them), as the instance may be stale, the pickup having
        # been changed in the meantime (eg: collected while the bot reminds it),
        # so that such changes are not overwritten
        exists = name in (pickup.get("notifications", None) or [])
        self._push_fields(notifications=[] if exists else [name], messages=messages)

    @appier.link(name="Tag")
    def tag_url(self, absolute=False):
        return appier.get_app().url_for("pickup_api.tag", id=self.id, absolute=absolute)

    @appier.link(name="Tag PDF")
    def tag_pdf_url(self, absolute=False):
        return appier.get_app().url_for(
            "pickup_api.tag_pdf", id=self.id, absolute=absolute
        )

    @property
    def reminder(self):
        """
        The name of the reminder of the ready pickup that is due (not
        yet sent) by the time it has waited at the store, the latest
        one only, in case several are due (eg: after a long downtime).

        :rtype: String
        :return: The name of the reminder that is due, or none in case
        no reminder is due.
        """

        if not self.status == "ready" or not self.ready_date:
            return None
        days = appier.conf("PICKUP_REMINDER_DAYS", REMINDER_DAYS, cast=list)
        elapsed = (time.time() - self.ready_date) / 86400.0
        due = [
            name for name, _days in zip(REMINDER_NAMES, days) if elapsed >= float(_days)
        ]
        if not due or due[-1] in self.notifications:
            return None
        return due[-1]

    @property
    def stage(self):
        for stage, statuses in self.__class__.STAGES:
            if self.status in statuses:
                return stage
        return None

    @property
    def since(self):
        """
        The date since when the pickup is in its status, the one of its
        last change of status, from which the time it waits is measured.

        :rtype: float
        :return: The date of the last change of the status of the pickup,
        the one of its creation in case it has none.
        """

        return self.events[-1]["timestamp"] if self.events else self.created

    @property
    def packer(self):
        """
        The store that packs the parcel of the pickup, the one that
        sends it (its source), the pickup store itself for an in-store
        reservation, where its tag is printed.

        :rtype: Store
        :return: The store that packs the parcel of the pickup.
        """

        return self.source

    @property
    def is_expired(self):
        if not self.status == "ready" or not self.deadline:
            return False
        return time.time() > self.deadline

    @property
    def is_delivered(self):
        """
        If the items of the pickup are already with the customer, as
        its order was marked as received (or completed) in the meantime,
        the pickup being then never closed (expired or canceled).

        :rtype: bool
        :return: If the order of the pickup was delivered.
        """

        return self.order.status in DELIVERED_STATUSES

    @property
    def customer(self):
        """
        The name of the customer of the pickup, from the billing address
        of its order, as the shipping address of a pickup order is the one
        of its store.

        :rtype: String
        :return: The name of the customer, or none in case the order has
        no billing address (or a name in it).
        """

        address = self.order.billing_address
        if not address:
            return None
        values = (address.first_name, address.last_name)
        return " ".join(value for value in values if value) or None

    @property
    def phone(self):
        """
        The phone number of the customer of the pickup, as given in the
        billing address of its order, as the shipping address of a pickup
        order is the one of its store (with the phone number of the store).

        :rtype: String
        :return: The phone number of the customer, or none in case the
        order has no billing address (or a phone number in it).
        """

        address = self.order.billing_address
        return (address.phone_number if address else None) or None

    @property
    def mobile(self):
        """
        The mobile number of the customer of the pickup to which the SMS
        are sent, the digits of its phone number with the dial prefix of
        its country (eg: 351912345678), as expected by the SMS services.

        A number with no dial prefix is only known to be the one of an
        address in Portugal, any other one being left out, as otherwise
        the pickup code could be sent to someone else.

        :rtype: String
        :return: The mobile number of the customer, or none in case it
        has no number to which an SMS can be sent.
        """

        # leaves out the trunk zero (eg: +33 (0)6 12 34 56 78), that is only
        # dialed in the country of the number
        number = (self.phone or "").replace("(0)", "")
        number = re.sub(r"[^0-9+]", "", number)
        if number.startswith("00"):
            number = "+" + number[2:]
        if not number.startswith("+"):
            country = self.order.billing_address.country if number else None
            if not (country or "").upper() == "PT":
                return None
            number = "+351" + re.sub(r"^351(?=\d{9}$)", "", number)
        match = MOBILE_REGEX.match(number)
        return match.group(1) if match else None

    def _handlers(self, name, sms=True):
        # the handlers of the events set for the provided one (including the
        # ones that match several events, eg: `pickup.*`), without the ones
        # that send an SMS in case there's no number to send it to
        cls = appier_extras.admin.Event
        events = cls.find_e(name={"$in": cls._get_permutations(name)})
        handlers = set(event.handler for event in events)
        return sorted(
            handler for handler in handlers if sms or not handler in SMS_HANDLERS
        )

    def _day(self, timestamp):
        # the day of a (UTC) date as written in the messages (eg: 02/01/2027),
        # the same one that is shown in the emails of the store
        if not timestamp:
            return None
        date = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=timestamp)
        return date.strftime("%d/%m/%Y")

    def _ascii(self, value):
        # the value without its accents, as the characters that are not in the
        # GSM alphabet may not reach the customer as written in an SMS
        value = unicodedata.normalize("NFKD", appier.legacy.u(value or ""))
        return appier.legacy.str(value.encode("ascii", "ignore"))

    def _tag_rows(self, value, size):
        # the modules of the Data Matrix code of a value, none in case it
        # can't be encoded or its code is larger than its place in the tag,
        # that then shows the value as text only
        from .. import barcode

        if not value:
            return None
        try:
            rows = barcode.datamatrix(value)
        except ValueError:
            return None
        return rows if len(rows) <= size else None

    def _matrix_png(self, rows, scale=2):
        # the PNG image of a 2D code (base64 encoded, as inlined in the XMPL
        # document) with its size in pixels, as the size of its block
        from .. import barcode

        if not rows:
            return None
        data = barcode.to_png_matrix(rows, scale=scale)
        return dict(
            source=appier.legacy.str(base64.b64encode(data)),
            width=len(rows[0]) * scale,
            height=len(rows) * scale,
        )

    def _tag_store(self, store):
        # the store as shown by the tag: its code (as big as it fits), else
        # its number or the start of its name, and its number and name
        if not store:
            return None
        number, name = store.number, store.short_name or ""
        if number == name:
            number = None
        code = store.code or store.number or name[:3].upper()
        return dict(code=code, number=number, name=name)

    def _format_quantity(self, quantity):
        quantity_int = int(quantity)
        if quantity_int == quantity:
            return quantity_int
        return quantity

    @classmethod
    def _logo_url(cls):
        return appier.conf("PICKUP_TAG_LOGO", None) or appier.conf("STORE_LOGO", None)

    @classmethod
    def _tag_logo(cls, url, height=24):
        # the logo of the tag (eg: the one of the brand) as a black and white
        # image (base64 encoded) of the height of the tag's logo (4.2 mm),
        # the tag being printed without it in case it fails to be retrieved
        if not url:
            return None
        try:
            from PIL import Image

            data = appier.get(url, timeout=LOGO_TIMEOUT)
            image = Image.open(appier.legacy.BytesIO(data)).convert("RGBA")
            background = Image.new("RGBA", image.size, (255, 255, 255, 255))
            image = Image.alpha_composite(background, image).convert("L")
            width = max(int(image.size[0] * height / float(image.size[1])), 1)
            image = image.resize((width, height), Image.LANCZOS)
        except Exception as exception:
            appier.get_app().logger.warning(
                "Problem retrieving logo of tags '%s' - %s ..." % (url, exception)
            )
            return None

        # turns every pixel that is not (nearly) white into black, so that
        # the logos of light colors are printed whole, as opaque pixels (the
        # printing documents use the alpha of the images as their mask)
        mask = image.point(lambda value: 255 if value < 200 else 0)
        logo = Image.new("RGBA", image.size, (255, 255, 255, 255))
        logo.paste((0, 0, 0, 255), mask=mask)
        buffer = appier.legacy.BytesIO()
        logo.save(buffer, "PNG")
        return dict(
            source=appier.legacy.str(base64.b64encode(buffer.getvalue())),
            width=width,
            height=height,
        )

    @classmethod
    def _tag_images(cls):
        # the static images of the tag, as their (base64 encoded) PNG images
        base_path = os.path.join(appier.get_app().static_path, "images", "tag")
        images = dict()
        for name in TAG_IMAGES:
            path = os.path.join(base_path, name + ".png")
            file = open(path, "rb")
            try:
                data = file.read()
            finally:
                file.close()
            images[name] = appier.legacy.str(base64.b64encode(data))
        return images

    def _source(self):
        """
        Sources the items of the pickup from the per-store stock of
        their products: reserved in the pickup store when it holds
        every item, otherwise sent from the fulfilment store or from
        the store with the most stock, the pickup waiting for a source
        to be assigned (by hand) when no single store holds every item.
        """

        needs = self._needs()
        stores = [_store for _store in store.Store.find_e() if _store.omni_id]

        if self._holds(needs, self.store):
            self.source = self.store
            self.mode = "reserve"
            self._set_status("reserved")
            return

        fulfilment_id = appier.conf("PICKUP_FULFILMENT_STORE", None, cast=int)
        fulfilment = (
            store.Store.get_e(id=fulfilment_id, raise_e=False)
            if fulfilment_id
            else None
        )
        if self._holds(needs, fulfilment):
            self.source = fulfilment
            self.mode = "transfer"
            self._set_status("to_dispatch")
            return

        candidates = [
            _store
            for _store in stores
            if not _store.id == self.store.id and self._holds(needs, _store)
        ]
        if candidates:
            candidates.sort(key=lambda _store: -self._stock(needs, _store))
            self.source = candidates[0]
            self.mode = "transfer"
            self._set_status("to_dispatch")
            return

        self._set_status("to_source")

    def _needs(self):
        needs = dict()
        for index, line in enumerate(self.order.lines):
            merchandise = line.merchandise
            meta = merchandise.meta or dict()
            object_id = meta.get("object_id", None)
            key = object_id or "line-%d" % index
            need = needs.get(key, None) or dict(
                object_id=object_id,
                quantity=0.0,
                hand=float(merchandise.quantity_hand or 0.0),
                stocks=meta.get("stocks", None) or [],
            )
            need["quantity"] += float(line.quantity)
            needs[key] = need
        return needs

    def _holds(self, needs, _store):
        omni_id = _store.omni_id if _store else None
        if not omni_id or not needs:
            return False
        for need in appier.legacy.values(needs):
            if not need["object_id"]:
                return False
            if self._available(need, omni_id) < need["quantity"]:
                return False
        return True

    def _stock(self, needs, _store):
        return sum(
            [
                self._available(need, _store.omni_id)
                for need in appier.legacy.values(needs)
            ]
        )

    def _available(self, need, omni_id):
        # the stock of the store into which the sales are imported into Omni
        # is not in the per-store stocks (as synced by the Omni bot), but in
        # the stock on hand of the merchandise, already decremented by the
        # (paid) order itself, that is then added back
        if omni_id == appier.conf("OMNI_BOT_STORE", None, cast=int):
            hand = need["hand"]
            if self.order.inventory_decremented:
                hand += need["quantity"]
            return max(hand, 0.0)
        for stock in need["stocks"]:
            if not stock.get("store_id", None) == omni_id:
                continue
            on_hand = stock.get("stock_on_hand", 0) or 0
            reserved = stock.get("stock_reserved", 0) or 0
            return max(float(on_hand) - float(reserved), 0.0)
        return 0.0

    def _transfer(self, origin, destination, suffix=None):
        appier.verify(origin, message="No source store defined for pickup")
        appier.verify(
            origin.omni_id, message="No Omni store set for store '%s'" % origin.name
        )
        appier.verify(
            destination.omni_id,
            message="No Omni store set for store '%s'" % destination.name,
        )
        lines = []
        for need in appier.legacy.values(self._needs()):
            appier.verify(
                need["object_id"],
                message="Product was not imported from Omni, no object ID",
            )
            lines.append(
                dict(
                    merchandise=dict(object_id=need["object_id"]),
                    quantity=need["quantity"],
                )
            )
        description = "budy:pickup:%s" % self.order.reference
        if suffix:
            description += ":" + suffix
        payload = dict(
            transfer=dict(
                origin=dict(object_id=origin.omni_id),
                destination=dict(object_id=destination.omni_id),
                description=description,
                transfer_lines=lines,
            )
        )
        api = self.owner.get_omni_api()
        return api.create_transfer(payload)

    def _sync_transfer(self):
        try:
            self.sync_transfer_s()
        except Exception as exception:
            self.logger.warning(
                "Problem retrieving transfer of pickup %s - %s ..."
                % (self.id, exception)
            )

    def _close(self, status):
        # verifies that the items of the pickup are not with the customer
        # (as its order was received in the meantime) before returning them
        # or changing the pickup, as they're then not to be returned
        order = self.order.reload()
        appier.verify(
            not order.status in DELIVERED_STATUSES,
            message="Order is %s" % order.status,
        )

        # returns the items to the source store in case they were sent to
        # the pickup store (by an Omni transfer), as the items of an in-store
        # reservation never left the store, and the ones of a pickup not yet
        # dispatched are still in the source store
        if self.transfer_id and not self.return_id:
            transfer = self._transfer(self.store, self.source, suffix="return")
            self.return_id = transfer["object_id"]
            self.return_code = transfer.get("identifier", None)
        self._set_status(status)
        self.save()

        # cancels the (paid) order, marking it to be refunded by hand, as
        # there's no refund through the payment providers
        if order.status in CANCELED_STATUSES:
            return
        order.meta = order.meta or dict()
        order.meta.update(refund_pending=True, refund_reason="pickup %s" % status)
        order.mark_canceled_s()

    def _set_status(self, status):
        self.status = status
        self.events = (self.events or []) + [dict(status=status, timestamp=time.time())]

    def _verify_status(self, *statuses):
        appier.verify(
            self.status in statuses,
            message="Pickup is %s, not %s"
            % (
                self._label(self.status),
                " or ".join(self._label(status) for status in statuses),
            ),
        )

    def _label(self, status):
        return status.replace("_", " ")
