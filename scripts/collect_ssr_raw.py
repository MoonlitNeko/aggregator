#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect and deduplicate raw SSR nodes from sources defined in config/ssr.json."""

import base64
import json
import os
import re
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "ssr.json")
OUTPUT_DIR = os.path.join(ROOT, "output")
SSR_RE = re.compile(r"ssr://[A-Za-z0-9+/=_-]+")


def maybe_decode_b64(text: str) -> str:
    stripped = text.strip()
    if not stripped or "ssr://" in stripped:
        return stripped
    padded = stripped + "=" * (-len(stripped) % 4)
    try:
        decoded = base64.b64decode(padded).decode("utf8", errors="ignore")
        if "://" in decoded:
            return decoded
    except Exception:
        pass
    return stripped


def node_key(link: str) -> str:
    payload = link[6:].strip()
    payload += "=" * (-len(payload) % 4)
    try:
        decoded = base64.urlsafe_b64decode(payload).decode("utf8", errors="ignore")
        return decoded.split("/?")[0]
    except Exception:
        return link


def main() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(CONFIG_PATH, "r", encoding="utf8") as f:
        config = json.load(f)

    urls = [
        site["subscribe"]
        for site in config.get("sites", [])
        if site.get("enable", True) and isinstance(site.get("subscribe"), str) and site["subscribe"].startswith("http")
    ]

    seen: set[str] = set()
    links: list[str] = []
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf8", errors="ignore")
            decoded = maybe_decode_b64(raw)
            found = SSR_RE.findall(decoded)
            added = 0
            for link in found:
                k = node_key(link)
                if k not in seen:
                    seen.add(k)
                    links.append(link)
                    added += 1
            print(f"[raw] {url} -> {len(found)} found, {added} new")
        except Exception as exc:
            print(f"[raw] WARN failed {url}: {exc}")

    raw_plain = "\n".join(links) + ("\n" if links else "")
    raw_b64 = base64.b64encode("\n".join(links).encode("utf8")).decode("ascii") if links else ""

    with open(os.path.join(OUTPUT_DIR, "ssr-raw.txt"), "w", encoding="utf8") as f:
        f.write(raw_plain)
    with open(os.path.join(OUTPUT_DIR, "ssr-raw-b64.txt"), "w", encoding="utf8") as f:
        f.write(raw_b64)
    print(f"[raw] total unique SSR nodes saved: {len(links)}")

    alive_b64_path = os.path.join(OUTPUT_DIR, "ssr.txt")
    if os.path.isfile(alive_b64_path):
        with open(alive_b64_path, "r", encoding="utf8") as f:
            alive_raw = f.read().strip()
        alive_plain = maybe_decode_b64(alive_raw)
        alive_links = SSR_RE.findall(alive_plain)
        with open(os.path.join(OUTPUT_DIR, "ssr-plain.txt"), "w", encoding="utf8") as f:
            f.write("\n".join(alive_links) + ("\n" if alive_links else ""))
        print(f"[alive] decoded {len(alive_links)} alive SSR nodes -> output/ssr-plain.txt")


if __name__ == "__main__":
    main()
