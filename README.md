# SiteVaani

**Voice-first *haziri* (attendance), *kharchi* (cash advance), and material ledger for India’s small construction contractors (*thekedars*).**

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Single%20Container-2496ED?style=flat-square&logo=docker&logoColor=white)](https://www.docker.com/)
[![Zero-Key Mode](https://img.shields.io/badge/Voice%20Engine-Zero--Key%20Local-1F6F4A?style=flat-square)](#configuration-envexample)
[![Tests](https://img.shields.io/badge/Tests-9%2F9%20Passing-1F6F4A?style=flat-square)](#automated-testing)
[![License: MIT](https://img.shields.io/badge/License-MIT-635F56?style=flat-square)](#license)

`[Demo Video (YouTube)](#)` · `[Pitch Deck (PDF)](#)` · `[Live Demo (Optional)](#)`

---

## Problem vs. Solution

| On-Site Reality for Small Contractors | How SiteVaani Solves It |
| --- | --- |
| Daily attendance (*haziri*), cash advances (*kharchi*), and material deliveries (*cement, ret, sariya*) are scribbled in pocket diaries and lost or miscalculated on Saturday settlement. | **One-breath Hinglish voice logging:** Speak multi-intent updates (*"Ramesh ka aadha din, Sonu ko 500 kharchi, 100 bori UltraTech cement"*) into a daylight-readable mobile ledger. |
| Existing accounting apps require tedious form entry, English literacy, or paid cloud LLM keys that break on job sites. | **Deterministic Zero-Key Local Voice Engine:** Runs 100% locally in a single container with zero `.env` or API keys, built-in disambiguation, high-value guardrails, and one-tap WhatsApp *Hisaab Chitthi* slips. |

---

## Quick Start (Zero-Key Docker Setup)

**Starts cleanly with zero API keys and no `.env` file.**

```bash
git clone https://github.com/AkshatKumarSingh001/SiteVaani.git
cd SiteVaani
docker compose up --build
```

Open **`http://localhost:3000`** in Chrome or Edge.

On first startup, SQLite automatically seeds two active sites so every tab is immediately testable:
- **Sharma Ji Site** *(active default)* — 6 workers (*Ramesh*, *Sonu*, *Raju Mistri*, *Raju Beldar*, *Manoj*, *Vijay*), earlier-week attendance/kharchi entries, and initial stock (`50 bori UltraTech Cement`, `2000 pieces Bricks (Eent)`).
- **Patel Villa** — 2 workers (*Suresh*, *Deepak*), earlier-week entries, and `30 bori ACC Cement`.

> **Tip for testing without a microphone:** Use the 4 clickable **Try Demo Chips** or the keyboard toggle directly above the mic button in the bottom dock.

<details>
<summary>Run locally without Docker (Python 3.11+)</summary>

```bash
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 3000 --reload
```

Then open `http://localhost:3000`.

</details>

---

## System Architecture

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryTextColor': '#0F172A', 'secondaryTextColor': '#0F172A', 'tertiaryTextColor': '#0F172A', 'lineColor': '#EA580C', 'edgeLabelBackground': '#FEF3C7'}}}%%
flowchart TB
    subgraph Client["Client Layer — Warm Paper Mobile UI (Port 3000)"]
        UI["static/index.html + styles.css + app.js"]
        STT["Web Speech API (hi-IN / en-IN)"]
        TTS["SpeechSynthesis Spoken Reply"]
        CHITTHI["Perforated Hisaab Chitthi + WhatsApp Link"]
        DEMO["Try Demo Chips + Manual Input + Edit Modals"]
    end

    subgraph API["Application Layer — FastAPI (app/main.py)"]
        ROUTES["REST API + Static File Server"]
        MODELS["Pydantic Schemas (app/models.py)"]
    end

    subgraph NLU["Voice NLU Layer (app/parser.py)"]
        OPT["Optional GEMINI_API_KEY Rewrite Hook"]
        NORM["Devanagari-to-Hinglish + Phonetic + Hindi Number Normalizer"]
        PARSE["Multi-Intent Extractor + Correction / Hisaab Engine"]
        STATE["Ambiguity & High-Value Guardrail State Machine"]
    end

    subgraph DB["Persistence Layer — SQLite (app/database.py)"]
        SQLITE["sitevaani.db: sites, workers, attendance, kharchi, materials, action_history, pending_sessions"]
    end

    STT --> UI
    DEMO --> UI
    UI -->|HTTP JSON| ROUTES
    ROUTES <--> MODELS
    ROUTES --> OPT
    OPT -->|Fallback or Local Mode| NORM
    NORM --> PARSE
    PARSE <--> STATE
    STATE <--> SQLITE
    ROUTES <--> SQLITE
    ROUTES --> UI
    UI --> TTS
    UI --> CHITTHI

    classDef clientLayer fill:#EFF6FF,stroke:#2563EB,stroke-width:2px,color:#0F172A
    classDef apiLayer fill:#EEF2FF,stroke:#4F46E5,stroke-width:2px,color:#0F172A
    classDef nluLayer fill:#FFFBEB,stroke:#D97706,stroke-width:2px,color:#0F172A
    classDef dbLayer fill:#ECFDF5,stroke:#059669,stroke-width:2px,color:#0F172A
    classDef box fill:#FFFFFF,stroke:#334155,stroke-width:1.5px,color:#0F172A
    class Client clientLayer
    class API apiLayer
    class NLU nluLayer
    class DB dbLayer
    class UI,STT,TTS,CHITTHI,DEMO,ROUTES,MODELS,OPT,NORM,PARSE,STATE,SQLITE box
    linkStyle default stroke:#EA580C,stroke-width:2.5px
```

---

## End-to-End Voice & Multi-Turn Flow

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryTextColor': '#0F172A', 'secondaryTextColor': '#0F172A', 'tertiaryTextColor': '#0F172A', 'lineColor': '#F59E0B', 'edgeLabelBackground': '#FEF3C7'}}}%%
flowchart TD
    START(["Contractor speaks Hindi/Hinglish/Devanagari or taps Demo Chip"]) --> POST["POST /api/voice with transcript, active_site_id, session_id"]
    POST --> NORM["Normalize Devanagari, phonetics, and Hindi number words"]
    NORM --> CHECK{"Pending session state or intent type?"}

    CHECK -->|"Ambiguous worker e.g. Raju"| AMB["Store pending_sessions row"]
    AMB --> ASK_ROLE["Reply: Kaunsa Raju — Mistri ya Beldar?"]
    ASK_ROLE -->|"Next turn: Mistri or Beldar"| GUARD

    CHECK -->|"Normal attendance, kharchi, or stock"| GUARD{"kharchi > ₹2,000 or material > 200 units?"}
    GUARD -->|"Yes"| HOLD["Hold in pending_sessions"]
    HOLD --> ASK_CONF["Reply: Confirm karein — Haan ya Nahi?"]
    ASK_CONF -->|"Haan / Confirm"| COMMIT["Commit batch to SQLite + action_history"]
    ASK_CONF -->|"Nahi / Cancel"| DISCARD["Clear pending_sessions + return cancelled"]

    GUARD -->|"No"| COMMIT
    COMMIT --> RESP["Refresh UI tabs + speak concise Hindi/Hinglish TTS"]

    CHECK -->|"Voice correction or Undo"| CORR["Update latest matching entry in place or revert batch"]
    CORR --> RESP

    CHECK -->|"Weekly Hisaab query"| HISAAB["Compute days_worked * daily_rate - total_kharchi"]
    HISAAB --> SLIP["Speak net payable + render Hisaab breakdown / WhatsApp Chitthi"]

    classDef entry fill:#EFF6FF,stroke:#2563EB,stroke-width:2px,color:#0F172A
    classDef decision fill:#FEF3C7,stroke:#D97706,stroke-width:2px,color:#0F172A
    classDef warn fill:#FFEDD5,stroke:#EA580C,stroke-width:2px,color:#0F172A
    classDef safe fill:#DCFCE7,stroke:#16A34A,stroke-width:2px,color:#0F172A
    classDef cancel fill:#FFE4E6,stroke:#E11D48,stroke-width:2px,color:#0F172A
    class START,POST,NORM entry
    class CHECK,GUARD decision
    class AMB,ASK_ROLE,HOLD,ASK_CONF warn
    class COMMIT,RESP,CORR,HISAAB,SLIP safe
    class DISCARD cancel
    linkStyle default stroke:#F59E0B,stroke-width:2.5px
```

---

## Voice Capabilities & Example Utterances

| Scenario | What the Contractor Says | What SiteVaani Does |
| --- | --- | --- |
| **Multi-Intent Logging** | *"Sharma Ji site pe aaj 2 mistri aur 3 beldar aaye. Ramesh ka aadha din laga do, Sonu ko 500 kharchi diya, aur 100 bori UltraTech cement utra."* | Logs bulk role attendance (`2 Mistri`, `3 Beldar`), `0.5` day for Ramesh, `₹500` kharchi for Sonu, and `+100 bori` UltraTech Cement in one atomic batch. |
| **Devanagari & Hindi Numbers** | *"रमेश का आधा दिन, सोनू को पाँच सौ खर्ची, एक सौ बोरी अल्ट्राटेक सीमेंट"* | Transliterates Chrome `hi-IN` Devanagari output and Hindi number words (`paanch sau` → `500`, `ek sau` → `100`) into identical ledger entries. |
| **Voice Correction** | *"Nahi, Sonu ko 500 nahi 300 diya tha"* / *"Ramesh ka full day kar do"* | Updates the latest matching entry in SQLite in place without creating duplicates, saving the prior value in `action_history`. |
| **Undo / Cancel** | *"Galat hai"* / *"Cancel"* / *"Undo"* | Clears any pending confirmation or reverts the most recent committed or edited batch. |
| **Ambiguity Disambiguation** | *"Raju ko 200 kharchi diya"* → *"Mistri"* | Holds the entry and asks *"Kaunsa Raju — Mistri ya Beldar?"*, then commits to the selected Raju on the next turn. |
| **High-Value Guardrail** | *"Raju ko 5000 kharchi diya"* → *"Mistri"* → *"Haan"* | First resolves ambiguity, then intercepts `kharchi > ₹2,000` (or `material > 200 units`) and asks *"Haan ya Nahi?"* before writing. |
| ***Dedh Haziri* & Site Switch** | *"Patel Villa mein Suresh ki dedh haziri laga do aur Deepak ko 400 advance"* | Switches target site to **Patel Villa**, logs `1.5` days for Suresh, and logs `₹400` advance for Deepak. |
| **Saturday *Hisaab*** | *"Sharma Ji site ka hisaab batao"* / *"Sonu ka kitna banta hai?"* | Calculates `(days_worked × daily_rate) − total_kharchi` over the 7-day rolling window and returns spoken + structured payout summaries. |

---

## Key Engineering & UX Highlights

- **Zero-Key Local Voice Engine (`Local Voice Engine (Zero-Key Mode)`):** Built without external LLM requirements or paid API keys. Every NLU path is deterministic, fast, and inspectable in `app/parser.py`.
- **Imperative `"do"` Guard:** In Hinglish, `"do"` means both the number `2` (*"do mistri"*) and the imperative verb *"give/do"* (*"kar do"*, *"laga do"*, *"de do"*). `_convert_hindi_numbers` distinguishes verb context from numeric context so phrases like *"Ramesh ka full day kar do"* never corrupt into `"kar 2"`.
- **Daylight-Readable Warm Paper UI:** Designed with high-contrast ledger tokens (`#F5F2EB` paper, `#FFFFFF` ledger cards, `#D44D1A` terracotta mic, `#1F6F4A` haziri, `#2B547E` stock), `Plus Jakarta Sans` + `IBM Plex Mono` tabular numerals, and a `430px` mobile-first frame.
- **In-Place Edit & Perforated WhatsApp *Chitthi*:** Every **Today** card supports one-tap **Edit** (days, daily wage rate, kharchi presets, material quantity/unit) and **Undo**; the **Workers** tab supports **Edit ₹** daily wage updates and a perforated **Hisaab Chitthi** receipt modal with one-tap **Copy Slip** and `https://wa.me/?text=...` export.
- **Optional Cloud Upgrade Hook:** When `GEMINI_API_KEY` is provided in the environment, `_optional_gemini_rewrite` normalizes noisy Hinglish transcripts via Gemini Flash (`3.5s` timeout) before passing them to the local rule engine, automatically falling back to Local Mode on any failure.

---

## API Endpoints & Project Structure

### Implemented FastAPI Endpoints (`app/main.py`)

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | Serves the static mobile-first frontend (`static/index.html`) |
| `GET` | `/api/health` | Container readiness check and active voice engine mode |
| `GET` | `/api/bootstrap` | Returns sites, active site, Today feed, weekly Workers summary, and Stock |
| `GET` | `/api/sites` | Lists all seeded construction sites |
| `GET` | `/api/today` | Returns Today’s color-coded attendance, kharchi, and material entries |
| `GET` | `/api/workers` | Returns 7-day worker payouts `(days × rate − kharchi)` and bulk headcount |
| `GET` | `/api/stock` | Returns aggregated site material totals and recent delivery logs |
| `POST` | `/api/voice` | Processes Hinglish/Devanagari transcript with stateful multi-turn resolution |
| `PATCH` | `/api/entries/{entry_type}/{entry_id}` | Edits an existing Today card (`attendance`, `kharchi`, or `materials`) |
| `PATCH` | `/api/workers/{worker_id}` | Updates a worker’s daily wage rate (`daily_rate`) |
| `POST` | `/api/undo/{entry_type}/{entry_id}` | One-tap undo for an individual Today card |

### Project Structure

```text
SiteVaani/
├── app/
│   ├── __init__.py
│   ├── database.py          # SQLite schema, auto-seeding, queries, edit & undo persistence
│   ├── main.py              # FastAPI routes + static frontend mount on port 3000
│   ├── models.py            # Pydantic request/response schemas
│   └── parser.py            # Stateful Hinglish/Devanagari NLU + optional Gemini hook
├── static/
│   ├── index.html           # Mobile-first shell, tabs, voice dock, chitthi & edit modals
│   ├── styles.css           # Warm paper ledger design system & animations
│   └── app.js               # Web Speech API (hi-IN/en-IN), TTS, mic probe, REST client
├── tests/
│   └── test_parser.py       # 9 unit & endpoint tests covering all NLU & UI flows
├── .dockerignore
├── .env.example             # Optional GEMINI_API_KEY placeholder
├── .gitignore
├── Dockerfile               # Single-container Python 3.11-slim build exposing port 3000
├── docker-compose.yml       # Zero-key compose config (GEMINI_API_KEY=${GEMINI_API_KEY:-})
├── requirements.txt
└── README.md
```

---

## Configuration (`.env.example`)

SiteVaani requires **no `.env` file**. An optional template is provided in `.env.example`:

```env
# Optional Gemini API key for enhanced Hinglish transcript normalization.
# Leave unset or keep placeholder to run 100% locally in Zero-Key Mode.
GEMINI_API_KEY=your_optional_key_here
```

- When `GEMINI_API_KEY` is unset or left as the placeholder, the UI displays **Local Voice Engine (Zero-Key Mode)** and executes 100% locally.
- Optional environment variable `DATABASE_PATH` overrides the default `sitevaani.db` file location (used by tests for isolated runs).

---

## Automated Testing

Run the full test suite against `tests/test_parser.py`:

```bash
pytest -v
```

All **9 test cases** in `tests/test_parser.py` pass:
1. `test_zero_key_mode_badge` — Confirms zero-key fallback returns `Local Voice Engine (Zero-Key Mode)`.
2. `test_flow_1_multi_intent_and_hindi_numbers` — Verifies bulk role counts, half-day attendance, Hindi number words, phonetic spelling (`simint`), and stock accumulation (`50 + 100 = 150 bori`).
3. `test_flow_2_voice_corrections_and_undo` — Verifies in-place kharchi correction (`500 -> 300`), attendance update (`full day kar do`), and `"Galat hai"` undo restoration.
4. `test_flow_3_ambiguity_then_guardrail_confirm_and_cancel` — Verifies multi-turn `"Raju"` disambiguation followed by `> ₹2,000` guardrail (`Haan` commit) and `> 200 units` material cancellation (`Nahi`).
5. `test_flow_4_dedh_haziri_and_site_switching` — Verifies `1.5` day multiplier and cross-site utterance routing (*Patel Villa*).
6. `test_flow_5_weekly_hisaab_queries` — Verifies worker-level and site-level weekly net payable calculations.
7. `test_fastapi_endpoints_and_demo_chips` — Verifies `/`, `/api/health`, `/api/bootstrap`, `/api/voice`, and `/api/undo/{type}/{id}`.
8. `test_devanagari_web_speech_output` — Verifies Devanagari transcripts from Chrome `hi-IN` Web Speech API.
9. `test_edit_entry_endpoint_and_undo` — Verifies `PATCH /api/workers/{id}`, `PATCH /api/entries/{type}/{id}` across kharchi/attendance/materials, and voice `"Undo"` restoration.

---

## License

This project is licensed under the [MIT License](LICENSE).
