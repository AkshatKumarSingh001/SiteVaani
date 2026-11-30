"""Deterministic stateful Hinglish/Hindi NLU parser for SiteVaani.

Supports multi-intent utterances, Hindi number words, phonetic spelling variants,
voice corrections and undo, multi-turn worker disambiguation, high-value guardrails,
weekly hisaab queries, and an optional GEMINI_API_KEY enhancement hook.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Optional

from app import database as db

KHARCHI_GUARDRAIL_LIMIT = 2000
MATERIAL_GUARDRAIL_LIMIT = 200

HINDI_UNITS: dict[str, float] = {
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "chaar": 4,
    "paanch": 5,
    "panch": 5,
    "chhah": 6,
    "chhe": 6,
    "che": 6,
    "saat": 7,
    "sat": 7,
    "aath": 8,
    "ath": 8,
    "nau": 9,
    "no": 9,
    "das": 10,
    "gyarah": 11,
    "barah": 12,
    "terah": 13,
    "chaudah": 14,
    "pandrah": 15,
    "solah": 16,
    "satrah": 17,
    "atharah": 18,
    "unnis": 19,
    "bees": 20,
    "bis": 20,
    "pachees": 25,
    "pachis": 25,
    "tees": 30,
    "tis": 30,
    "chalis": 40,
    "chaalis": 40,
    "pachaas": 50,
    "pachas": 50,
    "saath": 60,
    "sath": 60,
    "sattar": 70,
    "assi": 80,
    "nabbe": 90,
}

HINDI_MULTIPLIERS: dict[str, int] = {
    "sau": 100,
    "so": 100,
    "hazaar": 1000,
    "hazar": 1000,
}

PHONETIC_REPLACEMENTS: list[tuple[str, str]] = [
    (r"\bhajri\b|\bhajiri\b|\bhaazri\b|\bhazari\b", "haziri"),
    (r"\bsimint\b|\bsement\b|\bciment\b|\bseement\b", "cement"),
    (r"\bmisri\b|\bmistry\b|\brajmistri\b|\bmason\b", "mistri"),
    (r"\bbeldaar\b|\bmajdoor\b|\bmazdoor\b|\blabour\b|\blabor\b|\bhelper\b", "beldar"),
    (r"\bkharcha\b", "kharchi"),
    (r"\budhaar\b|\budhar\b", "advance"),
    (r"\bboriyan\b|\bboriya\b", "bori"),
    (r"\bbags\b", "bag"),
    (r"\bkatte\b|\bkatta\b", "bori"),
    (r"\btrali\b|\btractor\b", "trolley"),
    (r"\bsaria\b", "sariya"),
    (r"\beenta\b|\bint\b", "eent"),
    (r"\bbalu\b|\breti\b", "ret"),
    (r"\bkilo\b", "kg"),
    (r"\bhalf\s+day\b", "aadha din"),
    (r"\bhalf\b", "aadha"),
    (r"\badha\b", "aadha"),
    (r"\bpoora\s+din\b|\bpura\s+din\b|\bfull\s+day\b", "full day"),
]

CANCEL_WORDS = {
    "nahi",
    "na",
    "no",
    "cancel",
    "mat karo",
    "rehne do",
    "galat",
    "galat hai",
    "chhodo",
    "band karo",
}

CONFIRM_WORDS = {
    "haan",
    "ha",
    "han",
    "yes",
    "ji",
    "ji haan",
    "confirm",
    "ok",
    "okay",
    "theek hai",
    "thik hai",
    "kar do",
    "kardo",
    "sahi hai",
    "pakka",
}

UNDO_PHRASES = {
    "cancel",
    "galat hai",
    "galat",
    "undo",
    "wapas lo",
    "hatao",
    "pichla hatao",
    "last entry hatao",
}

HISAAB_KEYWORDS = (
    "hisaab",
    "hisab",
    "kitna banta",
    "kitne bante",
    "kitna baaki",
    "kitna baki",
    "kitna dena",
    "baki hai",
    "baaki hai",
    "payout",
    "settlement",
    "hisab kitab",
)

MATERIAL_KEYWORDS = {
    "cement": ("Cement", "bori"),
    "ultratech": ("UltraTech Cement", "bori"),
    "acc": ("ACC Cement", "bori"),
    "ambuja": ("Ambuja Cement", "bori"),
    "birla": ("Birla Cement", "bori"),
    "shree": ("Shree Cement", "bori"),
    "ret": ("Ret (Sand)", "trolley"),
    "sand": ("Ret (Sand)", "trolley"),
    "badarpur": ("Badarpur Sand", "trolley"),
    "morang": ("Morang Sand", "trolley"),
    "sariya": ("Sariya (Steel)", "kg"),
    "steel": ("Sariya (Steel)", "kg"),
    "tmt": ("Sariya (Steel)", "kg"),
    "eent": ("Bricks (Eent)", "pieces"),
    "brick": ("Bricks (Eent)", "pieces"),
    "bricks": ("Bricks (Eent)", "pieces"),
    "gitti": ("Gitti (Aggregate)", "trolley"),
    "bajri": ("Gitti (Aggregate)", "trolley"),
    "aggregate": ("Gitti (Aggregate)", "trolley"),
    "rori": ("Gitti (Aggregate)", "trolley"),
}

MATERIAL_UNITS = {
    "bori": "bori",
    "bag": "bori",
    "ton": "ton",
    "tons": "ton",
    "kg": "kg",
    "quintal": "quintal",
    "trolley": "trolley",
    "trip": "trip",
    "piece": "pieces",
    "pieces": "pieces",
    "nag": "pieces",
    "cft": "cft",
    "brass": "brass",
    "bundle": "bundle",
    "bundles": "bundle",
}

KHARCHI_KEYWORDS = {
    "kharchi",
    "advance",
    "rupaye",
    "rupees",
    "rs",
    "diya",
    "diye",
    "de",
    "dedo",
    "bheja",
    "mila",
}

ATTENDANCE_KEYWORDS = {
    "haziri",
    "attendance",
    "din",
    "day",
    "aaya",
    "aaye",
    "aye",
    "present",
    "laga",
    "lagao",
    "aadha",
    "dedh",
    "full",
}


def get_engine_info() -> dict[str, str]:
    """Return active NLU engine mode and UI badge label without crashing if key is absent."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or key == "your_optional_key_here" or key.startswith("your_"):
        return {
            "engine_mode": "local",
            "engine_label": "Local Voice Engine (Zero-Key Mode)",
        }
    return {
        "engine_mode": "hybrid",
        "engine_label": "Hybrid Voice Engine (Gemini + Local)",
    }


