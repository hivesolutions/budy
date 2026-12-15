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

import appier

ADMIN_UI_PREFIX = "admin-ui"
""" The prefix path for the Admin UI static files,
relative to the application's static directory """


class AdminUIController(appier.Controller):
    """
    Controller responsible for serving the Budy Admin UI
    single page application (SPA) built with React and
    TypeScript.

    The built static files are expected to be located in
    the `static/admin-ui` directory within the package.
    """

    @appier.route("/admin-ui", "GET")
    @appier.route("/admin-ui/", "GET")
    def admin_ui(self):
        return self._serve_index()

    @appier.route("/admin-ui/<regex('.+'):path>", "GET")
    def admin_ui_path(self, path):
        # tries to serve the requested static file, only when it's
        # inside of the admin UI directory (so that nothing is told
        # about the files outside of it), and if it does not exist
        # falls back to the index file to support client-side routing
        base_path = os.path.normpath(
            os.path.join(self.owner.static_path, ADMIN_UI_PREFIX)
        )
        static_path = os.path.normpath(os.path.join(base_path, path))
        is_inside = static_path.startswith(base_path + os.sep)
        if is_inside and os.path.isfile(static_path):
            resource = os.path.relpath(static_path, self.owner.static_path)
            return self.send_static(resource, cache=True)
        return self._serve_index()

    def _serve_index(self):
        """
        Serves the main `index.html` file for the SPA,
        this is the entry point for the admin UI application.

        :rtype: String
        :return: The contents of the index HTML file.
        """

        resource = os.path.join(ADMIN_UI_PREFIX, "index.html")
        static_path = os.path.join(self.owner.static_path, resource)
        if not os.path.isfile(static_path):
            raise appier.NotFoundError(message="Admin UI not built")
        return self.send_static(resource)
