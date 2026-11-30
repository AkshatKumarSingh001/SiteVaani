"""Comprehensive unit tests covering all 5 SiteVaani Hinglish NLU parser flows."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from app import database as db
from app.parser import get_engine_info, process_voice_command


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Create an isolated seeded SQLite database for each test."""
    db_file = str(tmp_path / "test_sitevaani.db")
    monkeypatch.setenv("DATABASE_PATH", db_file)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    db.init_db(db_file)
    return db_file


def test_zero_key_mode_badge(temp_db: str) -> None:
    info = get_engine_info()
    assert info["engine_mode"] == "local"
    assert info["engine_label"] == "Local Voice Engine (Zero-Key Mode)"


def test_flow_1_multi_intent_and_hindi_numbers(temp_db: str) -> None:
    resp = process_voice_command(
        "Sharma Ji site pe aaj 2 mistri aur 3 beldar aaye. "
        "Ramesh ka aadha din laga do, Sonu ko paanch sau kharchi diya, "
        "aur ek sau bori UltraTech simint utra.",
        session_id="s1",
        db_path=temp_db,
    )
    assert resp["status"] == "committed"
    assert resp["site_name"] == "Sharma Ji Site"
    assert len(resp["actions"]) == 5

    today = db.get_today_entries(resp["site_id"], db_path=temp_db)
    # 2 mistri + 3 beldar + 1 Ramesh = 6 headcount
    assert today["summary"]["attendance_count"] == 6
    assert today["summary"]["kharchi_total"] == 500
    assert today["summary"]["material_deliveries"] == 1

    stock = db.get_stock_summary(resp["site_id"], db_path=temp_db)
    ultratech = next(t for t in stock["totals"] if t["material_name"] == "UltraTech Cement")
    # 50 pre-seeded + 100 newly delivered = 150
    assert ultratech["total_quantity"] == 150.0


def test_flow_2_voice_corrections_and_undo(temp_db: str) -> None:
    # Log initial multi-intent
    r1 = process_voice_command(
        "Ramesh ka aadha din, Sonu ko 500 kharchi, 100 bori UltraTech cement",
        session_id="s2",
        db_path=temp_db,
    )
    assert r1["status"] == "committed"

    # Correct Sonu's kharchi from 500 -> 300 without duplicating
    r2 = process_voice_command(
        "Nahi, Sonu ko 500 nahi 300 diya tha",
        session_id="s2",
        db_path=temp_db,
    )
    assert r2["status"] == "corrected"
    today = db.get_today_entries(r1["site_id"], db_path=temp_db)
    assert today["summary"]["kharchi_total"] == 300

    # Correct Ramesh's attendance from 0.5 -> 1.0
    r3 = process_voice_command(
        "Ramesh ka full day kar do",
        session_id="s2",
        db_path=temp_db,
    )
    assert r3["status"] == "corrected"
    att_entries = [e for e in db.get_today_entries(r1["site_id"], db_path=temp_db)["entries"] if e["entry_type"] == "attendance"]
    assert len(att_entries) == 1
    assert "Full Day" in att_entries[0]["subtitle"]

    # Undo last action ("Galat hai") reverts Ramesh back to 0.5
    r4 = process_voice_command("Galat hai", session_id="s2", db_path=temp_db)
    assert r4["status"] == "undone"
    att_entries_after = [e for e in db.get_today_entries(r1["site_id"], db_path=temp_db)["entries"] if e["entry_type"] == "attendance"]
    assert "Aadha Din" in att_entries_after[0]["subtitle"]


def test_flow_3_ambiguity_then_guardrail_confirm_and_cancel(temp_db: str) -> None:
    # Turn 1: Ambiguous "Raju" + High value 5000
    r1 = process_voice_command("Raju ko 5000 kharchi diya", session_id="s3", db_path=temp_db)
    assert r1["status"] == "needs_clarification"
    assert "Kaunsa Raju" in r1["spoken_reply"]

    # Nothing saved yet
    today_mid = db.get_today_entries(r1["site_id"], db_path=temp_db)
    assert today_mid["summary"]["kharchi_total"] == 0

    # Turn 2: Disambiguate as Mistri -> triggers high-value guardrail confirmation
    r2 = process_voice_command("Mistri", session_id="s3", db_path=temp_db)
    assert r2["status"] == "needs_confirmation"
    assert "5,000" in r2["spoken_reply"]
    assert "Haan ya Nahi" in r2["spoken_reply"]

    # Still nothing committed before confirmation
    assert db.get_today_entries(r1["site_id"], db_path=temp_db)["summary"]["kharchi_total"] == 0

    # Turn 3: Confirm with "Haan"
    r3 = process_voice_command("Haan", session_id="s3", db_path=temp_db)
    assert r3["status"] == "committed"
    assert db.get_today_entries(r1["site_id"], db_path=temp_db)["summary"]["kharchi_total"] == 5000

    # Verify material > 200 guardrail and cancellation
    r4 = process_voice_command("250 bori UltraTech cement", session_id="s3b", db_path=temp_db)
    assert r4["status"] == "needs_confirmation"
    r5 = process_voice_command("Nahi", session_id="s3b", db_path=temp_db)
    assert r5["status"] == "cancelled"
    stock = db.get_stock_summary(r4["site_id"], db_path=temp_db)
    ultratech = next(t for t in stock["totals"] if t["material_name"] == "UltraTech Cement")
    assert ultratech["total_quantity"] == 50.0


