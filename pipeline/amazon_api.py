from __future__ import annotations
"""Amazon Creators API client (official Associates product API for amazon.in).

Gives live price, list price (MRP), % off, photos and feature bullets straight from
Amazon, so the pipeline doesn't depend on scraping pages that block GitHub runners.

Switched off unless both secrets are set:
    CREATORS_CREDENTIAL_ID
    CREATORS_CREDENTIAL_SECRET
Optional:
    CREATORS_CREDENTIAL_VERSION  (default 3.2, the EU-region version that covers amazon.in)
    CREATORS_TOKEN_URL           (overrides the token endpoint picked from the version)
    AMAZON_API_SEARCH_INDEX      (default "Electronics")

Amazon's rules: send the partner tag on every request and use the returned links unedited.
Access depends on recent referred sales; when Amazon refuses, callers fall back to scraping.
Docs: https://affiliate-program.amazon.com/creatorsapi/docs/
"""

import os
import re
import time
from typing import Any, Dict, List, Optional

import requests

API_BASE = "https://creatorsapi.amazon/catalog/v1"
MARKETPLACE = "www.amazon.in"
TOKEN_URLS = {
    "3.1": "https://api.amazon.com/auth/o2/token",    # NA
    "3.2": "https://api.amazon.co.uk/auth/o2/token",  # EU (includes India)
    "3.3": "https://api.amazon.co.jp/auth/o2/token",  # FE
}

ITEM_RESOURCES = [
    "itemInfo.title",
    "itemInfo.features",
    "images.primary.large",
    "images.variants.large",
    "offersV2.listings.price",
    "offersV2.listings.availability",
]

_token_cache: Dict[str, Any] = {"token": "", "expires": 0.0}
_last_call = [0.0]


class CreatorsApiError(RuntimeError):
    pass


def api_enabled() -> bool:
    return bool(os.getenv("CREATORS_CREDENTIAL_ID", "").strip() and os.getenv("CREATORS_CREDENTIAL_SECRET", "").strip())


def _partner_tag() -> str:
    return os.getenv("AMAZON_ASSOCIATE_TAG", "dealcircuit08-21")


def _token_url() -> str:
    override = os.getenv("CREATORS_TOKEN_URL", "").strip()
    if override:
        return override
    version = os.getenv("CREATORS_CREDENTIAL_VERSION", "3.2").strip()
    return TOKEN_URLS.get(version, TOKEN_URLS["3.2"])


def _get_token(session: requests.Session) -> str:
    now = time.time()
    if _token_cache["token"] and now < _token_cache["expires"] - 60:
        return _token_cache["token"]
    resp = session.post(
        _token_url(),
        data={
            "grant_type": "client_credentials",
            "client_id": os.getenv("CREATORS_CREDENTIAL_ID", "").strip(),
            "client_secret": os.getenv("CREATORS_CREDENTIAL_SECRET", "").strip(),
            "scope": "creatorsapi::default",
        },
        timeout=20,
    )
    if resp.status_code != 200:
        # Never print the response body or credentials; the status is enough to diagnose.
        raise CreatorsApiError(f"Creators API token request failed (HTTP {resp.status_code})")
    body = resp.json()
    token = body.get("access_token", "")
    if not token:
        raise CreatorsApiError("Creators API token response had no access_token")
    _token_cache["token"] = token
    _token_cache["expires"] = now + float(body.get("expires_in", 3600))
    return token


def _post(operation: str, payload: Dict[str, Any], session: Optional[requests.Session] = None) -> Dict[str, Any]:
    if not api_enabled():
        raise CreatorsApiError("Creators API credentials are not set")
    s = session or requests.Session()
    # New accounts are limited to 1 request per second.
    wait = 1.05 - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    _last_call[0] = time.time()
    resp = s.post(
        f"{API_BASE}/{operation}",
        json={"marketplace": MARKETPLACE, "partnerTag": _partner_tag(), **payload},
        headers={
            "Authorization": f"Bearer {_get_token(s)}",
            "Content-Type": "application/json",
            "x-marketplace": MARKETPLACE,
        },
        timeout=25,
    )
    if resp.status_code == 429:
        raise CreatorsApiError("Creators API refused the request (HTTP 429: over the limit, or no recent qualifying sales)")
    if resp.status_code != 200:
        raise CreatorsApiError(f"Creators API {operation} failed (HTTP {resp.status_code})")
    return resp.json()


def _rupees(money: Optional[Dict[str, Any]]) -> str:
    if not money:
        return ""
    amount = money.get("amount")
    if amount is None:
        return money.get("displayAmount", "") or ""
    try:
        return f"₹{int(round(float(amount))):,}"
    except (TypeError, ValueError):
        return money.get("displayAmount", "") or ""


