from __future__ import annotations
"""Amazon Affiliate Deal Fetcher.

Extracts ASIN, creates affiliate tracking links with associate tag 'dealcircuit08-21',
and extracts product titles, prices, discounts, and high-res gallery images.
"""

import os
import re
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

ASSOCIATE_TAG = os.getenv("AMAZON_ASSOCIATE_TAG", "dealcircuit08-21")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9,en-GB;q=0.8",
    "sec-ch-ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
    "upgrade-insecure-requests": "1",
}


def amazon_session() -> requests.Session:
    """Returns a requests session for Amazon.in.

    Amazon usually blocks GitHub Actions' cloud IPs, so live prices never load there.
    Set AMAZON_PROXY_URL (e.g. an India residential proxy, "http://user:pass@host:port")
    to route Amazon requests through it. Without it, requests go out directly.
    """
    session = requests.Session()
    proxy = os.getenv("AMAZON_PROXY_URL", "").strip()
    if proxy:
        session.proxies.update({"http": proxy, "https": proxy})
    return session


def _scrape_rating(soup: BeautifulSoup) -> str:
    """Returns the product's real star rating like '4.1 ★', or '' if the page shows none."""
    candidates = []
    pop = soup.find(id="acrPopover")
    if pop and pop.get("title"):
        candidates.append(pop.get("title"))
    for sel in ["#acrPopover span.a-icon-alt", "#averageCustomerReviews span.a-icon-alt", "i.a-icon-star span.a-icon-alt"]:
        el = soup.select_one(sel)
        if el:
            candidates.append(el.get_text(strip=True))
    for text in candidates:
        m = re.search(r"(\d(?:\.\d)?)\s*out of\s*5", text or "")
        if m:
            val = float(m.group(1))
            if 1.0 <= val <= 5.0:
                return f"{val:.1f} ★"
    return ""


def shorten_product_title(raw_title: str) -> str:
    """Builds a short, readable product name for banners and YouTube titles."""
    base = re.sub(r"(?i)^amazon brand\s*[-–:]\s*", "", raw_title.strip())
    cleaned_title = re.sub(r"\[.*?\]", "", base)
    cleaned_title = re.sub(r"\(.*?\)", "", cleaned_title)
    cleaned_title = cleaned_title.split("|")[0].split(" - ")[0].split(",")[0]
    cleaned_title = re.sub(r"(?i)\b(202\d|new launch|india's|first time|compatible with|for iphone|with mic)\b.*", "", cleaned_title)
    cleaned_title = re.sub(r"(?i)\bw/\S+.*", "", cleaned_title)
    words = cleaned_title.split()
    # A one- or two-word result (e.g. just the brand "boAt") tells viewers nothing; use more of the raw title instead.
    if len(words) < 3:
        words = re.sub(r"\[.*?\]|\(.*?\)|[|,]", " ", base).split()
    short_words = words[:7] if len(words) > 7 else words
    dangling = {"to", "for", "with", "and", "or", "in", "on", "of", "by", "from", "at", "a", "an", "the", "in-ear", "travel"}
    while len(short_words) > 3 and short_words[-1].lower().strip(" -:,|") in dangling:
        # If the next word is the product noun (e.g. "Adapter", "Neckband"), include it instead of dropping
        if len(short_words) < len(words) and len(" ".join(short_words + [words[len(short_words)]])) <= 50:
            short_words.append(words[len(short_words)])
            break
        short_words.pop()
    return " ".join(short_words).strip(" -:,|")


def extract_asin(url: str) -> str:
    """Extracts the 10-character Amazon ASIN from any product URL."""
    match = re.search(r"/(?:dp|gp/product|d)/([A-Z0-9]{10})", url)
    if match:
        return match.group(1)

    clean = url.strip().split("?")[0].rstrip("/")
    possible_asin = clean.split("/")[-1]
    if len(possible_asin) == 10 and possible_asin.isalnum():
        return possible_asin

    raise ValueError(f"Could not find a valid 10-character ASIN in the provided URL: {url}")


