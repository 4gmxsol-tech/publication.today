#!/usr/bin/env python3
"""Rebuild sitemap.xml for Publication.today from the pages on disk.

Every indexable page is listed once with its canonical URL. lastmod is the date
of the last git commit that changed that page (falls back to no lastmod). Pages
that are not indexable landing pages (404, the article template, the generic
section.html that serves ?category= variants, index.html which is the root URL)
are left out.
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = "https://publication.today"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)

CORE = [
    ("", "index.html", "1.0"),
    ("section-fitness.html", "section-fitness.html", "0.8"),
    ("section-health.html", "section-health.html", "0.8"),
    ("section-skincare.html", "section-skincare.html", "0.8"),
    ("section-nutrition.html", "section-nutrition.html", "0.8"),
    ("section-wellness.html", "section-wellness.html", "0.8"),
    ("section-beauty.html", "section-beauty.html", "0.8"),
    ("section-football.html", "section-football.html", "0.8"),
    ("section-technology.html", "section-technology.html", "0.8"),
    ("shop.html", "shop.html", "0.5"),
    ("2027-goals-planner.html", "2027-goals-planner.html", "0.8"),
    ("privacy.html", "privacy.html", "0.3"),
]


def _is_shallow() -> bool:
    out = subprocess.run(["git", "rev-parse", "--is-shallow-repository"],
                         cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()
    return out == "true"


def _existing_lastmods() -> dict:
    # In a shallow checkout (CI) git history is missing, so keep the lastmod
    # already recorded in sitemap.xml instead of inventing a different one.
    try:
        tree = ET.parse(ROOT / "sitemap.xml")
    except (OSError, ET.ParseError):
        return {}
    ns = {"s": NS}
    return {u.findtext("s:loc", "", ns): u.findtext("s:lastmod", "", ns)
            for u in tree.getroot().findall("s:url", ns)}


SHALLOW = _is_shallow()
OLD_LASTMODS = _existing_lastmods() if SHALLOW else {}


def git_lastmod(path: pathlib.Path, url: str = "") -> str:
    if SHALLOW:
        return OLD_LASTMODS.get(url, "")
    out = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", str(path.relative_to(ROOT))],
        cwd=ROOT, capture_output=True, text=True, check=False,
    ).stdout.strip()
    return out if re.fullmatch(r"\d{4}-\d{2}-\d{2}", out) else ""


def canonical_ok(path: pathlib.Path, url: str) -> bool:
    match = re.search(r'<link rel="canonical" href="([^"]*)"', path.read_text(encoding="utf-8"))
    return bool(match) and match.group(1) == url


def main() -> None:
    entries: list[tuple[str, str, str]] = []
    for relative, source, priority in CORE:
        target = ROOT / source
        if not target.is_file():
            raise SystemExit(f"Core page is missing: {source}")
        entries.append((f"{BASE}/{relative}", git_lastmod(target, f"{BASE}/{relative}"), priority))

    for page in sorted((ROOT / "articles").glob("*.html")):
        url = f"{BASE}/articles/{page.name}"
        if page.name.startswith("."):
            continue
        if not canonical_ok(page, url):
            raise SystemExit(f"Canonical tag does not match URL: {page.name}")
        entries.append((url, git_lastmod(page, url), "0.7"))

    locs = [entry[0] for entry in entries]
    if len(locs) != len(set(locs)):
        raise SystemExit("Duplicate sitemap URLs detected.")

    urlset = ET.Element(f"{{{NS}}}urlset")
    for loc, lastmod, priority in entries:
        node = ET.SubElement(urlset, f"{{{NS}}}url")
        ET.SubElement(node, f"{{{NS}}}loc").text = loc
        if lastmod:
            ET.SubElement(node, f"{{{NS}}}lastmod").text = lastmod
        ET.SubElement(node, f"{{{NS}}}priority").text = priority

    ET.indent(urlset, space="  ")
    ET.ElementTree(urlset).write(ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    with open(ROOT / "sitemap.xml", "a", encoding="utf-8") as handle:
        handle.write("\n")
    print(f"Generated sitemap.xml with {len(entries)} URLs.")


if __name__ == "__main__":
    main()