def _short_features(values: List[str]) -> str:
    out: List[str] = []
    for text in values or []:
        if not text or len(text) <= 10:
            continue
        if any(w in text.lower() for w in ["warranty", "brand", "country of origin", "customer service"]):
            continue
        benefit = text.split(":")[0] if ":" in text else text.split(".")[0]
        benefit = re.sub(r"\[.*?\]|\(.*?\)", "", benefit).strip(" -:,.")
        words = benefit.split()
        if 2 <= len(words) <= 7 and benefit.title() not in out:
            out.append(benefit.title())
        if len(out) >= 3:
            break
    return ", ".join(out)


def _best_listing(item: Dict[str, Any]) -> Dict[str, Any]:
    listings = (item.get("offersV2") or {}).get("listings") or []
    for listing in listings:
        if listing.get("isBuyBoxWinner"):
            return listing
    return listings[0] if listings else {}


def item_to_deal(item: Dict[str, Any]) -> Dict[str, Any]:
    """Converts one API item into the same deal dict that fetch_amazon_deal returns."""
    from pipeline.fetch_deal import shorten_product_title  # local import avoids a cycle

    asin = item.get("asin", "")
    info = item.get("itemInfo") or {}
    raw_title = ((info.get("title") or {}).get("displayValue") or "").strip()

    listing = _best_listing(item)
    price = listing.get("price") or {}
    deal_price = _rupees(price.get("money"))
    basis = price.get("savingBasis") or {}
    mrp = _rupees(basis.get("money")) if basis else ""
    pct = (price.get("savings") or {}).get("percentage")
    discount = f"{int(pct)}% OFF" if isinstance(pct, (int, float)) and pct > 0 else ""
    in_stock = ((listing.get("availability") or {}).get("type") or "IN_STOCK") == "IN_STOCK"

    images: List[str] = []
    imgs = item.get("images") or {}
    primary = ((imgs.get("primary") or {}).get("large") or {}).get("url")
    if primary:
        images.append(primary)
    for var in imgs.get("variants") or []:
        url = ((var or {}).get("large") or {}).get("url")
        if url and url not in images:
            images.append(url)

    return {
        "asin": asin,
        "title": shorten_product_title(raw_title) if raw_title else "",
        "full_title": raw_title,
        "price": deal_price,
        "deal_price": deal_price,
        "original_price": mrp,
        "discount": discount,
        "features": _short_features((info.get("features") or {}).get("displayValues") or []),
        "rating": "",  # the API has no star rating; videos show none rather than a guess
        "price_verified": bool(deal_price) and in_stock,
        # Amazon requires its returned link to be used unedited.
        "affiliate_url": item.get("detailPageURL") or f"https://www.amazon.in/dp/{asin}?tag={_partner_tag()}",
        "images": images[:4],
        "source": "creators_api",
    }


def get_items(asins: List[str], session: Optional[requests.Session] = None) -> List[Dict[str, Any]]:
    """Live details for up to 10 ASINs per call (more are split into batches)."""
    deals: List[Dict[str, Any]] = []
    unique = list(dict.fromkeys(a for a in asins if a))
    for i in range(0, len(unique), 10):
        batch = unique[i:i + 10]
        data = _post("getItems", {"itemIds": batch, "itemIdType": "ASIN", "resources": ITEM_RESOURCES}, session)
        items = (data.get("itemResults") or {}).get("items") or []
        by_asin = {it.get("asin"): it for it in items}
        for asin in batch:  # keep the caller's order; the API may reorder results
            if asin in by_asin:
                deals.append(item_to_deal(by_asin[asin]))
    return deals


def search_items(
    keywords: str,
    max_price_rupees: Optional[int] = None,
    min_saving_percent: Optional[int] = None,
    item_count: int = 10,
    item_page: int = 1,
    session: Optional[requests.Session] = None,
    search_index: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Searches amazon.in and returns deal dicts with live prices.

    search_index defaults to AMAZON_API_SEARCH_INDEX (Electronics); pass "All" to search every department.
    """
    payload: Dict[str, Any] = {
        "keywords": keywords,
        "searchIndex": search_index or os.getenv("AMAZON_API_SEARCH_INDEX", "Electronics"),
        "itemCount": max(1, min(10, item_count)),
        "itemPage": max(1, min(10, item_page)),
        "availability": "Available",
        "condition": "New",
        "resources": ITEM_RESOURCES,
    }
    if max_price_rupees:
        payload["maxPrice"] = int(max_price_rupees) * 100  # paise, the lowest denomination
    if min_saving_percent:
        payload["minSavingPercent"] = int(min(99, max(1, min_saving_percent)))
    data = _post("searchItems", payload, session)
    items = (data.get("searchResult") or {}).get("items") or []
    return [item_to_deal(it) for it in items]
