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

from . import base


class ReviewBot(base.Bot):
    def __init__(self, *args, **kwargs):
        base.Bot.__init__(self, *args, **kwargs)
        self.enabled = appier.conf("REVIEW_BOT_ENABLED", False, cast=bool)
        self.days = appier.conf("REVIEW_BOT_DAYS", 5, cast=int)
        self.window = appier.conf("REVIEW_BOT_WINDOW", 14 * 86400, cast=int)
        self.enabled = kwargs.get("enabled", self.enabled)
        self.days = kwargs.get("days", self.days)
        self.window = kwargs.get("window", self.window)

    def tick(self):
        if not self.enabled:
            return
        self.sync_received()

    def sync_received(self):
        # asks for an opinion on the orders received the provided number
        # of days ago (within the window, so that the orders received long
        # ago, or before the received date was recorded, are never asked),
        # once per order, as the notification is recorded in the order, the
        # ones completed since then included, as they keep their received date
        limit = time.time() - self.days * 86400
        kwargs = dict(status={"$in": ["received", "completed"]})

        # finds only the orders within the window and not yet asked, with
        # MongoDB, as not every adapter supports such queries (eg: the tiny one)
        if budy.Order._is_mongo():
            kwargs.update(
                received_date={"$gt": limit - self.window, "$lte": limit},
                notifications={"$ne": "order.review"},
            )

        for order in budy.Order.find_e(**kwargs):
            # verifies the received date of the order again, as not every
            # adapter supports range queries (eg: the tiny one)
            if not order.received_date:
                continue
            if order.received_date > limit:
                continue
            if order.received_date <= limit - self.window:
                continue
            if "order.review" in order.notifications:
                continue
            try:
                order.notify_once_s(name="order.review")
            except Exception as exception:
                self.logger.warning(
                    "Problem asking opinion of order %s - %s ..."
                    % (order.reference, exception)
                )
                continue
            self.logger.info("Asked opinion of order %s ..." % order.reference)
