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

import appier

import budy

from budy import barcode

from . import root


class PickupAPIController(root.RootAPIController):
    @appier.route("/api/pickups/<int:id>/tag", "GET")
    @appier.ensure(token="admin")
    def tag(self, id):
        pickup = budy.Pickup.get_v(id=id)

        # retrieves the transport slip of the transfer in case it was
        # not yet issued by Omni when the pickup was dispatched, so that
        # the tag shows it (and its ATCUD) to travel with the parcel
        if pickup.transfer_id and not pickup.atcud:
            pickup._sync_transfer()

        items = []
        for line in pickup.order.lines:
            product = line.product
            is_upca = barcode.is_upca(product.upc)
            code = product.upc if is_upca else product.sku or product.product_id

            # the code of a size (a merchandise of its own, the one that is
            # sourced and sent) is its own one, as the sizes of a product
            # share the codes of the product, falling back to them otherwise
            size_code = line.merchandise.product_id if line.size else None
            if size_code and not size_code == product.product_id:
                is_upca = False
                code = size_code
            items.append(
                dict(
                    description=product.short_description,
                    size=line.size_s,
                    quantity=self._format_quantity(line.quantity),
                    code=code,
                    barcode=self._barcode(code, upca=is_upca),
                )
            )
        units = self._format_quantity(sum(line.quantity for line in pickup.order.lines))
        return self.template(
            "report/tag.html.tpl",
            pickup=pickup,
            order=pickup.order,
            items=items,
            units=units,
            transfer_barcode=self._barcode(pickup.transfer_code),
            order_barcode=self._barcode(pickup.order.reference),
        )

    @appier.route("/api/pickups/<int:id>/tag.pdf", "GET")
    @appier.ensure(token="admin")
    def tag_pdf(self, id):
        headless_url = appier.conf("BUDY_HEADLESS_URL", "https://headless.bemisc.com")
        headless_key = appier.conf("BUDY_HEADLESS_KEY", None)
        appier.verify(not headless_key == None)
        pickup = budy.Pickup.get_v(id=id)
        account = self.admin_account.from_session()
        account = account.reload(rules=False)
        tag_url = appier.get_app().url_for(
            "pickup_api.tag", id=pickup.id, skey=account.key, absolute=True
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

    def _barcode(self, value, upca=False):
        if not value:
            return None
        try:
            modules = barcode.upca(value) if upca else barcode.code128(value)
        except ValueError:
            return None
        return barcode.to_svg(modules)

    def _format_quantity(self, quantity):
        quantity_int = int(quantity)
        if quantity_int == quantity:
            return quantity_int
        return quantity
