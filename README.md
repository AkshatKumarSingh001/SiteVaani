# SiteVaani — Voice-First Thekedar Ledger

**SiteVaani** is a mobile-first, voice-powered attendance (*haziri*), cash advance (*kharchi*), and material ledger built for small Indian construction contractors (*thekedars*).

It runs **100% locally with zero API keys** using a deterministic stateful Hinglish/Hindi NLU parser (`Local Voice Engine (Zero-Key Mode)`), with an optional `GEMINI_API_KEY` upgrade hook.

## Quick Start (Docker — Zero Keys Required)

```bash
docker compose up --build
```

Open **http://localhost:3000** in your browser. No `.env` file or secret keys are needed.

## Local Development (Python 3.11+)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 3000 --reload
```

Run parser unit tests:

```bash
pytest -v
```

## Features

- **Multi-Intent Hinglish Voice Parser (`app/parser.py`)**: Logs bulk role attendance (`2 mistri aur 3 beldar`), named half/full/1.5 attendance (`aadha din`, `dedh haziri`), worker cash advances (`kharchi`), and material deliveries (`100 bori UltraTech cement`) from a single utterance.
- **Voice Corrections & Undo**: Update entries naturally (`"Nahi, Sonu ko 500 nahi 300 diya tha"`, `"Ramesh ka full day kar do"`) or undo with `"Cancel"` / `"Galat hai"` / one-tap **Undo** cards.
- **Ambiguous Name Disambiguation**: Automatically asks `"Kaunsa Raju — Mistri ya Beldar?"` before saving when multiple workers share a name.
- **High-Value Guardrails**: Requires `"Haan"` / `"Nahi"` confirmation for kharchi > ₹2,000 or material quantity > 200 units.
- **Weekly Settlement (`Hisaab`) & WhatsApp Slip**: Computes `(days_worked * daily_rate) - total_kharchi` via voice or the Workers tab, with a one-tap WhatsApp payout slip modal.
- **Quick Demo Chips**: Four clickable demo phrases in the bottom dock allow instant testing without a microphone or on browsers without Web Speech API support.
