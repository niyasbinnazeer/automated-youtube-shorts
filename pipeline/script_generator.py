from __future__ import annotations
"""Creator-Grade AI Script & Hook Generation Engine using Gemini API.

Adheres strictly to the TechBurner / MKBHD creator-grade hook formula:
- 0–3s (The Hook): "If you're still using [outdated alternative] in 2026, you're doing it wrong."
- 3–15s (The Agitation & Solution): Exact specs, wattages, or problem solved in 2 crisp sentences.
- 15–25s (The Value Drop): "Usually [MRP], but right now it's down to [Deal Price] on Amazon."
- 25–30s (Native YouTube CTA): "Tap the [View Products] button tagged right below to lock in the discount before it ends."
"""

import os
import json
import warnings
from typing import Dict, Any, Optional
from dotenv import load_dotenv

warnings.filterwarnings("ignore")
load_dotenv()

CREATOR_PROMPT_TEMPLATE = """You are a lead creator scriptwriter for a top viral tech YouTube channel (like TechBurner, Beebom, Ali Abdaal).
Write a high-retention 25-28 second YouTube Short script for this tech deal:

Product Name: {title}
Original MRP: {original_price}
Deal Price: {deal_price}
Discount: {discount}
Key Features: {features}

STRICT HOOK & SCRIPT RULES:
1. 0–3s (The Viral Hook): MUST start with an urgent, disruptive pattern interrupt or negative curiosity frame:
   - "If you are still using [inferior alternative] in 2026, stop wasting your money."
   - OR "Amazon just crashed the price on one of the most useful gadgets of 2026."
   NEVER start with "Hello guys", "Today we have", "Check out this", or greeting filler.
2. 3–15s (Agitation & Solution): Highlight 2 standout killer specs and explain why it destroys the competition in 2 fast-paced, punchy sentences.
3. 15–24s (The Value Drop): Announce the price drop with excitement:
   "Usually {original_price}, but right now it is down to just {deal_price} on Amazon. That is an insane {discount} off."
4. 24–28s (Dual Conversion CTA): {cta_instruction}

CRITICAL RETENTION FORMATTING:
- Total word count MUST be strictly between 55 and 68 words so it speaks briskly in ~25-28 seconds.
- High-energy, punchy, conversational Indian English delivery.
- Output ONLY the raw spoken narration text. Absolutely NO brackets, NO stage directions, NO asterisks, NO quotation marks.
"""


def generate_short_script(
    title: str,
    deal_price: str,
    original_price: str = "",
    discount: str = "",
    features: str = "",
    cta_mode: str = "auto",
    api_key: Optional[str] = None,
) -> str:
    """Generates a creator-grade YouTube Shorts script using Gemini API with exact retention pacing."""
    key = api_key or os.getenv("GEMINI_API_KEY")

    # Resolve CTA mode: "description" (100% hands-off) or "shopping_tag" (in-app tagger)
    mode = cta_mode if cta_mode != "auto" else os.getenv("DEFAULT_CTA_MODE", "description").lower()
    if mode == "shopping_tag":
        cta_instruction = 'End with this exact subscriber + link conversion call: "Tap the View Products button tagged below, and subscribe for daily price drops!"'
        fallback_cta = "Tap the View Products button tagged below, and subscribe for daily price drops!"
    else:
        cta_instruction = 'End with this exact subscriber + link conversion call: "Grab this deal from the direct link in the description, and subscribe for daily price drops!"'
        fallback_cta = "Grab this deal from the direct link in the description, and subscribe for daily price drops!"

    # Clean currency formatting
    clean_deal = str(deal_price).replace("₹", "Rs. ").strip()
    clean_mrp = str(original_price).replace("₹", "Rs. ").strip()

    if key and key.strip() and key != "your_gemini_api_key_here":
        try:
            from google import genai
            client = genai.Client(api_key=key)
            prompt = CREATOR_PROMPT_TEMPLATE.format(
                title=title,
                original_price=clean_mrp or "full retail price",
                deal_price=clean_deal,
                discount=discount or "a massive discount",
                features=features or "ultra-fast performance and premium durability",
                cta_instruction=cta_instruction,
            )
            model_name = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            script_text = ""
            if hasattr(response, "candidates") and response.candidates:
                for candidate in response.candidates:
                    if candidate.content and candidate.content.parts:
                        for part in candidate.content.parts:
                            if hasattr(part, "text") and part.text:
                                script_text += part.text + " "
            if not script_text.strip() and hasattr(response, "text"):
                script_text = response.text

            script_text = script_text.strip()
            # Clean any leftover formatting or stage directions
            lines = [l for l in script_text.splitlines() if not l.startswith("[") and not l.startswith("**")]
            cleaned = " ".join(lines).replace('"', '').replace('*', '').strip()
            return cleaned
        except Exception as e:
            print(f"Gemini API note: {e}. Using creator-grade fallback template.")

    # High-converting Creator Fallback Template
    mrp_text = f"Usually {original_price}" if original_price else "Usually priced way higher"
    disc_text = f"That's {discount} off!" if discount else "That is a huge discount!"
    fallback_script = (
        f"If you're still settling for cheap alternatives in 2026, you're doing it completely wrong. "
        f"The {title} solves this with {features or 'top-tier performance and premium build quality'}. "
        f"{mrp_text}, but right now it's down to just {deal_price} on Amazon. {disc_text} "
        f"{fallback_cta}"
    )
    return fallback_script


if __name__ == "__main__":
    script = generate_short_script(
        title="Sony WH-1000XM5 Wireless Headphones",
        deal_price="₹19,989",
        original_price="₹34,990",
        discount="43% OFF",
        features="industry-leading noise cancellation, 30-hour battery life, ultra-comfortable fit",
    )
    print("Generated Creator-Grade Script:\n" + script)
