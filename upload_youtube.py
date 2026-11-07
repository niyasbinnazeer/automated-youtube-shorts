from __future__ import annotations
"""Root CLI entrypoint for YouTube Short Uploader & Mobile Handoff."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline.yt_uploader import upload_short_to_youtube, format_youtube_metadata

if __name__ == "__main__":
    import pipeline.yt_uploader as uploader
    uploader.main() if hasattr(uploader, "main") else None

