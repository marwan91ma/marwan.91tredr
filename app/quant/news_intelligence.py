"""SQLite-backed economic news cache and strict CSV/JSON feed adapters."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import requests


IMPACT_VALUES = {"low", "medium", "high"}


# Deterministic local aliases for common macro-calendar event names. Unknown
# titles are deliberately preserved verbatim rather than guessed/translated.
_ARABIC_TITLE_ALIASES = (
    ("core pce price index", "مؤشر أسعار نفقات الاستهلاك الشخصي الأساسي"),
    ("pce price index", "مؤشر أسعار نفقات الاستهلاك الشخصي"),
    ("fomc interest rate decision", "قرار الفائدة للجنة الفيدرالية للسوق المفتوحة"),
    ("federal funds rate", "سعر الفائدة على الأموال الفيدرالية"),
    ("non-farm payrolls", "الوظائف غير الزراعية"),
    ("nonfarm payrolls", "الوظائف غير الزراعية"),
    ("average hourly earnings", "متوسط الأجور بالساعة"),
    ("initial jobless claims", "طلبات إعانة البطالة الأولية"),
    ("continuing jobless claims", "طلبات إعانة البطالة المستمرة"),
    ("adp employment change", "تغير التوظيف وفق ADP"),
    ("ism manufacturing pmi", "مؤشر ISM لمديري المشتريات الصناعي"),
    ("ism services pmi", "مؤشر ISM لمديري المشتريات الخدمي"),
    ("consumer price index", "مؤشر أسعار المستهلك"),
    ("core cpi", "مؤشر أسعار المستهلك الأساسي"),
    ("cpi", "مؤشر أسعار المستهلك"),
    ("ppi", "مؤشر أسعار المنتجين"),
    ("unemployment rate", "معدل البطالة"),
    ("retail sales", "مبيعات التجزئة"),
    ("gross domestic product", "الناتج المحلي الإجمالي"),
    ("gdp", "الناتج المحلي الإجمالي"),
    ("durable goods orders", "طلبات السلع المعمرة"),
    ("consumer confidence", "ثقة المستهلك"),
    ("jolts job openings", "فرص العمل وفق JOLTS"),
    ("trade balance", "الميزان التجاري"),
    ("existing home sales", "مبيعات المنازل القائمة"),
    ("housing starts", "بدايات الإسكان"),
)


def arabic_news_title(title: str) -> str:
    """Translate known calendar phrases locally; preserve all unknown text.

    This is a deterministic terminology dictionary, not machine translation.
    Numeric values, release qualifiers and source suffixes remain untouched.
    """
    raw = str(title or "").strip()
    folded = raw.casefold()
    for source_phrase, arabic_phrase in _ARABIC_TITLE_ALIASES:
        start = folded.find(source_phrase)
        if start >= 0:
            end = start + len(source_phrase)
            return raw[:start] + arabic_phrase + raw[end:]
    return raw


@dataclass(frozen=True)
class NewsItem:
    title: str
    currency: str
    impact: str
    event_time_utc: str
    source: str
    event_id: str = ""
    forecast: str = ""
    previous: str = ""
    actual: str = ""

    def validated(self) -> "NewsItem":
        title = self.title.strip()
        currency = self.currency.strip().upper()
        impact = self.impact.strip().lower()
        if not title:
            raise ValueError("News title cannot be empty.")
        if not currency or len(currency) > 12:
            raise ValueError("Currency must be provided (e.g. USD).")
        if impact not in IMPACT_VALUES:
            raise ValueError("Impact must be low, medium or high.")
        event_time = parse_utc(self.event_time_utc)
        if not self.source.strip():
            raise ValueError("News source must be provided.")
        return NewsItem(
            title=title, currency=currency, impact=impact,
            event_time_utc=event_time.isoformat(), source=self.source.strip(),
            event_id=self.event_id.strip(), forecast=str(self.forecast or ""),
            previous=str(self.previous or ""), actual=str(self.actual or ""),
        )


def parse_utc(value: str | datetime) -> datetime:
    dt = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Event time must include an explicit timezone or Z suffix.")
    return dt.astimezone(timezone.utc)


class NewsStore:
    def __init__(self, db_path: str | Path):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS news_events (
                event_key TEXT PRIMARY KEY,
                event_id TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                currency TEXT NOT NULL,
                impact TEXT NOT NULL,
                event_time_utc TEXT NOT NULL,
                source TEXT NOT NULL,
                forecast TEXT NOT NULL DEFAULT '',
                previous TEXT NOT NULL DEFAULT '',
                actual TEXT NOT NULL DEFAULT '',
                fetched_at_utc TEXT NOT NULL
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_news_event_time ON news_events(event_time_utc)")
            conn.execute("""CREATE TABLE IF NOT EXISTS news_sync_state (
                singleton_id INTEGER PRIMARY KEY CHECK(singleton_id = 1),
                last_successful_fetch_utc TEXT NOT NULL,
                source TEXT NOT NULL
            )""")
            # Backfill last-sync state for databases created by the first Alpha build.
            conn.execute("""INSERT OR IGNORE INTO news_sync_state(singleton_id,last_successful_fetch_utc,source)
                SELECT 1, MAX(fetched_at_utc), 'legacy event cache' FROM news_events HAVING MAX(fetched_at_utc) IS NOT NULL""")

    @staticmethod
    def _key(item: NewsItem) -> str:
        # Prefer stable provider event IDs; otherwise deduplicate by normalized
        # title/currency/time, independent of the syndicating source name.
        if item.event_id:
            material = "id|" + item.event_id.casefold() + "|" + item.currency
        else:
            material = "event|" + "|".join([item.title.casefold(), item.currency, item.event_time_utc])
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def upsert_many(self, items: Iterable[NewsItem]) -> int:
        rows = []
        now = datetime.now(timezone.utc).isoformat()
        for raw in items:
            item = raw.validated()
            rows.append((self._key(item), item.event_id, item.title, item.currency,
                         item.impact, item.event_time_utc, item.source, item.forecast,
                         item.previous, item.actual, now))
        source_summary = ", ".join(sorted({row[6] for row in rows})) if rows else "successful empty calendar sync"
        with self._connect() as conn:
            if rows:
                conn.executemany("""INSERT INTO news_events
                (event_key,event_id,title,currency,impact,event_time_utc,source,forecast,previous,actual,fetched_at_utc)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(event_key) DO UPDATE SET
                  title=excluded.title, currency=excluded.currency, impact=excluded.impact,
                  event_time_utc=excluded.event_time_utc, source=excluded.source,
                  forecast=excluded.forecast, previous=excluded.previous, actual=excluded.actual,
                  fetched_at_utc=excluded.fetched_at_utc""", rows)
            conn.execute("""INSERT INTO news_sync_state(singleton_id,last_successful_fetch_utc,source)
                VALUES(1,?,?) ON CONFLICT(singleton_id) DO UPDATE SET
                last_successful_fetch_utc=excluded.last_successful_fetch_utc, source=excluded.source""",
                (now, source_summary))
        return len(rows)

    def list_events(self, start_utc: datetime, end_utc: datetime) -> List[Dict[str, Any]]:
        start = parse_utc(start_utc).isoformat()
        end = parse_utc(end_utc).isoformat()
        with self._connect() as conn:
            rows = conn.execute("""SELECT * FROM news_events
                WHERE event_time_utc >= ? AND event_time_utc < ?
                ORDER BY event_time_utc ASC""", (start, end)).fetchall()
        return [dict(row) for row in rows]

    def cache_age_seconds(self, now: Optional[datetime] = None) -> Optional[float]:
        with self._connect() as conn:
            row = conn.execute("SELECT last_successful_fetch_utc AS fetched FROM news_sync_state WHERE singleton_id=1").fetchone()
        if not row or not row["fetched"]:
            return None
        fetched = parse_utc(row["fetched"])
        current = parse_utc(now or datetime.now(timezone.utc))
        return max(0.0, (current - fetched).total_seconds())

    def import_csv(self, file_path: str | Path, source_name: str = "CSV import") -> int:
        imported: List[NewsItem] = []
        with Path(file_path).open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {"title", "currency", "impact", "event_time_utc"}
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                raise ValueError("CSV columns required: title,currency,impact,event_time_utc; optional: event_id,source,forecast,previous,actual")
            for row in reader:
                imported.append(NewsItem(
                    title=row.get("title", ""), currency=row.get("currency", ""),
                    impact=row.get("impact", ""), event_time_utc=row.get("event_time_utc", ""),
                    source=row.get("source") or source_name, event_id=row.get("event_id", ""),
                    forecast=row.get("forecast", ""), previous=row.get("previous", ""), actual=row.get("actual", ""),
                ).validated())
        return self.upsert_many(imported)


class JsonNewsFeedProvider:
    """Optional configured JSON endpoint; no endpoint is hard-coded."""

    def __init__(self, url: str, token: str = "", timeout: int = 10, max_bytes: int = 1_000_000):
        self.url = (url or "").strip()
        self.token = (token or "").strip()
        self.timeout = max(2, min(int(timeout), 20))
        self.max_bytes = max(10_000, min(int(max_bytes), 2_000_000))

    def fetch(self) -> List[NewsItem]:
        if not self.url.startswith("https://"):
            raise ValueError("News JSON feed URL must use HTTPS.")
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        with requests.get(self.url, headers=headers, timeout=self.timeout, stream=True) as response:
            response.raise_for_status()
            content = bytearray()
            for chunk in response.iter_content(16_384):
                content.extend(chunk)
                if len(content) > self.max_bytes:
                    raise ValueError("News feed exceeds configured size limit.")
        payload = json.loads(content.decode("utf-8"))
        values = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(values, list):
            raise ValueError("News JSON response must contain an 'items' array.")
        result = []
        for value in values:
            if not isinstance(value, dict):
                continue
            result.append(NewsItem(
                title=str(value.get("title", "")), currency=str(value.get("currency", "")),
                impact=str(value.get("impact", "")), event_time_utc=str(value.get("event_time_utc", "")),
                source=str(value.get("source", "Configured JSON feed")), event_id=str(value.get("event_id", "")),
                forecast=str(value.get("forecast", "")), previous=str(value.get("previous", "")),
                actual=str(value.get("actual", "")),
            ).validated())
        return result


def news_impact_color(impact: str) -> str:
    return {"low": "#60A5FA", "medium": "#FACC15", "high": "#F87171"}.get(str(impact).lower(), "#A1A1AA")


def arabic_impact(impact: str) -> str:
    return {"low": "منخفض", "medium": "متوسط", "high": "مرتفع"}.get(str(impact).lower(), "غير محدد")
