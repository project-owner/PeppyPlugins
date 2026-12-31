import html
import json
import logging
import os
import random
import re
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
import pygame
import unicodedata

from ui.container import Container
from screensaver.screensaver import Screensaver, PLUGIN_CONFIGURATION
from util.keys import UTF8
from util.config import CURRENT, LABELS, LANGUAGE, LOADING, NEWS
from util.qrutil import render_qr_surface

BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_NON_PRINTABLE_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffd]")

def _strip_html(raw_text):
    """Removes HTML tags and decodes HTML entities into clean plain text."""
    if not raw_text:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", raw_text)
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_rgb(value, default=(0, 255, 65)):
    """Parses 'R, G, B' config strings into an integer 3-tuple."""
    try:
        parts = [int(x.strip()) for x in str(value).split(",")]
        if len(parts) == 3:
            return tuple(max(0, min(255, c)) for c in parts)
    except Exception:
        pass
    return default


def _local_name(tag):
    """Strips XML namespace prefix '{...}' from an ElementTree tag."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag

def decode_feed_bytes(raw_bytes, content_type=""):
    """Decodes raw HTTP feed bytes cleanly using XML declaration, Content-Type charset, or fallbacks."""
    if not raw_bytes:
        return ""

    head = raw_bytes[:256].decode("ascii", errors="ignore")
    xml_enc = None
    m_xml = re.search(r'encoding=["\']([A-Za-z0-9._-]+)["\']', head, re.IGNORECASE)
    if m_xml:
        xml_enc = m_xml.group(1)

    http_enc = None
    m_http = re.search(r"charset=([A-Za-z0-9._-]+)", content_type or "", re.IGNORECASE)
    if m_http:
        http_enc = m_http.group(1)

    candidates = []
    for enc in (xml_enc, http_enc, "utf-8", "cp1252", "iso-8859-1", "cp1251"):
        if enc and enc.lower() not in [c.lower() for c in candidates]:
            candidates.append(enc)

    for enc in candidates:
        try:
            text = raw_bytes.decode(enc)
            if "\ufffd" not in text:
                return text
        except (UnicodeDecodeError, LookupError):
            continue

    return raw_bytes.decode("utf-8", errors="ignore")

def is_clean_printable(text):
    """Returns True if text contains no non-printable control chars, replacement chars, or unassigned glyphs."""
    if not text or not isinstance(text, str):
        return False
    if _NON_PRINTABLE_RE.search(text):
        return False
    for ch in text:
        if ch in ("\t", "\n", "\r"):
            continue
        cat = unicodedata.category(ch)
        if cat in ("Cc", "Cs", "Co", "Cn"):
            return False
    return True

class News(Container, Screensaver):
    """3D Matrix digital rain RSS news screensaver with interactive overlay."""

    def __init__(self, util):
        self.util = util
        self.config = util.config
        self.name = NEWS
        plugin_folder = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

        Screensaver.__init__(self, self.name, util, self.name, has_exit_area=True)
        self.bg_color = _parse_rgb(
            self._get_str("background.color", "0, 0, 0"), (0, 0, 0)
        )
        Container.__init__(
            self, util, bounding_box=util.screen_rect, background=self.bg_color
        )

        self.animated = False
        self.feeds_file = os.path.join(plugin_folder, "active-feeds.json")
        self.feeds_mtime = 0.0

        self.rss_refresh_minutes = self._get_float("rss.refresh.minutes", 20.0)
        self.max_items_per_feed = self._get_int("max.items.per.feed", 15)
        self.filter_by_language = self._get_bool("filter.by.language", True)
        self.depth_layers = max(2, self._get_int("depth.layers", 3))
        self.max_streams = max(4, self._get_int("max.streams", 18))
        self.base_speed = self._get_float("base.speed", 4.2)
        self.min_font_size = self._get_int("min.font.size", 16)
        self.max_font_size = self._get_int("max.font.size", 34)
        self.fg_color = _parse_rgb(
            self._get_str("foreground.color", "0, 255, 65"), (0, 255, 65)
        )
        self.overlay_scroll_speed = self._get_float("overlay.scroll.speed", 1.0)
        self.overlay_show_qr = self._get_bool("overlay.show.qr", True)

        self.layer_fonts = []
        self.layer_colors = []
        self.layer_speeds = []
        self._init_depth_layers()

        self.articles = []
        self.articles_lock = threading.Lock()
        self.active_streams = []
        self.running = False
        self.fetch_thread = None
        self.last_fetch_time = 0.0
        self.web_send_json = None

        self.overlay_article = None
        self.overlay_text_surface = None
        self.overlay_qr_surface = None
        self.overlay_scroll_y = 0.0
        self.overlay_rect = None
        self.overlay_body_rect = None

    def _get_str(self, key, default):
        try:
            return self.plugin_config_file.get(PLUGIN_CONFIGURATION, key)
        except Exception:
            return default

    def _get_int(self, key, default):
        try:
            return int(self._get_str(key, default))
        except Exception:
            return default

    def _get_float(self, key, default):
        try:
            return float(self._get_str(key, default))
        except Exception:
            return default

    def _get_bool(self, key, default):
        val = str(self._get_str(key, default)).strip().lower()
        if val in ("true", "1", "yes", "on"):
            return True
        if val in ("false", "0", "no", "off"):
            return False
        return default

    def _init_depth_layers(self):
        """Scales Matrix feed font sizes and speeds proportionally to screen resolution."""
        w, h = self.bounding_box.width, self.bounding_box.height
        # Scale smoothly for any resolution (320x240, 480x320, 800x480, 1280x720, 1920x1080)
        res_scale = min(w / 800.0, h / 480.0)
        min_sz = max(12, int(round(self.min_font_size * 1.15 * res_scale)))
        max_sz = max(min_sz + 6, int(round(self.max_font_size * 1.15 * res_scale)))

        for layer in range(self.depth_layers):
            t = layer / float(self.depth_layers - 1)
            font_size = int(round(min_sz + t * (max_sz - min_sz)))
            brightness = 0.32 + 0.68 * (t ** 1.3)
            color = tuple(int(c * brightness) for c in self.fg_color)
            speed = (0.45 + 0.75 * t) * self.base_speed * max(0.5, res_scale)

            self.layer_fonts.append(self.util.get_font(font_size))
            self.layer_colors.append(color)
            self.layer_speeds.append(speed)

    def _load_active_feeds(self):
        """Loads active-feeds.json and matches Peppy's active language (e.g. English-USA -> English)."""
        if not os.path.exists(self.feeds_file):
            logging.debug(f"News active-feeds.json not found: {self.feeds_file}")
            return []

        try:
            self.feeds_mtime = os.path.getmtime(self.feeds_file)
            with open(self.feeds_file, "r", encoding=UTF8) as f:
                feeds = json.load(f)
        except Exception as exc:
            logging.debug(f"News failed to read active-feeds.json: {exc}")
            return []

        if self.filter_by_language:
            current_lang = self.config.get(CURRENT, {}).get(LANGUAGE, "")
            base_lang = current_lang.split("-")[0].strip().lower()
            if base_lang:
                filtered = [
                    item
                    for item in feeds
                    if item.get("language", "").split("-")[0].strip().lower() == base_lang
                ]
                if filtered:
                    return filtered

        return feeds

    def _parse_feed_xml(self, xml_bytes, feed_meta):
        """Parses RSS 2.0 or Atom XML bytes with sanitization and regex fallback."""
        items = []
        topic = feed_meta.get("topic", "News")
        source = feed_meta.get("name", "RSS")
        xml_text = xml_bytes.decode("utf-8", errors="replace")

        sanitized = re.sub(
            r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)",
            "&amp;",
            xml_text,
        )

        try:
            root = ET.fromstring(sanitized)

            # RSS 2.0 (<item>)
            rss_items = [el for el in root.iter() if _local_name(el.tag) == "item"]
            for node in rss_items[: self.max_items_per_feed]:
                title = ""
                link = ""
                desc = ""
                for child in node:
                    tag = _local_name(child.tag)
                    if tag == "title" and not title:
                        title = _strip_html(child.text)
                    elif tag == "link" and not link:
                        link = (child.text or "").strip()
                    elif tag in ("description", "encoded") and not desc:
                        desc = _strip_html(child.text)
                if title:
                    items.append({
                        "topic": topic,
                        "source": source,
                        "title": title,
                        "summary": desc or title,
                        "url": link,
                    })

            if items:
                return items

            # Atom (<entry>)
            entries = [el for el in root.iter() if _local_name(el.tag) == "entry"]
            for node in entries[: self.max_items_per_feed]:
                title = ""
                link = ""
                summary = ""
                for child in node:
                    tag = _local_name(child.tag)
                    if tag == "title" and not title:
                        title = _strip_html(child.text)
                    elif tag == "link" and not link:
                        if child.attrib.get("rel", "alternate") == "alternate":
                            link = (child.attrib.get("href") or "").strip()
                    elif tag in ("content", "summary") and not summary:
                        summary = _strip_html(child.text)
                if title:
                    items.append({
                        "topic": topic,
                        "source": source,
                        "title": title,
                        "summary": summary or title,
                        "url": link,
                    })
            return items
        except ET.ParseError:
            for block in re.findall(r"<item\b[^>]*>(.*?)</item>", xml_text, re.S)[
                : self.max_items_per_feed
            ]:
                t_m = re.search(
                    r"<title[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", block, re.S
                )
                l_m = re.search(
                    r"<link[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", block, re.S
                )
                d_m = re.search(
                    r"<description[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>",
                    block,
                    re.S,
                )
                title = _strip_html(t_m.group(1)) if t_m else ""
                if title:
                    items.append({
                        "topic": topic,
                        "source": source,
                        "title": title,
                        "summary": _strip_html(d_m.group(1)) if d_m else title,
                        "url": (l_m.group(1) if l_m else "").strip(),
                    })
            return items

    def _fetch_single_feed(self, feed_meta):
        """Fetches and parses one RSS/Atom feed with encoding detection and printable text filtering."""
        url = (feed_meta.get("url") or "").strip()
        if not url:
            return []

        topic = feed_meta.get("topic") or "News"
        source = feed_meta.get("name") or url

        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": BROWSER_USER_AGENT},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw_bytes = resp.read()
                content_type = resp.headers.get("Content-Type", "")
        except Exception as exc:
            logging.debug(f"News feed fetch failed ({url}): {exc}")
            return []

        xml_text = decode_feed_bytes(raw_bytes, content_type)
        if not xml_text:
            return []

        xml_text = re.sub(
            r'(<\?xml[^>]+)\s+encoding=["\'][^"\']+["\']',
            r"\1",
            xml_text,
            count=1,
            flags=re.IGNORECASE,
        )
        xml_text = re.sub(
            r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)",
            "&amp;",
            xml_text,
        )

        try:
            root = ET.fromstring(xml_text)
        except Exception as exc:
            logging.debug(f"News feed XML parse failed ({url}): {exc}")
            return []

        results = []

        # RSS 2.0 (<item>)
        rss_items = [el for el in root.iter() if _local_name(el.tag) == "item"]
        for node in rss_items:
            if len(results) >= self.max_items_per_feed:
                break
            title = ""
            link = ""
            desc = ""
            for child in node:
                tag = _local_name(child.tag)
                if tag == "title" and not title:
                    title = _strip_html(child.text)
                elif tag == "link" and not link:
                    link = (child.text or "").strip()
                elif tag in ("description", "encoded") and not desc:
                    desc = _strip_html(child.text)

            if not title or not is_clean_printable(title):
                continue
            if desc and not is_clean_printable(desc):
                desc = ""

            results.append(
                {
                    "topic": topic,
                    "source": source,
                    "title": title,
                    "summary": desc or title,
                    "url": link or url,
                }
            )

        if results:
            return results

        # Atom (<entry>)
        entries = [el for el in root.iter() if _local_name(el.tag) == "entry"]
        for node in entries:
            if len(results) >= self.max_items_per_feed:
                break
            title = ""
            link = ""
            summary = ""
            for child in node:
                tag = _local_name(child.tag)
                if tag == "title" and not title:
                    title = _strip_html(child.text)
                elif tag == "link" and not link:
                    if child.attrib.get("rel", "alternate") == "alternate":
                        link = (child.attrib.get("href") or "").strip()
                elif tag in ("content", "summary") and not summary:
                    summary = _strip_html(child.text)

            if not title or not is_clean_printable(title):
                continue
            if summary and not is_clean_printable(summary):
                summary = ""

            results.append(
                {
                    "topic": topic,
                    "source": source,
                    "title": title,
                    "summary": summary or title,
                    "url": link or url,
                }
            )

        return results

    def _fetch_all_feeds(self):
        """Fetches active feeds concurrently and streams batches into self.articles immediately."""
        feeds = self._load_active_feeds()
        logging.debug(f"News screensaver loaded {len(feeds)} active feeds")
        if not feeds:
            return

        collected = []
        sent_initial_web = False
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(self._fetch_single_feed, meta) for meta in feeds]
            for fut in as_completed(futures):
                if not self.running:
                    return
                batch = fut.result()
                if batch:
                    collected.extend(batch)
                    with self.articles_lock:
                        if len(self.articles) < 30:
                            self.articles.extend(batch)
                    if not sent_initial_web:
                        sent_initial_web = True
                        self._broadcast_web_state()

        logging.debug(f"News screensaver fetched {len(collected)} articles")
        if collected:
            random.shuffle(collected)
            with self.articles_lock:
                self.articles = collected
            self.last_fetch_time = time.time()
            self._broadcast_web_state()

    def _background_loop(self):
        """Periodically fetches RSS feeds and watches for active-feeds.json edits."""
        refresh_sec = max(60.0, self.rss_refresh_minutes * 60.0)
        while self.running:
            file_changed = False
            try:
                if os.path.exists(self.feeds_file):
                    if os.path.getmtime(self.feeds_file) != self.feeds_mtime:
                        file_changed = True
            except Exception:
                pass

            if file_changed or (time.time() - self.last_fetch_time) >= refresh_sec:
                self._fetch_all_feeds()

            for _ in range(20):
                if not self.running:
                    break
                time.sleep(0.25)

    def _is_position_clear(self, candidate_rect, layer, speed, initial_spread):
        """
        Ensures streams on the same or adjacent depth layers (similar colors)
        do not overlap vertically at spawn time or overtake each other on screen.
        """
        v_pad = 6
        h_gap = 45
        cand_top = candidate_rect.top - v_pad
        cand_bottom = candidate_rect.bottom + v_pad

        for other in self.active_streams:
            if abs(other["layer"] - layer) > 1:
                continue

            other_rect = other["rect"]
            if cand_bottom <= other_rect.top or cand_top >= other_rect.bottom:
                continue

            if initial_spread:
                if not (
                    candidate_rect.right + h_gap < other_rect.left
                    or candidate_rect.left > other_rect.right + h_gap
                ):
                    return False
            else:
                if candidate_rect.left < other_rect.right + h_gap:
                    return False

                if speed > other["speed"]:
                    time_to_exit = candidate_rect.right / max(0.1, speed)
                    other_right_at_exit = other_rect.right - (
                        other["speed"] * time_to_exit
                    )
                    if other_right_at_exit + h_gap > 0:
                        return False

        return True

    def _spawn_stream(self, initial_spread=False):
        """Creates a non-overlapping horizontal Matrix feed stream on a 3D depth layer."""
        with self.articles_lock:
            if self.articles:
                article = random.choice(self.articles)
                is_placeholder = False
            else:
                loading_text = (
                    self.config.get(LABELS, {}).get(LOADING, "Loading") + "..."
                )
                article = {
                    "topic": "News",
                    "source": "Peppy Player",
                    "title": loading_text,
                    "summary": "",
                    "url": "",
                }
                is_placeholder = True

        layer = random.randint(0, self.depth_layers - 1)
        font = self.layer_fonts[layer]
        color = self.layer_colors[layer]
        speed = self.layer_speeds[layer] * random.uniform(0.92, 1.08)

        surface = font.render(article["title"], True, color)
        w, h = surface.get_width(), surface.get_height()
        max_y = max(4, self.bounding_box.height - h - 4)

        for _ in range(20):
            y = random.randint(4, max_y)
            x = (
                float(random.randint(0, self.bounding_box.width))
                if initial_spread
                else float(self.bounding_box.width + random.randint(20, 180))
            )
            rect = pygame.Rect(int(x), y, w, h)
            if self._is_position_clear(rect, layer, speed, initial_spread):
                return {
                    "article": article,
                    "placeholder": is_placeholder,
                    "layer": layer,
                    "surface": surface,
                    "x": x,
                    "y": y,
                    "speed": speed,
                    "rect": rect,
                }

        return None

    def _open_overlay(self, article):
        """Builds the full-screen semi-transparent article overlay with fitted text and QR code."""
        self.overlay_article = article
        self.overlay_scroll_y = 0.0

        w, h = self.bounding_box.width, self.bounding_box.height
        self.overlay_rect = pygame.Rect(0, 0, w, h)

        pad_x = int(w * 0.07)
        pad_y = int(h * 0.08)

        qr_size = 0
        self.overlay_qr_surface = None
        if self.overlay_show_qr and article.get("url"):
            target_qr = min(140, int((h - 2 * pad_y) * 0.42))
            self.overlay_qr_surface = render_qr_surface(
                article["url"], target_qr, self.fg_color, self.bg_color
            )
            if self.overlay_qr_surface:
                qr_size = self.overlay_qr_surface.get_width()

        scale = max(0.65, h / 480.0)
        body_font = self.util.get_font(max(12, int(16 * scale)))
        line_h = body_font.get_linesize() + 2
        text_area_w = w - 2 * pad_x - (qr_size + 16 if qr_size else 0)
        text_area_h = h - 2 * pad_y
        max_lines = max(1, text_area_h // line_h)

        header_lines = [
            f"[{article['topic'].upper()}]  {article['source']}",
            article["title"],
            "-" * 36,
        ]
        wrapped_lines = []
        for raw_line in header_lines + [article["summary"]]:
            words = raw_line.split(" ")
            current = ""
            for word in words:
                test = f"{current} {word}".strip()
                if body_font.size(test)[0] <= text_area_w:
                    current = test
                else:
                    if current:
                        wrapped_lines.append(current)
                    current = word
            if current:
                wrapped_lines.append(current)
            wrapped_lines.append("")

        while wrapped_lines and wrapped_lines[-1] == "":
            wrapped_lines.pop()

        if len(wrapped_lines) > max_lines:
            wrapped_lines = wrapped_lines[:max_lines]
            while wrapped_lines and wrapped_lines[-1] == "":
                wrapped_lines.pop()
            if wrapped_lines:
                last_line = wrapped_lines[-1].rstrip(" .")
                while last_line and body_font.size(last_line + "...")[0] > text_area_w:
                    last_line = last_line[:-1].rstrip()
                wrapped_lines[-1] = (last_line + "...") if last_line else "..."

        total_h = max(line_h, len(wrapped_lines) * line_h)
        self.overlay_text_surface = pygame.Surface(
            (text_area_w, total_h), pygame.SRCALPHA
        )
        for idx, line in enumerate(wrapped_lines):
            color = (
                self.fg_color
                if idx >= 2
                else tuple(min(255, int(c * 1.15)) for c in self.fg_color)
            )
            line_surf = body_font.render(line, True, color)
            self.overlay_text_surface.blit(line_surf, (0, idx * line_h))

        self.overlay_body_rect = pygame.Rect(
            pad_x,
            pad_y,
            text_area_w,
            text_area_h,
        )

    def _close_overlay(self):
        self.overlay_article = None
        self.overlay_text_surface = None
        self.overlay_qr_surface = None

    def _draw_overlay(self, screen):
        """Draws a full-screen semi-transparent article overlay with scrolling text."""
        backdrop = pygame.Surface(
            (self.bounding_box.width, self.bounding_box.height), pygame.SRCALPHA
        )
        backdrop.fill((*self.bg_color, 195))
        screen.blit(backdrop, (0, 0))

        if self.overlay_text_surface and self.overlay_body_rect:
            max_scroll = max(
                0,
                self.overlay_text_surface.get_height()
                - self.overlay_body_rect.height,
            )
            if max_scroll > 0:
                self.overlay_scroll_y += self.overlay_scroll_speed
                if self.overlay_scroll_y > max_scroll + 40:
                    self.overlay_scroll_y = 0.0

            crop = pygame.Rect(
                0,
                int(min(max_scroll, self.overlay_scroll_y)),
                self.overlay_body_rect.width,
                min(
                    self.overlay_body_rect.height,
                    self.overlay_text_surface.get_height(),
                ),
            )
            screen.blit(self.overlay_text_surface, self.overlay_body_rect.topleft, crop)

        if self.overlay_qr_surface:
            qr_x = self.bounding_box.width - self.overlay_qr_surface.get_width() - 20
            qr_y = self.bounding_box.height - self.overlay_qr_surface.get_height() - 20
            screen.blit(self.overlay_qr_surface, (qr_x, qr_y))

    def start(self):
        """Starts the screensaver and background RSS fetching thread."""
        self.running = True
        self._close_overlay()
        self.active_streams = []
        self.last_fetch_time = 0.0
        self.fetch_thread = threading.Thread(
            target=self._background_loop, daemon=True
        )
        self.fetch_thread.start()
        self._broadcast_web_state()

    def stop(self):
        """Stops the screensaver and releases active streams."""
        self.running = False
        self._close_overlay()
        self.active_streams = []

    def is_exit_clicked(self, event=None):
        """
        Called by ScreensaverDispatcher.cancel_screensaver(event) on click/tap.
        Returns False if a headline or the open overlay was tapped (keeping the
        screensaver active), or True if empty background was tapped to exit.
        """
        if event is None or not hasattr(event, "pos"):
            return True

        pos = event.pos

        if self.overlay_article is not None:
            self._close_overlay()
            return False

        for stream in sorted(
            self.active_streams, key=lambda s: s["layer"], reverse=True
        ):
            if not stream.get("placeholder") and stream["rect"].collidepoint(pos):
                self._open_overlay(stream["article"])
                return False

        return True

    def refresh(self, init=False):
        """Initial screen clear on screensaver start and Web UI sync."""
        if init:
            screen = self.util.pygame_screen
            screen.fill(self.bg_color)
            self._broadcast_web_state()
            return self.bounding_box
        return None

    def update(self):
        """Called every frame by EventDispatcher when refresh() returns None."""
        if not self.running:
            return None

        screen = self.util.pygame_screen
        screen.fill(self.bg_color)

        with self.articles_lock:
            has_articles = bool(self.articles)

        target_streams = self.max_streams if has_articles else 1
        if len(self.active_streams) < target_streams:
            initial = len(self.active_streams) == 0
            new_stream = self._spawn_stream(initial_spread=initial)
            if new_stream:
                self.active_streams.append(new_stream)

        if self.overlay_article is None:
            surviving = []
            for stream in self.active_streams:
                stream["x"] -= stream["speed"]
                stream["rect"].x = int(stream["x"])
                if stream["rect"].right > 0:
                    surviving.append(stream)
            self.active_streams = surviving

        for stream in sorted(self.active_streams, key=lambda s: s["layer"]):
            screen.blit(stream["surface"], (stream["rect"].x, stream["rect"].y))

        if self.overlay_article is not None:
            self._draw_overlay(screen)

        return self.bounding_box

    def set_web(self, send_json):
        """Called by ScreensaverDispatcher to bind/unbind Web UI JSON sender."""
        self.web_send_json = send_json
        if send_json and self.running:
            self._broadcast_web_state()

    def _broadcast_web_state(self):
        """Sends lightweight config and article JSON (zero images) to Web UI."""
        if not self.web_send_json:
            return
        loading_text = self.config.get(LABELS, {}).get(LOADING, "Loading") + "..."
        try:
            self.web_send_json({
                "command": "news_config",
                "width": self.bounding_box.width,
                "height": self.bounding_box.height,
                "fg_color": list(self.fg_color),
                "bg_color": list(self.bg_color),
                "depth_layers": self.depth_layers,
                "max_streams": self.max_streams,
                "base_speed": self.base_speed,
                "min_font_size": self.min_font_size,
                "max_font_size": self.max_font_size,
                "overlay_show_qr": self.overlay_show_qr,
                "loading_text": loading_text,
            })
            with self.articles_lock:
                articles_copy = list(self.articles)
            if articles_copy:
                self.web_send_json({
                    "command": "news_articles",
                    "articles": articles_copy,
                })
        except Exception:
            pass
