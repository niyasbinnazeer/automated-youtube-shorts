# Master Blueprint: Automated YouTube Shorts E-Commerce Affiliate Engine

---

## 1. Executive Summary & Core Objective

The goal of this project is to build an **autonomous, $0-cost content-to-commerce pipeline** that generates high-converting, vertical (9:16) YouTube Shorts promoting trending e-commerce deals (Amazon, Flipkart, EarnKaro, Cuelinks, etc.), automatically uploads them to YouTube, and streamlines native in-video product tagging for affiliate monetization.

### Key Tenets
1. **Zero Recurring Tool Costs:** All core operations (Voiceover, Video Rendering, Scriptwriting, and Automation) run locally or on free-tier APIs. No subscriptions to ElevenLabs, Creatomate, or paid scraping services.
2. **Authentic Localization:** High-fidelity Indian English neural voices (`en-IN-NeerjaNeural` / `en-IN-PrabhatNeural`) with expressive pacing and dynamic pauses.
3. **95% Automation / 5% Human Touchpoint:** The pipeline handles scraping, writing, voice synthesis, motion graphics, audio ducking, and upload. The user's sole role is a **15–30 second mobile verification** to attach the native YouTube Shopping product tag and switch the video from Unlisted to Public.

---

## 2. End-to-End System Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                        PHASE 1: DEAL EXTRACTION                        │
│   Scrape / API: Amazon PA-API, EarnKaro, Cuelinks, or Web Scraper      │
│   Output: Product Title, Clean Images, Price, Discount %, Affiliate URL │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
┌───────────────────────────────────▼────────────────────────────────────┐
│                   PHASE 2: AI SCRIPT & HOOK ENGINE                     │
│   Gemini 1.5 Flash (Free Tier)                                         │
│   Input: Product specs, problem-solver angle                           │
│   Output: 30-sec script formatted with SSML pauses & emphasis tags     │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
┌───────────────────────────────────▼────────────────────────────────────┐
│               PHASE 3: AUDIO SYNTHESIS & DUCKING                       │
│   Engine: edge-tts (Microsoft Azure Indian Neural Models)              │
│   Voice: en-IN-NeerjaNeural (Female) / en-IN-PrabhatNeural (Male)      │
│   Output: High-bitrate voiceover MP3 + exact duration calculation      │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
┌───────────────────────────────────▼────────────────────────────────────┐
│               PHASE 4: VIDEO ASSEMBLY & ANIMATION                      │
│   Engine: Native FFmpeg Filtergraph (1080x1920 @ 30fps)                │
│   Effects: Dynamic Ken Burns (smooth zoom-in/pan)                      │
│   Audio Mixing: Background track ducked to 15% volume under voice      │
│   Output: final_short.mp4 (9:16 Vertical)                              │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
┌───────────────────────────────────▼────────────────────────────────────┐
│               PHASE 5: YOUTUBE AUTOMATION & TAGGING                    │
│   1. YouTube Data API v3 uploads video as "UNLISTED"                   │
│   2. Script pings Telegram/WhatsApp alert with product link            │
│   3. HUMAN CHECKPOINT (15-30 secs): Open YT Studio App, tap "Products",│
│      attach affiliate sticker, switch to "PUBLIC".                     │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Technology Stack & Zero-Cost Breakdown

| Pipeline Stage | Selected Tool | Why Selected | Monthly Cost |
|---|---|---|---|
| **Orchestration & Coding** | **Google Antigravity** | Agentic IDE with direct terminal, browser, and file execution | **$0** |
| **Deal Scraping** | Python (`requests`, `playwright`) | Direct extraction of product images and details | **$0** |
| **Brain / Scriptwriting** | **Gemini 1.5 Flash API** | Ultra-fast, high rate limits on free tier, writes structured SSML | **$0** |
| **Voice Synthesis (TTS)** | **`edge-tts` (Microsoft Azure)** | Realistic Indian English accent, native emotion & pause control | **$0** |
| **Audio Inspection** | **`mutagen`** | Inspects exact audio duration to synchronize frames & music | **$0** |
| **Video Engine** | **FFmpeg** | Robust local rendering for 9:16 vertical crop, pan/zoom, and mixing | **$0** |
| **Video Distribution** | **YouTube Data API v3** | Official API endpoint for automated video uploads | **$0** |
| **Human Notification** | **Telegram Bot API** | Sends preview and mobile tag reminders instantly | **$0** |
| **Total Pipeline Cost** | — | — | **$0.00 / month** |

---

## 4. Phased Implementation Roadmap

