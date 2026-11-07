# PROJECT DIRECTIVE: Automated YouTube Shorts E-Commerce Video Engine

## 1. Role & Objective
Act as an autonomous Python media engineer in Google Antigravity. Your objective is to scaffold, install, configure, execute, and verify a complete, zero-cost pipeline that produces 9:16 vertical YouTube Shorts (1080x1920) for e-commerce deals.

The pipeline combines:
- **Microsoft Azure/Edge Indian Neural Voiceover** via `edge-tts` (`en-IN-NeerjaNeural` or `en-IN-PrabhatNeural`).
- **Smooth Ken Burns zoom/pan animation** on product images using native `ffmpeg`.
- **Background music integration** with automatic audio ducking (music lowered to 15% under voice).
- **Automated orchestration** that requires zero paid APIs.

---

## 2. Workspace Layout
Ensure the following directory structure exists in the project workspace:

```text
affiliate-shorts-autopilot/
├── AGENT_SPEC.md              # This directive
├── requirements.txt          # Python dependencies
├── assets/
│   ├── music/                # Store royalty-free upbeat background audio (.mp3)
│   └── sample_products/      # Store demo/scraped product images (.jpg / .png)
├── temp/                     # Ephemeral audio and frame files (auto-cleared)
├── output/                   # Final rendered MP4 videos
├── pipeline/
│   ├── __init__.py
│   ├── voice_gen.py          # Indian Neural TTS with SSML inflection
│   └── video_assembler.py    # FFmpeg 9:16 Pan/Zoom + Ducking Engine
└── run_pipeline.py           # Master execution script
```

---

## 3. Environment & Prerequisites Checklist
Run terminal checks and install missing components:

1. **System FFmpeg**: Check with `ffmpeg -version`. If missing on macOS, install using `brew install ffmpeg`.
2. **Python Requirements**: Create `requirements.txt` with:
   ```text
   edge-tts>=6.1.12
   mutagen>=1.47.0
   requests>=2.31.0
   pillow>=10.2.0
   ```
   Install them via: `pip install -r requirements.txt`.

---

## 4. Implementation Specs

### A. Voice Engine (`pipeline/voice_gen.py`)
- **Default Voice**: `en-IN-NeerjaNeural` (Female, crisp Indian-English accent) or `en-IN-PrabhatNeural` (Male).
- **Dynamic SSML Formatting**: Wrap all raw text input in a valid `<speak>` and `<mstts:express-as>` payload with configurable pause tags (`<break time="250ms"/>`).
- **Function**: `async def generate_voiceover(ssml_text: str, output_path: str) -> str`
- Must export high-quality `.mp3` into `temp/`.

### B. Media Assembler (`pipeline/video_assembler.py`)
- **Resolution**: Strict 9:16 vertical standard (`1080x1920`).
- **Image Motion (Ken Burns)**:
  - Scale and crop source image to fill `1080x1920`.
  - Apply `zoompan` filter zooming from `1.0x` to `1.18x` smoothly over the exact duration of the voiceover + 1 second padding.
- **Audio Ducking**:
  - Input 0: Product Image (`loop 1`)
  - Input 1: Voiceover MP3
  - Input 2: Background Music MP3 (looped via `-stream_loop -1`)
  - Filter graph must lower music volume to `0.15` and combine voice + music via `amix=inputs=2:duration=first:dropout_transition=2`.
  - If no background music is provided, gracefully render with voiceover only.
- **Codec Profile**: `-c:v libx264 -preset fast -pix_fmt yuv420p -c:a aac -b:a 192k`.

### C. Master Orchestrator (`run_pipeline.py`)
- Accepts product details (title, hook, offer script, image path, optional music path).
- Ensures directories exist.
- Triggers `generate_voiceover()`.
- Calculates duration using `mutagen.mp3.MP3`.
- Calls `video_assembler.py` to compile the final `.mp4` into `output/`.
- Cleans up ephemeral files in `temp/`.
- Emits output filepath and file size upon completion.

---

## 5. Mock Asset Provisioning (For Initial Test Run)
If no local files are present in `assets/`:
1. Use `Pillow` in Python to generate a clean, mock 1080x1080 test card with text "PREMIUM WIRELESS EARBUDS - 50% OFF" and save as `assets/sample_products/test_product.jpg`.
2. Generate an empty or synthesized ambient audio track or accept runs where music is bypassed until user drops their MP3 into `assets/music/`.

---

## 6. Execution Instructions for Antigravity Agent
1. **Scaffold**: Build the directories and files defined in Section 2.
2. **Setup**: Verify FFmpeg and install Python dependencies.
3. **Execute Test Run**: Execute `python run_pipeline.py`.
4. **Self-Heal**: If FFmpeg exits with non-zero status codes (aspect ratio mismatch or filter errors), inspect standard error, adjust the filter complex, and re-run.
5. **Surface Artifact**: Present the rendered `output/final_short.mp4` for review.