def _optional_gemini_rewrite(transcript: str, site_names: list[str], worker_names: list[str]) -> str:
    """Optionally normalize noisy Hinglish via Gemini if GEMINI_API_KEY is configured.

    Falls back immediately to the raw transcript on any error or timeout.
    """
    info = get_engine_info()
    if info["engine_mode"] != "hybrid":
        return transcript

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    prompt = (
        "Normalize this Indian construction contractor Hinglish voice transcript into "
        "clean Romanized Hinglish preserving all names, numbers, and intents without adding commentary. "
        f"Known sites: {', '.join(site_names)}. Known workers: {', '.join(worker_names)}.\n"
        f"Transcript: {transcript}"
    )
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text or transcript
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError):
        return transcript


DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

DEVANAGARI_WORD_MAP: dict[str, str] = {
    "रमेश": "ramesh",
    "सोनू": "sonu",
    "राजू": "raju",
    "मनोज": "manoj",
    "विजय": "vijay",
    "सुरेश": "suresh",
    "दीपक": "deepak",
    "शर्मा": "sharma",
    "जी": "ji",
    "पटेल": "patel",
    "विला": "villa",
    "साइट": "site",
    "मिस्त्री": "mistri",
    "बेलदार": "beldar",
    "मजदूर": "beldar",
    "मज़दूर": "beldar",
    "आधा": "aadha",
    "दिन": "din",
    "फुल": "full",
    "डे": "day",
    "पूरा": "poora",
    "डेढ़": "dedh",
    "हाजिरी": "haziri",
    "हाज़िरी": "haziri",
    "हाजरी": "haziri",
    "आए": "aaye",
    "आये": "aaye",
    "आया": "aaya",
    "लगा": "laga",
    "दो": "do",
    "कर": "kar",
    "दे": "de",
    "दिया": "diya",
    "दिए": "diye",
    "था": "tha",
    "थे": "the",
    "थी": "thi",
    "नहीं": "nahi",
    "नही": "nahi",
    "ना": "na",
    "हाँ": "haan",
    "हां": "haan",
    "कैंसिल": "cancel",
    "गलत": "galat",
    "है": "hai",
    "हैं": "hain",
    "खर्ची": "kharchi",
    "खर्चा": "kharchi",
    "एडवांस": "advance",
    "रुपये": "rupees",
    "रुपए": "rupees",
    "बोरी": "bori",
    "बोरियां": "bori",
    "बैग": "bag",
    "सीमेंट": "cement",
    "सिमेंट": "cement",
    "अल्ट्राटेक": "ultratech",
    "एसीसी": "acc",
    "अंबुजा": "ambuja",
    "रेत": "ret",
    "बालू": "ret",
    "सरिया": "sariya",
    "ईंट": "eent",
    "ईंटें": "eent",
    "गिट्टी": "gitti",
    "बजरी": "gitti",
    "ट्रॉली": "trolley",
    "उतरा": "utra",
    "उतरी": "utra",
    "हिसाब": "hisaab",
    "किताब": "kitab",
    "बताओ": "batao",
    "बताइए": "batao",
    "कितना": "kitna",
    "कितने": "kitne",
    "बनता": "banta",
    "बनते": "bante",
    "बाकी": "baaki",
    "एक": "ek",
    "तीन": "teen",
    "चार": "char",
    "पांच": "paanch",
    "पाँच": "paanch",
    "छह": "chhah",
    "सात": "saat",
    "आठ": "aath",
    "नौ": "nau",
    "दस": "das",
    "बीस": "bees",
    "पचास": "pachaas",
    "सौ": "sau",
    "हजार": "hazaar",
    "हज़ार": "hazaar",
    "ढाई": "dhai",
    "का": "ka",
    "के": "ke",
    "की": "ki",
    "को": "ko",
    "में": "mein",
    "पे": "pe",
    "पर": "par",
    "से": "se",
    "और": "aur",
    "आज": "aaj",
    "या": "ya",
    "बदल": "badal",
    "हटाओ": "hatao",
    "वापस": "wapas",
    "लो": "lo",
    "कौनसा": "kaunsa",
    "कौन": "kaun",
}

_DEV_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
}
_DEV_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f",
}
_DEV_MATRAS = {
    "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॅ": "e", "ॉ": "o",
}


