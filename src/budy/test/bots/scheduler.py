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

import logging
import unittest

import appier

import budy


class SchedulerTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_tick(self):
        calls = []

        scheduler = budy.Scheduler(self.app)
        scheduler.omni_bot.tick = lambda: calls.append("omni")
        scheduler.omni_bot.tick_import = lambda: calls.append("import")
        scheduler.tracking_bot.tick = lambda: calls.append("tracking")
        scheduler.pickup_bot.tick = lambda: calls.append("pickup")
        scheduler.review_bot.tick = lambda: calls.append("review")
        scheduler.tick()

        self.assertEqual(calls, ["omni", "tracking", "pickup", "review"])

    def test_tick_failure(self):
        calls = []

        def tick_failure():
            raise appier.OperationalError(message="Omni is unavailable")

        # a bot that fails (eg: with Omni unreachable) doesn't keep the
        # following ones from ticking
        scheduler = budy.Scheduler(self.app)
        scheduler.omni_bot.tick = tick_failure
        scheduler.tracking_bot.tick = lambda: calls.append("tracking")
        scheduler.pickup_bot.tick = lambda: calls.append("pickup")
        scheduler.review_bot.tick = lambda: calls.append("review")
        scheduler.tick()

        self.assertEqual(calls, ["tracking", "pickup", "review"])


class ImportSchedulerTest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_init(self):
        scheduler = budy.ImportScheduler(self.app)

        self.assertEqual(scheduler.timeout, 900.0)
        self.assertEqual(scheduler.omni_bot.retry_delay, 900.0)
        self.assertNotEqual(scheduler.omni_bot, self.app.scheduler.omni_bot)

        try:
            # verifies that the timeout of the main loop (for the sync of the
            # products) is not used for the import loop, that has its own
            appier.conf_s("SCHEDULER_TIMEOUT", 10800)

            scheduler = budy.ImportScheduler(self.app)
            main_scheduler = budy.Scheduler(self.app)

            self.assertEqual(scheduler.timeout, 900.0)
            self.assertEqual(main_scheduler.timeout, 10800.0)

            appier.conf_s("OMNI_BOT_IMPORT_TIMEOUT", 60)

            scheduler = budy.ImportScheduler(self.app)

            self.assertEqual(scheduler.timeout, 60.0)
            self.assertEqual(scheduler.omni_bot.retry_delay, 60.0)
        finally:
            appier.conf_r("SCHEDULER_TIMEOUT")
            appier.conf_r("OMNI_BOT_IMPORT_TIMEOUT")

    def test_tick(self):
        calls = []

        scheduler = budy.ImportScheduler(self.app)
        scheduler.omni_bot.tick = lambda: calls.append("omni")
        scheduler.omni_bot.tick_import = lambda: calls.append("import")
        scheduler.tick()

        self.assertEqual(calls, ["import"])
