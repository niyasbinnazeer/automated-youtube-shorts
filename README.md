# 🎬 Autonomous YouTube Shorts Affiliate Engine

An autonomous, **$0-tool-cost** video generation pipeline that transforms Amazon/Flipkart deals into high-retention 9:16 vertical YouTube Shorts with agency-grade motion graphics, Indian English neural voiceovers, kinetic karaoke captions, and automated publishing handoffs.

---

## ⚡ Key Highlights

- **100% Free / $0 Tool Cost:** No ElevenLabs, Creatomate, or paid APIs. Powered by local FFmpeg 7.1, Microsoft Edge-TTS neural voices, Rembg local AI cutout models, and Google Gemini.
- **Automated Affiliate Link Insertion:** Auto-injects your Amazon Associates tag (`dealcircuit08-21`) into every scraped product URL.
- **7-Layer Motion Graphics Engine:**
  - **Layer 0:** 1080×1920 ambient studio glow with dynamic Ken Burns zoom & radial spotlight.
  - **Layer 1:** 3D floating product cutouts with studio halo, drop shadow, and smooth sine bobbing physics.
  - **Layer 2:** Top Deal Banner with TrueType typography (`Arial Black`), gold border, and accurate MRP diagonal strikethrough.
  - **Layer 3:** Dynamic floating feature spec pills (`⚡ 40H BATTERY`, `🔇 ACTIVE NOISE CANCELLATION`).
  - **Layer 4:** Kinetic karaoke captions with neon yellow text and spring scale bounce.
  - **Layer 5:** Pulsing neon bottom CTA pointing directly to YouTube's native shopping tag sticker.
  - **Master Audio:** 48kHz stereo master, voice boosted to 125%, background music ducked to 12% with a 1.2s smooth exit fadeout.
- **95% Autonomous / 5% Human Touchpoint:** Headless upload to YouTube as `UNLISTED` + instant Telegram mobile notification to spend 15–30 seconds pinning the native YouTube Shopping tag before flipping to `PUBLIC`.

---

## 🛠️ Project Structure

```
Automated Youtube Shorts/
├── main.py                  # Master CLI Orchestrator (single deal, URL, or batch)
├── scheduler.py             # Autonomous cron/interval queue runner
├── run_pipeline.py          # Direct pipeline runner
├── sample_deals.json        # Batch deals demo file
├── deals_queue.json         # Automated publishing queue
├── pipeline/
│   ├── fetch_deal.py        # Amazon deal & gallery scraper (auto-injects tag dealcircuit08-21)
│   ├── deal_scraper.py      # Multi-source scraper & gallery asset downloader
│   ├── script_generator.py  # Gemini-powered viral hook & scriptwriter (~1.7s)
│   ├── voice_gen.py         # Edge-TTS Indian Neural voice synthesis & word boundaries
│   ├── subtitle_gen.py      # Word-synced .ass kinetic subtitles with pop-in scale tags
│   ├── asset_prep.py        # Rembg studio cutouts, typography badges & ambient backdrops
│   ├── video_assembler.py   # Native FFmpeg 7-layer motion graphics compositor
│   └── yt_uploader.py       # YouTube Data API v3 uploader & Telegram alerting
└── assets/
    ├── music/               # Upbeat pop & lofi royalty-free audio tracks
    └── sample_products/     # High-res product angles & cached demo assets
```

---

## 🚀 Quickstart Commands

### 1. Run Automated Test Suite
Verifies all 6 subsystems (Scraping, AI Scriptwriting, Voice, Subtitles, Fonts, SFX):
```bash
.venv/bin/python3 test_suite.py
```

### 2. Test Demo Mode (Creator-Grade Output)
Renders a complete Short with Gemini-written copy, neural voice, 14-cut pacing, and Hormozi captions:
```bash
.venv/bin/python3 main.py --demo
```

### 3. Scrape Live Amazon Deal & Auto-Inject Affiliate Tag
Pass any Amazon India product URL. The pipeline extracts ASIN, tags it with `dealcircuit08-21`, downloads gallery photos, and renders the video:
```bash
.venv/bin/python3 main.py --url "https://www.amazon.in/dp/B0GKFDM4JZ"
```

Or run the deal fetcher directly to inspect scraped JSON:
```bash
.venv/bin/python3 pipeline/fetch_deal.py "https://www.amazon.in/dp/B09XS7JWHH"
```

### 3. Batch Video Generation
Process multiple deals from a JSON file in one command:
```bash
.venv/bin/python3 main.py --batch sample_deals.json
```

