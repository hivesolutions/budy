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
import shutil
import logging
import tempfile
import unittest

import appier

import budy


class AdminUITest(unittest.TestCase):
    def setUp(self):
        self.app = budy.BudyApp(level=logging.ERROR)
        self.static_path = self.app.static_path
        self.app.static_path = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.app.static_path)
        self.app.static_path = self.static_path
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_admin_ui(self):
        response = self.app.get("/admin-ui")

        self.assertEqual(response.code, 404)
        self.assertIn(b"Admin UI not built", response.data)

        self._build()

        response = self.app.get("/admin-ui")

        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"<html>index</html>")

        response = self.app.get("/admin-ui/")

        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"<html>index</html>")

    def test_admin_ui_path(self):
        response = self.app.get("/admin-ui/orders")

        self.assertEqual(response.code, 404)

        self._build()

        response = self.app.get("/admin-ui/index.js")

        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"console.log('index');")

        response = self.app.get("/admin-ui/orders")

        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"<html>index</html>")

        response = self.app.get("/admin-ui/orders/123")

        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"<html>index</html>")

        response = self.app.get("/admin-ui/admin-ui.js")

        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"<html>index</html>")

    def test_admin_ui_path_outside(self):
        self._build()

        with open(os.path.join(self.app.static_path, "secret.txt"), "wb") as file:
            file.write(b"secret")

        # the paths outside of the admin UI directory are all answered
        # with the index, the existing files (inside or outside of the
        # static directory) as the missing ones, so that nothing is told
        # about them (e.g. if a file exists in the server)
        for path in (
            "/admin-ui/../secret.txt",
            "/admin-ui/../../../../../../etc/passwd",
            "/admin-ui/../../../../../../etc/missing",
            "/admin-ui//etc/passwd",
            "/admin-ui/./../admin-ui/../secret.txt",
        ):
            response = self.app.get(path)

            self.assertEqual(response.code, 200, path)
            self.assertEqual(response.data, b"<html>index</html>", path)

        response = self.app.get("/admin-ui/./index.js")

        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"console.log('index');")

    def _build(self):
        path = os.path.join(self.app.static_path, "admin-ui")
        os.makedirs(path)
        with open(os.path.join(path, "index.html"), "wb") as file:
            file.write(b"<html>index</html>")
        with open(os.path.join(path, "index.js"), "wb") as file:
            file.write(b"console.log('index');")