def fetch_amazon_deal(product_url: str, associate_tag: Optional[str] = None) -> Dict[str, Any]:
    """Scrapes Amazon product page and extracts deal metadata and multi-angle gallery photos."""
    tag = associate_tag or ASSOCIATE_TAG
    asin = extract_asin(product_url)
    clean_url = f"https://www.amazon.in/dp/{asin}"
    affiliate_url = f"{clean_url}?tag={tag}"

    # Prefer Amazon's official Creators API when its keys are set; scrape the page only as a fallback.
    from pipeline import amazon_api
    if amazon_api.api_enabled() and not associate_tag:
        try:
            api_deals = amazon_api.get_items([asin])
            if api_deals and api_deals[0].get("deal_price"):
                print(f"🔍 Live details for ASIN {asin} from Amazon's Creators API.")
                return api_deals[0]
            print(f"ℹ️ Creators API had no live offer for {asin}; trying the product page.")
        except amazon_api.CreatorsApiError as e:
            print(f"ℹ️ {e}; trying the product page.")

    print(f"🔍 Fetching details for ASIN: {asin} (Affiliate Tag: {tag})...")
    session = amazon_session()
    response = session.get(clean_url, headers=HEADERS, timeout=20)
    if response.status_code != 200:
        raise Exception(f"Failed to fetch Amazon page (HTTP {response.status_code})")

    soup = BeautifulSoup(response.text, "html.parser")

    # 1. Product Title
    title_elem = soup.find(id="productTitle")
    if not title_elem:
        # Amazon may have served a bot challenge or empty shell on cloud IP
        if "api-services-support@amazon.com" in response.text or "Robot Check" in response.text:
            raise RuntimeError(f"Amazon bot challenge encountered for ASIN {asin}")
        raise RuntimeError(f"Amazon product page missing #productTitle for ASIN {asin}")
    raw_title = title_elem.get_text(strip=True)

    # 2. Deal Price
    price_elem = soup.find(class_="a-price-whole")
    if price_elem:
        raw_price = price_elem.get_text(strip=True).rstrip(".")
        deal_price = f"₹{raw_price}"
    else:
        offscreen_elem = soup.select_one(".a-price .a-offscreen")
        deal_price = offscreen_elem.get_text(strip=True) if offscreen_elem else "Special Price"

        # 3. Original MRP (Strikethrough) - check multiple Amazon DOM structures
    mrp = ""
    mrp_selectors = [
        "#corePriceDisplay_desktop_feature_div span.a-price.a-text-price[data-a-strike='true'] span.a-offscreen",
        "#corePrice_feature_div span.a-price.a-text-price[data-a-strike='true'] span.a-offscreen",
        ".basisPrice .a-price.a-text-price span.a-offscreen",
        ".basisPrice .a-offscreen",
        ".a-price[data-a-strike='true'] .a-offscreen",
    ]
    for sel in mrp_selectors:
        mrp_elem = soup.select_one(sel)
        if mrp_elem and mrp_elem.get_text(strip=True):
            candidate_mrp = mrp_elem.get_text(strip=True)
            # Exclude unit prices (e.g. per 100g) and ensure MRP > deal_price
            parent_text = mrp_elem.parent.parent.get_text(strip=True).lower() if mrp_elem.parent and mrp_elem.parent.parent else ""
            if "/" in candidate_mrp or "per " in parent_text or "/count" in parent_text or "/100" in parent_text or "/kg" in parent_text:
                continue
            try:
                dp_num = float(re.sub(r"[^\d.]", "", deal_price) or 0)
                mp_num = float(re.sub(r"[^\d.]", "", candidate_mrp) or 0)
                if mp_num > dp_num > 0:
                    mrp = f"₹{int(round(mp_num)):,}"
                    break
            except Exception:
                pass

    # 4. Discount Percentage (scraped or calculated from MRP vs Deal Price)
    saving_elem = soup.find(class_="savingsPercentage")
    discount = ""
    if saving_elem:
        disc_raw = saving_elem.get_text(strip=True).replace("-", "").strip()
        if re.search(r"\d+\s*%", disc_raw):
            discount = f"{disc_raw} OFF" if "OFF" not in disc_raw.upper() else disc_raw.upper()

    if not discount and mrp and deal_price:
        try:
            dp_val = float(re.sub(r"[^\d.]", "", deal_price))
            mp_val = float(re.sub(r"[^\d.]", "", mrp))
            if mp_val > dp_val > 0:
                pct = int(round((mp_val - dp_val) / mp_val * 100))
                if 5 <= pct <= 95:
                    discount = f"{pct}% OFF"
        except Exception:
            pass

    if not discount:
        discount = "FLASH DEAL"

    # 5. Extract High-Res Multi-Angle Gallery Images (up to 4 distinct shots)
    images: List[str] = []

    def _add_clean_img(url_str: str) -> None:
        if not url_str or not url_str.startswith("http"):
            return
        low = url_str.lower()
        if any(bad in low for bad in ["play-button", "play-icon", "video", "sprite", "transparent-pixel", "grey-pixel"]):
            return
        # Convert thumbnail modifier to high-res master
        master = re.sub(r"\._[A-Z0-9_,]+_\.", ".", url_str)
        if master not in images:
            images.append(master)

    # Method A: colorImages inline JSON in scripts (highest-res multi-angle gallery)
    for script in soup.find_all("script"):
        s_text = script.string or script.get_text() or ""
        if "colorImages" in s_text or "imageGalleryData" in s_text:
            for m in re.finditer(r'"hiRes"\s*:\s*"(https://[^"]+)"', s_text):
                _add_clean_img(m.group(1))
            for m in re.finditer(r'"large"\s*:\s*"(https://[^"]+)"', s_text):
                _add_clean_img(m.group(1))
            if len(images) >= 4:
                break

    # Method B: Alt image thumbnails with resolution master unstripping
    if len(images) < 4:
        thumbs = soup.select("#altImages img")
        for t in thumbs:
            src = t.get("data-old-hires") or t.get("src") or ""
            if "images/I/" in src:
                _add_clean_img(src)

    # Method C: Landing image dynamic dict or fallback src
    if len(images) < 4:
        landing_img = soup.find(id="landingImage") or soup.find(id="imgBlkFront")
        if landing_img:
            if landing_img.get("data-old-hires"):
                _add_clean_img(landing_img.get("data-old-hires"))
            if landing_img.get("data-a-dynamic-image"):
                try:
                    dyn = json.loads(landing_img.get("data-a-dynamic-image"))
                    for k in dyn.keys():
                        _add_clean_img(k)
                except Exception:
                    pass
            if landing_img.get("src"):
                _add_clean_img(landing_img.get("src"))

    # 6. Extract Bullet Points / Features
    features_list = []
    feature_bullets = soup.select("#feature-bullets li span.a-list-item")
    for fb in feature_bullets:
        text = fb.get_text(strip=True)
        if text and len(text) > 10 and not any(w in text.lower() for w in ["warranty", "brand", "country of origin", "customer service"]):
            # Extract the leading key benefit phrase before colon or period
            if ":" in text:
                benefit = text.split(":")[0].strip()
            else:
                benefit = text.split(".")[0].strip()
            # Clean uppercase noise or punctuation
            benefit = re.sub(r"\[.*?\]|\(.*?\)", "", benefit).strip(" -:,.")
            words = benefit.split()
            if 2 <= len(words) <= 7 and benefit not in features_list:
                features_list.append(benefit.title())
        if len(features_list) >= 3:
            break

    # No made-up placeholder features: if the page has no usable bullets, leave this empty
    features_str = ", ".join(features_list)

    short_title = shorten_product_title(raw_title)

    deal_payload = {
        "asin": asin,
        "title": short_title,
        "full_title": raw_title,
        "price": deal_price,
        "deal_price": deal_price,
        "original_price": mrp,
        "discount": discount,
        "features": features_str,
        "rating": _scrape_rating(soup),
        "price_verified": deal_price != "Special Price",
        "affiliate_url": affiliate_url,
        "images": images[:4],  # Top 4 gallery images
    }

    return deal_payload


if __name__ == "__main__":
    import sys
    test_url = sys.argv[1] if len(sys.argv) > 1 else "https://www.amazon.in/dp/B0GKFDM4JZ"
    print(f"Testing deal fetcher on: {test_url}")
    try:
        data = fetch_amazon_deal(test_url)
        print("\n" + "=" * 50)
        print("Scraped Deal Payload:")
        print("=" * 50)
        print(json.dumps(data, indent=2, ensure_ascii=False))
    except Exception as e:
        print(f"Error fetching deal: {e}")