### 4. Automated Publishing Scheduler
Run the autonomous queue processor:
```bash
# Process next pending deal in deals_queue.json and exit
.venv/bin/python3 scheduler.py --once

# Run continuous background scheduler (every 3 hours)
.venv/bin/python3 scheduler.py --interval-minutes 180
```

---

## ⚙️ Environment Configuration (`.env`)

```env
# Gemini API Key (Configured)
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.1-flash-lite

# Amazon Associates Tag
AMAZON_ASSOCIATE_TAG=dealcircuit08-21

# YouTube Data API Credentials (for automated upload)
YOUTUBE_CLIENT_SECRETS_FILE=client_secrets.json

# Telegram Alerts (Mobile handoff notification)
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# Voice Settings
DEFAULT_VOICE=en-IN-NeerjaNeural

# Amazon access (GitHub secret AMAZON_PROXY_URL). Amazon blocks GitHub's cloud IPs,
# so without a proxy no live price loads there and the run posts nothing.
AMAZON_PROXY_URL=

# 1 = post saved backup deals without a live price check (off by default)
ALLOW_UNVERIFIED_DEALS=0
```

### Price accuracy rules
- A Short is only made when Amazon's live page confirms the price, MRP and a discount of at least `--min-discount`.
- Backup deals (curated pool, past Telegram deals) are re-checked live; their saved prices are never shown as today's price.
- Long-form videos need at least 5 on-topic items with live prices (`--min-items`); otherwise the day is skipped and the next topic is used tomorrow.
- Star ratings are shown only when Amazon shows one for that product.

### Amazon Creators API (recommended for live prices)
GitHub's servers are usually blocked by Amazon's product pages. Amazon's official Creators API avoids that:
1. In Associates Central, open **Tools > Creators API**, then **Create Application** and **Create Credential**. Amazon only offers this to Associates accounts with recent qualifying sales.
2. Add `CREATORS_CREDENTIAL_ID`, `CREATORS_CREDENTIAL_SECRET` and `CREATORS_CREDENTIAL_VERSION` (shown with the credential, usually `3.2` for amazon.in) as repository secrets.
3. Shorts and long-form discovery then search Amazon through the API first and only scrape pages if the API refuses.

Notes: the API gives live price, MRP, % off, photos and feature bullets, but no star rating, so API-sourced videos show no rating. Affiliate links returned by the API are used unedited, as Amazon requires. Access pauses after 30 days with no referred sales, and the pipeline then falls back to scraping.

---

## 📱 The 5% Mobile Handoff Protocol

YouTube requires native YouTube Shopping product tag stickers to be attached through YouTube Studio:
1. Video is generated and automatically uploaded to YouTube with privacy set to `UNLISTED`.
2. A Telegram alert is instantly sent to your mobile phone with the direct video link.
3. Open YouTube Studio on your phone $\to$ tap **Edit** $\to$ **Products** $\to$ select the product $\to$ change visibility to **Public**.
4. Time required: **~20 seconds** per video.


## Motion graphics Shorts (Remotion)

Shorts are rendered by the Remotion project in `remotion/` (the look approved on Dec 26, 2026):
a hook with the price, up to 3 features, the price drop, then "link in bio", with word-by-word captions.

- `pipeline/short_plan.py` words the Short. Prices and savings come only from the checked deal data;
  Gemini only words the hook phrase and features, and any number it uses must be in the deal's feature text.
- `pipeline/gemini_voice.py` records each line with Gemini's voice in an Indian English style, about 12% slower
  than its default. If Gemini can't voice the whole Short, it uses Microsoft's Indian English voice instead.
- `pipeline/voice_rotation.py` switches between the female (Kore) and male (Puck) voice in random runs of
  1 to 3 Shorts; the state is kept in `data/voice_rotation.json`.
- `pipeline/remotion_render.py` renders the video. If Remotion fails, that run posts nothing (set `ALLOW_CLASSIC_FALLBACK=1`
  to fall back to the old look instead). `python run_pipeline.py --renderer classic` forces the old look.
- `remotion/check.sh` renders frames for the cases in `remotion/test-props/` (no features, one feature without MRP, three
  features, a long price); the Remotion check workflow runs it on every pull request that touches `remotion/`.

Preview or tweak the design: `cd remotion && npm ci && npx remotion studio` (uses `src/sample-props.json`).
Fonts in `remotion/public/fonts` are Inter Tight, Instrument Serif and JetBrains Mono (SIL Open Font License).
