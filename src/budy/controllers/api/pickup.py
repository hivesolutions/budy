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

import appier

import budy

from budy import barcode

from . import root

ACTIONS = dict(
    dispatch=lambda pickup, object: pickup.dispatch_s(),
    sync=lambda pickup, object: pickup.sync_transfer_s(),
    receive=lambda pickup, object: pickup.receive_s(),
    ready=lambda pickup, object: pickup.mark_ready_s(),
    remind=lambda pickup, object: pickup.remind_s(last=bool(object.get("last"))),
    confirm=lambda pickup, object: pickup.confirm_s(object.get("code")),
    assign=lambda pickup, object: pickup.assign_source_s(
        budy.Store.get(id=int(object.get("store")))
    ),
    expire=lambda pickup, object: pickup.expire_s(),
    cancel=lambda pickup, object: pickup.cancel_s(),
)
""" The actions that the admin runs on a pickup, by their name, each
with the operation of the pickup it runs, with the parameters of the
request (eg: the code of the hand-over) """

EAGER = ("order", "store", "source")
""" The references loaded with the pickups of a page, at once for all
of them (the order with its own ones, eg: its billing address), as
they're shown by the list """

LIST_STAGES = (
    "to_source",
    "to_dispatch",
    "in_transit",
    "to_prepare",
    "ready",
    "collected",
    "closed",
)
""" The stages listed (and counted) by the admin, by the order of the
flow of the pickups, besides the overdue ones and all of them """

MAX_PICKUPS = 100
""" The maximum number of pickups of a page of the list, bounding
the work that a request triggers """

MAX_TAGS = 100
""" The maximum number of pickups whose tags are printed (or shown)
in a single request, bounding the work that a request triggers """


