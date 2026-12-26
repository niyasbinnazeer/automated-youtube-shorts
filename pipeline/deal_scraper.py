from __future__ import annotations
"""Deal scraper and product metadata extractor.

Supports scraping product details (Title, Price, MRP, Discount, Multi-Angle Gallery Images, Features)
from Amazon, Flipkart, and structured JSON deal feeds.
"""

import os
import re
import json
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
from urllib.parse import urlparse, parse_qs
import requests
from bs4 import BeautifulSoup
from PIL import Image

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-IN,en-GB,en-US;q=0.9,en;q=0.8",
    "DNT": "1",
    "Upgrade-Insecure-Requests": "1",
}


def download_product_image(image_url: str, save_path: Union[str, Path]) -> Path:
    """Downloads and verifies an e-commerce product image."""
    path = Path(save_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    response = requests.get(image_url, headers=HEADERS, timeout=20)
    response.raise_for_status()

    with open(path, "wb") as f:
        f.write(response.content)

    # Convert/verify with PIL
    with Image.open(path) as img:
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            # Put transparent product photos on white; a plain convert("RGB") shows the hidden pixels as grey bands
            rgba = img.convert("RGBA")
            img_rgb = Image.new("RGB", rgba.size, (255, 255, 255))
            img_rgb.paste(rgba, mask=rgba.split()[-1])
        else:
            img_rgb = img.convert("RGB")
        img_rgb.save(path, "JPEG", quality=95)

    return path


def clean_title(title: str, max_words: int = 8) -> str:
    """Cleans noisy e-commerce product titles into concise, punchy names."""
    cleaned = re.sub(r'\[.*?\]', '', title)
    cleaned = re.sub(r'\(.*?\)', '', cleaned)
    cleaned = re.sub(r'(?i)\b(with|for|and|upto|up to|latest model|warranty|pack of \d+)\b.*', '', cleaned)
    words = cleaned.split()
    if len(words) > max_words:
        cleaned = " ".join(words[:max_words])
    return cleaned.strip(" -:,|")


def scrape_amazon_deal(url: str) -> Dict[str, Any]:
    """Scrapes product details & multi-angle gallery photos directly from an Amazon product page."""
    session = requests.Session()
    response = session.get(url, headers=HEADERS, allow_redirects=True, timeout=20)
    soup = BeautifulSoup(response.text, "html.parser")

    # 1. Title extraction
    title_elem = soup.find(id="productTitle") or soup.find("h1", class_="a-size-large")
    raw_title = title_elem.get_text(strip=True) if title_elem else "Trending Deal Product"
    title = clean_title(raw_title)

    # 2. Price extraction
    deal_price = ""
    price_elem = (
        soup.find("span", class_="a-price-whole")
        or soup.find(id="priceblock_dealprice")
        or soup.find(id="priceblock_ourprice")
    )
    if price_elem:
        deal_price = "₹" + price_elem.get_text(strip=True).replace(".", "").replace(",", "")

    # 3. MRP extraction
    mrp = ""
    mrp_elem = soup.find("span", class_="a-price a-text-price")
    if mrp_elem:
        mrp_span = mrp_elem.find("span", class_="a-offscreen")
        if mrp_span:
            mrp = mrp_span.get_text(strip=True)

    # 4. Discount % extraction
    discount = ""
    disc_elem = soup.find("span", class_="savingsPercentage")
    if disc_elem:
        discount = disc_elem.get_text(strip=True).replace("-", "")
    elif deal_price and mrp:
        try:
            dp = float(re.sub(r'[^\d.]', '', deal_price))
            mp = float(re.sub(r'[^\d.]', '', mrp))
            if mp > dp:
                discount = f"{int(round((mp - dp) / mp * 100))}% OFF"
        except Exception:
            pass

    # 5. Multi-Angle Gallery Image Extraction
    gallery_urls: List[str] = []

    # Hero image
    img_elem = soup.find(id="landingImage") or soup.find(id="imgBlkFront")
    if img_elem:
        if img_elem.get("data-old-hires"):
            gallery_urls.append(img_elem.get("data-old-hires"))
        elif img_elem.get("data-a-dynamic-image"):
            try:
                dyn_dict = json.loads(img_elem.get("data-a-dynamic-image"))
                gallery_urls.extend(list(dyn_dict.keys())[:2])
            except Exception:
                pass
        if not gallery_urls and img_elem.get("src"):
            gallery_urls.append(img_elem.get("src"))

    # Gallery thumbnail strip (#altImages)
    alt_container = soup.find(id="altImages")
    if alt_container:
        for img_tag in alt_container.find_all("img"):
            src = img_tag.get("src")
            if src and "images/I/" in src:
                # Convert thumbnail URL to original full-res URL
                full_res = re.sub(r'\._[A-Z0-9_,]+_\.', '.', src)
                if full_res not in gallery_urls and "play-button" not in full_res and "video" not in full_res:
                    gallery_urls.append(full_res)
            if len(gallery_urls) >= 4:
                break

    # 6. Features extraction
    features = []
    feat_container = soup.find(id="feature-bullets")
    if feat_container:
        for li in feat_container.find_all("li"):
            txt = li.get_text(strip=True)
            if txt and not txt.startswith("›"):
                features.append(txt)
    features_summary = "; ".join(features[:3]) if features else "Ultra-durable, premium design, high efficiency"

    return {
        "title": title,
        "raw_title": raw_title,
        "deal_price": deal_price or "Special Price",
        "original_price": mrp,
        "discount": discount or "Limited Deal",
        "features": features_summary,
        "gallery_urls": gallery_urls,
        "image_url": gallery_urls[0] if gallery_urls else "",
        "affiliate_url": response.url,
    }


def load_deals_from_json(json_path: Union[str, Path]) -> List[Dict[str, Any]]:
    """Loads a list of deal dictionaries from a JSON file for batch video generation."""
    path = Path(json_path).resolve()
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_deal_info(
    title: str,
    deal_price: str,
    original_price: str = "",
    discount: str = "",
    features: str = "",
    image_url: Optional[str] = None,
    gallery_urls: Optional[List[str]] = None,
    local_image_path: Optional[str] = None,
    affiliate_url: str = "",
) -> Dict[str, Any]:
    """Formats deal metadata and downloads up to 4 multi-angle product gallery images."""
    deal_data: Dict[str, Any] = {
        "title": title.strip(),
        "deal_price": deal_price.strip(),
        "original_price": original_price.strip(),
        "discount": discount.strip(),
        "features": features.strip(),
        "affiliate_url": affiliate_url.strip(),
        "images": [],
    }

    # Handle local file
    if local_image_path:
        # Check if comma-separated list of images
        for part in local_image_path.split(","):
            p = Path(part.strip())
            if p.exists():
                deal_data["images"].append(p.resolve())

    # Download gallery URLs if provided
    urls_to_download = gallery_urls or ([image_url] if image_url else [])
    safe_slug = re.sub(r'[^a-zA-Z0-9_-]', '_', title)[:25].strip("_")

    for i, u in enumerate(urls_to_download[:4]):
        save_target = Path("assets/sample_products") / f"{safe_slug}_angle_{i}.jpg"
        try:
            downloaded = download_product_image(u, save_target)
            if downloaded not in deal_data["images"]:
                deal_data["images"].append(downloaded)
        except Exception as e:
            print(f"Failed downloading gallery image {i} ({u}): {e}")

    # Fallback to demo images if empty
    if not deal_data["images"]:
        fallback = Path("assets/sample_products/test_product.jpg").resolve()
        if fallback.exists():
            deal_data["images"].append(fallback)

    return deal_data
