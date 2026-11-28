#!/usr/bin/env python3
"""og_check.py - does this page produce a large link preview on X / Slack / Discord?

Usage: python3 og_check.py https://example.com [more urls]
Stdlib only. Fetches the raw HTML the way a crawler does (no JavaScript),
then checks the tags a large-image preview depends on.
"""
import html as htmllib, re, sys, urllib.request, urllib.error
from urllib.parse import urljoin

UA = "Mozilla/5.0 (compatible; Twitterbot/1.0)"

def fetch(url, limit=600_000, hops=5):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.geturl(), r.status, r.headers.get("content-type", ""), r.read(limit)
    except urllib.error.HTTPError as e:  # older Pythons don't follow 308
        if e.code in (307, 308) and hops and e.headers.get("Location"):
            return fetch(urljoin(url, e.headers["Location"]), limit, hops - 1)
        raise

def meta(html, key):
    for pat in (r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']*)',
                r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']%s["\']'):
        m = re.search(pat % re.escape(key), html, re.I)
        if m:
            return htmllib.unescape(m.group(1).strip())
    return None

def check(url):
    final, status, _, body = fetch(url)
    html = body.decode("utf-8", "ignore")
    tags = {k: meta(html, k) for k in
            ("og:title", "og:description", "og:image", "twitter:card", "twitter:image")}
    problems = []
    img = tags["twitter:image"] or tags["og:image"]
    if not img:
        problems.append("no og:image / twitter:image in the raw HTML -> no image preview "
                        "(tags injected by JavaScript are invisible to crawlers)")
    if not tags["twitter:card"]:
        problems.append("no twitter:card -> X will not use the large-image layout")
    elif tags["twitter:card"] != "summary_large_image":
        problems.append(f"twitter:card is '{tags['twitter:card']}' -> small thumbnail on X")
    if not tags["og:title"]:
        problems.append("no og:title -> preview title falls back to <title> or the URL")
    if img:
        iu = urljoin(final, img)
        if not iu.startswith("https://"):
            problems.append(f"image URL is not https: {iu}")
        try:
            _, ist, ctype, ib = fetch(iu, limit=6_000_000)
            if ist != 200:
                problems.append(f"image returns HTTP {ist}")
            if not ctype.startswith("image/") or "svg" in ctype:
                problems.append(f"image content-type '{ctype}' (use PNG/JPG/WebP, not SVG)")
            if len(ib) >= 5_000_000:
                problems.append(f"image is {len(ib)//1000} KB (X limit is 5 MB)")
            elif len(ib) > 1_000_000:
                problems.append(f"image is {len(ib)//1000} KB - works, but slow for chat apps")
        except Exception as e:
            problems.append(f"image fetch failed: {e}")
    print(f"\n{url}  (HTTP {status})")
    for k, v in tags.items():
        print(f"  {k:15} {v[:70] if v else '-'}")
    print("  OK: large preview should work" if not problems else
          "\n".join("  ! " + p for p in problems))

if __name__ == "__main__":
    for u in sys.argv[1:] or ["https://penny24x7.github.io/"]:
        try:
            check(u)
        except Exception as e:
            print(f"\n{u}\n  ! fetch failed: {e}")
