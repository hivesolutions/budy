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
import logging
import unittest

import appier

import budy


class EasypayV2APITest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)

        # replaces the Easypay API of the orders with one that only keeps
        # the notifications, so that no scheduler and storage are started
        self.notifications = []
        self._get_api_easypay_v2 = budy.Order.__dict__["_get_api_easypay_v2"]
        api = appier.MockObject(
            notify_payment=lambda data: self.notifications.append(data)
        )
        budy.Order._get_api_easypay_v2 = staticmethod(lambda: api)

    def tearDown(self):
        budy.Order._get_api_easypay_v2 = self._get_api_easypay_v2
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_generic_notification(self):
        payload = dict(id="identifier", key="key", type="capture", status="success")

        response = self.app.post(
            "/api/easypay_v2/generic_notification",
            data=json.dumps(payload).encode("utf-8"),
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(self.notifications, [payload])

        response = self.app.post(
            "/api/easypay_v2/generic_notification",
            data=json.dumps(payload).encode("utf-8"),
            headers=[("X_EASYPAY_CODE", "code")],
        )

        self.assertEqual(response.code, 200)
        self.assertEqual(self.notifications, [payload, payload])

        try:
            appier.conf_s("EASYPAY_CODE", "code")

            for headers in (
                [],
                [("X_EASYPAY_CODE", "")],
                [("X_EASYPAY_CODE", "other")],
                [("X_EASYPAY_CODE", "CODE")],
                [("X_EASYPAY_CODE", "code ")],
                [("X_SEEPLUS_KEY", "code")],
            ):
                response = self.app.post(
                    "/api/easypay_v2/generic_notification",
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                )

                self.assertEqual(response.code, 401)
                self.assertEqual(len(self.notifications), 2)

            response = self.app.post(
                "/api/easypay_v2/generic_notification",
                data=json.dumps(payload).encode("utf-8"),
                headers=[("X_EASYPAY_CODE", "code")],
            )

            self.assertEqual(response.code, 200)
            self.assertEqual(self.notifications, [payload, payload, payload])
        finally:
            appier.conf_r("EASYPAY_CODE")
