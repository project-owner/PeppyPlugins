# Copyright 2016-2026 Peppy Player peppy.player@gmail.com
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

from configparser import ConfigParser
import gzip
import json
import logging
import os
import threading
import time
from tornado.web import RequestHandler

from util.config import CURRENT, LANGUAGE
from util.keys import UTF8

try:
    from screensaver.news.desktop.catalogbuilder import CatalogBuilder
except Exception:
    try:
        from screensaver.news.catalogbuilder import CatalogBuilder
    except Exception:
        CatalogBuilder = None

PLUGIN_SECTION = "Plugin Configuration"
NEWS_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


class NewsHandler(RequestHandler):
    """REST API handler for News screensaver config, active feeds, and RSS catalog."""

    _update_lock = threading.Lock()
    _updating = False
    _status = {"status": "idle", "count": 0, "error": ""}

    def initialize(self, peppy):
        self.peppy = peppy
        self.util = peppy.util
        self.config = self.util.config
        self.news_dir = NEWS_DIR
        self.config_path = os.path.join(self.news_dir, "screensaver-config.txt")
        self.active_feeds_path = os.path.join(self.news_dir, "active-feeds.json")
        self.catalog_path = os.path.join(self.news_dir, "rss-catalog.json")
        self.catalog_gz_path = os.path.join(self.news_dir, "rss-catalog.json.gz")

    def set_default_headers(self):
        self.set_header("Content-Type", "application/json; charset=UTF-8")

    def get(self, action=""):
        action = (action or "").strip("/")
        if action == "config":
            self._handle_get_config()
        elif action == "catalog":
            self._handle_get_catalog()
        elif action == "catalog/status":
            self.write(
                json.dumps(
                    {
                        "updating": NewsHandler._updating,
                        **NewsHandler._status,
                    }
                )
            )
        else:
            self._handle_get_feeds()

    def post(self, action=""):
        action = (action or "").strip("/")
        if action == "config":
            self._handle_save_config()
        elif action == "catalog/update":
            self._handle_update_catalog()
        else:
            self._handle_save_feeds()

    def put(self, action=""):
        action = (action or "").strip("/")
        if action == "config":
            self._handle_save_config()
        else:
            self._handle_save_feeds()

    def _handle_get_config(self):
        cp = ConfigParser()
        if os.path.exists(self.config_path):
            cp.read(self.config_path, encoding=UTF8)
        sec = cp[PLUGIN_SECTION] if cp.has_section(PLUGIN_SECTION) else {}

        data = {
            "update.period": int(sec.get("update.period", 1)),
            "rss.refresh.minutes": float(sec.get("rss.refresh.minutes", 20)),
            "max.items.per.feed": int(sec.get("max.items.per.feed", 15)),
            "filter.by.language": sec.get("filter.by.language", "True").lower() == "true",
            "depth.layers": int(sec.get("depth.layers", 3)),
            "max.streams": int(sec.get("max.streams", 18)),
            "base.speed": float(sec.get("base.speed", 4.2)),
            "min.font.size": int(sec.get("min.font.size", 16)),
            "max.font.size": int(sec.get("max.font.size", 34)),
            "foreground.color": sec.get("foreground.color", "0, 255, 65"),
            "background.color": sec.get("background.color", "0, 0, 0"),
            "overlay.show.qr": sec.get("overlay.show.qr", "True").lower() == "true",
        }
        self.write(json.dumps(data))

    def _handle_save_config(self):
        try:
            body = json.loads(self.request.body.decode(UTF8))
            cp = ConfigParser()
            if os.path.exists(self.config_path):
                cp.read(self.config_path, encoding=UTF8)
            if not cp.has_section(PLUGIN_SECTION):
                cp.add_section(PLUGIN_SECTION)

            for key, val in body.items():
                cp.set(PLUGIN_SECTION, str(key), str(val))

            os.makedirs(self.news_dir, exist_ok=True)
            tmp_path = self.config_path + ".tmp"
            with open(tmp_path, "w", encoding=UTF8) as f:
                cp.write(f)
            os.replace(tmp_path, self.config_path)

            self.write(json.dumps({"status": "ok"}))
        except Exception as exc:
            logging.debug(f"Failed to save screensaver-config.txt: {exc}")
            self.set_status(500)
            self.write(json.dumps({"error": str(exc)}))

    def _handle_get_feeds(self):
        feeds = []
        if os.path.exists(self.active_feeds_path):
            try:
                with open(self.active_feeds_path, "r", encoding=UTF8) as f:
                    feeds = json.load(f)
            except Exception as exc:
                logging.debug(f"Failed to read active-feeds.json: {exc}")

        current_lang = self.config.get(CURRENT, {}).get(LANGUAGE, "English-USA")
        self.write(
            json.dumps(
                {
                    "current_language": current_lang,
                    "feeds": feeds if isinstance(feeds, list) else [],
                },
                ensure_ascii=False,
            )
        )

    def _handle_save_feeds(self):
        try:
            body = json.loads(self.request.body.decode(UTF8))
            feeds = body.get("feeds", body) if isinstance(body, dict) else body
            if not isinstance(feeds, list):
                self.set_status(400)
                self.write(json.dumps({"error": "Expected a list of feeds"}))
                return

            cleaned = []
            for item in feeds:
                if not isinstance(item, dict) or not item.get("url"):
                    continue
                cleaned.append(
                    {
                        "registry": str(item.get("registry", "Custom")).strip(),
                        "language": str(item.get("language", "English")).strip(),
                        "topic": str(item.get("topic", "News")).strip(),
                        "name": str(item.get("name", item["url"])).strip(),
                        "url": str(item["url"]).strip(),
                    }
                )

            os.makedirs(self.news_dir, exist_ok=True)
            tmp_path = self.active_feeds_path + ".tmp"
            with open(tmp_path, "w", encoding=UTF8) as f:
                json.dump(cleaned, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, self.active_feeds_path)

            self.write(json.dumps({"saved": len(cleaned), "feeds": cleaned}, ensure_ascii=False))
        except Exception as exc:
            logging.debug(f"Failed to save active-feeds.json: {exc}")
            self.set_status(500)
            self.write(json.dumps({"error": str(exc)}))

    @staticmethod
    def _flatten_catalog(raw_data):
        """Extracts feed entries from rss-catalog.json (Registry -> Language -> Topic -> [feeds])."""
        flat = []
        url_keys = ("url", "feed_url", "rss", "xmlUrl", "link")

        def _walk(node, path_keys):
            if isinstance(node, list):
                for item in node:
                    _walk(item, path_keys)
            elif isinstance(node, dict):
                found_url = None
                for uk in url_keys:
                    val = node.get(uk)
                    if isinstance(val, str) and val.strip().startswith("http"):
                        found_url = val.strip()
                        break

                if found_url:
                    reg = node.get("registry") or (path_keys[0] if len(path_keys) >= 1 else "Catalog")
                    lang = node.get("language") or (path_keys[1] if len(path_keys) >= 2 else "English")
                    topic = node.get("topic") or (path_keys[2] if len(path_keys) >= 3 else (path_keys[-1] if path_keys else "News"))
                    name = node.get("name") or node.get("title") or found_url
                    flat.append(
                        {
                            "registry": str(reg).strip(),
                            "language": str(lang).strip(),
                            "topic": str(topic).strip(),
                            "name": str(name).strip(),
                            "url": found_url,
                        }
                    )
                else:
                    for k, v in node.items():
                        if k in ("version", "generated_at", "total_feeds", "stats"):
                            continue
                        next_path = (
                            path_keys
                            if k in ("catalog", "registries", "feeds", "languages")
                            else path_keys + [str(k)]
                        )
                        _walk(v, next_path)

        _walk(raw_data, [])
        return flat

    def _handle_get_catalog(self):
        try:
            updated_at = None
            data = None
            if os.path.exists(self.catalog_gz_path):
                updated_at = int(os.path.getmtime(self.catalog_gz_path))
                with gzip.open(self.catalog_gz_path, "rt", encoding=UTF8) as f:
                    data = json.load(f)
            elif os.path.exists(self.catalog_path):
                updated_at = int(os.path.getmtime(self.catalog_path))
                with open(self.catalog_path, "r", encoding=UTF8) as f:
                    data = json.load(f)

            feeds = self._flatten_catalog(data) if data is not None else []
            raw_json = json.dumps(
                {
                    "feeds": feeds,
                    "updated_at": updated_at,
                },
                ensure_ascii=False,
            ).encode(UTF8)

            if "gzip" in self.request.headers.get("Accept-Encoding", ""):
                self.set_header("Content-Encoding", "gzip")
                self.write(gzip.compress(raw_json, compresslevel=6))
            else:
                self.write(raw_json)
        except Exception as exc:
            logging.debug(f"Failed to read rss-catalog.json.gz: {exc}")
            self.set_status(500)
            self.write(json.dumps({"error": str(exc)}))

    def _handle_update_catalog(self):
        if CatalogBuilder is None:
            self.set_status(500)
            self.write(json.dumps({"error": "CatalogBuilder module not available"}))
            return

        with NewsHandler._update_lock:
            if NewsHandler._updating:
                self.write(json.dumps({"status": "running", "updating": True}))
                return
            NewsHandler._updating = True
            NewsHandler._status = {"status": "running", "count": 0, "error": ""}

        def _worker():
            try:
                builder = CatalogBuilder(output_path=self.catalog_gz_path, compress=True)
                stats = builder.build()
                if isinstance(stats, dict) and "total_feeds" in stats:
                    count = stats["total_feeds"]
                else:
                    count = len(NewsHandler._flatten_catalog(stats))
                NewsHandler._status = {
                    "status": "done",
                    "count": count,
                    "error": "",
                    "finished_at": int(time.time()),
                }
            except Exception as exc:
                logging.debug(f"CatalogBuilder failed: {exc}")
                NewsHandler._status = {
                    "status": "error",
                    "count": 0,
                    "error": str(exc),
                }
            finally:
                NewsHandler._updating = False

        threading.Thread(target=_worker, daemon=True).start()
        self.write(json.dumps({"status": "started", "updating": True}))


def get_routes(peppy):
    """Returns Tornado route tuples contributed by the news plugin."""
    return [
        (r"/api/news/?(.*)", NewsHandler, {"peppy": peppy}),
    ]
