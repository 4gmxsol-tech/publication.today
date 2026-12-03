#!/usr/bin/env python3
"""Check ad loading: no consent gate, no raw ad code in HTML, accurate privacy disclosure."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
DIRECT_AD = re.compile(
    r"<(?:script|iframe)\b[^>]*\bsrc\s*=\s*[\"']https?://(?:www\.)?(?:bicea\.org|bauval\.org|highrevenueformat\.com)/",
    re.IGNORECASE,
)
INLINE_OPTIONS = re.compile(r"\batOptions\s*=", re.IGNORECASE)

errors = []
for page in ROOT.rglob("*.html"):
    if ".git" in page.parts or "node_modules" in page.parts:
        continue
    source = page.read_text(encoding="utf-8", errors="replace")
    if DIRECT_AD.search(source) or INLINE_OPTIONS.search(source):
        errors.append(f"Ad code must be injected by the loader, not embedded in HTML: {page.relative_to(ROOT)}")

homepage = (ROOT / "index.html").read_text(encoding="utf-8")
privacy = (ROOT / "privacy.html").read_text(encoding="utf-8")
consent = (ROOT / "assets/js/adsterra-ads.js").read_text(encoding="utf-8")
engine = ROOT / "assets/js/adsterra-ads-engine.js"

if homepage.count("data-adsterra-manual-slot=") != 2:
    errors.append("Homepage must retain both ad placements.")
for phrase in ('data-adsterra-ad-key=', 'data-adsterra-ad-url=', 'assets/js/adsterra-ads.js'):
    if phrase not in homepage:
        errors.append(f"Homepage must retain ad placeholder/script: missing {phrase}")

for phrase in ("Advertising and third-party services", "Adsterra", "cookies"):
    if phrase.lower() not in privacy.lower():
        errors.append(f"Privacy notice is missing advertising disclosure: {phrase}")
for stale in ("Accept advertising", "Reject advertising", "change-ad-preferences"):
    if stale.lower() in (privacy + consent).lower():
        errors.append(f"Leftover consent UI text found: {stale}")
for stale in ("showConsent", "readChoice", "writeChoice", "CONSENT_KEY ="):
    if stale in consent:
        errors.append(f"Leftover consent code in loader: {stale}")
if "adsterra-ads-engine.js" not in consent:
    errors.append("Loader must load the ad engine.")
if not engine.is_file():
    errors.append("The ad engine file is missing.")

if errors:
    print("\n".join(f"FAIL: {item}" for item in errors))
    sys.exit(1)

print("PASS: no consent gate; ads load automatically through the loader; privacy notice matches.")
