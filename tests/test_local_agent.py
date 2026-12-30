from pathlib import Path
import sys

import pytest

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))
from local_agent import LocalAgent


def test_offline_knowledge_answers_without_network(tmp_path, monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("network must not be used by built-in offline mode")
    monkeypatch.setattr("requests.get", blocked)
    monkeypatch.setattr("requests.post", blocked)
    agent = LocalAgent(str(tmp_path / "agent.db"))
    answer = agent.answer("اشرح SMC و Order Block")
    assert "Liquidity Sweep" in answer
    assert "Order Block" in answer


def test_status_reports_no_mt5_without_guessing(tmp_path):
    agent = LocalAgent(str(tmp_path / "agent.db"))
    answer = agent.answer("ما حالة النظام؟", context={"mt5_connected": False})
    assert "لا يوجد اتصال مؤكد" in answer
    assert "غير متاح" in answer


def test_positions_require_mt5_connection(tmp_path):
    agent = LocalAgent(str(tmp_path / "agent.db"))
    answer = agent.answer("ما الصفقات المفتوحة؟", context={"mt5_connected": False})
    assert "MT5 غير متصل" in answer


def test_latest_analysis_is_labelled_as_saved_not_live(tmp_path):
    agent = LocalAgent(str(tmp_path / "agent.db"))
    answer = agent.answer("ما آخر تحليل؟", context={"last_analysis": {
        "signal": "WAIT", "reason": "No setup", "confidence": 0.5, "timestamp": "2026-12-20 00:00:00"
    }})
    assert "آخر تحليل محفوظ" in answer
    assert "50.0%" in answer
    assert "ليس بالضرورة تحليلاً لحظياً" in answer


def test_conversation_history_persists_locally(tmp_path):
    db = str(tmp_path / "agent.db")
    agent = LocalAgent(db)
    agent.answer("مرحبا")
    history = agent.get_history()
    assert [item["role"] for item in history] == ["user", "assistant"]
    assert "وكيل MITS المحلي" in history[-1]["content"]


def test_ollama_endpoint_is_loopback_only():
    with pytest.raises(ValueError):
        LocalAgent(ollama_url="https://example.com")
    with pytest.raises(ValueError):
        LocalAgent(ollama_url="http://example.com:11434")


def test_capability_answer_discloses_local_engine_limits(tmp_path):
    agent = LocalAgent(str(tmp_path / "agent.db"))
    answer = agent.answer("من أنت وماذا تستطيع؟")
    assert "ليس نموذجاً لغوياً ضخماً" in answer
    assert "لا ينفذ" in answer


def test_agent_reports_account_specific_daily_pnl_limits(tmp_path):
    agent = LocalAgent(str(tmp_path / "agent.db"))
    answer = agent.answer("ما حدود الربح والخسارة اليومية؟", context={
        "daily_pnl_guard": {
            "login": 123, "server": "Demo", "daily_loss_limit": 15,
            "daily_profit_target": 20, "halted": True, "reason": "Daily loss reached"
        }
    })
    assert "حد الخسارة اليومية: 15" in answer
    assert "هدف الربح اليومي: 20" in answer
    assert "موقوف عن فتح صفقات جديدة" in answer
