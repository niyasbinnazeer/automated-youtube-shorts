from __future__ import annotations
"""Amazon Clean URL Shortener & Canonical Affiliate Link Engine.

Converts long, bloated Amazon search/session URLs into clean, high-CTR canonical links:
- Input:  https://www.amazon.in/boAt-BassHeads-210-Earphones/dp/B0G48KWP3C/ref=sr_1_1?crid=...&qid=...
- Output: https://amazon.in/dp/B0G48KWP3C?tag=dealcircuit08-21 (Clean Amazon Canonical)
"""

import os
import re
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

DEFAULT_AFFILIATE_TAG = os.getenv("AMAZON_ASSOCIATE_TAG", "dealcircuit08-21")
DEFAULT_EARNKARO_ID = os.getenv("EARNKARO_USER_ID", "5775925")


def get_earnkaro_profit_url(product_url: str, user_id: Optional[str] = None) -> str:
    """Generates an official EarnKaro profit shortlink (fktr.in, myntr.it, ajiio.in) via API."""
    try:
        from pipeline.earnkaro_converter import convert_url_to_earnkaro
        converted = convert_url_to_earnkaro(product_url)
        if converted and converted != product_url:
            return converted
    except Exception:
        pass

    # Fallback to web redirect
    uid = user_id or DEFAULT_EARNKARO_ID
    import urllib.parse
    clean = product_url.split("?")[0] if "flipkart.com" in product_url else product_url
    encoded = urllib.parse.quote(clean)
    return f"https://earnkaro.com/deals?r={uid}&url={encoded}"


def extract_asin(url: str) -> Optional[str]:
    """Extracts 10-character Amazon Standard Identification Number (ASIN)."""
    if not url:
        return None
    match = re.search(r"/(?:dp|gp/product|d)/([A-Z0-9]{10})", url)
    if match:
        return match.group(1)
    # Check if raw string is an ASIN
    cleaned = url.strip()
    if re.fullmatch(r"[A-Z0-9]{10}", cleaned):
        return cleaned
    return None


def get_clean_affiliate_url(
    url_or_asin: str,
    tag: Optional[str] = None,
    domain: str = "amazon.in",
) -> str:
    """Generates a clean, bloat-free Amazon canonical affiliate short link.

    Format: https://amazon.in/dp/{ASIN}?tag={tag}
    """
    if not url_or_asin:
        return ""

    # Preserve EarnKaro affiliate links as-is
    if any(k in url_or_asin for k in ["fktr.in", "myntr.it", "ajiio.in", "earnkaro.com"]):
        return url_or_asin

    # Links returned by Amazon's Creators API carry Amazon's own tracking parameters (linkCode=...).
    # Amazon's API rules say to use them without editing, so they are kept exactly as returned.
    if "amazon." in url_or_asin and "linkCode=" in url_or_asin:
        return url_or_asin

    aff_tag = tag or DEFAULT_AFFILIATE_TAG
    asin = extract_asin(url_or_asin)
    if not asin:
        # Fallback to appending tag if ASIN regex failed
        clean = url_or_asin.split("?")[0].split("ref=")[0].rstrip("/")
        separator = "&" if "?" in clean else "?"
        return f"{clean}{separator}tag={aff_tag}"

    return f"https://{domain}/dp/{asin}?tag={aff_tag}"


def get_display_short_url(url_or_asin: str, domain: str = "amzn.in") -> str:
    """Creates an ultra-short display format for captions and social media."""
    asin = extract_asin(url_or_asin)
    if asin:
        return f"https://{domain}/d/{asin}"
    return url_or_asin


if __name__ == "__main__":
    test_url = "https://www.amazon.in/boAt-BassHeads-210-Earphones-Black/dp/B0G48KWP3C/ref=sr_1_1?crid=26P123&keywords=boat&qid=1731055&sprefix=boat%2Caps%2C243&sr=8-1"
    print("Input: ", test_url)
    print("Clean: ", get_clean_affiliate_url(test_url))
    print("Short: ", get_display_short_url(test_url))

