from datetime import datetime, timedelta, timezone

import pytest

from quant.news_intelligence import NewsItem, NewsStore, JsonNewsFeedProvider, news_impact_color, arabic_news_title
from quant.news_risk_guard import NewsRiskGuard


def event(at, currency="USD", impact="high", title="US CPI"):
    return NewsItem(title=title, currency=currency, impact=impact,
                    event_time_utc=at.isoformat(), source="test calendar", event_id=title).validated()


def test_news_store_deduplicates_and_reads_time_window(tmp_path):
    store = NewsStore(tmp_path / "news.sqlite3")
    now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
    item = event(now + timedelta(minutes=30))
    store.upsert_many([item, item])
    values = store.list_events(now, now + timedelta(hours=2))
    assert len(values) == 1
    assert values[0]["currency"] == "USD"
    assert store.cache_age_seconds() is not None


def test_news_deduplication_works_across_syndicating_sources(tmp_path):
    store = NewsStore(tmp_path / "news.sqlite3")
    when = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
    first = NewsItem("US CPI", "USD", "high", when.isoformat(), "Source A", event_id="cpi-123").validated()
    duplicate = NewsItem("US CPI Updated", "USD", "high", when.isoformat(), "Source B", event_id="cpi-123").validated()
    store.upsert_many([first])
    store.upsert_many([duplicate])
    values = store.list_events(when - timedelta(minutes=1), when + timedelta(minutes=1))
    assert len(values) == 1
    assert values[0]["title"] == "US CPI Updated"
    assert values[0]["source"] == "Source B"


def test_successful_empty_calendar_sync_is_still_fresh(tmp_path):
    store = NewsStore(tmp_path / "news.sqlite3")
    store.upsert_many([])
    assert store.cache_age_seconds() is not None
    assert store.list_events(datetime(2026, 12, 30, tzinfo=timezone.utc),
                             datetime(2026, 12, 31, tzinfo=timezone.utc)) == []


def test_news_csv_import_requires_explicit_utc_and_impact(tmp_path):
    csv_path = tmp_path / "events.csv"
    csv_path.write_text(
        "title,currency,impact,event_time_utc,source\nCPI,USD,high,2026-12-30T12:30:00Z,Calendar\n",
        encoding="utf-8",
    )
    store = NewsStore(tmp_path / "news.sqlite3")
    assert store.import_csv(csv_path) == 1
    bad = tmp_path / "bad.csv"
    bad.write_text("title,currency,impact,event_time_utc\nCPI,USD,high,2026-12-30 12:30:00\n", encoding="utf-8")
    with pytest.raises(ValueError):
        store.import_csv(bad)


def test_news_colors_match_impact():
    assert news_impact_color("low") == "#60A5FA"
    assert news_impact_color("medium") == "#FACC15"
    assert news_impact_color("high") == "#F87171"


def test_news_guard_blocks_before_and_during_event():
    guard = NewsRiskGuard(minutes_before=30, minutes_after=15)
    now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
    future = event(now + timedelta(minutes=20))
    allowed, reason = guard.can_open_new_trade(
        symbol="XAUUSD.m", now=now, events=[{"currency": future.currency, "impact": future.impact,
        "event_time_utc": future.event_time_utc, "title": future.title}], calendar_fresh=True,
    )
    assert allowed is False
    assert "خبر عالي التأثير" in reason
    during = now + timedelta(minutes=20)
    allowed, _ = guard.can_open_new_trade(
        symbol="XAUUSD.m", now=during, events=[{"currency": future.currency, "impact": future.impact,
        "event_time_utc": future.event_time_utc, "title": future.title}], calendar_fresh=True,
    )
    assert allowed is False


def test_news_guard_requires_post_event_stability_then_allows():
    guard = NewsRiskGuard(minutes_before=30, minutes_after=15, stabilize_samples=3)
    event_time = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
    now = event_time + timedelta(minutes=20)
    item = {"event_id": "cpi", "currency": "USD", "impact": "high",
            "event_time_utc": event_time.isoformat(), "title": "CPI"}
    args = dict(symbol="XAUUSD", events=[item], calendar_fresh=True,
                current_spread=10, baseline_spread=10,
                current_volatility=2, baseline_volatility=2)
    assert guard.can_open_new_trade(now=now, **args)[0] is False
    assert guard.can_open_new_trade(now=now + timedelta(seconds=10), **args)[0] is False
    assert guard.can_open_new_trade(now=now + timedelta(seconds=31), **args)[0] is False
    assert guard.can_open_new_trade(now=now + timedelta(seconds=62), **args)[0] is True


def test_news_guard_fails_closed_on_stale_calendar_but_does_not_gate_close():
    guard = NewsRiskGuard()
    allowed, _ = guard.can_open_new_trade(symbol="XAUUSD", now=datetime.now(timezone.utc),
                                          events=[], calendar_fresh=False)
    assert allowed is False
    assert guard.affects_new_entries("CLOSE") is False
    assert guard.affects_new_entries("BUY") is True


def test_news_guard_ignores_unrelated_currency_and_old_events():
    guard = NewsRiskGuard()
    now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
    irrelevant = {"currency": "EUR", "impact": "high", "event_time_utc": (now + timedelta(minutes=10)).isoformat()}
    old = {"currency": "USD", "impact": "high", "event_time_utc": (now - timedelta(hours=4)).isoformat()}
    allowed, _ = guard.can_open_new_trade(symbol="XAUUSD.m", now=now,
                                          events=[irrelevant, old], calendar_fresh=True)
    assert allowed is True


def test_json_provider_rejects_http_and_missing_url():
    with pytest.raises(ValueError):
        JsonNewsFeedProvider("http://example.com/feed").fetch()



def test_local_arabic_news_title_dictionary_preserves_numbers_and_unknown_titles():
    assert arabic_news_title("US Core CPI (YoY) 3.2%") == "US مؤشر أسعار المستهلك الأساسي (YoY) 3.2%"
    assert arabic_news_title("Unmapped provider event") == "Unmapped provider event"
