from __future__ import annotations
"""EarnKaro Official Affiliate Link Converter Engine.

Integrates with the official EarnKaro Converter API (ekaro-api.affiliaters.in)
to convert any supported Indian e-commerce links (Flipkart, Myntra, Ajio, Nykaa,
Tata CLiQ, Swiggy Instamart, etc.) into EarnKaro affiliate commission links.
"""

import os
import json
import requests
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

EARNKARO_API_URL = "https://ekaro-api.affiliaters.in/api/converter/public"
DEFAULT_EARNKARO_TOKEN = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJfaWQiOiI2OTBhYzBiMDQ2MjkxYzAwMjI3MGM0N2YiLCJYX2tleSI6IjU3NzU5MjUiLCJpYXQiOjE3NjIzMTI4ODF9."
    "cRxV3l5_2tR-sE6N40w6Y9tU7q-9t18R_0B1I1c8yL8"
)
EARNKARO_API_TOKEN = os.getenv("EARNKARO_API_TOKEN", DEFAULT_EARNKARO_TOKEN)


def convert_deal_via_earnkaro(deal_text: str, api_token: Optional[str] = None) -> str:
    """Converts URLs inside deal_text into EarnKaro affiliate links via official API.
    
    Args:
        deal_text: The full text or URL containing the target deals.
        api_token: Optional override token (defaults to EARNKARO_API_TOKEN env var).
        
    Returns:
        The converted text with EarnKaro affiliate links, or original text if API fails.
    """
    raw_token = api_token or os.getenv("EARNKARO_API_TOKEN") or DEFAULT_EARNKARO_TOKEN
    token = raw_token.strip().strip('"').strip("'")
    if not token or token == "{your_api_token}":
        # Graceful fallback: return original text if token is not configured yet
        return deal_text

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    payload = json.dumps({
        "deal": deal_text,
        "convert_option": "convert_only"
    })

    try:
        response = requests.post(EARNKARO_API_URL, headers=headers, data=payload, timeout=12)
        if response.status_code == 200:
            res_data = response.json()
            # EarnKaro API typically returns {"success": 1, "data": "https://myntr.it/..."}
            # OR an error message inside "data": "We could not locate an affiliate URL to send..."
            if isinstance(res_data, dict):
                converted = str(res_data.get("data") or res_data.get("converted_deal") or res_data.get("deal") or "").strip()
                if (
                    converted
                    and converted.startswith("http")
                    and "could not locate" not in converted.lower()
                ):
                    return converted
            elif isinstance(res_data, str) and res_data.strip().startswith("http"):
                return res_data.strip()
        else:
            print(f"EarnKaro API returned HTTP {response.status_code}: {response.text}")
    except Exception as e:
        print(f"EarnKaro API conversion note: {e}")

    return deal_text


def convert_url_to_earnkaro(url: str, api_token: Optional[str] = None) -> str:
    """Convenience wrapper for single product URL conversion."""
    return convert_deal_via_earnkaro(url, api_token=api_token)


if __name__ == "__main__":
    test_deal = "🔥 Huge Flipkart Loot! boAt Airdopes 141 @ ₹899: https://www.flipkart.com/boat-airdopes-141"
    token = os.getenv("EARNKARO_API_TOKEN", "")
    if token:
        print(f"Testing EarnKaro conversion with token: {token[:8]}...")
        converted = convert_deal_via_earnkaro(test_deal)
        print("Converted Output:\n", converted)
    else:
        print("ℹ️ EARNKARO_API_TOKEN is not configured yet in .env.")
        print("Set EARNKARO_API_TOKEN=your_token_here to activate multi-store affiliate conversion!")