### Phase 1: Local Video & Voice Core (COMPLETED SPEC)
- [x] Configure Indian English voice (`en-IN-NeerjaNeural`) with SSML breaks.
- [x] Build FFmpeg 9:16 Ken Burns zoom-in filter (`zoompan`).
- [x] Implement audio ducking (voice at 100%, background music at 15%).
- [x] Package into modular `AGENT_SPEC.md` for Antigravity autonomous execution.

### Phase 2: Dynamic Scripting with Gemini API
- [ ] Connect Gemini 1.5 Flash via free API key.
- [ ] Design high-converting Shorts prompt:
  - **0–3s:** Viral Hook ("Stop scrolling if you're still using...").
  - **3–18s:** Agitation of the problem + product introduction.
  - **18–25s:** Pricing drop / discount reveal.
  - **25–30s:** Call-to-action ("Check the tagged product sticker below").
- [ ] Output structured SSML with timed breaks (`<break time="250ms"/>`).

### Phase 3: Automated Deal Sourcing & Media Ingestion
- [ ] Connect affiliate networks:
  - **Option A:** Amazon Associates Product Advertising API (PA-API) or structured scraper.
  - **Option B:** EarnKaro / Cuelinks API for multi-store Indian deals (Flipkart, Myntra, Amazon).
- [ ] Downloader module: Automatically grabs high-resolution product hero images, strips background if necessary, and downloads to `assets/products/`.

### Phase 4: Dynamic Captions / Typography Overlay (Optional Enhancement)
- [ ] Integrate **`faster-whisper`** (local, free).
- [ ] Auto-transcribe generated voiceover to get millisecond-level word timestamps.
- [ ] Burn kinetic karaoke-style captions (yellow/white animated words) using FFmpeg `.ass` subtitle filter or **Revideo**.

### Phase 5: YouTube Upload & Mobile Handoff
- [ ] Set up Google Cloud Project with YouTube Data API v3 enabled.
- [ ] Generate OAuth2 refresh token for headless uploads.
- [ ] Script uploads MP4 with metadata:
  - Title: Deal Hook + `#Shorts`
  - Description: Product highlights + official affiliate disclaimer.
  - Visibility: `Unlisted`.
- [ ] Trigger Telegram bot alert: *"Short uploaded! Tap to tag product [Affiliate URL] and publish."*

---

## 5. Human Intervention Protocol (The 5% Manual Rule)

### Why Full Automation Stops at Tagging
YouTube Data API v3 does not expose endpoints for YouTube Shopping product stickers. Third-party web scraping of YouTube Studio violates Google TOS and triggers account security verification.

### The 30-Second Manual Routine:
1. Automated script uploads the Short as **Unlisted**.
2. Telegram bot pings your phone: *"Deal video ready for [Product Name]"*.
3. Open the **YouTube Studio Mobile App**:
   - Go to **Content** $\rightarrow$ **Shorts**.
   - Tap the newly uploaded video $\rightarrow$ Tap **Edit (Pencil icon)**.
   - Tap **Products** $\rightarrow$ Search product or paste store link $\rightarrow$ Select item.
   - Change visibility from **Unlisted** to **Public**.
   - Tap **Save**.

---

## 6. Project Directory Structure in Antigravity

```text
affiliate-shorts-autopilot/
├── AGENT_SPEC.md              # Antigravity autonomous instructions
├── MASTER_PROJECT_PLAN.md     # Full architectural roadmap
├── requirements.txt          # Python dependencies
├── .env                       # API keys (Gemini, YouTube Client ID/Secret)
│
├── assets/
│   ├── music/                # Royalty-free background music tracks (.mp3)
│   └── sample_products/      # High-res product images
│
├── temp/                     # Ephemeral audio (.wav/.mp3), subtitles (.ass)
├── output/                   # Final rendered 9:16 Shorts (.mp4)
│
├── pipeline/
│   ├── __init__.py
│   ├── deal_scraper.py       # Sourcing deals, titles, discounts, images
│   ├── script_generator.py   # Gemini SSML generation
│   ├── voice_gen.py          # Edge-TTS Indian neural synthesis
│   ├── video_assembler.py    # FFmpeg zoom, ducking, and render engine
│   └── yt_uploader.py        # YouTube Data API upload module
│
└── main.py                   # Master CLI / cron runner
```

---

## 7. Immediate Next Steps

1. **Workspace Launch:** Open the project directory inside Google Antigravity.
2. **Execute Stage 1:** Run `AGENT_SPEC.md` so Antigravity compiles and tests your first video render artifact.
3. **Connect Gemini API:** Hook up the automated script-generation step using a free Google AI Studio key.
4. **Configure Affiliate Data Feed:** Finalize whether to pull deals via Amazon PA-API, EarnKaro, or a direct deals scraper.