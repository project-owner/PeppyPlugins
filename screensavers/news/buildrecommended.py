#!/usr/bin/env python3
"""
Reads rss-catalog.json (or rss-catalog.json.gz) and generates active-feeds.json
with a balanced set of 10-20 recommended feeds for each of Peppy Player's
9 supported languages.
python .\buildrecommended.py -c .\rss-catalog.json.gz -o .\active-feeds.json -n 15
"""

import argparse
import gzip
import json
import os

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

# Preferred topic order when picking a diverse sample for each language
PRIORITY_TOPICS = [
    "News",
    "Politics",
    "Music",
    "Art",
    "Photography",
    "Architecture",
    "Movies",
    "Books",
    "Tech",
    "Science",
    "Space",
    "Programming",
    "Gaming",
    "History",
    "Sports",
    "Travel",
    "Food",
    "Business & Economy",
]

REGISTRY_PRIORITY = [
    "Awesome RSS Feeds",
    "Awesome Tech RSS",
    "Global News List",
]

def load_catalog(catalog_path):
    if catalog_path.endswith(".gz"):
        with gzip.open(catalog_path, "rt", encoding="utf-8") as f:
            return json.load(f)
    with open(catalog_path, "r", encoding="utf-8") as f:
        return json.load(f)

def pick_feeds_for_language(catalog, language, target_count=15):
    """
    Collects up to `target_count` diverse feeds for `language` by cycling
    round-robin across available topics and registries.
    """
    # Gather {topic: [feed_dict, ...]} across registries in priority order
    topic_buckets = {}
    seen_urls = set()

    for registry in REGISTRY_PRIORITY:
        lang_data = catalog.get(registry, {}).get(language, {})
        for topic, feeds in lang_data.items():
            for feed in feeds:
                url = feed.get("url", "").strip()
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                topic_buckets.setdefault(topic, []).append(
                    {
                        "registry": registry,
                        "language": language,
                        "topic": topic,
                        "name": feed.get("name", url).strip(),
                        "url": url,
                    }
                )

    if not topic_buckets:
        return []

    # Order topics by PRIORITY_TOPICS first, followed by remaining topics alphabetically
    ordered_topics = [t for t in PRIORITY_TOPICS if t in topic_buckets]
    remaining_topics = sorted(t for t in topic_buckets if t not in ordered_topics)
    ordered_topics.extend(remaining_topics)

    # Round-robin across topics so we get broad topic variety
    selected = []
    topic_indices = {t: 0 for t in ordered_topics}

    while len(selected) < target_count:
        added_in_pass = False
        for topic in ordered_topics:
            if len(selected) >= target_count:
                break
            idx = topic_indices[topic]
            feeds = topic_buckets[topic]
            if idx < len(feeds):
                selected.append(feeds[idx])
                topic_indices[topic] = idx + 1
                added_in_pass = True
        if not added_in_pass:
            break

    return selected

def build_recommended(catalog_path="rss-catalog.json.gz", output_path="active-feeds.json", per_language=15):
    if not (10 <= per_language <= 20):
        raise ValueError("per_language should be between 10 and 20.")

    catalog = load_catalog(catalog_path)
    recommended = []

    print(f"Selecting up to {per_language} recommended feeds per language from '{catalog_path}':")
    for lang in SUPPORTED_LANGUAGES:
        picks = pick_feeds_for_language(catalog, lang, target_count=per_language)
        recommended.extend(picks)
        topics_covered = sorted({item["topic"] for item in picks})
        print(f"  - {lang:<8}: {len(picks):>2} feeds ({', '.join(topics_covered)})")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(recommended, f, ensure_ascii=False, indent=2)

    size_bytes = os.path.getsize(output_path)
    print(
        f"\nSaved '{output_path}' with {len(recommended)} total feeds "
        f"({size_bytes:,} bytes / {size_bytes / 1024:.1f} KB)."
    )

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate initial active-feeds.json with 10-20 feeds per language."
    )
    parser.add_argument(
        "-c",
        "--catalog",
        default="rss-catalog.json.gz",
        help="Path to rss-catalog.json.gz or rss-catalog.json (default: rss-catalog.json.gz)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="active-feeds.json",
        help="Output file path (default: active-feeds.json)",
    )
    parser.add_argument(
        "-n",
        "--count",
        type=int,
        default=15,
        help="Number of feeds per language, between 10 and 20 (default: 15)",
    )
    args = parser.parse_args()

    build_recommended(
        catalog_path=args.catalog,
        output_path=args.output,
        per_language=args.count,
    )