class PickupAPIController(root.RootAPIController):
    @appier.route("/api/pickups", "GET", json=True)
    @appier.ensure(token="admin")
    def list(self):
        stage = self.field("stage", "active")
        query = (self.field("query", "") or "").strip()
        order = self.field("order", cast=int)
        skip = self.field("skip", 0, cast=int)
        limit = self.field("limit", 25, cast=int)
        appier.verify(
            skip >= 0 and 0 < limit <= MAX_PICKUPS,
            message="Invalid page, at most %d pickups are listed at once" % MAX_PICKUPS,
            code=400,
        )
        pickups, total = self._find(
            stage,
            shop=self._viewing(),
            query=query,
            order=order,
            skip=skip,
            limit=limit,
        )
        return dict(total=total, pickups=[self._summary(pickup) for pickup in pickups])

    @appier.route("/api/pickups/count", "GET", json=True)
    @appier.ensure(token="admin")
    def count(self):
        shop = self._viewing()
        counts = dict(
            (stage, self._count(budy.Pickup.statuses(stage), shop=shop))
            for stage in LIST_STAGES
        )
        counts["active"] = sum(counts[stage] for stage in budy.Pickup.ACTIVE_STAGES)
        counts["overdue"] = self._find("overdue", shop=shop, limit=1)[1]
        counts["all"] = sum(counts[stage] for stage in LIST_STAGES)

        # the shop of the account (if any) is returned with the counts, so
        # that the admin of a shop account shows the shop it's locked to
        counts["shop"] = self._store(self._shop())
        return counts

    @appier.route("/api/pickups/scan", "POST", json=True)
    @appier.ensure(token="admin")
    def scan(self):
        object = appier.get_object()
        barcode = (object.get("barcode", None) or "").strip()
        pickup = budy.Pickup.find_barcode(barcode)
        if not pickup:
            raise appier.NotFoundError(
                message="No pickup found for barcode '%s'" % barcode
            )
        self._verify_scope(pickup)

        # receives the parcel of the pickup in transit when scanned at its
        # pickup store, the one of the account or the one the back office is
        # viewing as, opening the pickup otherwise (eg: a parcel scanned at
        # the store that sends it, or a pickup ready at the counter)
        shop = self._shop()
        store_id = shop.id if shop else object.get("store", None)
        is_receiver = store_id == pickup.store.id
        action = "opened"
        if pickup.status == "in_transit" and is_receiver:
            pickup.receive_s()
            action = "received"
        return dict(action=action, pickup=self._summary(pickup))

    @appier.route("/api/pickups/print", "POST", json=True)
    @appier.ensure(token="admin")
    def print_tags(self):
        object = appier.get_object()
        pickups = self._pickups(object.get("ids", None))

        # loads the pictures of the tags (eg: the logo) only once, as they're
        # the same for every tag
        pictures = budy.Pickup.tag_pictures()
        results = []
        for pickup in pickups:
            try:
                job = pickup.print_tag_s(pictures=pictures)
            except Exception as exception:
                message = getattr(exception, "message", None) or str(exception)
                results.append(dict(id=pickup.id, printed=False, message=message))
                continue
            results.append(dict(id=pickup.id, printed=True, job=(job or {}).get("id")))
        return dict(results=results)

    @appier.route("/api/pickups/tags", "GET")
    @appier.ensure(token="admin")
    def tags(self):
        pickups = self._pickups(self.field("ids", "").split(","))
        return self._tags(pickups)

    @appier.route("/api/pickups/tags.pdf", "GET")
    @appier.ensure(token="admin")
    def tags_pdf(self):
        ids = ",".join(
            str(pickup.id) for pickup in self._pickups(self.field("ids", "").split(","))
        )
        return self._headless("pickup_api.tags", ids=ids)

    @appier.route("/api/pickups/<int:id>", "GET", json=True)
    @appier.ensure(token="admin")
    def show(self, id):
        pickup = budy.Pickup.get_v(id=id)
        self._verify_scope(pickup)
        return self._detail(pickup)

    @appier.route("/api/pickups/<int:id>/<str:action>", "POST", json=True)
    @appier.ensure(token="admin")
    def act(self, id, action):
        appier.verify(
            action in ACTIONS, message="Invalid action '%s'" % action, code=400
        )
        pickup = budy.Pickup.get_v(id=id)
        self._verify_scope(pickup)
        ACTIONS[action](pickup, appier.get_object())
        pickup = budy.Pickup.get(id=id)
        return self._detail(pickup)

    @appier.route("/api/pickups/<int:id>/tag", "GET")
    @appier.ensure(token="admin")
    def tag(self, id):
        pickup = budy.Pickup.get_v(id=id)
        self._verify_scope(pickup)
        return self._tags([pickup])

    @appier.route("/api/pickups/<int:id>/tag.pdf", "GET")
    @appier.ensure(token="admin")
    def tag_pdf(self, id):
        pickup = budy.Pickup.get_v(id=id)
        self._verify_scope(pickup)
        return self._headless("pickup_api.tag", id=pickup.id)

    def _shop(self):
        """
        The store (shop) of the account of the session, set in the meta
        of the account (`store`), to which the pickups of the account are
        restricted, none for a back office account (with every store).

        :rtype: Store
        :return: The store of the account, or none in case the account
        is not restricted to a store.
        """

        account = self.admin_account.from_session()
        store_id = (account.meta or dict()).get("store", None) if account else None
        if not store_id:
            return None
        store = budy.Store.get(id=int(store_id), raise_e=False)
        appier.verify(store, message="Store of the account not found", code=403)

        # refuses an account whose views are of another store, as they replace
        # the filter of its own one (instead of restricting it), that would then
        # list the pickups of the other store
        scope = budy.Pickup.apply_views(dict(store=store.id, source=store.id))
        appier.verify(
            scope["store"] == store.id and scope["source"] == store.id,
            message="Account restricted to another store",
            code=403,
        )
        return store

    def _viewing(self):
        """
        The store whose pickups are listed, the store of the account for
        a shop account, otherwise the one the back office is viewing as
        (`store` field), if any.

        :rtype: int
        :return: The identifier of the store, or none for every store.
        """

        shop = self._shop()
        if shop:
            return shop.id
        return self.field("store", cast=int)

    def _verify_scope(self, pickup):
        shop = self._shop()
        if not shop:
            return
        is_scoped = shop.id == pickup.store.id or (
            pickup.source and shop.id == pickup.source.id
        )
        if not is_scoped:
            raise appier.SecurityError(message="Pickup of another store", code=403)

    def _find(self, stage, shop=None, query=None, order=None, skip=0, limit=0):
        """
        Finds a page of the pickups of the provided stage (eg: the active
        ones, all of them or the overdue ones), of the provided store (the
        ones it hosts or sends), matching the query (the reference or
        email of the order, or the transfer of the pickup), with the total
        of the pickups found, all of them in the views of the account.

        The active pickups are the oldest first (as they're worked by
        their age), as well as the ones of each active stage, the other
        ones the newest first, only the pickups of the page being loaded,
        as the pickups closed pile up with time.

        :type stage: String
        :param stage: The stage of the pickups, `active`, `overdue`,
        `all` or one of the stages of the pickups.
        :type shop: int
        :param shop: The identifier of the store of the pickups.
        :type query: String
        :param query: The search, the reference or email of an order or
        the identifier of the Omni transfer of a pickup.
        :type order: int
        :param order: The identifier of the order of the pickups.
        :type skip: int
        :param skip: The number of pickups skipped, before the page.
        :type limit: int
        :param limit: The number of pickups of the page, all of them
        in case it's zero.
        :rtype: tuple
        :return: The page of the pickups found and their total.
        """

        if stage == "active":
            statuses = sum(
                [budy.Pickup.statuses(_stage) for _stage in budy.Pickup.ACTIVE_STAGES],
                (),
            )
        elif stage == "overdue":
            statuses = budy.Pickup.statuses("ready")
        elif stage == "all":
            statuses = None
        else:
            statuses = budy.Pickup.statuses(stage)
            appier.verify(statuses, message="Invalid stage '%s'" % stage, code=400)

        kwargs = dict()
        if statuses:
            kwargs["status"] = {"$in": list(statuses)}
        if order:
            kwargs["order"] = order
        if query:
            orders = budy.Order.find_v(
                reference=query, eager_l=False
            ) + budy.Order.find_v(email=query, eager_l=False)
            pickups = budy.Pickup.find_v(transfer_code=query, eager_l=False)
            pickups += budy.Pickup.find_v(
                order={"$in": [_order.id for _order in orders]}, eager_l=False
            )
            kwargs["id"] = {"$in": [pickup.id for pickup in pickups]}

        is_active = stage in ("active", "overdue") + budy.Pickup.ACTIVE_STAGES
        sort = [("id", 1 if is_active else -1)]
        end = skip + limit if limit else None

        # the overdue pickups are the ready ones past their deadline, as
        # verified by the pickups themselves (there are few ready ones)
        if stage == "overdue":
            pickups = self._find("ready", shop=shop, query=query, order=order)[0]
            pickups = [pickup for pickup in pickups if pickup.is_expired]
            return pickups[skip:end], len(pickups)

        # the pickups of a shop are the ones it hosts and the ones it sends,
        # merged by their identifiers (with no need to load them) so that only
        # the pickups of the page are loaded
        if shop:
            ids = set()
            for name in ("store", "source"):
                kwargs[name] = shop
                ids.update(
                    pickup["id"]
                    for pickup in budy.Pickup.find_v(
                        fields=("id",), map=True, fill=False, build=False, **kwargs
                    )
                )
                del kwargs[name]
            ids = sorted(ids, reverse=sort[0][1] == -1)
            page = ids[skip:end]
            pickups = (
                budy.Pickup.find_v(id={"$in": page}, eager=EAGER, sort=sort)
                if page
                else []
            )
            return pickups, len(ids)

        pickups = budy.Pickup.find_v(
            eager=EAGER, sort=sort, skip=skip, limit=limit, **kwargs
        )
        return pickups, budy.Pickup.count_v(**kwargs)

    def _count(self, statuses, shop=None):
        kwargs = dict(status={"$in": list(statuses)})
        if not shop:
            return budy.Pickup.count_v(**kwargs)
        return (
            budy.Pickup.count_v(store=shop, **kwargs)
            + budy.Pickup.count_v(source=shop, **kwargs)
            - budy.Pickup.count_v(store=shop, source=shop, **kwargs)
        )

    def _pickups(self, ids):
        # converts the identifiers of the pickups (as sent, either numbers
        # or their strings) and bounds their number, verifying the scope of
        # every one of them before any of their tags is printed or shown
        ids = [("%s" % id).strip() for id in ids or []]
        ids = [id for id in ids if id]
        appier.verify(ids, message="No pickups to print", code=400)
        appier.verify(
            len(ids) <= MAX_TAGS,
            message="At most %d tags are printed at once" % MAX_TAGS,
            code=400,
        )
        try:
            ids = [int(id) for id in ids]
        except ValueError:
            raise appier.OperationalError(message="Invalid pickup IDs", code=400)
        pickups = []
        for id in ids:
            pickup = budy.Pickup.get_v(id=id)
            self._verify_scope(pickup)
            pickups.append(pickup)
        return pickups

    def _summary(self, pickup):
        order = pickup.order
        return dict(
            id=pickup.id,
            status=pickup.status,
            stage=pickup.stage,
            mode=pickup.mode,
            overdue=pickup.is_expired,
            reminder=pickup.reminder,
            order=dict(
                id=order.id,
                reference=order.reference,
                email=order.email,
                customer=pickup.customer,
                status=order.status,
                total=order.total,
                currency=order.currency,
                quantity=order.quantity,
                date=order.date,
            ),
            store=self._store(pickup.store),
            source=self._store(pickup.source),
            transfer_code=pickup.transfer_code,
            transport_slip=pickup.transport_slip,
            atcud=pickup.atcud,
            return_code=pickup.return_code,
            created=pickup.created,
            since=pickup.since,
            dispatch_date=pickup.dispatch_date,
            receive_date=pickup.receive_date,
            ready_date=pickup.ready_date,
            collect_date=pickup.collect_date,
            deadline=pickup.deadline,
            print_date=pickup.print_date,
            notifications=pickup.notifications,
        )

    def _detail(self, pickup):
        detail = self._summary(pickup)
        here = pickup.store.omni_id
        source = pickup.source.omni_id if pickup.source else None
        detail["items"] = [
            dict(
                description=line.product.short_description,
                sku=line.product.sku or line.product.product_id,
                size=line.size_s,
                quantity=line.quantity,
                price=line.price,
                total=line.total,
                stock_here=self._stock(line, here),
                stock_source=None if source == here else self._stock(line, source),
            )
            for line in pickup.order.lines
        ]
        detail["events"] = pickup.events
        detail["phone"] = (
            pickup.order.account.phone_number if pickup.order.account else None
        )
        detail["printer"] = bool(pickup.packer and pickup.packer.print_node)
        detail["time"] = time.time()
        return detail

    def _stock(self, line, omni_id):
        if not omni_id:
            return None
        for stock in (line.merchandise.meta or dict()).get("stocks", None) or []:
            if not stock.get("store_id", None) == omni_id:
                continue
            return stock.get("stock_on_hand", 0)
        return 0

    def _store(self, store):
        if not store:
            return None
        return dict(id=store.id, name=store.name)

    def _tags(self, pickups):
        tags = []
        for pickup in pickups:
            tag = pickup.tag_data()
            for item in tag["items"]:
                item["barcode"] = self._matrix(item["rows"])
            tag.update(
                pickup=pickup,
                order=pickup.order,
                order_barcode=self._matrix(tag["rows"]),
                slip_barcode=self._matrix(tag["slip"]),
            )
            tags.append(tag)
        title = " ".join(tag["order"].reference for tag in tags) + " Tag"
        return self.template("report/tag.html.tpl", tags=tags, title=title)

    def _headless(self, route, **kwargs):
        headless_url = appier.conf("BUDY_HEADLESS_URL", "https://headless.bemisc.com")
        headless_key = appier.conf("BUDY_HEADLESS_KEY", None)
        appier.verify(not headless_key == None)
        account = self.admin_account.from_session()
        account = account.reload(rules=False)
        tag_url = appier.get_app().url_for(
            route, skey=account.key, absolute=True, **kwargs
        )
        return self.redirect(
            headless_url,
            params=dict(
                url=tag_url,
                format="pdf",
                prefer_css_page_size="1",
                wait_until="networkidle0",
                timeout=60000,
                key=headless_key,
            ),
        )

    def _matrix(self, rows):
        # the SVG image of a 2D code with its size in modules, as the size
        # of the code in the tag is its number of modules by their size
        if not rows:
            return None
        return dict(svg=barcode.to_svg_matrix(rows), size=len(rows))
