#!/usr/bin/env python3
"""
Utility class for building and updating the Peppy Player News screensaver
RSS catalog (rss-catalog.json or rss-catalog.json.gz) from open-source
CC0/open-data registries, normalized to Peppy Player's 9 languages.
Example:
python -m screensaver.news.catalogbuilder -o screensaver/news/rss-catalog.json
"""

import argparse
import gzip
import json
import os
import re
import threading
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import http.cookiejar

from screensaver.news.news import decode_feed_bytes, is_clean_printable
from concurrent.futures import ThreadPoolExecutor, as_completed

class CatalogBuilder:
    """Fetches, normalizes, and saves categorized RSS feeds across 9 languages."""

    SUPPORTED_LANGUAGES = [
        "Czech",
        "Dutch",
        "English",
        "French",
        "German",
        "Italian",
        "Polish",
        "Russian",
        "Spanish",
    ]

    COUNTRY_TO_LANGUAGE = {
        "Australia": "English",
        "Canada": "English",
        "Ireland": "English",
        "United Kingdom": "English",
        "United States": "English",
        "France": "French",
        "Germany": "German",
        "Italy": "Italian",
        "Poland": "Polish",
        "Russia": "Russian",
        "Mexico": "Spanish",
        "Spain": "Spanish",
    }

    ISO3_TO_LANGUAGE = {
        "CZE": "Czech",
        "NLD": "Dutch",
        "BEL": "Dutch",
        "AUS": "English",
        "CAN": "English",
        "IRL": "English",
        "NZL": "English",
        "GBR": "English",
        "USA": "English",
        "FRA": "French",
        "DEU": "German",
        "AUT": "German",
        "CHE": "German",
        "ITA": "Italian",
        "POL": "Polish",
        "RUS": "Russian",
        "ARG": "Spanish",
        "CHL": "Spanish",
        "COL": "Spanish",
        "MEX": "Spanish",
        "ESP": "Spanish",
    }

    AWESOME_TOPICS = [
        "Android",
        "Apple",
        "Architecture",
        "Books",
        "Business & Economy",
        "Cars",
        "DIY",
        "Fashion",
        "Food",
        "Football",
        "Gaming",
        "History",
        "Interior design",
        "Movies",
        "Music",
        "News",
        "Personal finance",
        "Photography",
        "Programming",
        "Science",
        "Space",
        "Sports",
        "Startups",
        "Tech",
        "Travel",
        "UI - UX",
        "Web Development",
    ]

    RAW_HOST = "https://raw." + "githubusercontent.com"

    AWESOME_RAW_BASE = "/".join([
        RAW_HOST, "plenaryapp", "awesome-rss-feeds", "master"
    ])
    NEWS_LIST_JSON_URL = "/".join([
        RAW_HOST, "vandenbroucke", "rss-news-list", "master", "data", "news_list.json"
    ])
    TECH_RSS_OPML_URL = "/".join([
        RAW_HOST, "tuan3w", "awesome-tech-rss", "main", "feeds.opml"
    ])

    _build_lock = threading.Lock()

    def __init__(self, output_path=None, compress=None, verbose=False):
        if not output_path:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            output_path = os.path.join(base_dir, "rss-catalog.json.gz")
        self.output_path = output_path
        if compress is None:
            self.compress = str(output_path).lower().endswith(".gz")
        else:
            self.compress = bool(compress)
        self.verbose = verbose

    def _log(self, msg):
        if self.verbose:
            print(msg)

    def _fetch_url(self, url, timeout=20):
        req = urllib.request.Request(
            url, headers={"User-Agent": "PeppyPlayer-CatalogBuilder/1.0"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")

    _reddit_lock = threading.Lock()
    _opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )

    def _validate_feed(self, feed_entry):
        """Validates feed reachability, XML structure, and clean printable UTF-8 text."""
        name = (feed_entry.get("name") or "").strip()
        topic = (feed_entry.get("topic") or "").strip()
        url = (feed_entry.get("url") or "").strip()

        if not url:
            return None, "missing URL"
        if not is_clean_printable(name):
            return None, f"non-printable feed name ({name!r})"
        if not is_clean_printable(topic):
            return None, f"non-printable topic ({topic!r})"

        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )

        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

        try:
            with opener.open(req, timeout=12) as resp:
                raw_bytes = resp.read()
                content_type = resp.headers.get("Content-Type", "")
        except Exception as exc:
            return None, f"request error: {exc}"

        xml_text = decode_feed_bytes(raw_bytes, content_type)
        if not xml_text:
            return None, "empty or undecodable response"

        xml_text = xml_text.lstrip("\ufeff \t\r\n")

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
            return None, f"XML parse error: {exc}"

        items = [
            el for el in root.iter()
            if el.tag.split("}")[-1].lower() in ("item", "entry")
        ]
        if not items:
            return None, "no <item> or <entry> elements found"

        valid_titles = 0
        for item in items[:5]:
            title_text = ""
            for child in item:
                tag = child.tag.split("}")[-1].lower()
                if tag == "title" and child.text:
                    title_text = child.text.strip()
                    break
            if title_text:
                if not is_clean_printable(title_text):
                    return None, f"non-printable headline ({title_text!r})"
                valid_titles += 1

        if valid_titles == 0:
            return None, "entries have empty titles"

        return feed_entry, None

    def _validate_catalog(self, catalog, max_workers=16):
        """Concurrently validates all feeds in catalog, logs invalid ones, and prunes them."""
        tasks = []
        for reg, langs in catalog.items():
            for lang, topics in langs.items():
                for topic, feeds in topics.items():
                    for feed in feeds:
                        tasks.append((reg, lang, topic, feed))

        if not tasks:
            return

        self._log(f"4/4 Validating {len(tasks)} candidate feeds...")
        valid_set = set()
        invalid_count = 0

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            future_map = {
                pool.submit(
                    self._validate_feed,
                    {"name": feed["name"], "topic": topic, "url": feed["url"]},
                ): (reg, lang, topic, feed)
                for reg, lang, topic, feed in tasks
            }
            for fut in as_completed(future_map):
                reg, lang, topic, feed = future_map[fut]
                try:
                    checked, reason = fut.result()
                    if checked is not None:
                        valid_set.add((reg, lang, topic, feed["url"]))
                    else:
                        invalid_count += 1
                        self._log(
                            f"  [Invalid] [{lang} | {topic}] {feed['name']} ({feed['url']}) -> {reason}"
                        )
                except Exception as exc:
                    invalid_count += 1
                    self._log(
                        f"  [Invalid] [{lang} | {topic}] {feed['name']} ({feed['url']}) -> {exc}"
                    )

        self._log(
            f"Validation complete: {len(valid_set)} valid, {invalid_count} invalid removed."
        )

        for reg, langs in catalog.items():
            for lang, topics in langs.items():
                empty_topics = []
                for topic, feeds in topics.items():
                    kept = [
                        f for f in feeds if (reg, lang, topic, f["url"]) in valid_set
                    ]
                    if kept:
                        topics[topic] = kept
                    else:
                        empty_topics.append(topic)
                for topic in empty_topics:
                    del topics[topic]

    def build(self):
        """
        Fetches all registries, validates and sorts the catalog dictionary, and
        atomically writes it to self.output_path (gzipped or plain JSON).
        """
        if not self._build_lock.acquire(blocking=False):
            raise RuntimeError("A catalog update is already in progress.")

        try:
            registries = [
                "Awesome RSS Feeds",
                "Global News List",
                "Awesome Tech RSS",
            ]
            catalog = {
                reg: {lang: {} for lang in self.SUPPORTED_LANGUAGES}
                for reg in registries
            }

            self._load_awesome_rss(catalog)
            self._load_rss_news_list(catalog)
            self._load_awesome_tech_rss(catalog)
            self._validate_catalog(catalog)
            self._sort_catalog(catalog)

            per_registry_counts = {
                reg: sum(
                    len(feeds)
                    for lang in catalog[reg].values()
                    for feeds in lang.values()
                )
                for reg in registries
            }
            total_feeds = sum(per_registry_counts.values())

            if total_feeds == 0:
                raise RuntimeError(
                    "No feeds could be downloaded; existing catalog preserved."
                )

            parent_dir = os.path.dirname(os.path.abspath(self.output_path))
            os.makedirs(parent_dir, exist_ok=True)
            tmp_path = f"{self.output_path}.tmp"

            if self.compress:
                with gzip.open(tmp_path, "wt", encoding="utf-8") as f:
                    json.dump(catalog, f, ensure_ascii=False, separators=(",", ":"))
            else:
                with open(tmp_path, "w", encoding="utf-8") as f:
                    json.dump(catalog, f, ensure_ascii=False, indent=2)

            os.replace(tmp_path, self.output_path)

            return {
                "status": "ok",
                "output_path": self.output_path,
                "compressed": self.compress,
                "total_feeds": total_feeds,
                "per_registry": per_registry_counts,
                "size_bytes": os.path.getsize(self.output_path),
            }
        finally:
            self._build_lock.release()

    def _parse_opml_by_category(self, xml_text, default_topic="News"):
        topics = {}
        sanitized_xml = re.sub(
            r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)",
            "&amp;",
            xml_text,
        )
        try:
            root = ET.fromstring(sanitized_xml)
            body = root.find("body")
            if body is None:
                return topics

            for outline in body.findall("outline"):
                xml_url = outline.attrib.get("xmlUrl")
                if xml_url:
                    name = (
                        outline.attrib.get("title")
                        or outline.attrib.get("text")
                        or xml_url
                    ).strip()
                    topics.setdefault(default_topic, []).append(
                        {"name": name, "url": xml_url.strip()}
                    )
                else:
                    topic_name = (
                        outline.attrib.get("title")
                        or outline.attrib.get("text")
                        or default_topic
                    ).strip()
                    for child in outline.findall("outline"):
                        child_url = child.attrib.get("xmlUrl")
                        if child_url:
                            name = (
                                child.attrib.get("title")
                                or child.attrib.get("text")
                                or child_url
                            ).strip()
                            topics.setdefault(topic_name, []).append(
                                {"name": name, "url": child_url.strip()}
                            )
            return topics
        except ET.ParseError:
            current_topic = default_topic
            for line in xml_text.splitlines():
                line_s = line.strip()
                if not line_s.startswith("<outline"):
                    continue
                url_match = re.search(r'xmlUrl\s*=\s*(["\'])([^"\']+)\1', line_s)
                if not url_match:
                    cat_match = re.search(
                        r'(?:title|text)\s*=\s*(["\'])([^"\']+)\1', line_s
                    )
                    if cat_match:
                        current_topic = cat_match.group(2).strip()
                else:
                    feed_url = url_match.group(2).strip()
                    title_match = re.search(
                        r'title\s*=\s*["\'](.+?)["\']\s+(?:text|type|xmlUrl|htmlUrl)=',
                        line_s,
                    )
                    text_match = re.search(
                        r'text\s*=\s*["\'](.+?)["\']\s+(?:title|type|xmlUrl|htmlUrl)=',
                        line_s,
                    )
                    name = (
                        (title_match.group(1) if title_match else None)
                        or (text_match.group(1) if text_match else None)
                        or feed_url
                    ).strip()
                    topics.setdefault(current_topic, []).append(
                        {"name": name, "url": feed_url}
                    )
            return topics

    def _add_feeds(self, catalog, registry, language, topic, feeds):
        if language not in self.SUPPORTED_LANGUAGES:
            return
        if topic in self.COUNTRY_TO_LANGUAGE:
            topic = "News"

        lang_bucket = catalog.setdefault(registry, {}).setdefault(language, {})
        topic_list = lang_bucket.setdefault(topic, [])
        existing_urls = {item["url"] for item in topic_list}

        for feed in feeds:
            url = (feed.get("url") or "").strip()
            name = (feed.get("name") or url).strip()
            if url and url not in existing_urls:
                topic_list.append({"name": name, "url": url})
                existing_urls.add(url)

    def _load_awesome_rss(self, catalog):
        self._log("1/3 Fetching plenaryapp/awesome-rss-feeds...")
        for topic in self.AWESOME_TOPICS:
            encoded = urllib.parse.quote(f"{topic}.opml")
            url = f"{self.AWESOME_RAW_BASE}/recommended/with_category/{encoded}"
            try:
                parsed = self._parse_opml_by_category(
                    self._fetch_url(url), default_topic=topic
                )
                for parsed_topic, feeds in parsed.items():
                    self._add_feeds(
                        catalog, "Awesome RSS Feeds", "English", parsed_topic, feeds
                    )
            except Exception as exc:
                self._log(f"  [Skip] Topic '{topic}': {exc}")

        for country, language in self.COUNTRY_TO_LANGUAGE.items():
            encoded = urllib.parse.quote(f"{country}.opml")
            url = f"{self.AWESOME_RAW_BASE}/countries/with_category/{encoded}"
            try:
                parsed = self._parse_opml_by_category(
                    self._fetch_url(url), default_topic="News"
                )
                for parsed_topic, feeds in parsed.items():
                    self._add_feeds(
                        catalog, "Awesome RSS Feeds", language, parsed_topic, feeds
                    )
            except Exception as exc:
                self._log(f"  [Skip] Country '{country}': {exc}")

    def _load_rss_news_list(self, catalog):
        self._log("2/3 Fetching vandenbroucke/rss-news-list...")
        try:
            data = json.loads(self._fetch_url(self.NEWS_LIST_JSON_URL))
            for entry in data:
                iso3 = entry.get("src_country", "")
                language = self.ISO3_TO_LANGUAGE.get(iso3)
                if not language:
                    continue

                feed_url = entry.get("URL") or entry.get("url")
                source_name = (
                    entry.get("src_name_short")
                    or entry.get("src_name_long")
                    or "News"
                )
                feed_title = entry.get("name") or ""
                display_name = (
                    f"{source_name} - {feed_title}"
                    if feed_title and feed_title.lower() != source_name.lower()
                    else source_name
                )
                if feed_url:
                    self._add_feeds(
                        catalog,
                        "Global News List",
                        language,
                        "News",
                        [{"name": display_name.strip(), "url": feed_url.strip()}],
                    )
        except Exception as exc:
            self._log(f"  [Skip] Global News List: {exc}")

    def _load_awesome_tech_rss(self, catalog):
        self._log("3/3 Fetching tuan3w/awesome-tech-rss...")
        try:
            parsed = self._parse_opml_by_category(
                self._fetch_url(self.TECH_RSS_OPML_URL), default_topic="Tech"
            )
            for topic, feeds in parsed.items():
                self._add_feeds(catalog, "Awesome Tech RSS", "English", topic, feeds)
        except Exception as exc:
            self._log(f"  [Skip] Awesome Tech RSS: {exc}")

    def _sort_catalog(self, catalog):
        for registry in catalog:
            for lang in catalog[registry]:
                sorted_topics = {}
                for topic in sorted(catalog[registry][lang].keys()):
                    sorted_topics[topic] = sorted(
                        catalog[registry][lang][topic],
                        key=lambda x: x["name"].lower(),
                    )
                catalog[registry][lang] = sorted_topics

def main():
    parser = argparse.ArgumentParser(description="Build Peppy Player RSS news catalog")
    default_out = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "rss-catalog.json.gz"
    )
    parser.add_argument(
        "-o",
        "--output",
        default=default_out,
        help="Output catalog path (default: screensaver/news/rss-catalog.json.gz)",
    )
    args = parser.parse_args()

    builder = CatalogBuilder(output_path=args.output, verbose=True)
    stats = builder.build()
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
