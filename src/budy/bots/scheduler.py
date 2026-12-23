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

from . import omni_bot
from . import pickup_bot
from . import review_bot
from . import tracking_bot

LOOP_TIMEOUT = 30.0
""" The time value to be used to sleep the main sequence
loop between ticks, this value should not be too small
to spend many resources or to high to create a long set
of time between external interactions """

IMPORT_TIMEOUT = 900.0
""" The time value to be used to sleep the import sequence
loop between ticks, much shorter than the main one, so that
the paid orders are imported into Omni soon after their
payment, apart from the (longer) sync of the products """


class Scheduler(appier.Scheduler):
    def __init__(self, owner, *args, **kwargs):
        appier.Scheduler.__init__(self, owner, timeout=LOOP_TIMEOUT, *args, **kwargs)
        self.omni_bot = omni_bot.OmniBot(owner=owner, **kwargs)
        self.tracking_bot = tracking_bot.TrackingBot(owner=owner, **kwargs)
        self.pickup_bot = pickup_bot.PickupBot(owner=owner, **kwargs)
        self.review_bot = review_bot.ReviewBot(owner=owner, **kwargs)

    def tick(self):
        appier.Scheduler.tick(self)

        # ticks every bot on its own, so that the failure of a bot (eg: the
        # Omni bot with Omni unreachable) doesn't keep the following ones
        # (eg: the reminders and expiry of the pickups) from running
        for bot in (self.omni_bot, self.tracking_bot, self.pickup_bot, self.review_bot):
            try:
                bot.tick()
            except Exception as exception:
                self.logger.warn(
                    "Problem ticking %s - %s ..." % (bot.__class__.__name__, exception)
                )


class ImportScheduler(appier.Scheduler):
    def __init__(self, owner, *args, **kwargs):
        appier.Scheduler.__init__(self, owner, timeout=IMPORT_TIMEOUT, *args, **kwargs)

        # sets the timeout of the import loop from its own configuration
        # value, as the scheduler sets the generic one (of the main loop)
        # for every scheduler, and runs an Omni bot of its own, so that the
        # import shares no Omni client with the sync of the products, that
        # spaces the retries of a failed import by (at least) that timeout
        self.timeout = appier.conf(
            "OMNI_BOT_IMPORT_TIMEOUT", IMPORT_TIMEOUT, cast=float
        )
        self.omni_bot = omni_bot.OmniBot(
            owner=owner, retry_delay=self.timeout, **kwargs
        )

    def tick(self):
        appier.Scheduler.tick(self)
        self.omni_bot.tick_import()
