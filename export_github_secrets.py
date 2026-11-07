from __future__ import annotations
"""Helper to prepare GitHub Actions Secrets for 24/7 Cloud Automation."""

import os
import base64
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def main():
    print("=" * 65)
    print("☁️ GITHUB ACTIONS SECRETS EXPORTER")
    print("=" * 65)
    print("To run this 24/7 in the cloud without your Mac being turned on:")
    print("1. Push this project to a PRIVATE GitHub repository.")
    print("2. Go to your GitHub Repo -> Settings -> Secrets and variables -> Actions.")
    print("3. Add the following 5 Repository Secrets:\n")

    # 1. GEMINI_API_KEY
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    print("Secret Name:  GEMINI_API_KEY")
    print(f"Secret Value: {gemini_key}\n" + "-" * 50)

    # 2. AMAZON_ASSOCIATE_TAG
    tag = os.getenv("AMAZON_ASSOCIATE_TAG", "dealcircuit08-21")
    print("Secret Name:  AMAZON_ASSOCIATE_TAG")
    print(f"Secret Value: {tag}\n" + "-" * 50)

    # 3. GOOGLE_SHEET_WEBHOOK_URL
    webhook = os.getenv("GOOGLE_SHEET_WEBHOOK_URL", "")
    print("Secret Name:  GOOGLE_SHEET_WEBHOOK_URL")
    print(f"Secret Value: {webhook}\n" + "-" * 50)

    # 4. YOUTUBE_CLIENT_SECRETS
    client_secrets = Path("client_secrets.json")
    if client_secrets.exists():
        print("Secret Name:  YOUTUBE_CLIENT_SECRETS")
        print(f"Secret Value: {client_secrets.read_text().strip()}\n" + "-" * 50)

    # 5. YOUTUBE_TOKEN_BASE64
    token_pickle = Path("token.pickle")
    if token_pickle.exists():
        b64 = base64.b64encode(token_pickle.read_bytes()).decode("utf-8")
        print("Secret Name:  YOUTUBE_TOKEN_BASE64")
        print(f"Secret Value: {b64}\n" + "-" * 50)

    print("=" * 65)
    print("✓ Once saved, GitHub Actions will automatically run 3x every day,")
    print("  uploading as UNLISTED and updating your Google Sheet while your Mac is off!")
    print("=" * 65)


if __name__ == "__main__":
    main()

