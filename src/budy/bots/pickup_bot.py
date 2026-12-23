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

from . import base


class PickupBot(base.Bot):
    def __init__(self, *args, **kwargs):
        base.Bot.__init__(self, *args, **kwargs)
        self.enabled = appier.conf("PICKUP_BOT_ENABLED", False, cast=bool)
        self.enabled = kwargs.get("enabled", self.enabled)

    def tick(self):
        if not self.enabled:
            return
        self.expire_pickups()
        self.remind_pickups()

    def expire_pickups(self):
        pickups = budy.Pickup.find_e(status="ready")
        for pickup in pickups:
            if not pickup.is_expired or pickup.is_delivered:
                continue
            try:
                pickup.expire_s()
            except Exception as exception:
                self.logger.warn(
                    "Problem expiring pickup %d - %s ..." % (pickup.id, exception)
                )
                continue
            self.logger.info("Expired pickup %d ..." % pickup.id)

    def remind_pickups(self):
        pickups = budy.Pickup.find_e(status="ready")
        for pickup in pickups:
            reminder = pickup.reminder
            if not reminder or pickup.is_delivered:
                continue
            try:
                pickup.notify_s(reminder)
            except Exception as exception:
                self.logger.warn(
                    "Problem reminding pickup %d - %s ..." % (pickup.id, exception)
                )
                continue
            self.logger.info("Sent %s for pickup %d ..." % (reminder, pickup.id))