def test_flow_4_dedh_haziri_and_site_switching(temp_db: str) -> None:
    r = process_voice_command(
        "Patel Villa mein Suresh ki dedh haziri laga do aur Deepak ko 400 advance",
        session_id="s4",
        db_path=temp_db,
    )
    assert r["status"] == "committed"
    assert r["site_name"] == "Patel Villa"
    today = db.get_today_entries(r["site_id"], db_path=temp_db)
    assert today["summary"]["attendance_count"] == 1
    assert today["summary"]["kharchi_total"] == 400
    att = next(e for e in today["entries"] if e["entry_type"] == "attendance")
    assert "Dedh Din" in att["subtitle"]


def test_flow_5_weekly_hisaab_queries(temp_db: str) -> None:
    # Seeded Sonu has 2.0 days @ 500 = 1000, kharchi 500 => net 500
    r_sonu = process_voice_command("Sonu ka kitna banta hai?", session_id="s5", db_path=temp_db)
    assert r_sonu["status"] == "query_result"
    assert r_sonu["hisaab"] is not None
    sonu_row = r_sonu["hisaab"]["workers"][0]
    assert sonu_row["name"] == "Sonu"
    assert sonu_row["days_worked"] == 2.0
    assert sonu_row["total_kharchi"] == 500.0
    assert sonu_row["net_payable"] == 500.0

    # Site-level hisaab
    r_site = process_voice_command("Sharma Ji site ka hisaab batao", session_id="s5", db_path=temp_db)
    assert r_site["status"] == "query_result"
    assert "Sharma Ji Site" in r_site["spoken_reply"]
    assert len(r_site["hisaab"]["workers"]) == 6


def test_fastapi_endpoints_and_demo_chips(temp_db: str) -> None:
    from app.main import bootstrap_state, handle_voice, health_check, serve_index, undo_single_entry
    from app.models import VoiceRequest

    index_resp = serve_index()
    assert Path(index_resp.path).exists()

    health = health_check()
    assert health["status"] == "ok"
    assert health["engine_mode"] == "local"

    boot = bootstrap_state(site_id=None)
    assert boot["active_site"]["name"] == "Sharma Ji Site"
    assert len(boot["workers_summary"]["workers"]) == 6

    # Demo Chip 1
    v1 = handle_voice(
        VoiceRequest(
            transcript="Ramesh ka aadha din, Sonu ko 500 kharchi, 100 bori UltraTech cement",
            active_site_id=boot["active_site"]["id"],
            session_id="api-demo",
        )
    )
    assert v1.status == "committed"
    assert len(v1.actions) == 3

    # Undo one card via REST handler
    kh_id = next(a.data["id"] for a in v1.actions if a.type == "kharchi")
    undo_res = undo_single_entry("kharchi", kh_id)
    assert undo_res["status"] == "undone"


def test_devanagari_web_speech_output(temp_db: str) -> None:
    """Ensure Devanagari transcripts from Chrome Web Speech (hi-IN) parse cleanly."""
    r = process_voice_command(
        "रमेश का आधा दिन, सोनू को 500 खर्ची, 100 बोरी अल्ट्राटेक सीमेंट",
        session_id="dev-1",
        db_path=temp_db,
    )
    assert r["status"] == "committed"
    assert len(r["actions"]) == 3

    r_hisaab = process_voice_command("शर्मा जी साइट का हिसाब बताओ", session_id="dev-1", db_path=temp_db)
    assert r_hisaab["status"] == "query_result"
    assert r_hisaab["site_name"] == "Sharma Ji Site"


def test_edit_entry_endpoint_and_undo(temp_db: str) -> None:
    from app.main import bootstrap_state, edit_single_entry, edit_worker_rate, handle_voice
    from app.models import EditEntryRequest, EditWorkerRequest, VoiceRequest

    boot = bootstrap_state(site_id=None)
    site_id = boot["active_site"]["id"]
    sonu_id = next(w["id"] for w in boot["workers_summary"]["workers"] if w["name"] == "Sonu")
    w_res = edit_worker_rate(sonu_id, EditWorkerRequest(daily_rate=550))
    assert w_res["status"] == "updated"
    assert w_res["worker"]["daily_rate"] == 550

    v = handle_voice(
        VoiceRequest(
            transcript="Ramesh ka aadha din, Sonu ko 500 kharchi, 100 bori UltraTech cement",
            active_site_id=site_id,
            session_id="edit-demo",
        )
    )
    kh_id = next(a.data["id"] for a in v.actions if a.type == "kharchi")
    att_id = next(a.data["id"] for a in v.actions if a.type == "attendance")
    mat_id = next(a.data["id"] for a in v.actions if a.type == "materials")

    res_kh = edit_single_entry("kharchi", kh_id, EditEntryRequest(amount=750))
    assert res_kh["status"] == "updated"
    assert res_kh["entry"]["amount"] == 750

    res_att = edit_single_entry("attendance", att_id, EditEntryRequest(days=1.0, daily_rate=900))
    assert res_att["entry"]["days"] == 1.0
    assert res_att["entry"]["daily_rate"] == 900

    res_mat = edit_single_entry("materials", mat_id, EditEntryRequest(quantity=120, unit="bori"))
    assert res_mat["entry"]["quantity"] == 120

    today = db.get_today_entries(site_id, db_path=temp_db)
    assert today["summary"]["kharchi_total"] == 750
    kh_card = next(e for e in today["entries"] if e["entry_type"] == "kharchi")
    assert kh_card["raw"]["amount"] == 750

    # Voice undo reverts the latest edit (materials 120 -> 100)
    u = handle_voice(VoiceRequest(transcript="Undo", active_site_id=site_id, session_id="edit-demo"))
    assert u.status == "undone"
    stock = db.get_stock_summary(site_id, db_path=temp_db)
    ultratech = next(t for t in stock["totals"] if t["material_name"] == "UltraTech Cement")
    assert ultratech["total_quantity"] == 150.0