def _transliterate_devanagari_word(word: str) -> str:
    if word in DEVANAGARI_WORD_MAP:
        return DEVANAGARI_WORD_MAP[word]
    out: list[str] = []
    i = 0
    n = len(word)
    while i < n:
        ch = word[i]
        # Handle 2-char nukta consonants
        if i + 1 < n and word[i + 1] == "\u093c" and word[i : i + 2] in _DEV_CONSONANTS:
            ch = word[i : i + 2]
            i += 1

        if ch in _DEV_VOWELS:
            out.append(_DEV_VOWELS[ch])
        elif ch in _DEV_CONSONANTS:
            out.append(_DEV_CONSONANTS[ch])
            nxt = word[i + 1] if i + 1 < n else ""
            if nxt == "\u094d":  # halant
                i += 1
            elif nxt in _DEV_MATRAS:
                out.append(_DEV_MATRAS[nxt])
                i += 1
            elif i + 1 < n and nxt not in {"ं", "ँ", "ः"}:
                out.append("a")
        elif ch in {"ं", "ँ"}:
            out.append("n")
        elif ch == "ः":
            out.append("h")
        elif ch in _DEV_MATRAS:
            out.append(_DEV_MATRAS[ch])
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _devanagari_to_hinglish(text: str) -> str:
    """Convert Devanagari Hindi speech output from Web Speech API into normalized Hinglish."""
    text = text.translate(DEVANAGARI_DIGITS).replace("।", ".")
    if not re.search(r"[\u0900-\u097F]", text):
        return text
    return re.sub(r"[\u0900-\u097F]+", lambda m: _transliterate_devanagari_word(m.group(0)), text)


