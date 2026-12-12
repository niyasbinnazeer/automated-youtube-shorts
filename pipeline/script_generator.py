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
import random
import warnings
from typing import Dict, Any, Optional
from dotenv import load_dotenv

warnings.filterwarnings("ignore")
load_dotenv()

CREATOR_PROMPT_TEMPLATE = """You are a lead creator scriptwriter for a top viral tech YouTube channel (like TechBurner, Beebom, MKBHD).
Write a high-retention 17-21 second YouTube Short script for this tech deal:

Product Name: {title}
Original MRP: {original_price}
Deal Price: {deal_price}
Discount: {discount}
Key Features: {features}

STRICT HOOK & SCRIPT RULES:
1. 0–3s (The Viral Hook): {hook_instruction}
   The hook must name the product category in the first sentence and be under 12 words.
   NEVER start with "Hello guys", "Today we have", "Check out this", "Amazon just crashed the price", or greeting filler.
2. 3–13s (Agitation & Solution): Name the {title} clearly. {feature_instruction} Use 2 brisk, punchy sentences. Do NOT use bizarre metaphors like "complete toys".
   NEVER invent specs, numbers, ratings or claims that are not in Key Features.
3. 13–19s (The Value Drop): {price_drop_instruction}
4. 19–24s (Conversion CTA): {cta_instruction}

CRITICAL RETENTION & SUBTITLE FORMATTING:
- Total word count MUST be strictly between 40 and 50 words so it speaks briskly in 17–21 seconds.
- Always write prices with "Rs." before the number (e.g., "Rs. 999", NEVER bare numbers like "999").
- Always write percentages with "%" attached (e.g., "74% off").
- Keep sentences short and punchy with single periods—no ellipses (...) or long mid-sentence dashes.
- Output ONLY the raw spoken narration text. Absolutely NO brackets, NO stage directions, NO asterisks, NO quotation marks.
"""


# Rotating hook styles so every Short doesn't open with the same sentence
HOOK_STYLES = [
    'Open with a relatable problem the product solves, e.g. "Your phone dies by lunch? Fix that for cheap."',
    'Open with a bold price contrast, e.g. "This costs less than a pizza and fixes your desk setup."',
    'Open with a direct question to the viewer, e.g. "Still using a tangled wired earphone in 2026?"',
    'Open with a surprising specific spec from Key Features, stated as a fact, e.g. "Forty hours of battery. Under a thousand rupees."',
    'Open with a quick myth-buster, e.g. "Good earbuds do not need to cost five thousand rupees."',
]

FALLBACK_HOOKS = [
    "Here is a deal worth a look today.",
    "Quick price drop alert from Amazon.",
    "Want a budget upgrade? Look at this one.",
    "This one just dropped in price.",
]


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

    # Resolve CTA mode: "description" (100% hands-off via DealCircuit.in + channel bio) or "shopping_tag"
    mode = cta_mode if cta_mode != "auto" else os.getenv("DEFAULT_CTA_MODE", "description").lower()
    if mode == "shopping_tag":
        cta_instruction = 'End with this exact conversion call: "Tap the View Products button below or visit DealCircuit.in, and subscribe for daily price drops!"'
        fallback_cta = "Tap the View Products button below or visit DealCircuit.in, and subscribe for daily price drops!"
    else:
        cta_instruction = 'End with this exact conversion call: "Grab this deal right now on DealCircuit.in or via our channel bio link, and subscribe for daily price drops!"'
        fallback_cta = "Grab this deal right now on DealCircuit.in or via our channel bio link, and subscribe for daily price drops!"

    # Clean currency formatting
    clean_deal = str(deal_price).replace("₹", "Rs. ").replace("Rs.", "Rs. ").strip()
    clean_deal = " ".join(clean_deal.split())
    if clean_deal and clean_deal[0].isdigit():
        clean_deal = f"Rs. {clean_deal}"

    clean_mrp = str(original_price).replace("₹", "Rs. ").replace("Rs.", "Rs. ").strip()
    clean_mrp = " ".join(clean_mrp.split())
    if clean_mrp and clean_mrp[0].isdigit():
        clean_mrp = f"Rs. {clean_mrp}"

    has_real_discount = bool(discount and "%" in str(discount))
    clean_disc = str(discount).strip() if has_real_discount else ""

    # "74% OFF" -> "74% off", spoken as "that's 74% off" (never "saving you 74% OFF")
    spoken_disc = clean_disc.lower().replace("off", "").strip() + " off" if clean_disc else ""

    if clean_mrp and clean_disc:
        price_drop_instruction = (
            f'Announce the price drop with excitement: "Usually {clean_mrp}, right now it is down to just {clean_deal} on Amazon. That is {spoken_disc}!"'
        )
    elif clean_mrp:
        price_drop_instruction = (
            f'Announce the price drop with excitement: "Usually {clean_mrp}, right now it is down to just {clean_deal} on Amazon!"'
        )
    else:
        price_drop_instruction = (
            f'Announce the flash price with excitement: "Right now you can grab it for just {clean_deal} on Amazon in this limited-time flash drop!"'
        )

    if features:
        feature_instruction = "Highlight the 2 most useful items from Key Features."
    else:
        feature_instruction = "No feature list is available, so describe in plain words what this kind of product is used for, without any specific numbers."

    if key and key.strip() and key != "your_gemini_api_key_here":
        try:
            from google import genai
            client = genai.Client(api_key=key)
            prompt = CREATOR_PROMPT_TEMPLATE.format(
                title=title,
                original_price=clean_mrp or "N/A",
                deal_price=clean_deal,
                discount=clean_disc or "N/A",
                features=features or "Not available",
                hook_instruction=random.choice(HOOK_STYLES),
                feature_instruction=feature_instruction,
                price_drop_instruction=price_drop_instruction,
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
            lines = [l for l in script_text.splitlines() if not l.startswith("[") and not l.startswith("**")]
            cleaned = " ".join(lines).replace('"', '').replace('*', '').strip()
            return cleaned
        except Exception as e:
            print(f"Gemini API note: {e}. Using creator-grade fallback template.")

    # High-converting Creator Fallback Template
    if clean_mrp and clean_disc:
        price_sentence = f"Usually {clean_mrp}, right now it is down to just {clean_deal} on Amazon. That is {spoken_disc}."
    elif clean_mrp:
        price_sentence = f"Usually {clean_mrp}, right now it is down to just {clean_deal} on Amazon."
    else:
        price_sentence = f"Right now it has dropped to just {clean_deal} on Amazon for a limited time."

    hook = random.choice(FALLBACK_HOOKS)
    feature_sentence = f"The {title} gives you {features}. " if features else f"It is the {title}. "
    fallback_script = (
        f"{hook} "
        f"{feature_sentence}"
        f"{price_sentence} "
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
