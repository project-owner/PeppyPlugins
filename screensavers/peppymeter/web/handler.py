# Copyright 2026 Peppy Player peppy.player@gmail.com
#
# This file is part of Peppy Player.
#
# Peppy Player is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Peppy Player is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Peppy Player. If not, see <http://gnu.org>.

import json
import os
import re
from tornado.web import RequestHandler

from util.keys import UTF8

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
IMAGES_DIR = os.path.join(PLUGIN_DIR, "images")
RES_PATTERN = re.compile(r"^\d+x\d+$")

class PeppymeterFoldersHandler(RequestHandler):
    """Returns available resolution skin folders under screensaver/peppymeter/images."""

    def initialize(self, peppy):
        self.peppy = peppy

    def set_default_headers(self):
        self.set_header("Content-Type", "application/json; charset=UTF-8")

    def get(self):
        folders = []
        scan_dir = IMAGES_DIR if os.path.isdir(IMAGES_DIR) else PLUGIN_DIR
        if os.path.isdir(scan_dir):
            for entry in os.scandir(scan_dir):
                if entry.is_dir() and RES_PATTERN.match(entry.name):
                    folders.append(entry.name)
        folders.sort(key=lambda s: tuple(int(x) for x in s.split("x")))
        self.write(json.dumps({"folders": folders}, ensure_ascii=False))

def get_routes(peppy):
    """Returns Tornado route tuples contributed by the peppyweather/peppymeter plugin."""
    return [
        (r"/api/peppymeter/folders", PeppymeterFoldersHandler, {"peppy": peppy}),
    ]