def normalize_text(text: str) -> str:
    """Lowercase, transliterate Devanagari, clean currency, apply phonetics, and convert Hindi numbers."""
    cleaned = _devanagari_to_hinglish(text.strip()).lower()
    cleaned = cleaned.replace("₹", " rs ")
    # Remove commas inside numbers like 5,000 -> 5000
    cleaned = re.sub(r"(?<=\d),(?=\d)", "", cleaned)
    # Normalize 5k -> 5000
    cleaned = re.sub(r"\b(\d+(?:\.\d+)?)k\b", lambda m: str(int(float(m.group(1)) * 1000)), cleaned)

    for pattern, repl in PHONETIC_REPLACEMENTS:
        cleaned = re.sub(pattern, repl, cleaned)

    cleaned = _convert_hindi_numbers(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _convert_hindi_numbers(text: str) -> str:
    """Convert Hindi number word sequences into digits while preserving 'aadha'/'dedh' day phrases."""
    tokens = re.findall(r"[a-z0-9.]+|[^a-z0-9.\s]+", text)
    out: list[str] = []
    i = 0
    n = len(tokens)

    while i < n:
        tok = tokens[i]

        # Special fractional multipliers with sau/hazaar: "dedh sau" -> 150, "dhai hazaar" -> 2500
        if tok in {"dedh", "dhai", "dhaai"} and i + 1 < n and tokens[i + 1] in HINDI_MULTIPLIERS:
            base = 1.5 if tok == "dedh" else 2.5
            mult = HINDI_MULTIPLIERS[tokens[i + 1]]
            out.append(str(int(base * mult)))
            i += 2
            continue

        # Special "aadha" only when NOT "aadha din" / "aadha haziri" — keep standalone "aadha" for day multiplier
        if tok == "aadha":
            out.append(tok)
            i += 1
            continue

        # Guard Hindi imperative verb "do" (e.g. "kar do", "laga do", "de do", "badal do")
        if tok == "do":
            prev_tok = tokens[i - 1] if i > 0 else ""
            next_tok = tokens[i + 1] if i + 1 < n else ""
            if prev_tok in {"kar", "de", "laga", "badal", "rehne", "bata", "likh", "bhej", "rakh", "chal"} or next_tok in {"", ",", ".", ";", "?", "!"}:
                out.append(tok)
                i += 1
                continue

        # Parse numeric sequences like: "paanch sau", "do hazaar paanch sau", "5 hazaar", "ek sau pachaas"
        if _is_num_start(tok, tokens, i):
            total = 0
            current = 0.0
            j = i
            consumed = False
            while j < n:
                t = tokens[j]
                if re.fullmatch(r"\d+(?:\.\d+)?", t):
                    val = float(t)
                    # Do not merge two independent raw digits adjacent unless separated by multiplier
                    if current != 0:
                        break
                    current = val
                    consumed = True
                    j += 1
                elif t in HINDI_UNITS:
                    val = HINDI_UNITS[t]
                    if current >= 100 and val < 100:
                        current += val
                    elif current != 0:
                        break
                    else:
                        current = val
                    consumed = True
                    j += 1
                elif t in HINDI_MULTIPLIERS:
                    mult = HINDI_MULTIPLIERS[t]
                    if current == 0:
                        current = 1
                    total += int(current * mult)
                    current = 0
                    consumed = True
                    j += 1
                else:
                    break

            if consumed:
                final_val = total + current
                if float(final_val).is_integer():
                    out.append(str(int(final_val)))
                else:
                    out.append(str(final_val))
                i = j
                continue

        out.append(tok)
        i += 1

    # Rejoin preserving punctuation attachment minimally
    rebuilt = ""
    for idx, t in enumerate(out):
        if idx > 0 and not re.fullmatch(r"[,.;?!]+", t):
            rebuilt += " "
        rebuilt += t
    return rebuilt


def _is_num_start(tok: str, tokens: list[str], idx: int) -> bool:
    if re.fullmatch(r"\d+(?:\.\d+)?", tok):
        return idx + 1 < len(tokens) and tokens[idx + 1] in HINDI_MULTIPLIERS
    if tok in HINDI_UNITS:
        # "no" can mean English "no" if standalone at start; only convert "no" if followed by multiplier
        if tok == "no":
            return idx + 1 < len(tokens) and tokens[idx + 1] in HINDI_MULTIPLIERS
        return True
    if tok in HINDI_MULTIPLIERS:
        return True
    return False


def _detect_site(norm_text: str, sites: list[dict[str, Any]], active_site_id: Optional[int]) -> dict[str, Any]:
    """Identify target site from utterance or fall back to active_site_id / default site."""
    for site in sites:
        s_low = site["name"].lower()
        # Match full site name or distinctive prefix ("sharma ji", "patel villa", "patel")
        tokens = [t for t in s_low.split() if t not in {"site", "villa"}]
        if s_low in norm_text:
            return site
        if len(tokens) >= 2 and " ".join(tokens) in norm_text:
            return site
        if tokens and re.search(rf"\b{re.escape(tokens[0])}\b", norm_text):
            return site

    if active_site_id is not None:
        for s in sites:
            if s["id"] == active_site_id:
                return s

    for s in sites:
        if s.get("is_default"):
            return s
    return sites[0]


def _extract_role_hint(text: str) -> Optional[str]:
    if re.search(r"\bmistri\b", text):
        return "Mistri"
    if re.search(r"\bbeldar\b", text):
        return "Beldar"
    return None


def _resolve_worker_in_clause(
    clause: str,
    workers: list[dict[str, Any]],
) -> Optional[dict[str, Any]]:
    """Find a named worker mentioned in the clause, detecting ambiguity if names collide."""
    matched_names: list[dict[str, Any]] = []
    for w in workers:
        if re.search(rf"\b{re.escape(w['name'].lower())}\b", clause):
            matched_names.append(w)

    if not matched_names:
        return None

    role_hint = _extract_role_hint(clause)
    if len(matched_names) == 1:
        w = matched_names[0]
        return {
            "ambiguous": False,
            "worker": w,
            "display_name": w["name"],
        }

    # Multiple matches (e.g., Raju Mistri and Raju Beldar)
    if role_hint:
        filtered = [w for w in matched_names if w["role"].lower() == role_hint.lower()]
        if len(filtered) == 1:
            w = filtered[0]
            return {
                "ambiguous": False,
                "worker": w,
                "display_name": f"{w['name']} ({w['role']})",
            }

    return {
        "ambiguous": True,
        "ambiguous_name": matched_names[0]["name"],
        "candidates": matched_names,
    }


def _has_duplicate_worker_name(worker_name: str, workers: list[dict[str, Any]]) -> bool:
    return sum(1 for w in workers if w["name"].lower() == worker_name.lower()) > 1


def _format_worker_display(worker: dict[str, Any], workers: list[dict[str, Any]]) -> str:
    if _has_duplicate_worker_name(worker["name"], workers):
        return f"{worker['name']} ({worker['role']})"
    return worker["name"]


def _extract_day_multiplier(clause: str) -> Optional[float]:
    if re.search(r"\baadha\b|0\.5\b", clause):
        return 0.5
    if re.search(r"\bdedh\b|1\.5\b", clause):
        return 1.5
    if re.search(r"\bfull\b|\bpoora\b|\bpura\b", clause):
        return 1.0
    if re.search(r"\b1\s+din\b|\b1\s+day\b|\bhaziri\b|\baaya\b|\baaye\b|\baye\b|\bpresent\b", clause):
        return 1.0
    return None


def _split_clauses(norm_text: str) -> list[str]:
    """Split normalized Hinglish sentence into independent intent clauses."""
    # Split on sentence punctuation and Hindi/English clause conjunctions
    raw_parts = re.split(r"[.;,\n]+|\s+\b(?:aur|and|phir|tatha)\b\s+", norm_text)
    return [p.strip() for p in raw_parts if p and p.strip()]


def _format_inr(amount: float | int) -> str:
    val = int(round(amount))
    return f"₹{val:,}"


def _format_qty(qty: float) -> str:
    return str(int(qty)) if float(qty).is_integer() else f"{qty:g}"


def _is_pure_cancel(norm_text: str) -> bool:
    stripped = re.sub(r"[.!?,]+", "", norm_text).strip()
    return stripped in CANCEL_WORDS


def _is_pure_confirm(norm_text: str) -> bool:
    stripped = re.sub(r"[.!?,]+", "", norm_text).strip()
    return stripped in CONFIRM_WORDS


def _build_hisaab_response(
    norm_text: str,
    site: dict[str, Any],
    workers: list[dict[str, Any]],
    engine_mode: str,
    db_path: Optional[str],
) -> dict[str, Any]:
    """Handle weekly settlement (Hisaab) queries for a site or specific worker."""
    summary = db.get_weekly_workers_summary(site["id"], db_path=db_path)
    resolved = _resolve_worker_in_clause(norm_text, workers)

    if resolved:
        if resolved["ambiguous"]:
            # Summarize both workers sharing the name cleanly
            names_lower = resolved["ambiguous_name"].lower()
            matching = [w for w in summary["workers"] if w["name"].lower() == names_lower]
            parts = []
            for w in matching:
                parts.append(
                    f"{w['name']} ({w['role']}): {w['days_worked']:g} din, "
                    f"kharchi {_format_inr(w['total_kharchi'])}, net {_format_inr(w['net_payable'])}"
                )
            reply = " | ".join(parts) + "."
            return {
                "status": "query_result",
                "spoken_reply": reply,
                "site_id": site["id"],
                "site_name": site["name"],
                "engine_mode": engine_mode,
                "actions": [],
                "options": [],
                "hisaab": {**summary, "workers": matching},
            }

        target_id = resolved["worker"]["id"]
        match = next((w for w in summary["workers"] if w["id"] == target_id), None)
        if match:
            reply = (
                f"{match['name']} ({match['role']}) ke {match['days_worked']:g} din ke "
                f"{_format_inr(match['gross_earned'])} bane, {_format_inr(match['total_kharchi'])} "
                f"kharchi kaat kar {_format_inr(match['net_payable'])} dene baaki hain."
            )
            return {
                "status": "query_result",
                "spoken_reply": reply,
                "site_id": site["id"],
                "site_name": site["name"],
                "engine_mode": engine_mode,
                "actions": [],
                "options": [],
                "hisaab": {**summary, "workers": [match]},
            }

    totals = summary["totals"]
    reply = (
        f"{site['name']} ka haftawari hisaab: kul {totals['days_worked']:g} din ki mazdoori "
        f"{_format_inr(totals['gross_earned'])}, kharchi {_format_inr(totals['total_kharchi'])}, "
        f"net {_format_inr(totals['net_payable'])} dene baaki hain."
    )
    return {
        "status": "query_result",
        "spoken_reply": reply,
        "site_id": site["id"],
        "site_name": site["name"],
        "engine_mode": engine_mode,
        "actions": [],
        "options": [],
        "hisaab": summary,
    }


def _try_parse_correction(
    norm_text: str,
    site: dict[str, Any],
    workers: list[dict[str, Any]],
    engine_mode: str,
    session_id: str,
    db_path: Optional[str],
) -> Optional[dict[str, Any]]:
    """Detect and execute voice corrections (e.g. 'Nahi, Sonu ko 500 nahi 300 diya tha', 'Ramesh ka full day kar do')."""
    has_old_new_num = re.search(r"\b(\d+)\s+(?:nahi|ki jagah|instead of)\s+(\d+)\b", norm_text)
    has_old_new_att = re.search(r"\b(aadha|dedh|full)\s+(?:din\s+)?nahi\s+(aadha|dedh|full)\b", norm_text)
    has_explicit_update = bool(re.search(r"\b(kar do|kardo|badal do|change|update)\b", norm_text))
    starts_correction = bool(re.match(r"^(?:nahi|na|sorry|galat)\b[, ]+", norm_text))

    if not (has_old_new_num or has_old_new_att or has_explicit_update or starts_correction):
        return None

    resolved = _resolve_worker_in_clause(norm_text, workers)
    if not resolved:
        return None

    if resolved["ambiguous"]:
        # Store correction intent for disambiguation
        action = {
            "type": "correction",
            "site_id": site["id"],
            "ambiguous": True,
            "ambiguous_name": resolved["ambiguous_name"],
            "candidates": resolved["candidates"],
            "raw_norm": norm_text,
        }
        db.set_pending_state(
            session_id,
            {"stage": "needs_clarification", "site_id": site["id"], "actions": [action]},
            db_path=db_path,
        )
        return {
            "status": "needs_clarification",
            "spoken_reply": f"Kaunsa {resolved['ambiguous_name']} — Mistri ya Beldar?",
            "site_id": site["id"],
            "site_name": site["name"],
            "engine_mode": engine_mode,
            "actions": [],
            "options": ["Mistri", "Beldar"],
            "hisaab": None,
        }

    worker = resolved["worker"]
    display_name = _format_worker_display(worker, workers)
    batch_id = db.new_batch_id()

    # Check attendance correction first if day multiplier keywords appear without kharchi keywords
    new_days = None
    if has_old_new_att:
        target_word = has_old_new_att.group(2)
        new_days = 0.5 if target_word == "aadha" else (1.5 if target_word == "dedh" else 1.0)
    elif has_explicit_update and any(k in norm_text for k in ("din", "day", "haziri", "aadha", "dedh", "full")):
        new_days = _extract_day_multiplier(norm_text)

    if new_days is not None:
        latest_att = db.find_latest_attendance_for_worker(site["id"], worker["id"], db_path=db_path)
        if latest_att:
            old_days = latest_att["days"]
            db.update_attendance_days(latest_att["id"], new_days, batch_id, db_path=db_path)
            day_label = "Full Day" if new_days == 1.0 else ("Aadha Din" if new_days == 0.5 else f"{new_days:g} Din")
            return {
                "status": "corrected",
                "spoken_reply": f"Theek hai, {display_name} ki haziri {old_days:g} se badal kar {day_label} kar di hai.",
                "site_id": site["id"],
                "site_name": site["name"],
                "engine_mode": engine_mode,
                "actions": [{"type": "attendance", "summary": f"{display_name}: {day_label}", "data": {"id": latest_att["id"], "days": new_days}}],
                "options": [],
                "hisaab": None,
            }
        # If no previous attendance existed, create it cleanly
        created = db.create_attendance(
            site_id=site["id"],
            worker_id=worker["id"],
            worker_name=display_name,
            role=worker["role"],
            headcount=1,
            days=new_days,
            daily_rate=worker["daily_rate"],
            batch_id=batch_id,
            db_path=db_path,
        )
        day_label = "Full Day" if new_days == 1.0 else ("Aadha Din" if new_days == 0.5 else f"{new_days:g} Din")
        return {
            "status": "committed",
            "spoken_reply": f"Likh diya: {display_name} {day_label}.",
            "site_id": site["id"],
            "site_name": site["name"],
            "engine_mode": engine_mode,
            "actions": [{"type": "attendance", "summary": f"{display_name}: {day_label}", "data": created}],
            "options": [],
            "hisaab": None,
        }

    # Kharchi correction
    old_amount: Optional[int] = None
    new_amount: Optional[int] = None
    if has_old_new_num:
        old_amount = int(float(has_old_new_num.group(1)))
        new_amount = int(float(has_old_new_num.group(2)))
    else:
        nums = [int(float(x)) for x in re.findall(r"\b\d+(?:\.\d+)?\b", norm_text)]
        if nums:
            new_amount = nums[-1]

    if new_amount is not None:
        latest_kh = db.find_latest_kharchi_for_worker(site["id"], worker["id"], amount=old_amount, db_path=db_path)
        if latest_kh:
            prev_amt = latest_kh["amount"]
            db.update_kharchi_amount(latest_kh["id"], new_amount, batch_id, db_path=db_path)
            return {
                "status": "corrected",
                "spoken_reply": f"Theek hai, {display_name} ki kharchi {_format_inr(prev_amt)} se badal kar {_format_inr(new_amount)} kar di hai.",
                "site_id": site["id"],
                "site_name": site["name"],
                "engine_mode": engine_mode,
                "actions": [{"type": "kharchi", "summary": f"{display_name}: {_format_inr(new_amount)}", "data": {"id": latest_kh["id"], "amount": new_amount}}],
                "options": [],
                "hisaab": None,
            }
        # If no existing kharchi entry matched, log as new kharchi (with guardrail check)
        if new_amount > KHARCHI_GUARDRAIL_LIMIT:
            action = {
                "type": "kharchi",
                "site_id": site["id"],
                "worker_id": worker["id"],
                "worker_name": display_name,
                "role": worker["role"],
                "amount": new_amount,
                "ambiguous": False,
            }
            db.set_pending_state(
                session_id,
                {"stage": "needs_confirmation", "site_id": site["id"], "actions": [action]},
                db_path=db_path,
            )
            return {
                "status": "needs_confirmation",
                "spoken_reply": f"{_format_inr(new_amount)} kharchi confirm karein — Haan ya Nahi?",
                "site_id": site["id"],
                "site_name": site["name"],
                "engine_mode": engine_mode,
                "actions": [],
                "options": ["Haan", "Nahi"],
                "hisaab": None,
            }

    return None


def _extract_material_from_clause(clause: str, site_id: int) -> Optional[dict[str, Any]]:
    matched_mat = None
    # Check specific brand combinations first (e.g. "ultratech cement")
    for kw in ("ultratech", "acc", "ambuja", "birla", "shree", "badarpur", "morang", "cement", "ret", "sand", "sariya", "steel", "tmt", "eent", "brick", "bricks", "gitti", "bajri", "aggregate", "rori"):
        if re.search(rf"\b{re.escape(kw)}\b", clause):
            matched_mat = MATERIAL_KEYWORDS[kw]
            break

    detected_unit = None
    for u_kw, u_canon in MATERIAL_UNITS.items():
        if re.search(rf"\b{re.escape(u_kw)}\b", clause):
            detected_unit = u_canon
            break

    if not matched_mat and not detected_unit:
        return None

    mat_name, default_unit = matched_mat if matched_mat else ("Material", detected_unit or "units")
    unit = detected_unit or default_unit

    nums = [float(x) for x in re.findall(r"\b\d+(?:\.\d+)?\b", clause)]
    qty = nums[0] if nums else 1.0

    return {
        "type": "materials",
        "site_id": site_id,
        "material_name": mat_name,
        "quantity": qty,
        "unit": unit,
        "ambiguous": False,
    }


def _extract_actions_from_clauses(
    clauses: list[str],
    site: dict[str, Any],
    workers: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    default_mistri_rate = next((w["daily_rate"] for w in workers if w["role"] == "Mistri"), 800)
    default_beldar_rate = next((w["daily_rate"] for w in workers if w["role"] == "Beldar"), 500)

    for clause in clauses:
        # 1. Material check
        mat = _extract_material_from_clause(clause, site["id"])
        if mat:
            actions.append(mat)
            continue

        # 2. Named worker check
        resolved = _resolve_worker_in_clause(clause, workers)
        if resolved:
            nums = [float(x) for x in re.findall(r"\b\d+(?:\.\d+)?\b", clause)]
            clause_tokens = set(re.findall(r"[a-z]+", clause))
            has_kharchi_kw = bool(clause_tokens & KHARCHI_KEYWORDS)
            day_mult = _extract_day_multiplier(clause)

            # Decide kharchi vs attendance for this named worker
            # If clause has kharchi keyword or an amount >= 10 (that isn't 0.5/1.5) without attendance keywords
            is_kharchi = False
            kharchi_amount = None
            for num in nums:
                if num >= 10:
                    kharchi_amount = int(round(num))
                    break

            if has_kharchi_kw and kharchi_amount is not None:
                is_kharchi = True
            elif kharchi_amount is not None and day_mult is None:
                is_kharchi = True

            if is_kharchi and kharchi_amount is not None:
                if resolved["ambiguous"]:
                    actions.append(
                        {
                            "type": "kharchi",
                            "site_id": site["id"],
                            "ambiguous": True,
                            "ambiguous_name": resolved["ambiguous_name"],
                            "candidates": resolved["candidates"],
                            "amount": kharchi_amount,
                        }
                    )
                else:
                    w = resolved["worker"]
                    actions.append(
                        {
                            "type": "kharchi",
                            "site_id": site["id"],
                            "ambiguous": False,
                            "worker_id": w["id"],
                            "worker_name": _format_worker_display(w, workers),
                            "role": w["role"],
                            "amount": kharchi_amount,
                        }
                    )
                continue

            # Named attendance
            days = day_mult if day_mult is not None else 1.0
            if resolved["ambiguous"]:
                actions.append(
                    {
                        "type": "attendance",
                        "site_id": site["id"],
                        "ambiguous": True,
                        "ambiguous_name": resolved["ambiguous_name"],
                        "candidates": resolved["candidates"],
                        "headcount": 1,
                        "days": days,
                    }
                )
            else:
                w = resolved["worker"]
                actions.append(
                    {
                        "type": "attendance",
                        "site_id": site["id"],
                        "ambiguous": False,
                        "worker_id": w["id"],
                        "worker_name": _format_worker_display(w, workers),
                        "role": w["role"],
                        "headcount": 1,
                        "days": days,
                        "daily_rate": w["daily_rate"],
                    }
                )
            continue

        # 3. Bulk role attendance check (e.g. "2 mistri", "3 beldar aaye")
        bulk_matches = re.findall(r"\b(\d+)\s+(mistri|beldar)\b", clause)
        if bulk_matches:
            days = _extract_day_multiplier(clause) or 1.0
            for count_str, role_raw in bulk_matches:
                count = int(count_str)
                role = "Mistri" if role_raw == "mistri" else "Beldar"
                rate = default_mistri_rate if role == "Mistri" else default_beldar_rate
                actions.append(
                    {
                        "type": "attendance",
                        "site_id": site["id"],
                        "ambiguous": False,
                        "worker_id": None,
                        "worker_name": f"{count} {role}",
                        "role": role,
                        "headcount": count,
                        "days": days,
                        "daily_rate": rate,
                    }
                )

    return actions


def _evaluate_and_commit(
    actions: list[dict[str, Any]],
    site: dict[str, Any],
    workers: list[dict[str, Any]],
    engine_mode: str,
    session_id: str,
    db_path: Optional[str],
) -> dict[str, Any]:
    """Check ambiguity and high-value guardrails; commit atomically if clear."""
    # 1. Ambiguity check
    for act in actions:
        if act.get("ambiguous"):
            db.set_pending_state(
                session_id,
                {"stage": "needs_clarification", "site_id": site["id"], "actions": actions},
                db_path=db_path,
            )
            amb_name = act["ambiguous_name"]
            return {
                "status": "needs_clarification",
                "spoken_reply": f"Kaunsa {amb_name} — Mistri ya Beldar?",
                "site_id": site["id"],
                "site_name": site["name"],
                "engine_mode": engine_mode,
                "actions": [],
                "options": ["Mistri", "Beldar"],
                "hisaab": None,
            }

    # 2. High-value guardrail check
    guardrail_prompts: list[str] = []
    for act in actions:
        if act["type"] == "kharchi" and act["amount"] > KHARCHI_GUARDRAIL_LIMIT:
            guardrail_prompts.append(f"{_format_inr(act['amount'])} kharchi")
        elif act["type"] == "materials" and act["quantity"] > MATERIAL_GUARDRAIL_LIMIT:
            guardrail_prompts.append(
                f"{_format_qty(act['quantity'])} {act['unit']} {act['material_name']}"
            )

    if guardrail_prompts:
        db.set_pending_state(
            session_id,
            {"stage": "needs_confirmation", "site_id": site["id"], "actions": actions},
            db_path=db_path,
        )
        prompt_text = f"{' aur '.join(guardrail_prompts)} confirm karein — Haan ya Nahi?"
        return {
            "status": "needs_confirmation",
            "spoken_reply": prompt_text,
            "site_id": site["id"],
            "site_name": site["name"],
            "engine_mode": engine_mode,
            "actions": [],
            "options": ["Haan", "Nahi"],
            "hisaab": None,
        }

    # 3. Commit all actions
    return _commit_actions(actions, site, engine_mode, session_id, db_path)


def _commit_actions(
    actions: list[dict[str, Any]],
    site: dict[str, Any],
    engine_mode: str,
    session_id: str,
    db_path: Optional[str],
) -> dict[str, Any]:
    db.clear_pending_state(session_id, db_path=db_path)
    batch_id = db.new_batch_id()
    committed_out: list[dict[str, Any]] = []
    spoken_parts: list[str] = []

    for act in actions:
        if act["type"] == "attendance":
            created = db.create_attendance(
                site_id=act["site_id"],
                worker_id=act.get("worker_id"),
                worker_name=act["worker_name"],
                role=act["role"],
                headcount=act.get("headcount", 1),
                days=act["days"],
                daily_rate=act["daily_rate"],
                batch_id=batch_id,
                db_path=db_path,
            )
            days = act["days"]
            day_str = "aadha din" if days == 0.5 else ("dedh din" if days == 1.5 else ("full day" if days == 1.0 else f"{days:g} din"))
            summary = f"{act['worker_name']} ({day_str})"
            committed_out.append({"type": "attendance", "summary": summary, "data": created})
            spoken_parts.append(f"{act['worker_name']} {day_str}")
        elif act["type"] == "kharchi":
            created = db.create_kharchi(
                site_id=act["site_id"],
                worker_id=act["worker_id"],
                worker_name=act["worker_name"],
                amount=act["amount"],
                batch_id=batch_id,
                db_path=db_path,
            )
            summary = f"{act['worker_name']}: {_format_inr(act['amount'])} kharchi"
            committed_out.append({"type": "kharchi", "summary": summary, "data": created})
            spoken_parts.append(f"{act['worker_name']} {_format_inr(act['amount'])} kharchi")
        elif act["type"] == "materials":
            created = db.create_material(
                site_id=act["site_id"],
                material_name=act["material_name"],
                quantity=act["quantity"],
                unit=act["unit"],
                batch_id=batch_id,
                db_path=db_path,
            )
            qty_str = _format_qty(act["quantity"])
            summary = f"{qty_str} {act['unit']} {act['material_name']}"
            committed_out.append({"type": "materials", "summary": summary, "data": created})
            spoken_parts.append(summary)

    if len(spoken_parts) == 1:
        reply = f"Likh diya: {spoken_parts[0]}."
    else:
        reply = "Likh diya: " + ", ".join(spoken_parts[:-1]) + f", aur {spoken_parts[-1]}."

    return {
        "status": "committed",
        "spoken_reply": reply,
        "site_id": site["id"],
        "site_name": site["name"],
        "engine_mode": engine_mode,
        "actions": committed_out,
        "options": [],
        "hisaab": None,
    }


def _handle_pending_turn(
    pending: dict[str, Any],
    norm_text: str,
    site: dict[str, Any],
    workers: list[dict[str, Any]],
    engine_mode: str,
    session_id: str,
    db_path: Optional[str],
) -> Optional[dict[str, Any]]:
    """Resolve active multi-turn clarification or guardrail confirmation state."""
    if _is_pure_cancel(norm_text):
        db.clear_pending_state(session_id, db_path=db_path)
        return {
            "status": "cancelled",
            "spoken_reply": "Theek hai, pending entry cancel kar di gayi.",
            "site_id": site["id"],
            "site_name": site["name"],
            "engine_mode": engine_mode,
            "actions": [],
            "options": [],
            "hisaab": None,
        }

    stage = pending.get("stage")
    pending_site = db.get_site_by_id(pending.get("site_id", site["id"]), db_path=db_path)
    pending_workers = db.get_workers(pending_site["id"], db_path=db_path)

    if stage == "needs_confirmation":
        if _is_pure_confirm(norm_text):
            return _commit_actions(pending["actions"], pending_site, engine_mode, session_id, db_path)
        # If the user spoke a new multi-word command/query instead of confirming, clear pending and continue
        if any(k in norm_text for k in HISAAB_KEYWORDS) or len(norm_text.split()) >= 4:
            db.clear_pending_state(session_id, db_path=db_path)
            return None
        return {
            "status": "needs_confirmation",
            "spoken_reply": "Confirm karne ke liye Haan ya Nahi bolein.",
            "site_id": pending_site["id"],
            "site_name": pending_site["name"],
            "engine_mode": engine_mode,
            "actions": [],
            "options": ["Haan", "Nahi"],
            "hisaab": None,
        }

    if stage == "needs_clarification":
        role_hint = _extract_role_hint(norm_text)
        if not role_hint:
            # If user issued a new command or query instead of answering clarification, clear pending and continue
            if any(k in norm_text for k in HISAAB_KEYWORDS) or len(norm_text.split()) >= 4:
                db.clear_pending_state(session_id, db_path=db_path)
                return None
            amb_name = next((a["ambiguous_name"] for a in pending["actions"] if a.get("ambiguous")), "worker")
            return {
                "status": "needs_clarification",
                "spoken_reply": f"Kaunsa {amb_name} — Mistri ya Beldar?",
                "site_id": pending_site["id"],
                "site_name": pending_site["name"],
                "engine_mode": engine_mode,
                "actions": [],
                "options": ["Mistri", "Beldar"],
                "hisaab": None,
            }

        updated_actions: list[dict[str, Any]] = []
        for act in pending["actions"]:
            if act.get("ambiguous"):
                chosen = next(
                    (c for c in act["candidates"] if c["role"].lower() == role_hint.lower()),
                    None,
                )
                if chosen:
                    if act["type"] == "correction":
                        db.clear_pending_state(session_id, db_path=db_path)
                        # Re-run correction with explicit role appended
                        return process_voice_command(
                            f"{chosen['name']} {chosen['role']} {act['raw_norm']}",
                            active_site_id=pending_site["id"],
                            session_id=session_id,
                            db_path=db_path,
                        )
                    new_act = dict(act)
                    new_act["ambiguous"] = False
                    new_act["worker_id"] = chosen["id"]
                    new_act["worker_name"] = _format_worker_display(chosen, pending_workers)
                    new_act["role"] = chosen["role"]
                    if act["type"] == "attendance":
                        new_act["daily_rate"] = chosen["daily_rate"]
                    new_act.pop("candidates", None)
                    new_act.pop("ambiguous_name", None)
                    updated_actions.append(new_act)
                else:
                    updated_actions.append(act)
            else:
                updated_actions.append(act)

        return _evaluate_and_commit(
            updated_actions,
            pending_site,
            pending_workers,
            engine_mode,
            session_id,
            db_path,
        )

    return None


def process_voice_command(
    transcript: str,
    active_site_id: Optional[int] = None,
    session_id: str = "default",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Main NLU entry point: parses Hinglish speech, updates SQLite state, returns spoken reply."""
    db.init_db(db_path)
    sites = db.get_sites(db_path)
    engine_info = get_engine_info()
    engine_mode = engine_info["engine_mode"]

    all_workers = db.get_workers(db_path=db_path)
    rewritten = _optional_gemini_rewrite(
        transcript,
        [s["name"] for s in sites],
        sorted({w["name"] for w in all_workers}),
    )
    norm_text = normalize_text(rewritten)
    site = _detect_site(norm_text, sites, active_site_id)
    workers = db.get_workers(site["id"], db_path=db_path)

    # 1. Check pending multi-turn state first
    pending = db.get_pending_state(session_id, db_path=db_path)
    if pending:
        pending_result = _handle_pending_turn(
            pending,
            norm_text,
            site,
            workers,
            engine_mode,
            session_id,
            db_path,
        )
        if pending_result is not None:
            return pending_result

    # 2. Check standalone Undo / Cancel
    stripped = re.sub(r"[.!?,]+", "", norm_text).strip()
    if stripped in UNDO_PHRASES or _is_pure_cancel(norm_text):
        reverted = db.undo_last_batch(db_path=db_path)
        if reverted:
            return {
                "status": "undone",
                "spoken_reply": "Pichli entry undo kar di gayi hai.",
                "site_id": site["id"],
                "site_name": site["name"],
                "engine_mode": engine_mode,
                "actions": [],
                "options": [],
                "hisaab": None,
            }
        return {
            "status": "unrecognized",
            "spoken_reply": "Abhi undo karne ke liye koi entry nahi hai.",
            "site_id": site["id"],
            "site_name": site["name"],
            "engine_mode": engine_mode,
            "actions": [],
            "options": [],
            "hisaab": None,
        }

    # 3. Check Hisaab (Weekly Settlement) query
    if any(kw in norm_text for kw in HISAAB_KEYWORDS):
        return _build_hisaab_response(norm_text, site, workers, engine_mode, db_path)

    # 4. Check Voice Correction intent
    correction_result = _try_parse_correction(norm_text, site, workers, engine_mode, session_id, db_path)
    if correction_result is not None:
        return correction_result

    # 5. Multi-intent extraction (Attendance, Kharchi, Materials)
    clauses = _split_clauses(norm_text)
    actions = _extract_actions_from_clauses(clauses, site, workers)
    if not actions:
        return {
            "status": "unrecognized",
            "spoken_reply": "Samajh nahi aaya. Haziri, kharchi, cement ya hisaab ke baare mein bolein.",
            "site_id": site["id"],
            "site_name": site["name"],
            "engine_mode": engine_mode,
            "actions": [],
            "options": [],
            "hisaab": None,
        }

    return _evaluate_and_commit(actions, site, workers, engine_mode, session_id, db_path)
