from __future__ import annotations
"""Direct CLI & programmatic wrapper for render_short_video."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.video_assembler import render_short_video

if __name__ == "__main__":
    from main import main
    main()

