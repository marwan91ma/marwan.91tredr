"""
====================================================================
🚀 MITS v6.0 - النسخة المتكاملة النهائية (التوليفة الذهبية)
====================================================================
✅ منطق الباك تست الفعال من v5.0 (وقف خسارة 1500 - Trailing 3000)
✅ Telegram + OpenAI + واجهة رسومية من v3.0
✅ التداول المباشر + إدارة المخاطر المتقدمة
✅ نظام التعزيز الذكي (3000 نقطة - نصف لوت)
✅ نظام الخروج من التراجع (30%)
✅ شروط دخول صارمة (RSI 35-65)
✅ الذاكرة العصبية وتعلم الأنماط
====================================================================
"""

# ===================================================================
# 1. المكتبات المطلوبة
# ===================================================================

import os
import json
import time
import sqlite3
import threading
import logging
import random
import re
import webbrowser
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional, Callable, List, Any
import numpy as np

try:
    import MetaTrader5 as mt5
except ImportError:  # The UI and local analytics can still run offline without the MT5 terminal package.
    class _MT5Unavailable:
        TIMEFRAME_M1 = 1
        TIMEFRAME_M5 = 5
        TIMEFRAME_M15 = 15
        TIMEFRAME_M30 = 30
        TIMEFRAME_H1 = 60
        TIMEFRAME_H4 = 240
        TIMEFRAME_D1 = 1440
        TIMEFRAME_W1 = 10080

        def __getattr__(self, name):
            raise RuntimeError("MetaTrader5 Python package is not installed in this environment.")

    mt5 = _MT5Unavailable()
import pandas as pd
import requests
from local_agent import LocalAgent
from whatsapp_cloud import WhatsAppCloudNotifier
from market_analyst import MarketAnalyst
from system_doctor import SystemDoctor
from performance_report import build_daily_report, format_daily_report
from pnl_guard import DailyPnLGuard
from quant.gold_intelligence import analyze_gold_ohlc, previous_day_levels, previous_week_levels, session_range, active_sessions, classify_regime, TIMEFRAME_COLUMNS
from quant.fair_value import FairValueModel
from quant.news_intelligence import arabic_news_title, NewsStore, JsonNewsFeedProvider, arabic_impact, news_impact_color
from quant.news_risk_guard import NewsRiskGuard
from quant.ai_request_optimizer import AIRequestOptimizer
from quant.execution_quality import ExecutionQualityMonitor
from quant.strategy_engine import StrategyEngine
from quant.performance_metrics import summarize_trade_pnls, bootstrap_trade_paths
from quant.cost_model import TradingCosts
from quant.portfolio_analytics import correlation_matrix
from quant.macro_pressure import analyze_macro_pressure
from quant.alpha_execution_gate import current_demo_orders_allowed, is_demo_account
from zoneinfo import ZoneInfo
from pathlib import Path
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
from i18n import LanguageManager, translate_text

# ===================================================================
# 2. الإعدادات الثابتة - النسخة المحسنة (من v5.0)
# ===================================================================

MT5_SYMBOL = os.getenv("MITS_SYMBOL", "XAUUSD.m")
MITS_VERSION = "8.0.0-alpha.3"
MITS_V8_ALPHA_MODE = True
MITS_NEWS_REFRESH_SECONDS = max(300, min(int(os.getenv("MITS_NEWS_REFRESH_SECONDS", "900")), 3600))
MITS_NEWS_CACHE_MAX_AGE_SECONDS = max(900, int(os.getenv("MITS_NEWS_CACHE_MAX_AGE_SECONDS", "21600")))
MITS_NEWS_GUARD_ENABLED = os.getenv("MITS_NEWS_GUARD_ENABLED", "1").strip().lower() in {"1", "true", "yes"}
V8_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
V8_DATA_DIR.mkdir(parents=True, exist_ok=True)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_URL = "https://api.openai.com/v1/chat/completions"

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TELEGRAM_ENABLED = os.getenv("MITS_TELEGRAM_ENABLED", "0").strip().lower() in {"1", "true", "yes"}
TRADING_ENABLED = os.getenv("MITS_V8_ENABLE_DEMO_ORDERS", "0").strip().lower() in {"1", "true", "yes", "on"}  # Alpha: DEMO opt-in only.

# ✅ إعدادات التحليل
OVERSOLD_THRESHOLD = 30
OVERBOUGHT_THRESHOLD = 70
CONFIDENCE_THRESHOLD = 0.4
MAX_ALLOWED_SPREAD = 100
MINIMUM_BALANCE = 5
DB_PATH = "mits_memory_v6.db"

# ✅ إعدادات التعزيز المحسنة (من v5.0)
SCALE_TRIGGER_POINTS = 3000
MAX_SCALING_ORDERS = 2
SCALE_LOT_RATIO = 0.5
SCALE_MIN_CONFIDENCE = 0.75

# ✅ إعدادات الهدف
TARGET_POINTS = 5000
BREAKEVEN_TRIGGER = 2000

# ✅ إعدادات السبريد والانزلاق
SPREAD_POINTS = 30
SLIPPAGE_POINTS = 10

# ✅ إعدادات Trailing Stop المحسنة (من v5.0)
TRAILING_START_POINTS = 3000
TRAILING_STEP_POINTS = 1000
TRAILING_ACTIVE = True

# ✅ إعدادات وقف الخسارة المحسنة (من v5.0)
STOP_LOSS_POINTS = 1500
MAX_DRAWDOWN_PERCENT = 0.50

# ✅ إعدادات شروط الدخول الصارمة (من v5.0)
RSI_ENTRY_MAX = 65
RSI_ENTRY_MIN = 35
TREND_STRENGTH_MIN = 0.5


# ===================================================================
# 2A. مزودو الذكاء الاصطناعي وإدارة الأسرار
# ===================================================================

AI_PROVIDERS = {
    "OpenAI": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini", "portal": "https://platform.openai.com/api-keys", "kind": "openai"},
    "DeepSeek": {"base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat", "portal": "https://platform.deepseek.com/api_keys", "kind": "openai"},
    "Google Gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta", "model": "gemini-2.5-flash", "portal": "https://aistudio.google.com/app/apikey", "kind": "gemini"},
    "NVIDIA NIM": {"base_url": "https://integrate.api.nvidia.com/v1", "model": "meta/llama-3.3-70b-instruct", "portal": "https://build.nvidia.com/", "kind": "openai"},
    "xAI Grok": {"base_url": "https://api.x.ai/v1", "model": "grok-3-mini", "portal": "https://console.x.ai/", "kind": "openai"},
    "OpenRouter": {"base_url": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini", "portal": "https://openrouter.ai/keys", "kind": "openai"},
    "Anthropic Claude": {"base_url": "https://api.anthropic.com/v1", "model": "claude-3-5-haiku-latest", "portal": "https://console.anthropic.com/settings/keys", "kind": "anthropic"},
    "Groq": {"base_url": "https://api.groq.com/openai/v1", "model": "llama-3.3-70b-versatile", "portal": "https://console.groq.com/keys", "kind": "openai"},
    "Mistral AI": {"base_url": "https://api.mistral.ai/v1", "model": "mistral-small-latest", "portal": "https://console.mistral.ai/api-keys/", "kind": "openai"},
    "Together AI": {"base_url": "https://api.together.xyz/v1", "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo", "portal": "https://api.together.ai/settings/api-keys", "kind": "openai"},
    "Fireworks AI": {"base_url": "https://api.fireworks.ai/inference/v1", "model": "accounts/fireworks/models/llama-v3p3-70b-instruct", "portal": "https://fireworks.ai/account/api-keys", "kind": "openai"},
    "Cerebras": {"base_url": "https://api.cerebras.ai/v1", "model": "llama-3.3-70b", "portal": "https://cloud.cerebras.ai/platform/", "kind": "openai"},
    "Perplexity": {"base_url": "https://api.perplexity.ai", "model": "sonar", "portal": "https://www.perplexity.ai/settings/api", "kind": "openai"},
    "Cohere": {"base_url": "https://api.cohere.com/compatibility/v1", "model": "command-r7b-12-2024", "portal": "https://dashboard.cohere.com/api-keys", "kind": "openai"},
    "Qwen / DashScope": {"base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus", "portal": "https://bailian.console.alibabacloud.com/?apiKey=1", "kind": "openai"},
    "Moonshot Kimi": {"base_url": "https://api.moonshot.ai/v1", "model": "moonshot-v1-8k", "portal": "https://platform.moonshot.ai/console/api-keys", "kind": "openai"},
    "Zhipu GLM": {"base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-4-flash", "portal": "https://open.bigmodel.cn/usercenter/apikeys", "kind": "openai"},
    "DeepInfra": {"base_url": "https://api.deepinfra.com/v1/openai", "model": "meta-llama/Meta-Llama-3.1-70B-Instruct", "portal": "https://deepinfra.com/dash/api_keys", "kind": "openai"},
}

AI_SETTINGS_FILE = "mits_ai_settings.json"
KEYRING_SERVICE = "MITS.TradingSystem"

def _load_ai_settings():
    try:
        with open(AI_SETTINGS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def _save_ai_settings(data):
    tmp = AI_SETTINGS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, AI_SETTINGS_FILE)

def _secure_set_secret(name: str, value: str):
    try:
        import keyring
        keyring.set_password(KEYRING_SERVICE, name, value)
        return True, ""
    except Exception as exc:
        return False, str(exc)

def _secure_get_secret(name: str):
    try:
        import keyring
        return keyring.get_password(KEYRING_SERVICE, name) or ""
    except Exception:
        return ""

WHATSAPP_SETTINGS_FILE = "mits_whatsapp_settings.json"

def _load_whatsapp_settings():
    try:
        with open(WHATSAPP_SETTINGS_FILE, "r", encoding="utf-8") as fh:
            value = json.load(fh)
            return value if isinstance(value, dict) else {}
    except Exception:
        return {}

def _save_whatsapp_settings(data):
    tmp = WHATSAPP_SETTINGS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, WHATSAPP_SETTINGS_FILE)

def _test_ai_provider(provider: str, model: str, api_key: str, base_url: str):
    spec = AI_PROVIDERS[provider]
    kind = spec["kind"]
    if not api_key.strip() or not model.strip():
        return False, "أدخل API Key واسم النموذج أولاً."
    try:
        if kind == "gemini":
            url = f"{base_url.rstrip('/')}/models/{model}:generateContent?key={api_key}"
            response = requests.post(url, json={"contents":[{"parts":[{"text":"Reply with exactly: MITS API OK"}]}],
                                                "generationConfig":{"maxOutputTokens":24}}, timeout=25)
        elif kind == "anthropic":
            url = f"{base_url.rstrip('/')}/messages"
            headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
            response = requests.post(url, headers=headers, json={"model":model,"max_tokens":24,
                "messages":[{"role":"user","content":"Reply with exactly: MITS API OK"}]}, timeout=25)
        else:
            url = f"{base_url.rstrip('/')}/chat/completions"
            headers = {"Authorization":f"Bearer {api_key}","Content-Type":"application/json"}
            response = requests.post(url, headers=headers, json={"model":model,"messages":[
                {"role":"user","content":"Reply with exactly: MITS API OK"}],"max_tokens":24}, timeout=25)
        if response.status_code == 200:
            return True, "نجح الاتصال بالمزود واستجاب النموذج."
        try:
            detail = response.json()
        except Exception:
            detail = response.text[:500]
        return False, f"HTTP {response.status_code}: {str(detail)[:700]}"
    except Exception as exc:
        return False, f"فشل الاتصال: {exc}"

def _call_configured_ai(provider: str, model: str, api_key: str, base_url: str, prompt: str):
    kind = AI_PROVIDERS.get(provider, {}).get("kind", "openai")
    if kind == "gemini":
        url = f"{base_url.rstrip('/')}/models/{model}:generateContent?key={api_key}"
        response = requests.post(url, json={"contents":[{"parts":[{"text":prompt}]}],
            "generationConfig":{"temperature":0.2,"maxOutputTokens":700}}, timeout=40)
        response.raise_for_status()
        body = response.json()
        return body["candidates"][0]["content"]["parts"][0]["text"]
    if kind == "anthropic":
        url = f"{base_url.rstrip('/')}/messages"
        headers = {"x-api-key":api_key,"anthropic-version":"2023-06-01","content-type":"application/json"}
        response = requests.post(url, headers=headers, json={"model":model,"max_tokens":700,
            "temperature":0.2,"messages":[{"role":"user","content":prompt}]}, timeout=40)
        response.raise_for_status()
        return response.json()["content"][0]["text"]
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization":f"Bearer {api_key}","Content-Type":"application/json"}
    response = requests.post(url, headers=headers, json={"model":model,"messages":[
        {"role":"system","content":"You are a trading analysis assistant. Return valid JSON only."},
        {"role":"user","content":prompt}],"temperature":0.2,"max_tokens":700}, timeout=40)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


# ===================================================================
# 2B. حاكم تراجع الحساب 50% مع حفظ القمة عبر إعادة التشغيل
# ===================================================================

class AccountDrawdownGuard:
    """Account-wide equity high-water mark. A breach latches the trading halt."""
    def __init__(self, limit: float = 0.50, db_path: str = "mits_memory_v6.db"):
        self.limit = float(limit)
        self.db_path = db_path
        self.login = None
        self.server = None
        self.high_water = 0.0
        self.tripped = False
        self.reason = ""

    def initialize(self, account_info):
        self.login = int(getattr(account_info, "login", 0) or 0)
        self.server = str(getattr(account_info, "server", "") or "")
        equity = float(getattr(account_info, "equity", 0.0) or 0.0)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS account_risk_guard (
                login INTEGER NOT NULL, server TEXT NOT NULL, high_water REAL NOT NULL,
                tripped INTEGER NOT NULL DEFAULT 0, updated_at TEXT,
                PRIMARY KEY(login, server))""")
            row = conn.execute("SELECT high_water, tripped FROM account_risk_guard WHERE login=? AND server=?",
                               (self.login, self.server)).fetchone()
            if row:
                self.high_water = max(float(row[0]), equity)
                self.tripped = bool(row[1])
            else:
                self.high_water = equity
                self.tripped = False
            self._persist(conn)

    def _persist(self, conn=None):
        if self.login is None:
            return
        own = conn is None
        if own:
            conn = sqlite3.connect(self.db_path)
        conn.execute("""INSERT INTO account_risk_guard(login,server,high_water,tripped,updated_at)
            VALUES(?,?,?,?,?) ON CONFLICT(login,server) DO UPDATE SET
            high_water=excluded.high_water,tripped=excluded.tripped,updated_at=excluded.updated_at""",
            (self.login, self.server, self.high_water, int(self.tripped), datetime.now().isoformat()))
        if own:
            conn.commit()
            conn.close()

    def reset(self, equity: float):
        """Explicit operator reset after review; resets high-water mark to current equity."""
        if self.login is None:
            raise RuntimeError("Risk guard is not initialized for a connected account.")
        self.high_water = float(equity)
        self.tripped = False
        self.reason = ""
        self._persist()

    def update(self, equity: float):
        if self.login is None:
            return {"tripped": False, "drawdown": 0.0, "high_water": 0.0}
        equity = float(equity)
        if equity > self.high_water:
            self.high_water = equity
            self._persist()
        drawdown = max(0.0, (self.high_water - equity) / self.high_water) if self.high_water > 0 else 0.0
        if drawdown >= self.limit and not self.tripped:
            self.tripped = True
            self.reason = f"تراجع Equity بلغ {drawdown:.2%} من أعلى قيمة مسجلة"
            self._persist()
        return {"tripped": self.tripped, "drawdown": drawdown, "high_water": self.high_water}

# ===================================================================
# 3. نظام التسجيل
# ===================================================================

def setup_logger():
    if not os.path.exists('logs'):
        os.makedirs('logs')

    log_file = f'logs/mits_v6_{datetime.now().strftime("%Y%m%d")}.log'
    logger = logging.getLogger('MITS_V6')
    logger.setLevel(logging.INFO)

    if logger.handlers:
        logger.handlers.clear()

    fh = logging.FileHandler(log_file, encoding='utf-8')
    fh.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
    logger.addHandler(fh)

    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
    logger.addHandler(ch)

    return logger

logger = setup_logger()

# ===================================================================
# 3A. WhatsApp Cloud API — outbound notification channel
# ===================================================================

whatsapp = WhatsAppCloudNotifier()
_whatsapp_saved = _load_whatsapp_settings()
try:
    whatsapp.configure(
        access_token=_secure_get_secret("whatsapp:access_token"),
        phone_number_id=str(_whatsapp_saved.get("phone_number_id", "")),
        recipient=str(_whatsapp_saved.get("recipient", "")),
        api_version=str(_whatsapp_saved.get("api_version", WhatsAppCloudNotifier.DEFAULT_API_VERSION)),
        template_name=str(_whatsapp_saved.get("template_name", WhatsAppCloudNotifier.DEFAULT_TEMPLATE_NAME)),
        language_code=str(_whatsapp_saved.get("language_code", WhatsAppCloudNotifier.DEFAULT_LANGUAGE_CODE)),
        mirror_notifications=bool(_whatsapp_saved.get("mirror_notifications", False)),
    )
except Exception as _whatsapp_config_error:
    logger.warning("WhatsApp settings are not ready: %s", _whatsapp_config_error)

# ===================================================================
# 4. نظام إشعارات Telegram وWhatsApp المتكامل
# ===================================================================

class TelegramNotifier:
    def __init__(self):
        self.token = TELEGRAM_BOT_TOKEN
        self.chat_id = TELEGRAM_CHAT_ID
        self.enabled = TELEGRAM_ENABLED and self.token and self.chat_id
        if self.enabled:
            logger.info("✅ Telegram Notifier Enabled")
        else:
            logger.warning("⚠️ Telegram Notifier Disabled")

    def _can_notify(self) -> bool:
        return bool(self.enabled or whatsapp.should_mirror())

    @staticmethod
    def _to_whatsapp_text(message: str) -> str:
        text = re.sub(r"</?b>", "*", str(message or ""), flags=re.IGNORECASE)
        text = re.sub(r"<[^>]*>", "", text)
        return text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")

    def send(self, message: str) -> bool:
        sent_any = False
        if self.enabled:
            try:
                url = f"https://api.telegram.org/bot{self.token}/sendMessage"
                payload = {
                    'chat_id': self.chat_id,
                    'text': message,
                    'parse_mode': 'HTML'
                }
                response = requests.post(url, json=payload, timeout=10)
                sent_any = response.status_code == 200
                if not sent_any:
                    logger.warning("Telegram returned HTTP %s", response.status_code)
            except Exception as e:
                logger.error(f"Telegram error: {e.__class__.__name__}")
        if whatsapp.should_mirror():
            queued = whatsapp.enqueue_alert(self._to_whatsapp_text(message))
            sent_any = sent_any or queued
        return sent_any

    def send_decision(self, signal: str, reason: str, confidence: float):
        if not self._can_notify():
            return

        signal_meanings = {
            "BUY": "📈 شراء فوري",
            "SELL": "📉 بيع فوري",
            "WAIT": "⏳ انتظار",
            "CLOSE": "🔒 إغلاق الصفقة",
            "SCALE_IN": "📊 تعزيز الصفقة"
        }

        message = f"""
🤖 <b>قرار الذكاء الاصطناعي v6.0</b>

🎯 القرار: {signal} ({signal_meanings.get(signal, 'غير معروف')})
📊 الثقة: {confidence:.1%}
📝 التبرير:
{reason}

🛡️ وقف الخسارة: {STOP_LOSS_POINTS} نقطة
🚀 Trailing: {TRAILING_START_POINTS} نقطة

⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #Decision #v6
"""
        self.send(message)

    def send_position_update(self, status: Dict, analysis: Dict, trend: Dict):
        if not self._can_notify():
            return

        ticket = status.get('ticket', 'N/A')
        pos_type = status.get('type', 'UNKNOWN').upper()
        lot = status.get('lot', 0)
        points = status.get('points', 0)
        profit_percent = status.get('profit_percent', 0)

        breakeven = "✅ مؤمنة" if status.get('breakeven', False) else "⏳ غير مؤمنة"
        trailing = "✅ مفعل" if status.get('trailing', False) else "⏳ غير مفعل"

        overall_trend = trend.get('overall_trend', 'محايد')
        confidence = analysis.get('confidence', 0)
        signal = analysis.get('signal', 'WAIT')

        emoji = "📈" if pos_type == "BUY" else "📉" if pos_type == "SELL" else "📊"

        message = f"""
{emoji} <b>تقرير الصفقة #{ticket}</b>

📊 الحالة: {pos_type} | {lot:.2f} لوت
💰 الربح: {points:.0f} نقطة ({profit_percent:.2f}%)
🛡️ الحماية: {breakeven}
🚀 Trailing: {trailing}

📈 الاتجاه العام: {overall_trend}
📊 ثقة AI: {confidence:.0%}
💡 التوصية: {signal}

⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #PositionUpdate #v6
"""
        self.send(message)

    def send_breakeven_alert(self, ticket: int, entry: float, points: float):
        if not self._can_notify():
            return

        message = f"""
🔒 <b>تم تأمين الصفقة!</b>

✅ الصفقة #{ticket}
📈 تم نقل الستوب إلى نقطة الدخول: {entry:.2f}
💰 الربح المحقق: {points:.0f} نقطة

🛡️ الخسارة الآن محدودة إلى 0%
⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #Breakeven #v6
"""
        self.send(message)

    def send_trailing_alert(self, ticket: int, new_sl: float, points: float):
        if not self._can_notify():
            return

        message = f"""
🚀 <b>تفعيل Trailing Stop!</b>

📈 الصفقة #{ticket}
💰 الربح: {points:.0f} نقطة
🛑 الستوب الجديد: {new_sl:.2f}

📈 الاستمرار في جني الأرباح مع تقدم السعر
⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #Trailing #v6
"""
        self.send(message)

    def send_drawdown_exit(self, ticket: int, drawdown_percent: float, points: float):
        if not self._can_notify():
            return

        message = f"""
⚠️ <b>خروج بسبب التراجع!</b>

📉 الصفقة #{ticket}
📊 التراجع: {drawdown_percent:.1%} من القمة
💰 الربح المحقق: {points:.0f} نقطة

🔴 تم الإغلاق التلقائي لحماية الحساب
⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #DrawdownExit #v6
"""
        self.send(message)

    def send_trade_opened(self, signal: str, lot: float, price: float, ticket: int, trend: str):
        if not self._can_notify():
            return

        emoji = "📈" if signal.upper() == 'BUY' else "📉"
        message = f"""
{emoji} <b>صفقة جديدة مفتوحة v6.0</b>

🔄 الإشارة: {signal}
📈 حجم اللوت: {lot:.2f}
💰 سعر الدخول: {price:.2f}
🎫 رقم الصفقة: {ticket}
📈 الاتجاه العام: {trend}

🛡️ وقف الخسارة: {STOP_LOSS_POINTS} نقطة
🚀 Trailing: {TRAILING_START_POINTS} نقطة

⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #TradeOpened #v6
"""
        self.send(message)

    def send_trade_closed(self, ticket: int, points: float, percent: float, profit: float, reason: str = ""):
        if not self._can_notify():
            return

        emoji = "✅" if profit > 0 else "❌"
        status = "رابحة" if profit > 0 else "خاسرة"

        message = f"""
{emoji} <b>صفقة مغلقة v6.0</b>

🎫 الصفقة #{ticket}
📊 النتيجة: {status}
💰 الربح/الخسارة: {points:.0f} نقطة
📊 نسبة الربح: {percent:.2f}%
💵 المبلغ: ${profit:.2f}
📝 السبب: {reason if reason else 'ضرب الستوب'}

⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #TradeClosed #v6
"""
        self.send(message)

    def send_startup(self, account_type: str, balance: float):
        if not self._can_notify():
            return

        message = f"""
🚀 <b>نظام مروان الذكي v6.0</b>

✅ تم بدء تشغيل النظام
💰 الرصيد: ${balance:.2f}
📊 نوع الحساب: {account_type}
📈 الذكاء الاصطناعي: OpenAI GPT-4o-mini
🧠 نظام التعلم: مفعل (تحليل الأنماط)

🛡️ <b>إعدادات الحماية المحسنة:</b>
• وقف الخسارة: {STOP_LOSS_POINTS} نقطة
• Trailing Stop: {TRAILING_START_POINTS} نقطة
• حد التراجع الأقصى: {MAX_DRAWDOWN_PERCENT:.0%}
• التعزيز: {SCALE_TRIGGER_POINTS} نقطة - نصف لوت

⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #Startup #v6
"""
        self.send(message)

    def send_error(self, error: str):
        if not self._can_notify():
            return

        message = f"""
⚠️ <b>خطأ في النظام v6.0</b>

{error}
⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}

#MITS #Error #v6
"""
        self.send(message)

telegram = TelegramNotifier()
telegram.token = _secure_get_secret("telegram:bot_token") or telegram.token
telegram.chat_id = _secure_get_secret("telegram:chat_id") or telegram.chat_id
telegram.enabled = bool(telegram.token and telegram.chat_id and (TELEGRAM_ENABLED or _secure_get_secret("telegram:bot_token")))

# ===================================================================
# 5. الاتصال بـ MT5
# ===================================================================

class MT5Connector:
    def __init__(self):
        self.connected = False
        self.symbol = MT5_SYMBOL
        self.market_open = False
        self.account_type = "غير معروف"
        self.magic = 123456

    def connect(self) -> bool:
        try:
            if not mt5.initialize():
                logger.error("فشل تهيئة MT5")
                return False

            # V8 Alpha is intentionally restricted to DEMO terminals. This also
            # prevents legacy recovery/position-management paths from touching REAL accounts.
            account_info = mt5.account_info()
            if account_info is None or not is_demo_account(
                getattr(account_info, "trade_mode", None),
                getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", None),
            ):
                logger.critical("MITS V8 Alpha رفض الاتصال: يسمح هذا الإصدار بحسابات DEMO فقط؛ استخدم V7.3 وفق إجراءاتك الحالية للحساب الحقيقي.")
                try:
                    mt5.shutdown()
                except Exception:
                    pass
                self.connected = False
                return False

            # Resolve broker-specific suffixes (.m, .pro, .ecn, etc.) without guessing.
            requested = self.symbol
            candidates = [requested]
            root = requested.split(".", 1)[0]
            candidates.extend([root, root + ".m", root + ".pro", root + ".ecn"])
            available = mt5.symbols_get()
            available_names = {item.name.lower(): item.name for item in (available or [])}
            resolved = next((available_names[c.lower()] for c in candidates if c.lower() in available_names), None)
            if resolved is None:
                logger.error(f"الرمز {requested} غير موجود. تحقق من اسم الرمز لدى الوسيط.")
                return False
            self.symbol = resolved
            global MT5_SYMBOL
            MT5_SYMBOL = resolved

            if not mt5.symbol_select(self.symbol, True):
                logger.error(f"فشل اختيار الرمز {self.symbol}")
                return False

            self.connected = True
            self.account_type = self._get_account_type()

            logger.info(f"✅ تم الاتصال بـ MT5 - {self.symbol}")
            logger.info(f"📊 نوع الحساب: {self.account_type}")

            balance = self.get_balance()
            telegram.send_startup(self.account_type, balance)

            return True

        except Exception as e:
            logger.error(f"خطأ في الاتصال: {e}")
            self.connected = False
            return False

    def _get_account_type(self) -> str:
        """Detect account mode from authoritative MT5 account_info.trade_mode."""
        try:
            info = mt5.account_info()
            if info is None:
                return "غير معروف"
            mode = getattr(info, "trade_mode", None)
            real_mode = getattr(mt5, "ACCOUNT_TRADE_MODE_REAL", 2)
            demo_mode = getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", 0)
            contest_mode = getattr(mt5, "ACCOUNT_TRADE_MODE_CONTEST", 1)
            if mode == real_mode:
                return "حقيقي"
            if mode == demo_mode:
                return "تجريبي"
            if mode == contest_mode:
                return "مسابقة"
            return "غير معروف"
        except Exception as exc:
            logger.error(f"تعذر تحديد نوع الحساب: {exc}")
            return "غير معروف"

    def ensure_connected(self) -> bool:
        if self.connected:
            try:
                info = mt5.account_info()
                if info is not None:
                    return True
                logger.warning("⚠️ فقدان الاتصال بـ MT5، إعادة محاولة...")
                self.connected = False
            except Exception:
                self.connected = False
        return self.connect()

    def check_market_status(self) -> bool:
        if not self.ensure_connected():
            return False

        try:
            rates = mt5.copy_rates_from_pos(self.symbol, mt5.TIMEFRAME_M1, 0, 1)
            if rates is None or len(rates) == 0:
                self.market_open = False
                return False

            last_time = datetime.fromtimestamp(rates[0][0])
            time_diff = (datetime.now() - last_time).total_seconds()
            self.market_open = time_diff < 600
            return self.market_open

        except Exception as e:
            logger.error(f"خطأ في التحقق من حالة السوق: {e}")
            self.market_open = False
            return False

    def get_market_status_text(self) -> str:
        self.check_market_status()
        return "🟢 مفتوح" if self.market_open else "🔴 مغلق"

    def get_balance(self) -> float:
        if not self.ensure_connected():
            return 0.0
        info = mt5.account_info()
        return info.balance if info else 0.0

    def get_open_positions(self, magic: int = None) -> List[Dict]:
        if not self.ensure_connected():
            return []

        try:
            positions = mt5.positions_get(symbol=self.symbol)
            if positions is None or len(positions) == 0:
                return []

            if magic is None:
                magic = self.magic

            positions = [pos for pos in positions if pos.magic == magic]
            if not positions:
                return []

            symbol_info = mt5.symbol_info(self.symbol)
            point = symbol_info.point if symbol_info else 0.01

            result = []
            for pos in positions:
                if pos.type == mt5.ORDER_TYPE_BUY:
                    points = (pos.price_current - pos.price_open) / point
                else:
                    points = (pos.price_open - pos.price_current) / point

                percent = (points * point) / pos.price_open * 100 if pos.price_open else 0.0

                result.append({
                    'ticket': pos.ticket,
                    'type': 'BUY' if pos.type == mt5.ORDER_TYPE_BUY else 'SELL',
                    'volume': pos.volume,
                    'price_open': pos.price_open,
                    'price_current': pos.price_current,
                    'sl': pos.sl,
                    'tp': pos.tp,
                    'profit': pos.profit,
                    'profit_points': points,
                    'profit_percent': percent,
                    'time': datetime.fromtimestamp(pos.time)
                })

            return result

        except Exception as e:
            logger.error(f"خطأ في جلب الصفقات المفتوحة: {e}")
            return []

    def get_position_summary(self) -> Dict:
        positions = self.get_open_positions()
        if not positions:
            return {
                'has_positions': False,
                'count': 0,
                'total_profit': 0,
                'total_points': 0,
                'positions': []
            }

        total_profit = sum(p['profit'] for p in positions)
        total_points = sum(p['profit_points'] for p in positions)

        return {
            'has_positions': True,
            'count': len(positions),
            'total_profit': total_profit,
            'total_points': total_points,
            'positions': positions
        }

    def get_autotrading_status(self) -> bool:
        if not self.ensure_connected():
            return False
        info = mt5.account_info()
        return info.trade_allowed if info else False

# ===================================================================
# 6. سحب البيانات
# ===================================================================

class DataFetcher:
    TIMEFRAMES = {
        'M5': mt5.TIMEFRAME_M5,
        'M15': mt5.TIMEFRAME_M15,
        'H1': mt5.TIMEFRAME_H1,
        'H4': mt5.TIMEFRAME_H4,
        'D1': mt5.TIMEFRAME_D1,
        'W1': mt5.TIMEFRAME_W1
    }

    def __init__(self):
        self.symbol = MT5_SYMBOL
        self.data_count = 0
        self.last_fetch = None

    def fetch_all(self, bars: int = 200) -> Dict[str, pd.DataFrame]:
        data = {}
        for name, tf in self.TIMEFRAMES.items():
            try:
                rates = mt5.copy_rates_from_pos(self.symbol, tf, 0, bars)
                if rates is not None and len(rates) > 0:
                    df = pd.DataFrame(rates)
                    df['time'] = pd.to_datetime(df['time'], unit='s')
                    data[name] = df
                else:
                    data[name] = pd.DataFrame()
            except Exception as e:
                logger.error(f"خطأ في سحب {name}: {e}")
                data[name] = pd.DataFrame()
        self.data_count += 1
        self.last_fetch = datetime.now()
        return data

    def get_summary(self) -> Dict:
        data = self.fetch_all()
        summary = {}
        for name, df in data.items():
            if not df.empty:
                summary[name] = {
                    'close': df['close'].iloc[-1],
                    'high': df['high'].max(),
                    'low': df['low'].min(),
                    'open': df['open'].iloc[-1],
                    'volume': df['tick_volume'].iloc[-1] if 'tick_volume' in df.columns else 0,
                    'dataframe': df
                }
        return summary

# ===================================================================
# 7. تحليل الاتجاه العام (48 شمعة)
# ===================================================================

class TrendAnalyzer:
    def __init__(self):
        self.trend_data = {
            'D1': {'dataframe': None, 'trend': 'محايد', 'strength': 0},
            'H4': {'dataframe': None, 'trend': 'محايد', 'strength': 0},
            'H1': {'dataframe': None, 'trend': 'محايد', 'strength': 0},
            'M15': {'dataframe': None, 'trend': 'محايد', 'strength': 0},
        }
        self.last_update = None
        self.symbol = MT5_SYMBOL

    def fetch_trend_data(self):
        try:
            timeframes = {
                'D1': mt5.TIMEFRAME_D1,
                'H4': mt5.TIMEFRAME_H4,
                'H1': mt5.TIMEFRAME_H1,
                'M15': mt5.TIMEFRAME_M15,
            }

            for name, tf in timeframes.items():
                rates = mt5.copy_rates_from_pos(self.symbol, tf, 0, 48)
                if rates is not None and len(rates) > 0:
                    df = pd.DataFrame(rates)
                    df['time'] = pd.to_datetime(df['time'], unit='s')
                    self.trend_data[name]['dataframe'] = df
                    self.trend_data[name]['trend'] = self._calculate_trend(df)
                    self.trend_data[name]['strength'] = self._calculate_strength(df)

            self.last_update = datetime.now()
            logger.info(f"📊 تم تحديث بيانات الاتجاه: {len(self.trend_data)} أطر")

        except Exception as e:
            logger.error(f"خطأ في سحب بيانات الاتجاه: {e}")

    def _calculate_trend(self, df: pd.DataFrame) -> str:
        if df is None or len(df) < 20:
            return 'محايد'

        try:
            sma_20 = df['close'].rolling(20).mean()
            sma_50 = df['close'].rolling(50).mean()

            if len(sma_20) < 50:
                return 'محايد'

            last_close = df['close'].iloc[-1]
            last_sma_20 = sma_20.iloc[-1]
            last_sma_50 = sma_50.iloc[-1]

            if pd.isna(last_sma_20) or pd.isna(last_sma_50):
                return 'محايد'

            if last_close > last_sma_20 > last_sma_50:
                return 'صاعد قوي'
            elif last_close > last_sma_20:
                return 'صاعد'
            elif last_close < last_sma_20 < last_sma_50:
                return 'هابط قوي'
            elif last_close < last_sma_20:
                return 'هابط'
            else:
                return 'محايد'

        except Exception as e:
            logger.error(f"خطأ في حساب الاتجاه: {e}")
            return 'محايد'

    def _calculate_strength(self, df: pd.DataFrame) -> float:
        if df is None or len(df) < 30:
            return 0.0

        try:
            x = np.array(range(len(df)))
            y = df['close'].values
            correlation = np.corrcoef(x, y)[0, 1] if len(x) > 1 else 0

            if pd.isna(correlation):
                return 0.0

            return abs(correlation)

        except Exception as e:
            logger.error(f"خطأ في حساب قوة الاتجاه: {e}")
            return 0.0

    def get_overall_trend(self) -> Dict:
        try:
            trends = []
            for tf in ['D1', 'H4', 'H1', 'M15']:
                data = self.trend_data.get(tf, {})
                trends.append({
                    'timeframe': tf,
                    'trend': data.get('trend', 'محايد'),
                    'strength': data.get('strength', 0)
                })

            bullish = [t for t in trends if t['trend'] in ['صاعد', 'صاعد قوي']]
            bearish = [t for t in trends if t['trend'] in ['هابط', 'هابط قوي']]

            bullish_count = len(bullish)
            bearish_count = len(bearish)

            if bullish_count >= 3:
                overall = 'صاعد قوي'
                confidence_boost = 0.30
            elif bullish_count >= 2:
                overall = 'صاعد'
                confidence_boost = 0.15
            elif bearish_count >= 3:
                overall = 'هابط قوي'
                confidence_boost = 0.30
            elif bearish_count >= 2:
                overall = 'هابط'
                confidence_boost = 0.15
            else:
                overall = 'محايد'
                confidence_boost = 0.0

            avg_strength = sum(t['strength'] for t in trends) / len(trends) if trends else 0

            return {
                'overall_trend': overall,
                'confidence_boost': confidence_boost,
                'avg_strength': avg_strength,
                'details': trends,
                'bullish_count': bullish_count,
                'bearish_count': bearish_count,
                'is_bullish': bullish_count > bearish_count,
                'is_bearish': bearish_count > bullish_count
            }

        except Exception as e:
            logger.error(f"خطأ في دمج الاتجاهات: {e}")
            return {
                'overall_trend': 'محايد',
                'confidence_boost': 0.0,
                'avg_strength': 0.0,
                'details': [],
                'bullish_count': 0,
                'bearish_count': 0,
                'is_bullish': False,
                'is_bearish': False
            }

# ===================================================================
# 8. الذاكرة العصبية المتقدمة (v6)
# ===================================================================

class MemoryManager:
    def __init__(self):
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(DB_PATH)
        conn.execute('''
            CREATE TABLE IF NOT EXISTS memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                signal TEXT,
                reason TEXT,
                entry_price REAL,
                exit_price REAL,
                profit_points REAL,
                profit_percent REAL,
                status TEXT,
                position_type TEXT,
                position_ticket INTEGER,
                pattern_detected TEXT,
                pattern_strength REAL,
                news_impact TEXT,
                sentiment_score REAL,
                confidence REAL,
                indicators TEXT,
                overall_trend TEXT,
                rsi_at_entry REAL,
                macd_at_entry TEXT,
                liquidity_level TEXT,
                timeframes_agreement INTEGER,
                max_profit_points REAL,
                drawdown_max REAL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # إضافة الأعمدة الجديدة
        columns = ['pattern_strength', 'overall_trend', 'rsi_at_entry', 'macd_at_entry',
                   'liquidity_level', 'timeframes_agreement', 'max_profit_points', 'drawdown_max']
        for col in columns:
            try:
                conn.execute(f"ALTER TABLE memory ADD COLUMN {col}")
            except:
                pass

        conn.commit()
        conn.close()

    def save(self, signal: str, reason: str, entry: float = None, ticket: int = None,
             pattern: str = None, pattern_strength: float = None, news: str = None,
             sentiment: float = None, confidence: float = None, indicators: str = None,
             overall_trend: str = None, rsi_at_entry: float = None,
             macd_at_entry: str = None, liquidity_level: str = None,
             timeframes_agreement: int = None) -> int:

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.execute(
            """INSERT INTO memory
               (timestamp, signal, reason, entry_price, status, position_ticket,
                pattern_detected, pattern_strength, news_impact, sentiment_score,
                confidence, indicators, overall_trend, rsi_at_entry, macd_at_entry,
                liquidity_level, timeframes_agreement)
               VALUES (datetime('now'), ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (signal, reason, entry, ticket, pattern, pattern_strength, news,
             sentiment, confidence, indicators, overall_trend, rsi_at_entry,
             macd_at_entry, liquidity_level, timeframes_agreement)
        )
        conn.commit()
        record_id = cursor.lastrowid
        conn.close()
        return record_id

    def update(self, record_id: int, exit_price: float, points: float, percent: float, status: str,
               max_points: float = None, max_drawdown: float = None):
        conn = sqlite3.connect(DB_PATH)
        if max_points is not None and max_drawdown is not None:
            conn.execute(
                "UPDATE memory SET exit_price = ?, profit_points = ?, profit_percent = ?, status = ?, max_profit_points = ?, drawdown_max = ? WHERE id = ?",
                (exit_price, points, percent, status, max_points, max_drawdown, record_id)
            )
        else:
            conn.execute(
                "UPDATE memory SET exit_price = ?, profit_points = ?, profit_percent = ?, status = ? WHERE id = ?",
                (exit_price, points, percent, status, record_id)
            )
        conn.commit()
        conn.close()

    def analyze_patterns(self) -> Dict:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.execute("""
            SELECT
                pattern_detected,
                COUNT(*) as total,
                SUM(CASE WHEN status = 'WIN' THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN status = 'LOSS' THEN 1 ELSE 0 END) as losses,
                AVG(profit_points) as avg_profit,
                AVG(confidence) as avg_confidence,
                AVG(pattern_strength) as avg_strength,
                AVG(max_profit_points) as avg_max_profit
            FROM memory
            WHERE pattern_detected IS NOT NULL AND pattern_detected != ''
            GROUP BY pattern_detected
            HAVING COUNT(*) >= 2
        """)

        results = {}
        for row in cursor.fetchall():
            pattern, total, wins, losses, avg_profit, avg_confidence, avg_strength, avg_max_profit = row
            total = total or 0
            wins = wins or 0
            losses = losses or 0
            success_rate = wins / total if total > 0 else 0

            results[pattern] = {
                'total': total,
                'wins': wins,
                'losses': losses,
                'success_rate': success_rate,
                'avg_profit': avg_profit or 0,
                'avg_confidence': avg_confidence or 0,
                'avg_strength': avg_strength or 0,
                'avg_max_profit': avg_max_profit or 0,
                'status': 'ممتاز' if success_rate >= 0.7 else 'جيد' if success_rate >= 0.5 else 'ضعيف'
            }

        conn.close()
        return results

    def get_successful(self, limit: int = 10) -> str:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.execute(
            "SELECT signal, reason, profit_points, pattern_detected, confidence, overall_trend FROM memory WHERE status = 'WIN' ORDER BY id DESC LIMIT ?",
            (limit,)
        )
        rows = cursor.fetchall()
        conn.close()
        if not rows:
            return "لا توجد أنماط سابقة"
        result = []
        for i, row in enumerate(rows, 1):
            pattern_info = f" (النمط: {row[3]})" if row[3] else ""
            confidence_info = f" (ثقة: {row[4]*100:.0f}%)" if row[4] else ""
            trend_info = f" (الاتجاه: {row[5]})" if row[5] else ""
            result.append(f"#{i}: {row[0]} - {row[1]} ({row[2]:.0f} points){pattern_info}{confidence_info}{trend_info}")
        return "\n".join(result)

# ===================================================================
# 9. التحليل الفني الأساسي
# ===================================================================

class TechnicalAnalyzer:
    def __init__(self):
        self.last_analysis = None

    def analyze(self, summary: Dict) -> Dict:
        result = {
            'patterns': [],
            'peaks': [],
            'valleys': [],
            'overbought': False,
            'oversold': False,
            'support_levels': [],
            'resistance_levels': [],
            'trend': 'محايد',
            'liquidity_zones': [],
            'retest_opportunity': False,
            'entry_signal': 'WAIT'
        }

        for tf, data in summary.items():
            if 'dataframe' not in data:
                continue

            df = data['dataframe']
            if df.empty or len(df) < 20:
                continue

            peaks = self._find_peaks(df)
            valleys = self._find_valleys(df)

            if peaks:
                result['peaks'].extend([{'price': p, 'timeframe': tf} for p in peaks[-5:]])
            if valleys:
                result['valleys'].extend([{'price': v, 'timeframe': tf} for v in valleys[-5:]])

            patterns = self._find_patterns(df)
            if patterns:
                result['patterns'].extend(patterns)

            rsi = self._calculate_rsi(df, 14)
            if rsi:
                if rsi > OVERBOUGHT_THRESHOLD:
                    result['overbought'] = True
                    result['entry_signal'] = 'SELL'
                elif rsi < OVERSOLD_THRESHOLD:
                    result['oversold'] = True
                    result['entry_signal'] = 'BUY'

            supports, resistances = self._find_support_resistance(df)
            result['support_levels'].extend(supports[-3:])
            result['resistance_levels'].extend(resistances[-3:])

            trend = self._determine_trend(df)
            if trend:
                result['trend'] = trend

            liquidity = self._find_liquidity_zones(df)
            if liquidity:
                result['liquidity_zones'].extend(liquidity)

            if self._check_retest_opportunity(df):
                result['retest_opportunity'] = True

        result['peaks'] = sorted(set([p['price'] for p in result['peaks']]), reverse=True)[:5]
        result['valleys'] = sorted(set([v['price'] for v in result['valleys']]))[:5]
        result['support_levels'] = sorted(set(result['support_levels']))[:3]
        result['resistance_levels'] = sorted(set(result['resistance_levels']), reverse=True)[:3]

        self.last_analysis = result
        return result

    def _find_peaks(self, df: pd.DataFrame) -> List[float]:
        peaks = []
        high = df['high'].values
        for i in range(2, len(high) - 2):
            if high[i] > high[i-1] and high[i] > high[i-2] and \
               high[i] > high[i+1] and high[i] > high[i+2]:
                peaks.append(high[i])
        return peaks

    def _find_valleys(self, df: pd.DataFrame) -> List[float]:
        valleys = []
        low = df['low'].values
        for i in range(2, len(low) - 2):
            if low[i] < low[i-1] and low[i] < low[i-2] and \
               low[i] < low[i+1] and low[i] < low[i+2]:
                valleys.append(low[i])
        return valleys

    def _find_patterns(self, df: pd.DataFrame) -> List[Dict]:
        patterns = []
        if len(df) < 5:
            return patterns

        close = df['close'].values
        open_ = df['open'].values
        high = df['high'].values
        low = df['low'].values

        last_5 = df.tail(5)

        if len(last_5) >= 1:
            c = close[-1]
            o = open_[-1]
            h = high[-1]
            l = low[-1]
            body = abs(c - o)
            lower_shadow = min(o, c) - l
            upper_shadow = h - max(o, c)

            if lower_shadow > 2 * body and upper_shadow < 0.3 * body:
                patterns.append({'type': 'Hammer', 'direction': 'BUY', 'strength': 0.7})

            if upper_shadow > 2 * body and lower_shadow < 0.3 * body:
                patterns.append({'type': 'Shooting Star', 'direction': 'SELL', 'strength': 0.7})

            if len(last_5) >= 2:
                if close[-1] > open_[-1] and close[-2] < open_[-2]:
                    if close[-1] > open_[-2] and open_[-1] < close[-2]:
                        patterns.append({'type': 'Bullish Engulfing', 'direction': 'BUY', 'strength': 0.8})

            if len(last_5) >= 2:
                if close[-1] < open_[-1] and close[-2] > open_[-2]:
                    if close[-1] < open_[-2] and open_[-1] > close[-2]:
                        patterns.append({'type': 'Bearish Engulfing', 'direction': 'SELL', 'strength': 0.8})

            if body < 0.1 * (h - l):
                patterns.append({'type': 'Doji', 'direction': 'NEUTRAL', 'strength': 0.5})

        return patterns

    def _calculate_rsi(self, df: pd.DataFrame, period: int = 14) -> Optional[float]:
        if len(df) < period + 1:
            return None

        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

        if loss.iloc[-1] == 0:
            return 100.0

        rs = gain.iloc[-1] / loss.iloc[-1]
        rsi = 100 - (100 / (1 + rs))

        return rsi

    def _find_support_resistance(self, df: pd.DataFrame) -> Tuple[List[float], List[float]]:
        supports = []
        resistances = []

        if len(df) < 20:
            return supports, resistances

        peaks = self._find_peaks(df)
        valleys = self._find_valleys(df)

        if peaks:
            resistances.extend(peaks)
        if valleys:
            supports.extend(valleys)

        pivot = (df['high'].iloc[-1] + df['low'].iloc[-1] + df['close'].iloc[-1]) / 3
        supports.append(pivot - (df['high'].iloc[-1] - df['low'].iloc[-1]) * 0.5)
        resistances.append(pivot + (df['high'].iloc[-1] - df['low'].iloc[-1]) * 0.5)

        return supports, resistances

    def _determine_trend(self, df: pd.DataFrame) -> str:
        if len(df) < 20:
            return "محايد"

        sma_20 = df['close'].rolling(window=20).mean()
        sma_50 = df['close'].rolling(window=50).mean()

        if len(sma_20) < 50:
            return "محايد"

        last_close = df['close'].iloc[-1]
        last_sma_20 = sma_20.iloc[-1]
        last_sma_50 = sma_50.iloc[-1]

        if last_close > last_sma_20 > last_sma_50:
            return "صاعد قوي"
        elif last_close > last_sma_20:
            return "صاعد"
        elif last_close < last_sma_20 < last_sma_50:
            return "هابط قوي"
        elif last_close < last_sma_20:
            return "هابط"
        else:
            return "محايد"

    def _find_liquidity_zones(self, df: pd.DataFrame) -> List[Dict]:
        zones = []
        if len(df) < 30:
            return zones

        volume = df['tick_volume'].values
        price = df['close'].values

        for i in range(20, len(volume)):
            if volume[i] > 1.5 * volume[i-1]:
                zones.append({
                    'price': price[i],
                    'volume': volume[i],
                    'type': 'high_volume'
                })

        return zones[-3:]

    def _check_retest_opportunity(self, df: pd.DataFrame) -> bool:
        if len(df) < 30:
            return False

        peak = df['high'].max()
        valley = df['low'].min()
        current = df['close'].iloc[-1]

        if current > peak * 0.998:
            return True

        if current < valley * 1.002:
            return True

        return False

# ===================================================================
# 10. التحليل الفني المتقدم
# ===================================================================

class AdvancedTechnicalAnalyzer:
    def __init__(self):
        self.last_analysis = {}

    def analyze(self, df: pd.DataFrame, timeframe: str = "M5") -> Dict:
        if df.empty or len(df) < 50:
            return {}

        result = {
            'timeframe': timeframe,
            'price': df['close'].iloc[-1],
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

        result['moving_averages'] = {
            'sma_10': df['close'].rolling(10).mean().iloc[-1],
            'sma_20': df['close'].rolling(20).mean().iloc[-1],
            'sma_50': df['close'].rolling(50).mean().iloc[-1],
            'sma_200': df['close'].rolling(200).mean().iloc[-1],
            'ema_12': df['close'].ewm(span=12, adjust=False).mean().iloc[-1],
            'ema_26': df['close'].ewm(span=26, adjust=False).mean().iloc[-1],
        }

        exp1 = df['close'].ewm(span=12, adjust=False).mean()
        exp2 = df['close'].ewm(span=26, adjust=False).mean()
        macd_line = exp1 - exp2
        signal_line = macd_line.ewm(span=9, adjust=False).mean()

        result['macd'] = {
            'macd': macd_line.iloc[-1] if not pd.isna(macd_line.iloc[-1]) else 0,
            'signal': signal_line.iloc[-1] if not pd.isna(signal_line.iloc[-1]) else 0,
            'histogram': (macd_line - signal_line).iloc[-1] if not pd.isna((macd_line - signal_line).iloc[-1]) else 0,
            'crossover': 'صاعد' if macd_line.iloc[-1] > signal_line.iloc[-1] else 'هابط'
        }

        sma_20 = df['close'].rolling(20).mean()
        std_20 = df['close'].rolling(20).std()
        upper_band = sma_20 + 2 * std_20
        lower_band = sma_20 - 2 * std_20

        result['bollinger'] = {
            'upper': upper_band.iloc[-1] if not pd.isna(upper_band.iloc[-1]) else 0,
            'middle': sma_20.iloc[-1] if not pd.isna(sma_20.iloc[-1]) else 0,
            'lower': lower_band.iloc[-1] if not pd.isna(lower_band.iloc[-1]) else 0,
            'position': 'مرتفع' if df['close'].iloc[-1] > sma_20.iloc[-1] + std_20.iloc[-1] else 'منخفض' if df['close'].iloc[-1] < sma_20.iloc[-1] - std_20.iloc[-1] else 'متوسط'
        }

        high = df['high'].iloc[-1]
        low = df['low'].iloc[-1]
        close = df['close'].iloc[-1]
        pivot = (high + low + close) / 3

        result['pivot_points'] = {
            'pivot': pivot,
            'r1': 2 * pivot - low,
            'r2': pivot + (high - low),
            'r3': 2 * pivot + (high - low),
            's1': 2 * pivot - high,
            's2': pivot - (high - low),
            's3': 2 * pivot - (high - low)
        }

        avg_volume = df['tick_volume'].tail(10).mean()
        last_volume = df['tick_volume'].iloc[-1]

        result['volume'] = {
            'average': avg_volume if not pd.isna(avg_volume) else 0,
            'current': last_volume if not pd.isna(last_volume) else 0,
            'ratio': last_volume / avg_volume if avg_volume > 0 else 1,
            'strength': 'قوي' if last_volume > avg_volume * 1.2 else 'ضعيف' if last_volume < avg_volume * 0.8 else 'متوسط'
        }

        try:
            x = np.array(range(len(df)))
            y = df['close'].values
            correlation = np.corrcoef(x, y)[0, 1] if len(x) > 1 else 0

            result['trend_strength'] = {
                'strength': abs(correlation) if not pd.isna(correlation) else 0,
                'direction': 'صاعد' if correlation > 0 else 'هابط',
                'momentum': 'قوي' if abs(correlation) > 0.7 else 'ضعيف' if abs(correlation) < 0.3 else 'متوسط'
            }
        except:
            result['trend_strength'] = {
                'strength': 0,
                'direction': 'محايد',
                'momentum': 'ضعيف'
            }

        rsi = self._calculate_rsi(df, 14)
        result['rsi'] = {
            'value': rsi if rsi is not None else 50,
            'status': 'تشبع شرائي' if rsi and rsi > OVERBOUGHT_THRESHOLD else 'تشبع بيعي' if rsi and rsi < OVERSOLD_THRESHOLD else 'محايد'
        }

        patterns = self._find_patterns(df)
        result['patterns'] = patterns

        self.last_analysis = result
        return result

    def analyze_all_timeframes(self, summary: Dict) -> Dict:
        results = {}
        for tf, data in summary.items():
            if 'dataframe' in data:
                df = data['dataframe']
                if not df.empty and len(df) >= 50:
                    results[tf] = self.analyze(df, tf)
        self.last_analysis = results
        return results

    def _calculate_rsi(self, df: pd.DataFrame, period: int = 14) -> Optional[float]:
        if len(df) < period + 1:
            return None

        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

        if loss.iloc[-1] == 0:
            return 100.0

        rs = gain.iloc[-1] / loss.iloc[-1]
        rsi = 100 - (100 / (1 + rs))

        return rsi

    def _find_patterns(self, df: pd.DataFrame) -> List[Dict]:
        patterns = []
        if len(df) < 5:
            return patterns

        close = df['close'].values
        open_ = df['open'].values
        high = df['high'].values
        low = df['low'].values

        last_5 = df.tail(5)

        if len(last_5) >= 1:
            c = close[-1]
            o = open_[-1]
            h = high[-1]
            l = low[-1]
            body = abs(c - o)
            lower_shadow = min(o, c) - l
            upper_shadow = h - max(o, c)

            if lower_shadow > 2 * body and upper_shadow < 0.3 * body:
                patterns.append({'type': 'Hammer', 'direction': 'BUY', 'strength': 0.7})

            if upper_shadow > 2 * body and lower_shadow < 0.3 * body:
                patterns.append({'type': 'Shooting Star', 'direction': 'SELL', 'strength': 0.7})

            if len(last_5) >= 2:
                if close[-1] > open_[-1] and close[-2] < open_[-2]:
                    if close[-1] > open_[-2] and open_[-1] < close[-2]:
                        patterns.append({'type': 'Bullish Engulfing', 'direction': 'BUY', 'strength': 0.8})

            if len(last_5) >= 2:
                if close[-1] < open_[-1] and close[-2] > open_[-2]:
                    if close[-1] < open_[-2] and open_[-1] > close[-2]:
                        patterns.append({'type': 'Bearish Engulfing', 'direction': 'SELL', 'strength': 0.8})

            if body < 0.1 * (h - l):
                patterns.append({'type': 'Doji', 'direction': 'NEUTRAL', 'strength': 0.5})

        return patterns

# ===================================================================
# 11. تحليل الأخبار الاقتصادية
# ===================================================================

class NewsAnalyzer:
    def __init__(self):
        self.last_news = []
        self.api_key = OPENAI_API_KEY
        self.url = OPENAI_URL

    def analyze(self) -> Dict:
        try:
            prompt = """
            # تحليل الأخبار الاقتصادية وتأثيرها على الذهب (XAUUSD)

            ## المطلوب:
            لا تفترض أنك تملك اتصالاً بمصدر أخبار مباشر. إذا لم تُرفق بيانات أخبار موثقة، أعد impact=محايد وscore=0.0 وrecommendation=WAIT.

            ## العوامل المهمة:
            1. أسعار الفائدة (Federal Reserve)
            2. التضخم (CPI, PPI)
            3. التوترات الجيوسياسية
            4. قوة الدولار الأمريكي (DXY)
            5. بيانات التوظيف (NFP)

            ## ملاحظات مهمة:
            - كن واقعياً في التقييم
            - تنوع في التقييم بين إيجابي وسلبي ومحايد
            - حدد درجة الثقة بناءً على وضوح البيانات

            أجب بصيغة JSON:
            {
                "impact": "إيجابي/سلبي/محايد",
                "score": 0.0-1.0,
                "factors": ["عامل1", "عامل2"],
                "key_events": ["حدث1", "حدث2"],
                "recommendation": "BUY/SELL/WAIT"
            }
            """

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            data = {
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": "أنت محلل اقتصادي خبير. كن موضوعياً وواقعياً."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.4,
                "max_tokens": 500
            }

            response = requests.post(self.url, headers=headers, json=data, timeout=30)

            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']
                start = content.find('{')
                end = content.rfind('}') + 1
                if start != -1 and end > start:
                    parsed = json.loads(content[start:end])
                    return {
                        'impact': parsed.get('impact', 'محايد'),
                        'score': parsed.get('score', 0.5),
                        'factors': parsed.get('factors', ['لا توجد بيانات كافية']),
                        'key_events': parsed.get('key_events', []),
                        'recommendation': parsed.get('recommendation', 'WAIT')
                    }

            return {
                'impact': 'محايد',
                'score': 0.5,
                'factors': ['لا توجد بيانات كافية'],
                'key_events': [],
                'recommendation': 'WAIT'
            }

        except Exception as e:
            logger.error(f"خطأ في تحليل الأخبار: {e}")
            return {
                'impact': 'محايد',
                'score': 0.5,
                'factors': ['خطأ في التحليل'],
                'key_events': [],
                'recommendation': 'WAIT'
            }

news_analyzer = NewsAnalyzer()

# ===================================================================
# 12. تحليل السيولة
# ===================================================================

class LiquidityAnalyzer:
    def __init__(self):
        self.last_analysis = None

    def analyze(self, summary: Dict) -> Dict:
        result = {
            'liquidity_level': 'متوسطة',
            'interest_rate_impact': 'محايد',
            'risk_appetite': 'معتدل',
            'market_depth': 'متوسطة',
            'recommendation': 'WAIT'
        }

        volumes = []
        for tf, data in summary.items():
            if 'dataframe' in data:
                df = data['dataframe']
                if not df.empty:
                    avg_volume = df['tick_volume'].tail(10).mean()
                    last_volume = df['tick_volume'].iloc[-1]
                    if avg_volume > 0:
                        ratio = last_volume / avg_volume
                        volumes.append(ratio)

        if volumes:
            avg_ratio = sum(volumes) / len(volumes)
            if avg_ratio > 1.3:
                result['liquidity_level'] = 'عالية'
                result['market_depth'] = 'عميقة'
            elif avg_ratio > 0.9:
                result['liquidity_level'] = 'متوسطة'
                result['market_depth'] = 'متوسطة'
            else:
                result['liquidity_level'] = 'منخفضة'
                result['market_depth'] = 'ضحلة'

        self.last_analysis = result
        return result

liquidity_analyzer = LiquidityAnalyzer()

# ===================================================================
# 13. نظام تحليل الأداء المتقدم
# ===================================================================

class PerformanceAnalyzer:
    def __init__(self):
        self.trades_history = []
        self.session_stats = {}

    def add_trade(self, trade_result: Dict):
        """إضافة نتيجة صفقة للتحليل"""
        self.trades_history.append(trade_result)
        self._update_stats()

    def _update_stats(self):
        """تحديث الإحصائيات"""
        if not self.trades_history:
            return

        total_trades = len(self.trades_history)
        winning_trades = len([t for t in self.trades_history if t.get('profit', 0) > 0])
        losing_trades = total_trades - winning_trades

        total_profit = sum([t.get('profit', 0) for t in self.trades_history])
        total_wins = sum([t.get('profit', 0) for t in self.trades_history if t.get('profit', 0) > 0])
        total_losses = abs(sum([t.get('profit', 0) for t in self.trades_history if t.get('profit', 0) <= 0]))

        self.session_stats = {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': winning_trades / total_trades if total_trades > 0 else 0,
            'total_profit': total_profit,
            'profit_factor': total_wins / total_losses if total_losses > 0 else 0,
            'avg_win': total_wins / winning_trades if winning_trades > 0 else 0,
            'avg_loss': total_losses / losing_trades if losing_trades > 0 else 0,
            'best_trade': max([t.get('profit', 0) for t in self.trades_history]) if self.trades_history else 0,
            'worst_trade': min([t.get('profit', 0) for t in self.trades_history]) if self.trades_history else 0
        }

    def get_performance_report(self) -> str:
        """الحصول على تقرير الأداء"""
        if not self.session_stats:
            return "لا توجد بيانات كافية للتحليل"

        stats = self.session_stats
        report = f"""
📊 تقرير الأداء المتقدم
{'=' * 50}
📈 الإحصائيات العامة:
• إجمالي الصفقات: {stats['total_trades']}
• الصفقات الرابحة: {stats['winning_trades']}
• الصفقات الخاسرة: {stats['losing_trades']}
• نسبة الفوز: {stats['win_rate']:.1%}

💰 الأداء المالي:
• إجمالي الربح/الخسارة: ${stats['total_profit']:.2f}
• Profit Factor: {stats['profit_factor']:.2f}
• متوسط الربح: ${stats['avg_win']:.2f}
• متوسط الخسارة: ${stats['avg_loss']:.2f}
• أفضل صفقة: ${stats['best_trade']:.2f}
• أسوأ صفقة: ${stats['worst_trade']:.2f}

{'=' * 50}
"""
        return report

# ===================================================================
# 14. إدارة المخاطر المتقدمة (v6 - مدمج من v5.0)
# ===================================================================

class RiskManagerV6:
    # ✅ إعدادات محسنة من v5.0
    STOP_LOSS_POINTS: int = 1500
    BREAKEVEN_TRIGGER_POINTS: int = 2000
    SCALE_TRIGGER_POINTS: int = 3000
    MAX_SCALING_ORDERS: int = 2
    SCALE_LOT_RATIO: float = 0.5
    SCALE_MIN_CONFIDENCE: float = 0.75

    # ✅ Trailing Stop المحسن
    TRAILING_START_POINTS: int = 3000
    TRAILING_STEP_POINTS: int = 1000
    TRAILING_ACTIVE: bool = True

    # ✅ نظام التراجع
    MAX_DRAWDOWN_PERCENT: float = 0.30

    # ✅ شروط الدخول الصارمة
    RSI_ENTRY_MAX: int = 65
    RSI_ENTRY_MIN: int = 35
    TREND_STRENGTH_MIN: float = 0.5

    # متغيرات التتبع
    _breakeven_applied: Dict[int, bool] = {}
    _trailing_active: Dict[int, bool] = {}
    _last_trailing_price: Dict[int, float] = {}
    _highest_price_tracking: Dict[int, float] = {}
    _lowest_price_tracking: Dict[int, float] = {}
    _max_points_tracking: Dict[int, float] = {}
    _entry_price_tracking: Dict[int, float] = {}

    @staticmethod
    def _get_point() -> float:
        try:
            symbol_info = mt5.symbol_info(MT5_SYMBOL)
            if symbol_info:
                return symbol_info.point
            return 0.01
        except:
            return 0.01

    @staticmethod
    def calculate_lot(balance: float) -> float:
        """
        ✅ حساب اللوت المحسن:
        - 5$ - 99$ → 0.01 (ثابت)
        - 100$+ → 0.01 + كل 50$ → 0.01 إضافي
        - حد أقصى ديناميكي حسب الرصيد
        """
        if balance < 5:
            return 0.0

        if balance < 100:
            return 0.01

        base_lot = 0.01
        extra_lot = ((balance - 100) // 50) * 0.01
        final_lot = base_lot + extra_lot

        # ✅ حد أقصى ديناميكي
        max_lot = min(10.0, balance / 1000)
        final_lot = min(final_lot, max_lot)

        logger.info(f"💰 حساب اللوت المحسن: الرصيد ${balance:.2f} → {final_lot:.2f} لوت")
        return round(final_lot, 2)

    @staticmethod
    def check_breakeven(position) -> bool:
        if isinstance(position, dict):
            sl = position.get('sl', 0)
            entry = position.get('price_open', 0)
            pos_type = str(position.get('type', '')).lower()
        else:
            if not hasattr(position, "sl"): return False
            sl = getattr(position, 'sl', 0)
            entry = getattr(position, 'price_open', 0)
            raw_type = getattr(position, "type", -1)
            pos_type = 'buy' if raw_type == mt5.ORDER_TYPE_BUY else 'sell'

        if sl == 0 or entry == 0:
            return False

        if pos_type == 'buy':
            return sl >= entry
        elif pos_type == 'sell':
            return sl <= entry
        return False

    @classmethod
    def dynamic_stop_loss(cls, entry: float, order_type: str) -> float:
        """وقف خسارة محسن - 1500 نقطة"""
        order_type = str(order_type).lower()
        point = cls._get_point()

        sl_distance = cls.STOP_LOSS_POINTS * point

        if order_type == "buy":
            sl = entry - sl_distance
        else:
            sl = entry + sl_distance

        logger.info(f"🛑 ستوب محسن: {order_type.upper()} | الدخول: {entry:.2f} | الستوب: {sl:.2f} | المسافة: {cls.STOP_LOSS_POINTS} نقطة")
        return round(sl, 2)

    @classmethod
    def should_scale(cls, points: float, confidence: float, count: int,
                     adv_analysis: Dict = None, overall_trend: Dict = None,
                     positions: List = None) -> Tuple[bool, str]:
        """
        ✅ شروط التعزيز الصارمة (من v5.0)
        """
        if not positions:
            return False, "لا توجد صفقات مفتوحة"

        main_position = positions[0] if positions else None
        if not main_position or not cls.check_breakeven(main_position):
            return False, "الصفقة الأصلية غير مؤمنة (Breakeven)"

        if points < cls.SCALE_TRIGGER_POINTS:
            return False, f"الربح {points:.0f} < {cls.SCALE_TRIGGER_POINTS} نقطة"

        if confidence < cls.SCALE_MIN_CONFIDENCE:
            return False, f"الثقة منخفضة ({confidence:.0%} < {cls.SCALE_MIN_CONFIDENCE:.0%})"

        if count >= cls.MAX_SCALING_ORDERS:
            return False, f"تم الوصول للحد الأقصى ({cls.MAX_SCALING_ORDERS})"

        if adv_analysis:
            macd_cross = adv_analysis.get("macd", {}).get("crossover", "محايد")
            if macd_cross not in ["صاعد", "هابط"]:
                return False, f"MACD غير واضح ({macd_cross})"

            rsi_val = adv_analysis.get("rsi", {}).get("value", 50.0)
            if rsi_val > cls.RSI_ENTRY_MAX or rsi_val < cls.RSI_ENTRY_MIN:
                return False, f"RSI متطرف ({rsi_val:.1f})"

            trend_strength = adv_analysis.get("trend_strength", {}).get("strength", 0.0)
            if trend_strength < cls.TREND_STRENGTH_MIN:
                return False, f"قوة الاتجاه ضعيفة ({trend_strength:.2f})"

        if overall_trend:
            overall = overall_trend.get('overall_trend', 'محايد')
            if overall in ['هابط', 'هابط قوي']:
                return False, f"الاتجاه العام {overall} لا يدعم التعزيز"

        return True, f"✅ تمت الموافقة على التعزيز (الربح {points:.0f} نقطة، ثقة {confidence:.0%})"

    @classmethod
    def calculate_scale_lot(cls, main_lot: float) -> float:
        """حساب حجم التعزيز (نصف لوت)"""
        scale_lot = main_lot * cls.SCALE_LOT_RATIO
        return round(max(scale_lot, 0.01), 2)

    @classmethod
    def should_apply_trailing(cls, current_points: float, ticket: int, current_price: float,
                              position_type: str, entry_price: float) -> Tuple[bool, float]:
        """
        ✅ نظام Trailing Stop المحسن (من v5.0)
        يبدأ عند 3000 نقطة ويتحرك كل 1000 نقطة
        """
        if not cls.TRAILING_ACTIVE:
            return False, 0.0

        point = cls._get_point()

        if ticket not in cls._max_points_tracking:
            cls._max_points_tracking[ticket] = current_points

        if current_points > cls._max_points_tracking[ticket]:
            cls._max_points_tracking[ticket] = current_points

        if not cls._trailing_active.get(ticket, False):
            if current_points >= cls.TRAILING_START_POINTS:
                cls._trailing_active[ticket] = True
                cls._last_trailing_price[ticket] = current_price
                cls._entry_price_tracking[ticket] = entry_price

                if position_type.upper() == 'BUY':
                    new_sl = current_price - (cls.TRAILING_STEP_POINTS * point)
                else:
                    new_sl = current_price + (cls.TRAILING_STEP_POINTS * point)

                logger.info(f"🚀 تفعيل Trailing Stop للصفقة {ticket} عند {current_points:.0f} نقطة")
                return True, round(new_sl, 2)
            return False, 0.0

        last_price = cls._last_trailing_price.get(ticket, current_price)
        price_move = abs(current_price - last_price) / point

        if price_move >= cls.TRAILING_STEP_POINTS:
            cls._last_trailing_price[ticket] = current_price

            if position_type.upper() == 'BUY':
                new_sl = current_price - (cls.TRAILING_STEP_POINTS * point)
            else:
                new_sl = current_price + (cls.TRAILING_STEP_POINTS * point)

            logger.info(f"📈 تحديث Trailing Stop للصفقة {ticket}: ستوب جديد {new_sl:.2f}")
            return True, round(new_sl, 2)

        return False, 0.0

    @classmethod
    def should_exit_due_to_drawdown(cls, current_points: float, ticket: int,
                                    current_price: float, position_type: str) -> Tuple[bool, str]:
        """
        ✅ نظام الخروج بسبب التراجع (من v5.0)
        """
        if ticket not in cls._max_points_tracking:
            return False, ""

        max_points = cls._max_points_tracking.get(ticket, 0)

        if max_points < 3000:
            return False, ""

        drawdown_pct = (max_points - current_points) / max_points

        if drawdown_pct >= cls.MAX_DRAWDOWN_PERCENT:
            logger.info(f"🔴 خروج بسبب التراجع: {drawdown_pct:.1%} من القمة")
            return True, f"تراجع {drawdown_pct:.1%} من القمة"

        return False, ""

    @classmethod
    def is_breakeven_protected(cls, ticket: int) -> bool:
        return cls._breakeven_applied.get(ticket, False)

    @classmethod
    def mark_breakeven_applied(cls, ticket: int):
        cls._breakeven_applied[ticket] = True
        logger.info(f"🛡️ تم تسجيل تأمين الصفقة {ticket}")

    @classmethod
    def update_price_tracking(cls, ticket: int, current_price: float, current_points: float):
        if ticket not in cls._highest_price_tracking:
            cls._highest_price_tracking[ticket] = current_price
            cls._lowest_price_tracking[ticket] = current_price
            cls._max_points_tracking[ticket] = current_points
        else:
            if current_price > cls._highest_price_tracking[ticket]:
                cls._highest_price_tracking[ticket] = current_price
            if current_price < cls._lowest_price_tracking[ticket]:
                cls._lowest_price_tracking[ticket] = current_price
            if current_points > cls._max_points_tracking[ticket]:
                cls._max_points_tracking[ticket] = current_points

    @classmethod
    def get_price_tracking(cls, ticket: int) -> Tuple[float, float, float]:
        return (
            cls._highest_price_tracking.get(ticket, 0.0),
            cls._lowest_price_tracking.get(ticket, 0.0),
            cls._max_points_tracking.get(ticket, 0.0)
        )

    @classmethod
    def clear_tracking(cls, ticket: int):
        cls._breakeven_applied.pop(ticket, None)
        cls._trailing_active.pop(ticket, None)
        cls._last_trailing_price.pop(ticket, None)
        cls._highest_price_tracking.pop(ticket, None)
        cls._lowest_price_tracking.pop(ticket, None)
        cls._max_points_tracking.pop(ticket, None)
        cls._entry_price_tracking.pop(ticket, None)

# ===================================================================
# 14. إدارة الصفقات
# ===================================================================

class OrderManager:
    def __init__(self):
        self.symbol = MT5_SYMBOL
        self.magic = 123456
        self.position = None
        self.entry_price = None
        self.position_type = None
        self.base_lot = 0.01
        self.scaling_orders = []
        self.sync_with_mt5()

    def sync_with_mt5(self):
        try:
            positions = mt5.positions_get(symbol=self.symbol)
            if not positions:
                self.position = None
                return

            our_positions = [p for p in positions if p.magic == self.magic]
            if not our_positions:
                self.position = None
                return

            our_positions.sort(key=lambda p: p.time)
            main_pos = our_positions[0]

            self.position = main_pos.ticket
            self.entry_price = main_pos.price_open
            self.position_type = 'buy' if main_pos.type == mt5.ORDER_TYPE_BUY else 'sell'
            self.base_lot = main_pos.volume
            self.scaling_orders = []

            for pos in our_positions[1:]:
                self.scaling_orders.append({
                    'ticket': pos.ticket,
                    'lot': pos.volume,
                    'price': pos.price_open
                })

            logger.info(f"🔄 تم استعادة الحالة: صفقة رئيسية + {len(self.scaling_orders)} تعزيزات")

        except Exception as e:
            logger.error(f"خطأ في استعادة الحالة: {e}")

    def open(self, order_type: str, lot: float, sl: float, tp: float) -> Tuple[bool, int, str]:
        if self.position is not None:
            return False, 0, "⚠️ توجد صفقة مفتوحة بالفعل"

        try:
            terminal = mt5.terminal_info()
            if terminal is None:
                return False, 0, "❌ لا يمكن الوصول إلى MT5"
        except Exception as e:
            return False, 0, f"❌ خطأ في الاتصال بـ MT5: {e}"

        symbol_info = mt5.symbol_info(self.symbol)
        if symbol_info is None:
            return False, 0, f"❌ الرمز {self.symbol} غير موجود في MT5"

        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return False, 0, "❌ لا يمكن الحصول على السعر من MT5"

        if order_type == 'buy':
            price = tick.ask
            mt5_type = mt5.ORDER_TYPE_BUY
        elif order_type == 'sell':
            price = tick.bid
            mt5_type = mt5.ORDER_TYPE_SELL
        else:
            return False, 0, f"❌ نوع الصفقة غير صالح: {order_type}"

        if lot <= 0:
            return False, 0, f"❌ حجم اللوت غير صالح: {lot}"

        volume_min = symbol_info.volume_min
        volume_max = symbol_info.volume_max
        volume_step = symbol_info.volume_step

        if lot < volume_min:
            lot = volume_min
        if lot > volume_max:
            lot = volume_max
        if volume_step > 0:
            steps = round((lot - volume_min) / volume_step)
            lot = volume_min + steps * volume_step

        digits = symbol_info.digits
        price = round(price, digits)
        if sl > 0:
            sl = round(sl, digits)
        if tp > 0:
            tp = round(tp, digits)
        else:
            tp = 0.0

        if order_type == 'buy':
            if sl <= 0 or sl >= price:
                return False, 0, f"❌ SL غير صالح للشراء: SL={sl}, Price={price}"
        else:
            if sl <= price:
                return False, 0, f"❌ SL غير صالح للبيع: SL={sl}, Price={price}"

        if tp > 0:
            if order_type == 'buy' and tp <= price:
                return False, 0, f"❌ TP غير صالح للشراء: TP={tp}, Price={price}"
            if order_type == 'sell' and tp >= price:
                return False, 0, f"❌ TP غير صالح للبيع: TP={tp}, Price={price}"

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.symbol,
            "volume": float(lot),
            "type": mt5_type,
            "price": float(price),
            "sl": float(sl),
            "tp": float(tp),
            "deviation": 20,
            "magic": self.magic,
            "comment": "MITS v6",
            "type_time": mt5.ORDER_TIME_GTC
        }

        filling_modes = [mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_RETURN]
        last_error = "فشل غير معروف"

        for attempt in range(2):
            for filling_mode in filling_modes:
                request["type_filling"] = filling_mode

                try:
                    result = mt5.order_send(request)
                except Exception as e:
                    last_error = f"استثناء MT5: {e}"
                    logger.error(last_error)
                    continue

                if result is not None and result.retcode == mt5.TRADE_RETCODE_DONE:
                    positions = mt5.positions_get(symbol=self.symbol)
                    our_positions = []
                    if positions:
                        our_positions = [p for p in positions if p.magic == self.magic]

                    if our_positions:
                        our_positions.sort(key=lambda p: p.time)
                        latest_pos = our_positions[-1]

                        self.position = latest_pos.ticket
                        self.entry_price = latest_pos.price_open
                        self.position_type = order_type
                        self.base_lot = latest_pos.volume
                        self.scaling_orders = []

                        logger.info(f"✅ تم فتح {order_type.upper()} - {latest_pos.volume} لوت بسعر {latest_pos.price_open:.{digits}f} (Ticket: {latest_pos.ticket})")

                        return True, latest_pos.ticket, ""

                    logger.warning("⚠️ تم قبول الأمر من MT5 لكن لم تظهر الصفقة فورًا.")
                    return True, result.order, ""

                elif result is not None:
                    last_error = f"كود {result.retcode}: {result.comment}"
                    logger.warning(f"⚠️ فشل التنفيذ Filling={filling_mode}: {last_error}")
                else:
                    last_error = f"فشل إرسال الأمر إلى MT5: {mt5.last_error()}"
                    logger.warning(last_error)

            if attempt == 0:
                logger.warning("🔁 إعادة محاولة فتح الصفقة بعد ثانية...")
                time.sleep(1)

        logger.error(f"❌ فشلت جميع محاولات فتح الصفقة: {last_error}")
        return False, 0, f"❌ فشل فتح الصفقة. آخر خطأ: {last_error}"

    def scale_in(self, lot: float, sl: float) -> Tuple[bool, str]:
        if not self.position:
            return False, "⚠️ لا توجد صفقة رئيسية للتعزيز"

        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return False, "❌ لا يمكن الحصول على السعر"

        symbol_info = mt5.symbol_info(self.symbol)
        if symbol_info is None:
            return False, "❌ لا يمكن الحصول على معلومات الرمز"

        price = tick.ask if self.position_type == 'buy' else tick.bid
        mt5_type = mt5.ORDER_TYPE_BUY if self.position_type == 'buy' else mt5.ORDER_TYPE_SELL

        digits = symbol_info.digits
        price = round(price, digits)
        sl = round(sl, digits)

        if self.position_type == 'buy':
            if sl <= 0 or sl >= price:
                return False, f"❌ SL غير صالح لتعزيز الشراء: SL={sl}, Price={price}"
        else:
            if sl <= price:
                return False, f"❌ SL غير صالح لتعزيز البيع: SL={sl}, Price={price}"

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.symbol,
            "volume": float(lot),
            "type": mt5_type,
            "price": float(price),
            "sl": float(sl),
            "tp": 0.0,
            "deviation": 20,
            "magic": self.magic,
            "comment": "MITS v6 Scale",
            "type_time": mt5.ORDER_TIME_GTC
        }

        filling_modes = [mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_RETURN]
        last_error = "فشل غير معروف"

        for filling_mode in filling_modes:
            request["type_filling"] = filling_mode

            try:
                result = mt5.order_send(request)
            except Exception as e:
                last_error = f"استثناء MT5: {e}"
                continue

            if result is not None and result.retcode == mt5.TRADE_RETCODE_DONE:
                positions = mt5.positions_get(symbol=self.symbol)
                our_positions = []
                if positions:
                    our_positions = [p for p in positions if p.magic == self.magic]

                if our_positions:
                    our_positions.sort(key=lambda p: p.time)
                    latest_pos = our_positions[-1]

                    self.scaling_orders.append({
                        'ticket': latest_pos.ticket,
                        'lot': latest_pos.volume,
                        'price': latest_pos.price_open
                    })

                    logger.info(f"✅ تم التعزيز #{len(self.scaling_orders)} - {latest_pos.volume} لوت")
                    return True, ""

                return False, "⚠️ تم قبول التعزيز لكن لم تظهر الصفقة فورًا"

            elif result is not None:
                last_error = f"كود {result.retcode}: {result.comment}"
            else:
                last_error = f"فشل الاتصال بـ MT5: {mt5.last_error()}"

        return False, f"❌ فشل التعزيز. آخر خطأ: {last_error}"

    def close_all(self) -> bool:
        if not self.position:
            logger.warning("⚠️ لا توجد صفقات للإغلاق")
            return False

        positions = mt5.positions_get(symbol=self.symbol)
        if not positions:
            self.position = None
            self.entry_price = None
            self.position_type = None
            self.scaling_orders = []
            return True

        our_positions = [p for p in positions if p.magic == self.magic]
        if not our_positions:
            self.position = None
            self.entry_price = None
            self.position_type = None
            self.scaling_orders = []
            return True

        all_closed = True
        for pos in our_positions:
            tick = mt5.symbol_info_tick(self.symbol)
            if tick is None:
                all_closed = False
                continue

            close_price = tick.bid if pos.type == mt5.ORDER_TYPE_BUY else tick.ask
            close_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY

            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": self.symbol,
                "volume": pos.volume,
                "type": close_type,
                "position": pos.ticket,
                "price": close_price,
                "deviation": 20,
                "magic": self.magic,
                "comment": "MITS v6 Close",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_FOK
            }

            try:
                result = mt5.order_send(request)
            except Exception as e:
                logger.error(f"❌ خطأ في إغلاق {pos.ticket}: {e}")
                all_closed = False
                continue

            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"❌ فشل إغلاق الصفقة {pos.ticket}: {result.comment if result else 'Unknown'}")
                all_closed = False
            else:
                logger.info(f"✅ تم إغلاق الصفقة {pos.ticket}")

        if all_closed:
            self.position = None
            self.entry_price = None
            self.position_type = None
            self.base_lot = 0.01
            self.scaling_orders = []

        return all_closed

    def move_sl_to_breakeven(self, ticket: int, new_sl: float) -> bool:
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return False

        pos = positions[0]
        current_tp = pos.tp if hasattr(pos, 'tp') else 0.0

        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "symbol": self.symbol,
            "sl": new_sl,
            "tp": current_tp
        }

        try:
            result = mt5.order_send(request)
        except Exception as e:
            logger.error(f"❌ خطأ في تعديل SL: {e}")
            return False

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"❌ فشل تعديل SL للصفقة {ticket}: {result.comment if result else 'Unknown'}")
            return False

        logger.info(f"✅ تم تعديل SL للصفقة {ticket} إلى {new_sl}")
        return True

    def get_status(self) -> Dict:
        if not self.position:
            return {'status': 'NO_POSITION'}

        positions = mt5.positions_get(ticket=self.position)
        if not positions:
            self.sync_with_mt5()
            if not self.position:
                return {'status': 'NO_POSITION'}
            positions = mt5.positions_get(ticket=self.position)
            if not positions:
                return {'status': 'NO_POSITION'}

        pos = positions[0]
        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return {'status': 'ERROR'}

        symbol_info = mt5.symbol_info(self.symbol)
        point = symbol_info.point if symbol_info else 0.01

        current_price = tick.bid if self.position_type == 'buy' else tick.ask

        if self.position_type == 'buy':
            points = (current_price - self.entry_price) / point
        else:
            points = (self.entry_price - current_price) / point

        profit_percent = (points * point) / self.entry_price * 100

        return {
            'status': 'OPEN',
            'type': self.position_type,
            'entry': self.entry_price,
            'current': current_price,
            'points': points,
            'profit_percent': profit_percent,
            'lot': pos.volume,
            'base_lot': self.base_lot,
            'scaling': len(self.scaling_orders),
            'sl': pos.sl,
            'tp': pos.tp,
            'ticket': self.position
        }

# ===================================================================
# 15. محرك الذكاء الاصطناعي المتقدم (v6)
# ===================================================================

class AIEngine:
    def __init__(self):
        self.api_key = OPENAI_API_KEY
        self.url = OPENAI_URL
        self.model = "gpt-4o-mini"
        self.provider = "OpenAI"
        self.last_analysis = None
        self.analysis_count = 0
        self.request_optimizer = AIRequestOptimizer(
            V8_DATA_DIR / "mits_v8_ai_usage.sqlite3",
            daily_budget=int(os.getenv("MITS_AI_DAILY_BUDGET", "3")),
            monthly_budget=int(os.getenv("MITS_AI_MONTHLY_BUDGET", "30")),
        )
        settings = _load_ai_settings()
        self.provider = settings.get("active_provider", "OpenAI")
        if self.provider not in AI_PROVIDERS:
            self.provider = "OpenAI"
        self.model = settings.get(self.provider, {}).get("model", AI_PROVIDERS[self.provider]["model"])
        self.base_url = settings.get(self.provider, {}).get("base_url", AI_PROVIDERS[self.provider]["base_url"])
        self.api_key = _secure_get_secret("ai:" + self.provider)
        if not self.api_key and self.provider == "OpenAI":
            self.api_key = OPENAI_API_KEY
        logger.info(f"AI provider selected: {self.provider} / {self.model}")

    def analyze(self, summary: Dict, memory: str, positions: Dict, market_open: bool,
                technical: Dict, adv_analysis: Dict, news: Dict, liquidity: Dict,
                overall_trend: Dict, pattern_analysis: Dict) -> Tuple[str, str, float, Dict]:

        prompt = self._build_advanced_prompt(summary, memory, positions, market_open,
                                            technical, adv_analysis, news, liquidity,
                                            overall_trend, pattern_analysis)
        signal, reason, confidence = self._call_openai(prompt)
        self.analysis_count += 1

        self.last_analysis = {
            'signal': signal,
            'reason': reason,
            'confidence': confidence,
            'summary': summary,
            'positions': positions,
            'market_open': market_open,
            'technical': technical,
            'adv_analysis': adv_analysis,
            'news': news,
            'liquidity': liquidity,
            'overall_trend': overall_trend,
            'pattern_analysis': pattern_analysis,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'analysis_number': self.analysis_count
        }

        return signal, reason, confidence, self.last_analysis

    def _build_advanced_prompt(self, summary: Dict, memory: str, positions: Dict,
                               market_open: bool, technical: Dict, adv_analysis: Dict,
                               news: Dict, liquidity: Dict, overall_trend: Dict,
                               pattern_analysis: Dict) -> str:

        prices_text = ""
        for tf, data in summary.items():
            if 'close' in data:
                prices_text += f"- {tf}: الإغلاق {data['close']:.2f} | الأعلى {data['high']:.2f} | الأدنى {data['low']:.2f}\n"

        # الاتجاه العام
        trend_text = ""
        if overall_trend:
            trend_text = f"""
## 📈 الاتجاه العام (تحليل 48 شمعة):
- الاتجاه العام: {overall_trend.get('overall_trend', 'محايد')}
- قوة الاتجاه: {overall_trend.get('avg_strength', 0):.2f}
- الأطر المتوافقة: {overall_trend.get('bullish_count', 0)} صاعد / {overall_trend.get('bearish_count', 0)} هابط
"""
            for d in overall_trend.get('details', []):
                emoji = "🟢" if d['trend'] in ['صاعد', 'صاعد قوي'] else "🔴" if d['trend'] in ['هابط', 'هابط قوي'] else "⚪"
                trend_text += f"  {emoji} {d['timeframe']}: {d['trend']} (قوة: {d['strength']:.2f})\n"

        # تحليل الأنماط
        pattern_text = ""
        if pattern_analysis:
            pattern_text = "\n## 📊 تحليل الأنماط التاريخية:\n"
            for pattern, data in sorted(pattern_analysis.items(), key=lambda x: x[1]['success_rate'], reverse=True):
                if data['total'] >= 2:
                    emoji = "✅" if data['success_rate'] >= 0.6 else "⚠️" if data['success_rate'] >= 0.4 else "❌"
                    pattern_text += f"{emoji} {pattern}: نجاح {data['success_rate']:.0%} ({data['wins']}/{data['total']})\n"

        adv_text = ""
        if adv_analysis:
            ma = adv_analysis.get('moving_averages', {})
            adv_text += f"""
## 📊 التحليل المتقدم (M5):
### المتوسطات المتحركة:
- SMA20: {ma.get('sma_20', 0):.2f}
- SMA50: {ma.get('sma_50', 0):.2f}

### MACD:
- التقاطع: {adv_analysis.get('macd', {}).get('crossover', 'محايد')}

### RSI:
- القيمة: {adv_analysis.get('rsi', {}).get('value', 50):.1f}
- الحالة: {adv_analysis.get('rsi', {}).get('status', 'محايد')}

### قوة الاتجاه:
- القوة: {adv_analysis.get('trend_strength', {}).get('strength', 0):.2f}
"""

        tech_text = f"""
## 📊 التحليل الفني الأساسي:
- الاتجاه (M5): {technical.get('trend', 'محايد')}
- التشبع الشرائي: {'نعم' if technical.get('overbought', False) else 'لا'}
- التشبع البيعي: {'نعم' if technical.get('oversold', False) else 'لا'}
"""

        news_text = f"""
## 📰 الأخبار الاقتصادية:
- التأثير: {news.get('impact', 'محايد')}
- الثقة: {news.get('score', 0.5):.1%}
"""

        positions_text = ""
        if positions.get('has_positions', False):
            positions_text += f"\n## 📊 الصفقات المفتوحة ({positions['count']}):\n"
            for pos in positions['positions']:
                positions_text += f"- {pos['type']} | {pos['volume']} لوت | {pos['profit_points']:.0f} نقطة\n"
        else:
            positions_text = "\n## 📊 الصفقات المفتوحة: لا توجد"

        market_status = "🟢 مفتوح" if market_open else "🔴 مغلق"

        return f"""
# 🤖 تحليل الذهب XAUUSD - v6.0

## 📊 حالة السوق: {market_status}

## 📈 البيانات:
{prices_text}

{trend_text}
{pattern_text}
{adv_text}
{tech_text}
{news_text}
{positions_text}

## ⚠️ تعليمات القرار (v6.0):
1. استخدم شروط الدخول الصارمة (RSI 35-65)
2. التعزيز فقط عند 3000+ نقطة وثقة 75%+
3. الهدف 5000 نقطة

## 🎯 القرارات:
- BUY/SELL: فتح صفقة
- WAIT: انتظار
- CLOSE: إغلاق
- SCALE_IN: تعزيز

الرد بصيغة JSON:
{{"signal": "BUY/SELL/WAIT/CLOSE/SCALE_IN", "reason": "التبرير", "confidence": 0.0-1.0}}
"""

    def explain_local_market_report(self, market_report: Dict) -> str:
        """Explain locally-computed metrics using the selected provider, commentary only."""
        if not self.api_key:
            raise RuntimeError(f"لا يوجد API Key مهيأ للمزود {self.provider}.")
        compact = json.dumps(market_report, ensure_ascii=False, default=str)[:14000]
        prompt = (
            "حلل بيانات الشموع التالية باللغة العربية. استخدم البيانات المقدمة فقط، وميّز بين الحقيقة والاستنتاج. "
            "اشرح توافق الأطر الزمنية والدعم والمقاومة والبنية والسيولة وFVG، واذكر ما الذي يبطل القراءة. "
            "لا تخترع أخباراً أو أسعاراً، ولا تصدر أمراً BUY/SELL أو تعليمات تنفيذ، ولا تتجاوز Risk Governor. "
            "إذا كانت البيانات ناقصة أو قديمة فصرح بذلك.\n\nDATA JSON:\n" + compact
        )
        cache_key = self.request_optimizer.make_key(self.provider, self.model, prompt)
        cached = self.request_optimizer.get_cached(cache_key)
        if cached is not None:
            return cached[:12000]
        allowed, budget_message = self.request_optimizer.reserve_request(self.provider, self.model, "market_commentary")
        if not allowed:
            raise RuntimeError("تم تجاوز ميزانية طلبات AI: " + budget_message)
        result = _call_configured_ai(self.provider, self.model, self.api_key, self.base_url, prompt)[:12000]
        self.request_optimizer.store_cached(cache_key, result)
        return result

    def _call_openai(self, prompt: str) -> Tuple[str, str, float]:
        try:
            if not self.api_key:
                return 'WAIT', f'لم يتم إعداد API Key للمزود {self.provider}', 0.0
            cache_key = self.request_optimizer.make_key(self.provider, self.model, prompt)
            cached = self.request_optimizer.get_cached(cache_key)
            if cached is not None:
                parsed = json.loads(cached)
                return (str(parsed.get("signal", "WAIT")), str(parsed.get("reason", "Cached response")),
                        max(0.0, min(1.0, float(parsed.get("confidence", 0.0)))))
            allowed, budget_message = self.request_optimizer.reserve_request(self.provider, self.model, "trade_analysis")
            if not allowed:
                return 'WAIT', f'تم إيقاف طلب AI لتجاوز الميزانية: {budget_message}', 0.0
            content = _call_configured_ai(self.provider, self.model, self.api_key, self.base_url, prompt)
            start = content.find('{')
            end = content.rfind('}') + 1
            if start < 0 or end <= start:
                return 'WAIT', 'استجابة النموذج لا تحتوي JSON صالحاً', 0.0
            parsed = json.loads(content[start:end])
            signal = str(parsed.get('signal', 'WAIT')).upper()
            if signal not in {'BUY', 'SELL', 'WAIT', 'CLOSE', 'SCALE_IN'}:
                signal = 'WAIT'
            reason = str(parsed.get('reason', ''))
            confidence = max(0.0, min(1.0, float(parsed.get('confidence', 0.0))))
            self.request_optimizer.store_cached(cache_key, json.dumps(
                {"signal": signal, "reason": reason, "confidence": confidence}, ensure_ascii=False
            ))
            return signal, reason, confidence
        except Exception as exc:
            logger.error(f"{self.provider} API error: {exc}")
            return 'WAIT', f'{self.provider} API error: {exc}', 0.0


# ===================================================================
# 16. الجدولة
# ===================================================================

class Scheduler:
    INTERVAL = 5

    def __init__(self):
        self.running = False
        self.thread = None
        self.func = None
        self.last_execution = None
        self.heartbeat_count = 0
        self.next_execution_time = None
        self.countdown_seconds = 0

    def set_func(self, func: Callable):
        self.func = func

    def start(self):
        if self.running:
            return
        if getattr(self.account_guard, "tripped", False):
            logger.critical("🛑 التداول محظور: حاكم المخاطر سجل تجاوز حد 50%. يتطلب إعادة ضبط صريحة بعد مراجعة الحساب.")
            return
        self.running = True
        self.next_execution_time = datetime.now() + timedelta(minutes=self.INTERVAL)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        logger.info(f"✅ الجدولة بدأت - كل {self.INTERVAL} دقائق")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)

    def _run(self):
        while self.running:
            now = datetime.now()

            if self.next_execution_time:
                remaining = (self.next_execution_time - now).total_seconds()
                self.countdown_seconds = max(0, int(remaining))

            if self.next_execution_time and now >= self.next_execution_time:
                self._execute()
                self.next_execution_time = now + timedelta(minutes=self.INTERVAL)
                self.countdown_seconds = self.INTERVAL * 60

            time.sleep(1)

    def _execute(self):
        try:
            if self.func:
                self.last_execution = datetime.now()
                self.heartbeat_count += 1
                logger.info(f"💓 نبض الجدولة #{self.heartbeat_count}")
                self.func()
        except Exception as e:
            logger.error(f"خطأ في الجدولة: {e}")

    def get_countdown(self) -> int:
        return self.countdown_seconds

    def get_status(self) -> Dict:
        return {
            'running': self.running,
            'heartbeat_count': self.heartbeat_count,
            'last_execution': self.last_execution,
            'interval_minutes': self.INTERVAL,
            'countdown': self.countdown_seconds,
            'next_execution': self.next_execution_time
        }

# ===================================================================
# 17. النظام الرئيسي (MITS v6.0)
# ===================================================================

class MITSSystemV6:
    def __init__(self):
        self.provider = "openai"
        self.running = False
        self.record_id = None
        self.open_time = None
        self.last_analysis = None
        self.last_technical = None
        self.last_adv_analysis = None
        self.last_news = None
        self.last_liquidity = None
        self.last_overall_trend = None

        self.highest_prices: Dict[int, float] = {}
        self.lowest_prices: Dict[int, float] = {}
        self.position_entry_prices: Dict[int, float] = {}
        self.position_types: Dict[int, str] = {}

        self.mt5 = MT5Connector()
        self.account_guard = AccountDrawdownGuard(limit=0.50)
        self.daily_pnl_guard = DailyPnLGuard(DB_PATH)
        self.news_store = NewsStore(V8_DATA_DIR / "mits_v8_news.sqlite3")
        self.news_risk_guard = NewsRiskGuard(
            enabled=MITS_NEWS_GUARD_ENABLED,
            minutes_before=int(os.getenv("MITS_NEWS_BLOCK_BEFORE_MINUTES", "30")),
            minutes_after=int(os.getenv("MITS_NEWS_BLOCK_AFTER_MINUTES", "15")),
            stabilize_samples=int(os.getenv("MITS_NEWS_STABLE_SAMPLES", "3")),
            stabilize_sample_interval_seconds=int(os.getenv("MITS_NEWS_STABLE_SAMPLE_INTERVAL_SECONDS", "30")),
            post_stabilization_minutes=int(os.getenv("MITS_NEWS_POST_STABILIZATION_MINUTES", "120")),
        )
        self.ai_request_optimizer = AIRequestOptimizer(
            V8_DATA_DIR / "mits_v8_ai_usage.sqlite3",
            daily_budget=int(os.getenv("MITS_AI_DAILY_BUDGET", "3")),
            monthly_budget=int(os.getenv("MITS_AI_MONTHLY_BUDGET", "30")),
        )
        self.execution_quality = ExecutionQualityMonitor()
        self.strategy_engine = StrategyEngine()
        self.gold_fair_value_model = FairValueModel()
        self.fetcher = DataFetcher()
        self.trend_analyzer = TrendAnalyzer()
        self.ai = AIEngine()
        self.ai.request_optimizer = self.ai_request_optimizer
        try:
            self.gold_fair_value_model.load(V8_DATA_DIR / "gold_fair_value_model.json")
        except Exception as model_error:
            logger.warning("Stored Gold Fair Value model ignored: %s", model_error.__class__.__name__)
        self.agent = LocalAgent()
        self.market_analyst = MarketAnalyst(mt5_module=mt5)
        self.doctor = SystemDoctor(logger=logger)
        self.memory = MemoryManager()
        self.orders = OrderManager()
        self.order_manager = self.orders
        self.scheduler = Scheduler()
        self.risk_manager = RiskManagerV6

        self.scheduler.set_func(self.analysis_cycle)
        self.dashboard = None

        self.monitor_thread = None
        self.monitor_running = False

        logger.info("=" * 50)
        logger.info("🚀 MITS V8 Alpha — Quantitative Autonomous Core")
        logger.info("📊 منطق الباك تست الفعال من v5.0")
        logger.info("📱 تقنيات Telegram + OpenAI + واجهة من v3.0")
        logger.info("🛡️ وقف الخسارة: 1500 نقطة")
        logger.info("🚀 Trailing: 3000 نقطة (خطوة 1000)")
        logger.info("📉 حد التراجع: 30%")
        logger.info("=" * 50)

    def connect_mt5(self) -> bool:
        success = self.mt5.connect()
        if success:
            account_info = mt5.account_info()
            if account_info is not None:
                self.account_guard.initialize(account_info)
                self.daily_pnl_guard.bind_account(getattr(account_info, "login", 0), getattr(account_info, "server", ""))
                if self.account_guard.tripped:
                    logger.critical("Risk latch was already active on this account; retrying pending-order cancellation and EA position closure.")
                    self._close_all_managed_positions_account_wide()
            self.orders.sync_with_mt5()
            self._restore_position_tracking()
            self.trend_analyzer.fetch_trend_data()
        return success

    def _restore_position_tracking(self):
        positions = self.mt5.get_open_positions()
        for pos in positions:
            ticket = pos['ticket']
            self.highest_prices[ticket] = max(pos['price_open'], pos['price_current'])
            self.lowest_prices[ticket] = min(pos['price_open'], pos['price_current'])
            self.position_entry_prices[ticket] = pos['price_open']
            self.position_types[ticket] = pos['type']

            if pos['type'] == 'BUY' and pos['sl'] >= pos['price_open']:
                self.risk_manager.mark_breakeven_applied(ticket)
            elif pos['type'] == 'SELL' and pos['sl'] <= pos['price_open']:
                self.risk_manager.mark_breakeven_applied(ticket)

            logger.info(f"🔄 استعادة تتبع الصفقة {ticket}")

    def get_balance(self) -> float:
        return self.mt5.get_balance()

    def start(self):
        if self.running:
            return
        if not self.mt5.connected:
            logger.error("MT5 غير متصل")
            return
        if not TRADING_ENABLED or not current_demo_orders_allowed(mt5):
            logger.warning("MITS V8 Alpha: تشغيل دورة التداول الآلي مقفل. يلزم حساب DEMO وتفعيل MITS_V8_ENABLE_DEMO_ORDERS=1 صراحةً. التحليل المحلي والواجهة يظلان متاحين.")
            return

        self.running = True
        self.monitor_running = True

        self.trend_analyzer.fetch_trend_data()

        self._start_breakeven_monitor()
        self.scheduler.start()

        logger.info("✅ MITS v6.0 يعمل")
        logger.info(f"🛡️ وقف الخسارة: {self.risk_manager.STOP_LOSS_POINTS} نقطة")
        logger.info(f"🚀 Trailing: {self.risk_manager.TRAILING_START_POINTS} نقطة")
        logger.info(f"📉 حد التراجع: {self.risk_manager.MAX_DRAWDOWN_PERCENT:.0%}")
        self.analysis_cycle()

    def stop(self):
        self.running = False
        self.monitor_running = False
        self.scheduler.stop()

        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2)

        logger.info("⏹️ MITS v6.0 متوقف")

    def _start_breakeven_monitor(self):
        def monitor_loop():
            logger.info("🔄 بدأت المراقبة الفورية (كل ثانية)")
            while self.monitor_running:
                try:
                    self._check_account_drawdown_limit()
                    if self.running and not self.account_guard.tripped:
                        self._check_and_move_breakeven_immediate()
                    time.sleep(1)
                except Exception as e:
                    logger.error(f"خطأ في المراقبة: {e}")
                    time.sleep(5)

        self.monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self.monitor_thread.start()

    def _check_account_drawdown_limit(self):
        try:
            account = mt5.account_info()
            if account is None:
                return
            state = self.account_guard.update(float(getattr(account, "equity", 0.0) or 0.0))
            if state["tripped"]:
                if self.running:
                    logger.critical("🛑 ACCOUNT RISK GOVERNOR: 50% equity drawdown reached. Trading halted.")
                    self._close_all_managed_positions_account_wide()
                    self.running = False
                    self.monitor_running = False
                    self.scheduler.stop()
                    telegram.send(f"🛑 MITS: تم إيقاف التداول تلقائياً بسبب تجاوز تراجع الحساب 50%.\\n"
                                  f"Equity: ${getattr(account, 'equity', 0):.2f}\\n"
                                  f"High-water: ${state['high_water']:.2f}\\n"
                                  f"Drawdown: {state['drawdown']:.2%}")
        except Exception as exc:
            logger.error(f"Account drawdown guard error: {exc}")

    def _close_all_managed_positions_account_wide(self):
        """Close only positions carrying this EA magic number, across managed symbols."""
        try:
            # Cancel pending EA orders first so they cannot activate after the halt.
            pending_orders = mt5.orders_get() or []
            for order in pending_orders:
                if int(getattr(order, "magic", -1)) != 123456:
                    continue
                remove_result = mt5.order_send({
                    "action": mt5.TRADE_ACTION_REMOVE,
                    "order": int(order.ticket),
                    "symbol": order.symbol,
                    "magic": 123456,
                    "comment": "MITS_50pct_equity_kill_switch",
                })
                if remove_result is None or remove_result.retcode != getattr(mt5, "TRADE_RETCODE_DONE", 10009):
                    logger.error(f"Failed removing pending EA order {order.ticket}: {remove_result}")
                else:
                    logger.critical(f"Removed pending EA order {order.ticket} due to 50% account drawdown.")

            positions = mt5.positions_get() or []
            for pos in positions:
                if int(getattr(pos, "magic", -1)) != 123456:
                    continue
                tick = mt5.symbol_info_tick(pos.symbol)
                info = mt5.symbol_info(pos.symbol)
                if tick is None or info is None:
                    logger.error(f"Cannot close {pos.ticket}: missing tick/symbol info for {pos.symbol}")
                    continue
                is_buy = int(pos.type) == int(getattr(mt5, "POSITION_TYPE_BUY", 0))
                request = {
                    "action": mt5.TRADE_ACTION_DEAL,
                    "symbol": pos.symbol,
                    "volume": float(pos.volume),
                    "type": mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY,
                    "position": int(pos.ticket),
                    "price": float(tick.bid if is_buy else tick.ask),
                    "deviation": 50,
                    "magic": 123456,
                    "comment": "MITS_50pct_equity_kill_switch",
                    "type_time": mt5.ORDER_TIME_GTC,
                    "type_filling": mt5.ORDER_FILLING_IOC,
                }
                result = None
                fill_modes = [
                    getattr(mt5, "ORDER_FILLING_IOC", 1),
                    getattr(mt5, "ORDER_FILLING_FOK", 0),
                    getattr(mt5, "ORDER_FILLING_RETURN", 2),
                ]
                for fill_mode in fill_modes:
                    request["type_filling"] = fill_mode
                    result = mt5.order_send(request)
                    if result is not None and result.retcode in (
                        getattr(mt5, "TRADE_RETCODE_DONE", 10009),
                        getattr(mt5, "TRADE_RETCODE_DONE_PARTIAL", 10010),
                    ):
                        break
                if result is None or result.retcode not in (
                    getattr(mt5, "TRADE_RETCODE_DONE", 10009),
                    getattr(mt5, "TRADE_RETCODE_DONE_PARTIAL", 10010),
                ):
                    logger.error(f"Failed closing managed position {pos.ticket}: {result}")
                else:
                    logger.critical(f"Close request accepted for managed position {pos.ticket} due to 50% account drawdown. Retcode={result.retcode}")
        except Exception as exc:
            logger.error(f"Account-wide emergency close failed: {exc}")

    def _check_and_move_breakeven_immediate(self):
        positions = self.mt5.get_open_positions(magic=123456)
        if not positions:
            return

        symbol_info = mt5.symbol_info(MT5_SYMBOL)
        point = symbol_info.point if symbol_info else 0.01

        for pos in positions:
            ticket = pos['ticket']

            if pos['type'] == 'BUY':
                calculated_points = (pos['price_current'] - pos['price_open']) / point
            else:
                calculated_points = (pos['price_open'] - pos['price_current']) / point

            if ticket not in self.highest_prices:
                self.highest_prices[ticket] = pos['price_open']
                self.lowest_prices[ticket] = pos['price_open']

            if pos['price_current'] > self.highest_prices.get(ticket, pos['price_open']):
                self.highest_prices[ticket] = pos['price_current']
            if pos['price_current'] < self.lowest_prices.get(ticket, pos['price_open']):
                self.lowest_prices[ticket] = pos['price_current']

            self.risk_manager.update_price_tracking(ticket, pos['price_current'], calculated_points)

            # ✅ Breakeven عند 2000 نقطة
            if calculated_points >= self.risk_manager.BREAKEVEN_TRIGGER_POINTS:
                if not self.risk_manager.is_breakeven_protected(ticket):
                    success = self.orders.move_sl_to_breakeven(ticket, pos['price_open'])
                    if success:
                        self.risk_manager.mark_breakeven_applied(ticket)
                        logger.info(f"🛡️ تأمين الصفقة {ticket} عند {calculated_points:.0f} نقطة")
                        telegram.send_breakeven_alert(ticket, pos['price_open'], calculated_points)

            # ✅ Trailing Stop عند 3000 نقطة (محسن)
            if calculated_points >= self.risk_manager.TRAILING_START_POINTS:
                should_trail, new_sl = self.risk_manager.should_apply_trailing(
                    calculated_points, ticket, pos['price_current'], pos['type'], pos['price_open']
                )

                if should_trail and new_sl > 0:
                    if pos['type'] == 'BUY' and new_sl > pos['sl']:
                        success = self.orders.move_sl_to_breakeven(ticket, new_sl)
                        if success:
                            logger.info(f"🚀 Trailing: {new_sl:.2f} (ربح {calculated_points:.0f})")
                            telegram.send_trailing_alert(ticket, new_sl, calculated_points)
                    elif pos['type'] == 'SELL' and new_sl < pos['sl']:
                        success = self.orders.move_sl_to_breakeven(ticket, new_sl)
                        if success:
                            logger.info(f"🚀 Trailing: {new_sl:.2f} (ربح {calculated_points:.0f})")
                            telegram.send_trailing_alert(ticket, new_sl, calculated_points)

            # ✅ الخروج بسبب التراجع (v5.0)
            if calculated_points >= 3000:
                should_exit, exit_reason = self.risk_manager.should_exit_due_to_drawdown(
                    calculated_points, ticket, pos['price_current'], pos['type']
                )
                if should_exit:
                    drawdown_pct = (self.risk_manager._max_points_tracking.get(ticket, 0) - calculated_points) / self.risk_manager._max_points_tracking.get(ticket, 1)
                    logger.info(f"🔴 خروج: {exit_reason}")
                    telegram.send_drawdown_exit(ticket, drawdown_pct, calculated_points)
                    self._close_position()
                    break

    def analysis_cycle(self, allow_execution: bool = True):
        if (not self.running and allow_execution) or getattr(self.account_guard, "tripped", False):
            return

        try:
            logger.info("━" * 30)
            logger.info("🔄 دورة التحليل v6.0")

            if not self.mt5.ensure_connected():
                logger.error("❌ لا يوجد اتصال بـ MT5")
                return

            market_open = self.mt5.check_market_status()
            if not market_open:
                logger.info("⏳ السوق مغلق")
                return

            # 1. تحديث بيانات الاتجاه
            self.trend_analyzer.fetch_trend_data()
            overall_trend = self.trend_analyzer.get_overall_trend()
            self.last_overall_trend = overall_trend
            logger.info(f"📈 الاتجاه العام: {overall_trend.get('overall_trend', 'محايد')}")

            # 2. سحب البيانات
            summary = self.fetcher.get_summary()
            logger.info(f"✅ تم سحب البيانات: {len(summary)} أطر")

            # 3. التحليل الفني
            technical = TechnicalAnalyzer().analyze(summary)
            self.last_technical = technical

            # 4. التحليل المتقدم
            adv_analysis_all = AdvancedTechnicalAnalyzer().analyze_all_timeframes(summary)
            self.last_adv_analysis = adv_analysis_all.get('M5', {})

            # 5. تحليل الأخبار
            news = news_analyzer.analyze()
            self.last_news = news

            # 6. تحليل السيولة
            liquidity = liquidity_analyzer.analyze(summary)
            self.last_liquidity = liquidity

            # 7. جلب الصفقات
            positions = self.mt5.get_position_summary()

            # 8. تحليل الأنماط
            pattern_analysis = self.memory.analyze_patterns()
            memory = self.memory.get_successful(10)

            # 9. استدعاء الذكاء الاصطناعي
            signal, reason, confidence, analysis = self.ai.analyze(
                summary, memory, positions, market_open,
                technical, adv_analysis_all.get('M5', {}), news, liquidity,
                overall_trend, pattern_analysis
            )

            self.last_analysis = analysis

            logger.info(f"🤖 القرار: {signal} (ثقة: {confidence:.0%})")
            logger.info(f"📝 التبرير: {reason}")

            # 10. إرسال الإشعارات
            has_position = positions.get('has_positions', False)

            if has_position:
                status = self.orders.get_status()
                if status['status'] == 'OPEN':
                    ticket = positions['positions'][0]['ticket']
                    status['breakeven'] = self.risk_manager.is_breakeven_protected(ticket)
                    status['trailing'] = self.risk_manager._trailing_active.get(ticket, False)
                    status['ticket'] = ticket
                    status['lot'] = positions['positions'][0]['volume']

                    telegram.send_position_update(status, analysis, overall_trend)

                    if signal in ['CLOSE', 'SCALE_IN']:
                        telegram.send_decision(signal, reason, confidence)
            else:
                telegram.send_decision(signal, reason, confidence)

            # 11. حفظ في الذاكرة
            if signal != 'WAIT':
                ticket = None
                if positions.get('has_positions', False) and positions['positions']:
                    ticket = positions['positions'][0]['ticket']
                pattern = technical.get('patterns', [{}])[0].get('type', '') if technical.get('patterns') else ''

                rsi_at_entry = adv_analysis_all.get('M5', {}).get('rsi', {}).get('value', 50)
                macd_at_entry = adv_analysis_all.get('M5', {}).get('macd', {}).get('crossover', 'محايد')
                liquidity_level = liquidity.get('liquidity_level', 'متوسطة')
                overall_trend_str = overall_trend.get('overall_trend', 'محايد')

                self.record_id = self.memory.save(
                    signal, reason, entry=None, ticket=ticket,
                    pattern=pattern, pattern_strength=0,
                    news=news.get('impact', ''), sentiment=0.5,
                    confidence=confidence, indicators="{}",
                    overall_trend=overall_trend_str,
                    rsi_at_entry=rsi_at_entry,
                    macd_at_entry=macd_at_entry,
                    liquidity_level=liquidity_level,
                    timeframes_agreement=overall_trend.get('bullish_count', 0) + overall_trend.get('bearish_count', 0)
                )

            # 12. تنفيذ القرار فقط في دورة التشغيل المستقلة؛ التحليل اليدوي لا يفتح صفقات.
            if allow_execution:
                self._execute(signal, reason, confidence, adv_analysis_all.get('M5', {}), overall_trend, pattern_analysis)
            else:
                logger.info("🔎 تحليل يدوي فقط: لم يتم إرسال أي أمر تداول.")

            logger.info("✅ اكتملت الدورة")
            logger.info("━" * 30)

        except Exception as e:
            logger.error(f"خطأ في الدورة: {e}")
            telegram.send_error(str(e))

    def _check_news_entry_guard(self, signal: str) -> Tuple[bool, str]:
        """Check only new entries/scales; never block position management/CLOSE."""
        if not self.news_risk_guard.affects_new_entries(signal):
            return True, "Position management is not blocked by the news entry guard."
        now_utc = datetime.now(tz=ZoneInfo("UTC"))
        events = self.news_store.list_events(
            now_utc - timedelta(hours=12), now_utc + timedelta(hours=24)
        )
        cache_age = self.news_store.cache_age_seconds(now_utc)
        calendar_fresh = cache_age is not None and cache_age <= MITS_NEWS_CACHE_MAX_AGE_SECONDS

        current_spread = baseline_spread = current_volatility = baseline_volatility = None
        try:
            if self.mt5.connected and mt5 is not None:
                symbol = self.mt5.symbol
                info = mt5.symbol_info(symbol)
                tick = mt5.symbol_info_tick(symbol)
                if info and tick and float(info.point) > 0:
                    observed = self.execution_quality.observe_spread(float(tick.bid), float(tick.ask), float(info.point))
                    current_spread = float(observed["spread_points"])
                    # Baseline excludes the just-added observation when possible.
                    history = list(self.execution_quality.spreads)[:-1]
                    if len(history) >= 10:
                        baseline_spread = float(np.median(history))
                rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 1, 100)
                if rates is not None and len(rates) >= 40:
                    vol_frame = pd.DataFrame(rates)
                    tr = pd.concat([
                        vol_frame["high"] - vol_frame["low"],
                        (vol_frame["high"] - vol_frame["close"].shift(1)).abs(),
                        (vol_frame["low"] - vol_frame["close"].shift(1)).abs(),
                    ], axis=1).max(axis=1)
                    atr_hist = tr.rolling(14).mean().dropna()
                    if len(atr_hist) >= 20:
                        current_volatility = float(atr_hist.iloc[-1])
                        baseline_volatility = float(atr_hist.iloc[:-1].tail(50).median())
        except Exception as exc:
            logger.warning("News guard market stability inputs unavailable: %s", exc.__class__.__name__)

        return self.news_risk_guard.can_open_new_trade(
            symbol=self.mt5.symbol,
            now=now_utc,
            events=events,
            calendar_fresh=calendar_fresh,
            current_spread=current_spread,
            baseline_spread=baseline_spread,
            current_volatility=current_volatility,
            baseline_volatility=baseline_volatility,
        )

    def _execute(self, signal: str, reason: str, confidence: float,
                 adv_analysis: Dict = None, overall_trend: Dict = None,
                 pattern_analysis: Dict = None):
        positions = self.mt5.get_open_positions()
        has_position = len(positions) > 0

        # V8 Alpha is analysis-first. Orders are locked by default and can only
        # be explicitly unlocked for a DEMO account (never REAL) via environment.
        if signal in ("BUY", "SELL", "SCALE_IN") and not current_demo_orders_allowed(mt5):
            logger.warning("MITS V8 Alpha: order execution locked. Enable DEMO-only testing explicitly; REAL accounts remain blocked.")
            return

        # News Risk Guard blocks new entries/scales only. Existing positions and CLOSE remain manageable.
        if signal in ("BUY", "SELL", "SCALE_IN"):
            allowed, news_reason = self._check_news_entry_guard(signal)
            if not allowed:
                logger.warning("MITS News Risk Guard blocked entry: %s", news_reason)
                return

        # Daily PnL guard blocks new entries/scale-ins only; CLOSE remains available.
        if signal in ("BUY", "SELL", "SCALE_IN"):
            guard_cfg = self.daily_pnl_guard.status()
            if guard_cfg.get("daily_loss_limit", 0) > 0 or guard_cfg.get("daily_profit_target", 0) > 0:
                pnl_report = build_daily_report(mt5, self)
                was_halted = bool(guard_cfg.get("halted"))
                pnl_state = self.daily_pnl_guard.evaluate(pnl_report)
                if pnl_state.get("blocked"):
                    block_reason = pnl_state.get("reason") or "بيانات PnL غير مكتملة؛ تم منع فتح صفقات جديدة احتياطياً."
                    logger.warning("Daily PnL Governor blocked entry: %s", block_reason)
                    if pnl_state.get("halted") and not was_halted:
                        telegram.send_error("🛑 MITS Daily PnL Governor: " + str(pnl_state.get("reason", "تم بلوغ الحد اليومي")))
                    return

        autotrading = self.mt5.get_autotrading_status()
        if not autotrading:
            logger.warning("⚠️ التداول الآلي معطل في MetaTrader 5")
            return


        # ✅ شروط أكثر صرامة من v5.0
        if signal in ['BUY', 'SELL'] and confidence < CONFIDENCE_THRESHOLD:
            logger.info(f"⏳ الثقة منخفضة ({confidence:.0%} < {CONFIDENCE_THRESHOLD:.0%})")
            return

        # ✅ التحقق من الاتجاه العام
        if signal in ['BUY', 'SELL'] and overall_trend:
            overall = overall_trend.get('overall_trend', 'محايد')
            if signal == 'BUY' and overall in ['هابط', 'هابط قوي']:
                logger.info(f"⏳ الاتجاه {overall} لا يدعم الشراء")
                return
            if signal == 'SELL' and overall in ['صاعد', 'صاعد قوي']:
                logger.info(f"⏳ الاتجاه {overall} لا يدعم البيع")
                return

        # ✅ التحقق من RSI الصارم (من v5.0)
        if signal in ['BUY', 'SELL'] and adv_analysis:
            rsi = adv_analysis.get('rsi', {}).get('value', 50)
            if signal == 'BUY' and rsi > self.risk_manager.RSI_ENTRY_MAX:
                logger.info(f"⏳ RSI مرتفع ({rsi:.1f}) - تجنب الشراء")
                return
            if signal == 'SELL' and rsi < self.risk_manager.RSI_ENTRY_MIN:
                logger.info(f"⏳ RSI منخفض ({rsi:.1f}) - تجنب البيع")
                return

        # ✅ التحقق من النمط
        if signal in ['BUY', 'SELL'] and pattern_analysis and self.last_technical:
            patterns = self.last_technical.get('patterns', [])
            if patterns:
                current_pattern = patterns[0].get('type', '')
                if current_pattern in pattern_analysis:
                    success_rate = pattern_analysis[current_pattern]['success_rate']
                    if success_rate < 0.4:
                        logger.info(f"⏳ تجنب {signal} - النمط {current_pattern} فاشل")
                        return

        if has_position:
            if signal == 'CLOSE':
                self._close_position()
            elif signal == 'SCALE_IN':
                self._scale_in(confidence, adv_analysis, overall_trend)
            return

        if signal == 'BUY' or signal == 'SELL':
            self._open_trade(signal, reason, adv_analysis, overall_trend)

    def _open_trade(self, signal: str, reason: str, adv_analysis: Dict = None, overall_trend: Dict = None):
        balance = self.mt5.get_balance()
        if balance < MINIMUM_BALANCE:
            logger.warning(f"⚠️ الرصيد منخفض: ${balance}")
            return

        tick = mt5.symbol_info_tick(MT5_SYMBOL)
        if not tick:
            logger.error("❌ فشل جلب السعر")
            return

        symbol_info = mt5.symbol_info(MT5_SYMBOL)
        point = symbol_info.point if symbol_info else 0.01

        # ✅ التحقق من السبريد
        spread_points = (tick.ask - tick.bid) / point
        if spread_points > MAX_ALLOWED_SPREAD:
            logger.warning(f"⚠️ السبريد مرتفع ({spread_points:.0f} نقطة)")
            return

        entry = tick.ask if signal == 'BUY' else tick.bid

        # ✅ استخدام وقف الخسارة المحسن (1500 نقطة)
        sl = self.risk_manager.dynamic_stop_loss(entry, signal.lower())
        tp = 0.0

        # ✅ حساب اللوت المحسن
        lot = self.risk_manager.calculate_lot(balance)

        logger.info(f"📊 فتح {signal} (v6.0):")
        logger.info(f"   💰 الدخول: {entry:.2f}")
        logger.info(f"   🛑 الستوب: {sl:.2f}")
        logger.info(f"   📦 اللوت: {lot}")

        success, ticket, error_msg = self.orders.open(signal.lower(), lot, sl, 0)
        if success:
            self.open_time = datetime.now()

            self.highest_prices[ticket] = entry
            self.lowest_prices[ticket] = entry
            self.position_entry_prices[ticket] = entry
            self.position_types[ticket] = signal.upper()

            self.risk_manager.update_price_tracking(ticket, entry, 0)

            logger.info(f"✅ فتح {signal} - {lot} لوت")

            trend_str = overall_trend.get('overall_trend', 'محايد') if overall_trend else 'محايد'
            telegram.send_trade_opened(signal, lot, entry, ticket, trend_str)

            if self.record_id:
                self.memory.update(self.record_id, entry, 0, 0, 'OPEN')
        else:
            logger.error(f"❌ فشل فتح الصفقة: {error_msg}")
            telegram.send_error(error_msg)

    def _scale_in(self, confidence: float, adv_analysis: Dict = None, overall_trend: Dict = None):
        status = self.orders.get_status()
        if status['status'] != 'OPEN':
            return

        positions = self.mt5.get_open_positions()
        if not positions:
            return

        first_pos = positions[0]
        pos_type = status.get('type', 'buy').lower()

        symbol_info = mt5.symbol_info(MT5_SYMBOL)
        point = symbol_info.point if symbol_info else 0.01

        if pos_type == 'buy':
            current_points = (status.get('current', 0) - status.get('entry', 0)) / point
        else:
            current_points = (status.get('entry', 0) - status.get('current', 0)) / point

        # ✅ استخدام شروط التعزيز الصارمة (من v5.0)
        should_scale, scale_reason = self.risk_manager.should_scale(
            points=current_points,
            confidence=confidence,
            count=status.get('scaling', 0),
            adv_analysis=adv_analysis,
            overall_trend=overall_trend,
            positions=positions
        )

        if should_scale:
            logger.info(f"✅ {scale_reason}")

            if not self.risk_manager.check_breakeven(first_pos):
                self.orders.move_sl_to_breakeven(first_pos['ticket'], first_pos['price_open'])
                self.risk_manager.mark_breakeven_applied(first_pos['ticket'])

            # ✅ حساب نصف لوت
            scale_lot = self.risk_manager.calculate_scale_lot(first_pos['volume'])
            scale_lot = max(scale_lot, 0.01)

            if pos_type == 'buy':
                sl_price = first_pos['price_open'] - (self.risk_manager.STOP_LOSS_POINTS * point)
            else:
                sl_price = first_pos['price_open'] + (self.risk_manager.STOP_LOSS_POINTS * point)

            sl_price = round(sl_price, 2)

            success = self.orders.scale_in(scale_lot, sl_price)
            if success:
                logger.info(f"✅ تعزيز: {scale_lot} لوت")
                telegram.send(f"📊 تعزيز بـ {scale_lot} لوت (ربح {current_points:.0f} نقطة)")
        else:
            logger.info(f"⏳ {scale_reason}")

    def _close_position(self):
        status = self.orders.get_status()
        if status['status'] != 'OPEN':
            return

        points = status['points']
        percent = status.get('profit_percent', 0.0)
        ticket = status.get('ticket', None)

        if self.orders.close_all():
            for t in list(self.highest_prices.keys()):
                self.risk_manager.clear_tracking(t)
            self.highest_prices.clear()
            self.lowest_prices.clear()
            self.position_entry_prices.clear()
            self.position_types.clear()

            if self.record_id:
                self.memory.update(self.record_id, status['current'], points, percent,
                                   'WIN' if points > 0 else 'LOSS')

            emoji = "✅" if points > 0 else "❌"
            profit = points * 0.01
            logger.info(f"{emoji} مغلقة - {points:.0f} نقطة ({percent:.2f}%)")

            reason = "انعكاس الاتجاه" if points > 0 else "ضرب الستوب"
            telegram.send_trade_closed(ticket, points, percent, profit, reason)

            self.record_id = None

    def set_dashboard(self, dashboard):
        self.dashboard = dashboard

# ===================================================================
# 18. الواجهة الرسومية
# ===================================================================

class Dashboard:
    def __init__(self, root, system):
        self.root = root
        self.system = system
        self.log_count = 0
        self._closing = False

        self.root.title("🚀 MITS v6.0 - التوليفة الذهبية النهائية")
        self.root.geometry("1400x1050")
        self.root.configure(bg="#1e1e2e")

        self._setup_ui()
        self.root.after(500, self._update_status_loop)
        self.root.after(500, self._update_countdown_loop)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _create_scrollable_tab(self, parent):
        """Create a vertically scrollable page while keeping nested Text widgets usable."""
        shell = ttk.Frame(parent)
        canvas = tk.Canvas(shell, highlightthickness=0, borderwidth=0, yscrollincrement=24)
        scrollbar = ttk.Scrollbar(shell, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        content = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=content, anchor="nw")

        def _sync_scroll_region(_event=None):
            bbox = canvas.bbox("all")
            if bbox:
                canvas.configure(scrollregion=bbox)

        def _sync_content_width(event):
            canvas.itemconfigure(window_id, width=max(1, event.width))
            _sync_scroll_region()

        content.bind("<Configure>", _sync_scroll_region, add="+")
        canvas.bind("<Configure>", _sync_content_width, add="+")

        # Use one application-level wheel handler; it scrolls the page only when the
        # pointer is over a page container, never when the pointer is over a Text box.
        if not hasattr(self, "_scroll_canvases"):
            self._scroll_canvases = []
            self._scroll_targets = {}
            self._scroll_after_ids = {}
            self._scroll_wheel_remainder = 0.0
        if not getattr(self, "_scroll_wheel_bound", False):
            self.root.bind_all("<MouseWheel>", self._on_page_mousewheel, add="+")
            self.root.bind_all("<Button-4>", self._on_page_mousewheel, add="+")
            self.root.bind_all("<Button-5>", self._on_page_mousewheel, add="+")
            self._scroll_wheel_bound = True
        self._scroll_canvases.append(canvas)

        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        return shell, content, canvas

    def _canvas_for_widget(self, widget):
        while widget is not None:
            if widget in getattr(self, "_scroll_canvases", []):
                return widget
            widget = getattr(widget, "master", None)
        return None

    def _on_page_mousewheel(self, event):
        # Let ScrolledText/Text/Treeview retain their own scrolling behavior.
        if isinstance(event.widget, (tk.Text, tk.Listbox, ttk.Treeview)):
            return None
        canvas = self._canvas_for_widget(event.widget)
        if canvas is None:
            return None

        if getattr(event, "num", None) == 4:
            units = -3
        elif getattr(event, "num", None) == 5:
            units = 3
        else:
            delta = float(getattr(event, "delta", 0) or 0)
            if delta == 0:
                return "break"
            self._scroll_wheel_remainder += (-delta / 120.0) * 3.0
            units = int(self._scroll_wheel_remainder)
            self._scroll_wheel_remainder -= units
        if units:
            self._animate_page_scroll(canvas, units)
        return "break"

    def _animate_page_scroll(self, canvas, units):
        bbox = canvas.bbox("all")
        if not bbox:
            return
        total_height = max(1, bbox[3] - bbox[1])
        current = canvas.yview()[0]
        target = self._scroll_targets.get(canvas, current)
        target = max(0.0, min(1.0, target + (units * 24.0 / total_height)))
        self._scroll_targets[canvas] = target
        if canvas in self._scroll_after_ids:
            return

        def _step():
            if not canvas.winfo_exists():
                self._scroll_after_ids.pop(canvas, None)
                self._scroll_targets.pop(canvas, None)
                return
            current_view = canvas.yview()[0]
            desired = self._scroll_targets.get(canvas, current_view)
            difference = desired - current_view
            if abs(difference) < 0.001:
                canvas.yview_moveto(desired)
                self._scroll_after_ids.pop(canvas, None)
                return
            canvas.yview_moveto(current_view + difference * 0.38)
            self._scroll_after_ids[canvas] = self.root.after(12, _step)

        self._scroll_after_ids[canvas] = self.root.after(1, _step)

    def _setup_ui(self):
        self.main_notebook = ttk.Notebook(self.root)
        self.main_notebook.pack(fill="both", expand=True)
        self.home_tab_shell, self.home_tab, self.home_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.ai_tab_shell, self.ai_tab, self.ai_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.agent_tab_shell, self.agent_tab, self.agent_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.telegram_tab_shell, self.telegram_tab, self.telegram_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.whatsapp_tab_shell, self.whatsapp_tab, self.whatsapp_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.risk_tab_shell, self.risk_tab, self.risk_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.main_notebook.add(self.home_tab_shell, text="الرئيسية")
        self.main_notebook.add(self.ai_tab_shell, text="مزودو الذكاء الاصطناعي")
        self.main_notebook.add(self.agent_tab_shell, text="وكيل MITS المحلي")
        self.main_notebook.add(self.telegram_tab_shell, text="Telegram")
        self.main_notebook.add(self.whatsapp_tab_shell, text="WhatsApp")
        self.main_notebook.add(self.risk_tab_shell, text="حماية رأس المال")
        control = ttk.LabelFrame(self.home_tab, text="🎛️ التحكم", padding=10)
        self.control_frame = control
        control.pack(fill="x", padx=10, pady=5)

        ttk.Label(control, text="مزود الذكاء:").grid(row=0, column=0, padx=5)
        self.ai_provider_status_label = ttk.Label(control,
                  text=f"AI: {getattr(self.system.ai, 'provider', 'غير محدد')} / {getattr(self.system.ai, 'model', '')}",
                  font=("Arial", 10, "bold"), foreground="#a6e3a1")
        self.ai_provider_status_label.grid(row=0, column=1, padx=5)

        self.connect_btn = ttk.Button(control, text="🔗 اتصال MT5", command=self._connect)
        self.connect_btn.grid(row=0, column=2, padx=5)

        self.start_btn = ttk.Button(control, text="▶️ تشغيل V8 Alpha", command=self._start, state="disabled")
        self.start_btn.grid(row=0, column=3, padx=5)

        self.stop_btn = ttk.Button(control, text="⏹️ إيقاف", command=self._stop, state="disabled")
        self.stop_btn.grid(row=0, column=4, padx=5)

        self.test_buy_btn = ttk.Button(control, text="🧪 BUY TEST", command=self._test_buy)
        self.test_buy_btn.grid(row=0, column=5, padx=5)

        self.test_sell_btn = ttk.Button(control, text="🧪 SELL TEST", command=self._test_sell)
        self.test_sell_btn.grid(row=0, column=6, padx=5)

        self.balance_label = ttk.Label(control, text="💰 الرصيد: --")
        self.balance_label.grid(row=0, column=7, padx=20)

        # حالة النظام
        status_frame = ttk.LabelFrame(self.home_tab, text="💓 حالة النظام v6.0", padding=10)
        status_frame.pack(fill="x", padx=10, pady=5)

        self.status_indicators = {}
        indicators = [
            ("status", "الحالة: ⚪ متوقف"),
            ("heartbeat", "💓 النبض: 0"),
            ("market", "📊 السوق: ⚪"),
            ("autotrading", "⚙️ التداول: ⚪"),
            ("account", "الحساب: غير معروف"),
            ("account_risk", "تراجع الحساب: 0.0% / حد 50%"),
            ("trend", "📈 الاتجاه: ⚪ محايد"),
            ("pattern", "📊 النمط: ⚪ لا يوجد"),
            ("news", "📰 الأخبار: ⚪ محايد"),
            ("telegram", "📱 Telegram: ⚪"),
            ("whatsapp", "WhatsApp: ⚪"),
            ("rsi", "📊 RSI: ⚪ 50"),
            ("macd", "📈 MACD: ⚪ محايد"),
            ("last_analysis", "⏰ آخر تحليل: --"),
            ("analysis_count", "📊 التحليلات: 0"),
            ("positions_count", "📈 الصفقات: 0")
        ]

        for i, (key, text) in enumerate(indicators):
            label = ttk.Label(status_frame, text=text, font=("Arial", 9))
            label.grid(row=0, column=i, padx=6, pady=5)
            self.status_indicators[key] = label

        if TELEGRAM_ENABLED:
            self.status_indicators["telegram"].config(text="📱 Telegram: 🟢 مفعل")

        # عداد التحليل
        timer_frame = ttk.LabelFrame(self.home_tab, text="⏱️ عداد التحليل التالي", padding=10)
        timer_frame.pack(fill="x", padx=10, pady=5)

        self.timer_label = ttk.Label(timer_frame, text="⏳ 00:00", font=("Arial", 24, "bold"), foreground="#89b4fa")
        self.timer_label.pack(pady=5)

        self.timer_progress = ttk.Progressbar(timer_frame, length=400, mode="determinate", maximum=300)
        self.timer_progress.pack(pady=5)

        # السجلات
        log_frame = ttk.LabelFrame(self.home_tab, text="📋 سجلات النظام", padding=10)
        log_frame.pack(fill="x", padx=10, pady=5)

        log_container = ttk.Frame(log_frame)
        log_container.pack(fill="x", pady=5)

        self.log_text = scrolledtext.ScrolledText(log_container, height=10, font=("Consolas", 10),
                                                   bg="#1e1e2e", fg="#cdd6f4", wrap=tk.WORD)
        self.log_text.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(log_container, orient="vertical", command=self.log_text.yview)
        scrollbar.pack(side="right", fill="y")
        self.log_text.config(yscrollcommand=scrollbar.set)

        self.log_text.tag_config("SUCCESS", foreground="#a6e3a1")
        self.log_text.tag_config("WARNING", foreground="#f9e2af")
        self.log_text.tag_config("ERROR", foreground="#f38ba8")
        self.log_text.tag_config("INFO", foreground="#89b4fa")
        self.log_text.tag_config("DECISION", foreground="#cba6f7")
        self.log_text.tag_config("TRADE", foreground="#a6e3a1")

        log_controls = ttk.Frame(log_frame)
        log_controls.pack(fill="x", pady=5)

        self.clear_log_btn = ttk.Button(log_controls, text="🗑️ مسح", command=self._clear_logs)
        self.clear_log_btn.pack(side="left", padx=5)

        self.export_log_btn = ttk.Button(log_controls, text="📤 تصدير", command=self._export_logs)
        self.export_log_btn.pack(side="left", padx=5)

        self.log_count_label = ttk.Label(log_controls, text="📊 السجلات: 0")
        self.log_count_label.pack(side="right", padx=5)

        # التحليل
        analysis_frame = ttk.LabelFrame(self.home_tab, text="📊 مركز التحليل الفني والأخبار والقرار", padding=10)
        analysis_frame.configure(height=520)
        analysis_frame.pack(fill="both", expand=True, padx=10, pady=8)
        analysis_frame.pack_propagate(False)

        paned = ttk.PanedWindow(analysis_frame, orient="horizontal")
        paned.pack(fill="both", expand=True)

        left_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=1)

        tech_frame = ttk.LabelFrame(left_frame, text="📈 التحليل الفني", padding=10)
        tech_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.tech_text = scrolledtext.ScrolledText(tech_frame, height=12, font=("Consolas", 10),
                                                    bg="#2d2d3d", fg="#a6e3a1", wrap=tk.WORD)
        self.tech_text.pack(fill="both", expand=True, ipadx=3, ipady=3)
        self.tech_text.insert("1.0", "بانتظار أول قراءة فنية من MT5.\nسيظهر هنا الرمز والإطار الزمني وآخر شمعة مغلقة وحالة السوق ومستويات البنية الفنية.\nاتصل بحساب DEMO ثم اضغط تحديث التحليل أو شغّل دورة التحليل.")

        news_frame = ttk.LabelFrame(left_frame, text="📰 الأخبار", padding=10)
        news_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.news_text = scrolledtext.ScrolledText(news_frame, height=8, font=("Consolas", 10),
                                                   bg="#2d2d3d", fg="#f9e2af", wrap=tk.WORD)
        self.news_text.pack(fill="both", expand=True, ipadx=3, ipady=3)
        self.news_text.insert("1.0", "لم يتم تحميل أخبار اليوم بعد. استورد تقويم الأخبار من تبويب ذكاء الذهب الكمي أو اضبط مصدر الأخبار الاختياري.\nسيظهر هنا ملخص الأخبار، بينما يبقى الشريط السفلي ظاهراً دائماً.")
        self.news_text.tag_config("LOW", foreground="#60a5fa")
        self.news_text.tag_config("MEDIUM", foreground="#facc15")
        self.news_text.tag_config("HIGH", foreground="#f87171")

        right_frame = ttk.Frame(paned)
        paned.add(right_frame, weight=1)

        decision_frame = ttk.LabelFrame(right_frame, text="🤖 قرار AI v6.0", padding=10)
        decision_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.decision_text = scrolledtext.ScrolledText(decision_frame, height=14, font=("Consolas", 10),
                                                       bg="#1e1e2e", fg="#cdd6f4", wrap=tk.WORD)
        self.decision_text.pack(fill="both", expand=True, ipadx=3, ipady=3)
        self.decision_text.insert("1.0", "لا يوجد قرار تحليل بعد. لن يصدر قرار إلا بعد اكتمال دورة التحليل وتوفر بيانات صالحة.\nتذكير: نسخة Alpha لا تفتح صفقات حقيقية.")

        positions_frame = ttk.LabelFrame(right_frame, text="📊 الصفقات", padding=10)
        positions_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.positions_text = scrolledtext.ScrolledText(positions_frame, height=6, font=("Consolas", 10),
                                                        bg="#1e1e2e", fg="#f9e2af", wrap=tk.WORD)
        self.positions_text.pack(fill="both", expand=True, ipadx=3, ipady=3)
        self.positions_text.insert("1.0", "حالة المراكز: بانتظار بيانات MT5.\nإذا لم توجد صفقات مفتوحة فسيظهر ذلك صراحة هنا.")

        self._build_ai_provider_tab()
        self._build_agent_tab()
        self._build_telegram_tab()
        self._build_whatsapp_tab()
        self._build_risk_tab()

    def _build_ai_provider_tab(self):
        outer = ttk.Frame(self.ai_tab, padding=12)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="مركز مزودي الذكاء الاصطناعي — اختر المزود، اكتب اسم النموذج والمفتاح، ثم اختبر الاتصال.",
                  font=("Arial", 11, "bold")).pack(anchor="e", pady=(0,8))
        ttk.Button(outer, text="طلب تحليل السوق الآن (دون تنفيذ صفقة)",
                   command=self._request_manual_analysis).pack(anchor="e", pady=(0,8))
        canvas = tk.Canvas(outer, highlightthickness=0, bg="#1e1e2e")
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)
        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.ai_provider_rows = {}
        saved = _load_ai_settings()
        for provider, spec in AI_PROVIDERS.items():
            row = ttk.LabelFrame(scroll_frame, text=provider, padding=7)
            row.pack(fill="x", padx=5, pady=4)
            cfg = saved.get(provider, {})
            model_var = tk.StringVar(value=cfg.get("model", spec["model"]))
            key_var = tk.StringVar(value="")
            url_var = tk.StringVar(value=cfg.get("base_url", spec["base_url"]))
            ttk.Label(row, text="Model").grid(row=0,column=0,padx=3,sticky="e")
            ttk.Entry(row, textvariable=model_var, width=29).grid(row=0,column=1,padx=3,sticky="ew")
            ttk.Label(row, text="API Key").grid(row=0,column=2,padx=3,sticky="e")
            ttk.Entry(row, textvariable=key_var, width=34, show="•").grid(row=0,column=3,padx=3,sticky="ew")
            ttk.Label(row, text="Endpoint").grid(row=1,column=0,padx=3,sticky="e")
            ttk.Entry(row, textvariable=url_var, width=60).grid(row=1,column=1,columnspan=3,padx=3,sticky="ew")
            ttk.Button(row, text="الحصول على API", command=lambda u=spec["portal"]: __import__("webbrowser").open(u)).grid(row=0,column=4,padx=3)
            status = ttk.Label(row, text="غير مختبر")
            status.grid(row=1,column=4,padx=3)
            ttk.Button(row, text="اختبار وحفظ وتفعيل", command=lambda p=provider,m=model_var,k=key_var,u=url_var,s=status: self._test_and_activate_provider(p,m,k,u,s)).grid(row=0,column=5,rowspan=2,padx=4)
            self.ai_provider_rows[provider] = (model_var,key_var,url_var,status)

    def _test_and_activate_provider(self, provider, model_var, key_var, url_var, status_label):
        model, api_key, base_url = model_var.get().strip(), key_var.get().strip(), url_var.get().strip()
        status_label.config(text="جارٍ الاختبار...")
        def task():
            ok, message = _test_ai_provider(provider, model, api_key, base_url)
            def finish():
                if not ok:
                    status_label.config(text="فشل الاختبار")
                    messagebox.showerror("اختبار مزود AI", message)
                    return
                secure_ok, secure_error = _secure_set_secret("ai:" + provider, api_key)
                if not secure_ok:
                    status_label.config(text="فشل حفظ المفتاح")
                    messagebox.showerror("تخزين آمن", "نجح الاتصال لكن تعذر تخزين المفتاح في مخزن النظام الآمن: " + secure_error)
                    return
                settings = _load_ai_settings()
                settings[provider] = {"model":model,"base_url":base_url}
                settings["active_provider"] = provider
                _save_ai_settings(settings)
                self.system.ai.provider = provider
                self.system.ai.model = model
                self.system.ai.base_url = base_url
                self.system.ai.api_key = api_key
                if hasattr(self, "ai_provider_status_label"):
                    self.ai_provider_status_label.config(text=f"AI: {provider} / {model}")
                status_label.config(text="متصل ومفعّل")
                self.log(f"تم تفعيل مزود AI: {provider} / {model}", "SUCCESS")
                messagebox.showinfo("اختبار مزود AI", message + "\\nتم حفظ المفتاح في مخزن بيانات الاعتماد الآمن وتفعيل المزود.")
            self.root.after(0, finish)
        threading.Thread(target=task,daemon=True).start()

    def _request_manual_analysis(self):
        if not self.system.mt5.connected:
            messagebox.showwarning("تحليل السوق", "اتصل بـ MetaTrader 5 أولاً.")
            return
        self.log("بدء تحليل يدوي — التنفيذ الآلي لن يُستدعى من هذا الطلب.", "INFO")
        threading.Thread(target=lambda: self.system.analysis_cycle(allow_execution=False), daemon=True).start()

    def _build_agent_tab(self):
        outer = ttk.Frame(self.agent_tab, padding=12)
        outer.pack(fill="both", expand=True)

        header = ttk.LabelFrame(outer, text="MITS AI Agent — وكيل محلي يعمل دون إنترنت", padding=10)
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(header,
            text="المحرك المدمج يعمل محلياً ويجيب عن المعرفة المدعومة. يمكن اختيار Ollama اختيارياً إذا كان نموذج محلي مثبتاً مسبقاً.",
            wraplength=1100, justify="right").pack(anchor="e", fill="x")
        self.agent_status_label = ttk.Label(header, text="الحالة: المحرك المحلي المدمج جاهز — لا يحتاج إنترنت", foreground="#a6e3a1")
        self.agent_status_label.pack(anchor="e", pady=(5, 0))

        settings = ttk.Frame(header)
        settings.pack(fill="x", pady=(8, 0))
        self.agent_use_ollama_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings, text="استخدام نموذج Ollama محلي عند توفره", variable=self.agent_use_ollama_var).pack(side="right", padx=5)
        ttk.Label(settings, text="اسم النموذج:").pack(side="right", padx=(12, 3))
        self.agent_ollama_model_var = tk.StringVar(value=LocalAgent.DEFAULT_OLLAMA_MODEL)
        ttk.Entry(settings, textvariable=self.agent_ollama_model_var, width=24).pack(side="right", padx=3)
        ttk.Button(settings, text="اختبار Ollama المحلي", command=self._agent_test_ollama).pack(side="right", padx=5)
        self.agent_use_provider_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings, text="تفسير التحليل بمزود AI السحابي المحدد", variable=self.agent_use_provider_var).pack(side="right", padx=8)
        ttk.Button(settings, text="مسح المحادثة", command=self._agent_clear_chat).pack(side="left", padx=5)

        tools_frame = ttk.LabelFrame(outer, text="أدوات الوكيل", padding=7)
        tools_frame.pack(fill="x", pady=(0, 8))
        self.agent_symbol_var = tk.StringVar(value=MT5_SYMBOL)
        ttk.Label(tools_frame, text="الرمز:").pack(side="right", padx=(6, 2))
        ttk.Entry(tools_frame, textvariable=self.agent_symbol_var, width=16).pack(side="right", padx=3)
        ttk.Button(tools_frame, text="تحليل الشارت محلياً", command=lambda: self._agent_run_quick("حلل الشارت")).pack(side="right", padx=4)
        ttk.Button(tools_frame, text="فحص الأعطال", command=lambda: self._agent_run_quick("افحص أعطال النظام")).pack(side="right", padx=4)
        ttk.Button(tools_frame, text="إصلاح آمن", command=lambda: self._agent_run_quick("حاول إصلاح الأعطال الآمنة")).pack(side="right", padx=4)
        ttk.Button(tools_frame, text="تقرير الأرباح والخسائر", command=lambda: self._agent_run_quick("اعرض تقرير الأرباح والخسائر اليوم")).pack(side="right", padx=4)

        chat_frame = ttk.LabelFrame(outer, text="المحادثة والأوامر", padding=8)
        chat_frame.pack(fill="both", expand=True)
        self.agent_chat_text = scrolledtext.ScrolledText(
            chat_frame, wrap=tk.WORD, font=("Arial", 11), bg="#11111b", fg="#cdd6f4",
            insertbackground="#cdd6f4", height=22, state="disabled")
        self.agent_chat_text.pack(fill="both", expand=True, padx=4, pady=4)
        self.agent_chat_text.tag_config("user", foreground="#89b4fa", spacing1=8, spacing3=5)
        self.agent_chat_text.tag_config("assistant", foreground="#a6e3a1", spacing1=8, spacing3=8)
        self.agent_chat_text.tag_config("system", foreground="#f9e2af", spacing1=5, spacing3=5)

        composer = ttk.Frame(outer)
        composer.pack(fill="x", pady=(8, 0))
        self.agent_input_var = tk.StringVar()
        self.agent_input_entry = ttk.Entry(composer, textvariable=self.agent_input_var, font=("Arial", 11))
        self.agent_input_entry.pack(side="right", fill="x", expand=True, padx=(0, 6))
        self.agent_input_entry.bind("<Return>", lambda event: self._agent_send())
        self.agent_send_button = ttk.Button(composer, text="إرسال", command=self._agent_send)
        self.agent_send_button.pack(side="right")

        disclaimer = ttk.Label(outer,
            text="الوكيل يستخدم بيانات MT5 أو ذاكرة الشموع المحلية للتحليل. يمكنه تشخيص الأعطال ومحاولة استعادة الاتصال الآمن؛ لا يعدل ملفات المصدر تلقائياً. تشغيل/إيقاف التداول يحتاج تأكيداً، وكل تنفيذ يبقى عبر Risk Governor.",
            wraplength=1100, justify="right", foreground="#f9e2af")
        disclaimer.pack(anchor="e", pady=(7, 0))
        self._agent_append("assistant",
            "مرحباً. أنا وكيل MITS المحلي. أعمل دون إنترنت، ويمكنني شرح مفاهيم التداول وقراءة حالة النظام والصفقات وآخر تحليل عندما تكون بيانات MT5 متاحة.\n"
            "جرّب: (ما حالة النظام؟) أو (اشرح SMC) أو (كيف أحسب المخاطرة؟).")

    def _agent_append(self, role, text):
        widget = getattr(self, "agent_chat_text", None)
        if widget is None:
            return
        widget.configure(state="normal")
        label = "أنت" if role == "user" else "وكيل MITS" if role == "assistant" else "النظام"
        tag = role if role in ("user", "assistant") else "system"
        widget.insert(tk.END, f"{label}:\n{text}\n\n", tag)
        widget.see(tk.END)
        widget.configure(state="disabled")

    def _agent_context_snapshot(self):
        context = {
            "mt5_connected": bool(getattr(self.system.mt5, "connected", False)),
            "account_type": getattr(self.system.mt5, "account_type", "غير معروف"),
            "symbol": getattr(self.system.mt5, "symbol", MT5_SYMBOL),
            "system_running": bool(getattr(self.system, "running", False)),
            "risk_tripped": bool(getattr(self.system.account_guard, "tripped", False)),
            "last_analysis": getattr(self.system, "last_analysis", None) or {},
            "positions": [],
            "daily_pnl_guard": self.system.daily_pnl_guard.status(),
        }
        try:
            pnl_report = build_daily_report(mt5, self.system)
            context["performance_report"] = pnl_report
            context["performance_report_text"] = format_daily_report(pnl_report)
        except Exception as exc:
            context["performance_report_text"] = f"تعذر إعداد تقرير الأداء: {exc.__class__.__name__}"
        if not context["mt5_connected"]:
            return context
        try:
            account = mt5.account_info()
            if account is not None:
                context.update({
                    "account_type": self.system.mt5.account_type,
                    "server": str(getattr(account, "server", "")),
                    "balance": float(getattr(account, "balance", 0.0)),
                    "equity": float(getattr(account, "equity", 0.0)),
                })
                high_water = float(getattr(self.system.account_guard, "high_water", 0.0) or 0.0)
                equity = context["equity"]
                context["drawdown"] = max(0.0, (high_water - equity) / high_water) if high_water > 0 else 0.0
            raw_positions = mt5.positions_get()
            magic = getattr(self.system.mt5, "magic", 123456)
            positions = []
            for position in (raw_positions or []):
                if int(getattr(position, "magic", -1)) != int(magic):
                    continue
                positions.append({
                    "symbol": str(getattr(position, "symbol", "")),
                    "type": "BUY" if int(getattr(position, "type", -1)) == getattr(mt5, "POSITION_TYPE_BUY", 0) else "SELL",
                    "volume": float(getattr(position, "volume", 0.0)),
                    "profit": float(getattr(position, "profit", 0.0)),
                    "sl": float(getattr(position, "sl", 0.0)),
                    "tp": float(getattr(position, "tp", 0.0)),
                })
            context["positions"] = positions
        except Exception as exc:
            context["context_warning"] = f"تعذر استكمال قراءة MT5: {exc}"
        return context

    def _agent_run_quick(self, prompt):
        if hasattr(self, "agent_symbol_var") and prompt == "حلل الشارت":
            prompt = f"حلل الشارت {self.agent_symbol_var.get().strip()} على الأطر D1 H4 H1 M15 M5"
        self.agent_input_var.set(prompt)
        self._agent_send()

    @staticmethod
    def _agent_market_request(message):
        raw = str(message or "")
        upper = raw.upper()
        frames = re.findall(r"\b(M5|M15|H1|H4|D1)\b", upper)
        if not frames:
            normalized = LocalAgent.normalize(raw)
            frame_aliases = [
                (("خمس دقائق", "خمسة دقائق", "5 دقائق"), "M5"),
                (("ربع ساعه", "15 دقيقه", "15 دقيقة"), "M15"),
                (("اربع ساعات", "4 ساعات"), "H4"),
                (("ساعه", "ساعة", "ساعة واحدة"), "H1"),
                (("يومي", "اليومي", "يوم"), "D1"),
            ]
            frames = [tf for aliases, tf in frame_aliases if any(alias in normalized for alias in aliases)]
        frames = list(dict.fromkeys(frames)) or ["D1", "H4", "H1", "M15", "M5"]
        known = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"]
        symbol = next((item for item in known if item in upper), None)
        if symbol is None:
            aliases = [
                (("الذهب", "ذهب"), "XAUUSD"), (("اليورو", "يورو"), "EURUSD"),
                (("الاسترليني", "الإسترليني", "الباوند", "الجنيه الاسترليني"), "GBPUSD"),
                (("الين", "دولار ين"), "USDJPY"), (("الفرنك",), "USDCHF"),
                (("الكندي", "دولار كندي"), "USDCAD"), (("الاسترالي", "الأسترالي"), "AUDUSD"),
                (("النيوزلندي", "النيوزيلندي"), "NZDUSD"),
            ]
            normalized = LocalAgent.normalize(raw)
            symbol = next((pair for names, pair in aliases if any(LocalAgent.normalize(n) in normalized for n in names)), None)
        if symbol == "XAUUSD":
            symbol = MT5_SYMBOL
        return symbol or MT5_SYMBOL, frames

    def _agent_control_command(self, message):
        normalized = LocalAgent.normalize(message)
        start_tokens = ("ابدأ التداول الان", "شغل التداول الان", "شغل التداول الالي الان", "ابدأ النظام الان", "start trading now")
        stop_tokens = ("اوقف التداول الان", "اوقف النظام الان", "عطل التداول الان", "stop trading now", "stop mits now")
        if any(token in normalized for token in start_tokens):
            if not self.system.mt5.connected:
                messagebox.showwarning("وكيل MITS", "يجب الاتصال بـ MT5 أولاً.")
                return True
            if self.system.account_guard.tripped:
                messagebox.showerror("وكيل MITS", "قاطع المخاطر HALTED. لا يمكن تشغيل التداول قبل مراجعة الحساب وإعادة ضبط القاطع يدوياً.")
                return True
            account_type = getattr(self.system.mt5, "account_type", "غير معروف")
            if not messagebox.askyesno("تأكيد تشغيل التداول", f"سيبدأ محرك التداول الحالي وقد يرسل أوامر إلى حساب {account_type}. هل تؤكد؟"):
                self._agent_append("system", "ألغيت عملية التشغيل.")
                return True
            if str(account_type).upper() == "REAL":
                from tkinter import simpledialog
                typed = simpledialog.askstring("تأكيد حساب حقيقي", "للتأكيد اكتب REAL:")
                if typed != "REAL":
                    self._agent_append("system", "لم يتم تشغيل التداول الحقيقي؛ لم يتم إدخال كلمة التأكيد.")
                    return True
            self._agent_append("system", f"تم قبول طلب تشغيل التداول على حساب {account_type}. يجري تشغيل محرك MITS الحالي...")
            def start_task():
                try:
                    self.system.start()
                    detail = "محرك التداول يعمل." if self.system.running else "لم يبدأ المحرك؛ راجع سجل MITS وقاطع المخاطر."
                except Exception as exc:
                    detail = f"فشل التشغيل: {exc.__class__.__name__}: {exc}"
                self.root.after(0, lambda: self._agent_append("assistant", detail))
            threading.Thread(target=start_task, name="MITS-Agent-Start", daemon=True).start()
            return True
        if any(token in normalized for token in stop_tokens):
            if messagebox.askyesno("تأكيد إيقاف MITS", "سيتم إيقاف دورة التداول الآلي. هذا لا يغلق الصفقات المفتوحة. هل تؤكد؟"):
                def stop_task():
                    try:
                        self.system.stop()
                        detail = "تم إيقاف محرك التداول. الصفقات المفتوحة لم تُغلق تلقائياً."
                    except Exception as exc:
                        detail = f"تعذر الإيقاف: {exc.__class__.__name__}: {exc}"
                    self.root.after(0, lambda: self._agent_append("assistant", detail))
                threading.Thread(target=stop_task, name="MITS-Agent-Stop", daemon=True).start()
            else:
                self._agent_append("system", "ألغيت عملية الإيقاف.")
            return True
        return False

    def _agent_send(self):
        message = self.agent_input_var.get().strip()
        if not message:
            return
        self.agent_input_var.set("")
        self._agent_append("user", message)
        normalized_message = LocalAgent.normalize(message)
        if "ارسل تقرير واتساب" in normalized_message or "ارسال تقرير واتساب" in normalized_message:
            if not whatsapp.enabled:
                self._agent_append("assistant", "WhatsApp غير مهيأ. افتح تبويب WhatsApp وأكمل الإعداد والاختبار أولاً.")
                return
            if not messagebox.askyesno("الوكيل — إرسال تقرير WhatsApp", "هل تريد إرسال تقرير الأداء الحالي إلى رقم WhatsApp المحفوظ؟"):
                self._agent_append("system", "لم يتم إرسال التقرير.")
                return
            report_text = format_daily_report(build_daily_report(mt5, self.system))
            def send_report_task():
                success, detail = whatsapp.send_template(report_text)
                answer = ("قبلت Meta التقرير للإرسال: " if success else "فشل إرسال تقرير WhatsApp: ") + detail
                self.root.after(0, lambda: self._agent_append("assistant", answer))
            threading.Thread(target=send_report_task, name="MITS-Agent-WhatsApp-Report", daemon=True).start()
            return
        if self._agent_control_command(message):
            return
        self.agent_send_button.configure(state="disabled")
        self.agent_status_label.configure(text="الحالة: ينفذ أدوات النظام ويحلل البيانات...", foreground="#f9e2af")
        use_ollama = bool(self.agent_use_ollama_var.get())
        use_provider = bool(self.agent_use_provider_var.get())
        model = self.agent_ollama_model_var.get().strip()

        def task():
            try:
                context = self._agent_context_snapshot()
                normalized = LocalAgent.normalize(message)
                if any(word in normalized for word in ("حلل", "تحليل الشارت", "تحليل الذهب", "حلل السوق")):
                    symbol, frames = self._agent_market_request(message)
                    market = self.system.market_analyst.analyze(symbol, frames, bars=400)
                    context["market_analysis"] = market
                    if use_provider and market.get("success"):
                        try:
                            context["provider_commentary"] = self.system.ai.explain_local_market_report(market)
                        except Exception as provider_exc:
                            context["provider_commentary_error"] = f"تعذر تفسير المزود: {provider_exc.__class__.__name__}: {provider_exc}"
                if any(word in normalized for word in ("افحص", "فحص النظام", "تشخيص", "الاعطال", "اعطال")):
                    diagnostics = self.system.doctor.diagnose(self.system)
                    context["diagnostics"] = diagnostics
                    context["diagnostics_text"] = SystemDoctor.format_report(diagnostics)
                if any(word in normalized for word in ("اصلح", "اصلاح", "صلح", "استعد الاتصال")):
                    repair = self.system.doctor.safe_repair(self.system)
                    context["repair_result"] = repair
                    context["diagnostics"] = self.system.doctor.diagnose(self.system)
                    context["diagnostics_text"] = SystemDoctor.format_report(context["diagnostics"])
                    context["diagnostics_text"] += "\n\nنتيجة الإصلاح الآمن:\n" + "\n".join(
                        f"{item['name']}: {item['status']} — {item['detail']}" for item in repair.get("actions", []))
                answer = self.system.agent.answer(message, context=context, use_ollama=use_ollama, model=model)
                if context.get("provider_commentary"):
                    answer += "\n\nتعليق مزود الذكاء الاصطناعي المحدد (مبني على التقرير المحلي):\n" + context["provider_commentary"]
                if context.get("provider_commentary_error"):
                    answer += "\n\n" + context["provider_commentary_error"]
            except Exception as exc:
                answer = f"حدث خطأ أثناء تنفيذ أدوات الوكيل: {exc.__class__.__name__}: {exc}"
            def finish():
                self._agent_append("assistant", answer)
                self.agent_send_button.configure(state="normal")
                self.agent_status_label.configure(text="الحالة: الوكيل جاهز — البيانات المحلية متاحة عند توفرها", foreground="#a6e3a1")
            try:
                self.root.after(0, finish)
            except Exception:
                pass
        threading.Thread(target=task, name="MITS-Agent-Task", daemon=True).start()

    def _agent_test_ollama(self):
        model = self.agent_ollama_model_var.get().strip()
        self.agent_status_label.configure(text="الحالة: يجري فحص Ollama على هذا الجهاز...", foreground="#f9e2af")
        def task():
            ok, info = self.system.agent.check_ollama(model)
            def finish():
                color = "#a6e3a1" if ok else "#f38ba8"
                self.agent_status_label.configure(text=("Ollama: " if ok else "Ollama غير متاح: ") + info, foreground=color)
                if not ok:
                    messagebox.showwarning("اختبار Ollama المحلي", info)
                else:
                    messagebox.showinfo("اختبار Ollama المحلي", info)
            self.root.after(0, finish)
        threading.Thread(target=task, daemon=True).start()

    def _agent_clear_chat(self):
        if not messagebox.askyesno("مسح المحادثة", "هل تريد حذف سجل محادثة الوكيل المحفوظ محلياً؟"):
            return
        try:
            self.system.agent.clear_history()
            self.agent_chat_text.configure(state="normal")
            self.agent_chat_text.delete("1.0", tk.END)
            self.agent_chat_text.configure(state="disabled")
            self._agent_append("system", "تم مسح سجل المحادثة المحلي.")
        except Exception as exc:
            messagebox.showerror("مسح المحادثة", str(exc))

    def _build_telegram_tab(self):
        frame = ttk.LabelFrame(self.telegram_tab, text="إعداد Telegram", padding=18)
        frame.pack(fill="x", padx=18, pady=18)
        ttk.Label(frame,text="Bot Token").grid(row=0,column=0,padx=6,pady=8,sticky="e")
        self.telegram_token_var = tk.StringVar()
        ttk.Entry(frame,textvariable=self.telegram_token_var,width=60,show="•").grid(row=0,column=1,padx=6,pady=8,sticky="ew")
        ttk.Label(frame,text="Chat ID").grid(row=1,column=0,padx=6,pady=8,sticky="e")
        self.telegram_chat_var = tk.StringVar()
        ttk.Entry(frame,textvariable=self.telegram_chat_var,width=60).grid(row=1,column=1,padx=6,pady=8,sticky="ew")
        ttk.Button(frame,text="حفظ واختبار Telegram",command=self._save_and_test_telegram).grid(row=2,column=1,padx=6,pady=12,sticky="e")
        ttk.Label(frame,text="يُخزّن Bot Token في مخزن بيانات الاعتماد الآمن لنظام التشغيل.").grid(row=3,column=1,padx=6,pady=4,sticky="e")
        frame.columnconfigure(1,weight=1)

    def _build_whatsapp_tab(self):
        outer = ttk.Frame(self.whatsapp_tab, padding=16)
        outer.pack(fill="both", expand=True)
        frame = ttk.LabelFrame(outer, text="إعداد WhatsApp Business Cloud API", padding=14)
        frame.pack(fill="x", padx=6, pady=6)

        saved = _load_whatsapp_settings()
        self.whatsapp_token_var = tk.StringVar(value="")
        self.whatsapp_phone_id_var = tk.StringVar(value=str(saved.get("phone_number_id", "")))
        self.whatsapp_recipient_var = tk.StringVar(value=str(saved.get("recipient", "")))
        self.whatsapp_api_version_var = tk.StringVar(value=str(saved.get("api_version", WhatsAppCloudNotifier.DEFAULT_API_VERSION)))
        self.whatsapp_template_var = tk.StringVar(value=str(saved.get("template_name", WhatsAppCloudNotifier.DEFAULT_TEMPLATE_NAME)))
        self.whatsapp_language_var = tk.StringVar(value=str(saved.get("language_code", WhatsAppCloudNotifier.DEFAULT_LANGUAGE_CODE)))
        self.whatsapp_mirror_var = tk.BooleanVar(value=bool(saved.get("mirror_notifications", False)))
        self.whatsapp_status_var = tk.StringVar(value=("مهيأ — التنبيهات الآلية مفعلة" if whatsapp.should_mirror() else "غير متصل / لم يتم التفعيل"))

        rows = [
            ("Access Token", self.whatsapp_token_var, True),
            ("Phone Number ID", self.whatsapp_phone_id_var, False),
            ("رقم المستلم الدولي", self.whatsapp_recipient_var, False),
            ("Graph API Version", self.whatsapp_api_version_var, False),
            ("اسم قالب التنبيه المعتمد", self.whatsapp_template_var, False),
            ("لغة القالب", self.whatsapp_language_var, False),
        ]
        for row, (label, variable, secret) in enumerate(rows):
            ttk.Label(frame, text=label).grid(row=row, column=0, padx=7, pady=6, sticky="e")
            ttk.Entry(frame, textvariable=variable, width=66, show="•" if secret else "").grid(
                row=row, column=1, padx=7, pady=6, sticky="ew")
        ttk.Label(frame, text="اترك Access Token فارغاً للإبقاء على الرمز المحفوظ في مخزن النظام الآمن.",
                  wraplength=760, justify="right").grid(row=6, column=1, padx=7, pady=(0, 7), sticky="e")
        ttk.Checkbutton(frame, text="إرسال إشعارات MITS تلقائياً إلى WhatsApp باستخدام قالب الرسائل",
                        variable=self.whatsapp_mirror_var).grid(row=7, column=1, padx=7, pady=7, sticky="e")
        self.whatsapp_periodic_report_var = tk.BooleanVar(value=bool(saved.get("periodic_report_enabled", False)))
        self.whatsapp_report_interval_var = tk.StringVar(value=str(saved.get("periodic_report_interval_hours", 24)))
        report_row = ttk.Frame(frame)
        report_row.grid(row=8, column=1, padx=7, pady=7, sticky="e")
        ttk.Checkbutton(report_row, text="تفعيل تقارير الأداء الدورية", variable=self.whatsapp_periodic_report_var).pack(side="right", padx=5)
        ttk.Label(report_row, text="كل (ساعة):").pack(side="right", padx=5)
        ttk.Entry(report_row, textvariable=self.whatsapp_report_interval_var, width=6).pack(side="right", padx=3)

        ttk.Label(frame, text="رسالة مخصصة (ترسل عبر القالب المعتمد):").grid(row=9, column=0, padx=7, pady=6, sticky="ne")
        self.whatsapp_custom_message = scrolledtext.ScrolledText(frame, height=3, width=75, wrap=tk.WORD)
        self.whatsapp_custom_message.grid(row=9, column=1, padx=7, pady=6, sticky="ew")
        buttons = ttk.Frame(frame)
        buttons.grid(row=10, column=1, padx=7, pady=10, sticky="e")
        ttk.Button(buttons, text="حفظ الإعدادات", command=self._save_whatsapp_settings).pack(side="right", padx=4)
        ttk.Button(buttons, text="اختبار الاتصال", command=self._test_whatsapp_connection).pack(side="right", padx=4)
        ttk.Button(buttons, text="إرسال تنبيه تجريبي", command=self._test_whatsapp_message).pack(side="right", padx=4)
        ttk.Button(buttons, text="إرسال الرسالة", command=self._send_whatsapp_custom_message).pack(side="right", padx=4)
        ttk.Button(buttons, text="إرسال تقرير أداء الآن", command=self._send_whatsapp_report_now).pack(side="right", padx=4)
        frame.columnconfigure(1, weight=1)

        status_frame = ttk.LabelFrame(outer, text="حالة WhatsApp", padding=12)
        status_frame.pack(fill="x", padx=6, pady=6)
        ttk.Label(status_frame, textvariable=self.whatsapp_status_var, font=("Arial", 10, "bold")).pack(anchor="e")
        ttk.Label(outer,
            text=("المتطلبات: Meta Business Portfolio + WhatsApp Business Account + رقم أعمال مسجل + "
                  "Access Token بصلاحية whatsapp_business_messaging. رقم المستلم يجب أن يكون قد وافق على تلقي الرسائل. "
                  "الإشعارات الآلية تستخدم قالباً معتمداً يحتوي متغير نص واحد في Body، مثال: تنبيه MITS: {{1}}. "
                  "لإرسال نص حر خارج نافذة خدمة العملاء، استخدم القوالب المعتمدة وفق سياسة Meta.\n"
                  "هذا التكامل للإرسال الصادر فقط؛ استقبال رسائل WhatsApp والرد عليها عبر Webhook غير مضاف في هذا الإصدار."),
            wraplength=980, justify="right").pack(anchor="e", padx=8, pady=8)
        ttk.Button(outer, text="فتح وثائق WhatsApp Cloud API الرسمية",
                   command=lambda: webbrowser.open("https://developers.facebook.com/documentation/business-messaging/whatsapp/overview")).pack(anchor="e", pady=6)

    def _collect_whatsapp_settings(self):
        token = self.whatsapp_token_var.get().strip() or _secure_get_secret("whatsapp:access_token")
        try:
            report_interval = int(self.whatsapp_report_interval_var.get().strip())
        except (ValueError, AttributeError):
            report_interval = 24
        if not 1 <= report_interval <= 168:
            raise ValueError("فترة التقرير الدورية يجب أن تكون بين 1 و168 ساعة.")
        config = {
            "phone_number_id": self.whatsapp_phone_id_var.get().strip(),
            "recipient": self.whatsapp_recipient_var.get().strip(),
            "api_version": self.whatsapp_api_version_var.get().strip() or WhatsAppCloudNotifier.DEFAULT_API_VERSION,
            "template_name": self.whatsapp_template_var.get().strip() or WhatsAppCloudNotifier.DEFAULT_TEMPLATE_NAME,
            "language_code": self.whatsapp_language_var.get().strip() or WhatsAppCloudNotifier.DEFAULT_LANGUAGE_CODE,
            "mirror_notifications": bool(self.whatsapp_mirror_var.get()),
            "periodic_report_enabled": bool(self.whatsapp_periodic_report_var.get()),
            "periodic_report_interval_hours": report_interval,
            "periodic_report_last_sent": (_load_whatsapp_settings().get("periodic_report_last_sent", "") or
                                           (datetime.now().isoformat(timespec="seconds") if self.whatsapp_periodic_report_var.get() else "")),
        }
        if not token:
            raise ValueError("أدخل Access Token أولاً.")
        if not config["phone_number_id"] or not config["recipient"]:
            raise ValueError("أدخل Phone Number ID ورقم المستلم الدولي.")
        whatsapp.configure(access_token=token,
            phone_number_id=config["phone_number_id"], recipient=config["recipient"],
            api_version=config["api_version"], template_name=config["template_name"],
            language_code=config["language_code"], mirror_notifications=config["mirror_notifications"])
        return token, config

    def _save_whatsapp_settings(self, show_message=True):
        try:
            token, config = self._collect_whatsapp_settings()
            ok, error = _secure_set_secret("whatsapp:access_token", token)
            if not ok:
                raise RuntimeError("تعذر تخزين Access Token بأمان: " + error)
            _save_whatsapp_settings(config)
            self.whatsapp_token_var.set("")
            self.whatsapp_status_var.set("الإعدادات محفوظة — " + ("التنبيهات الآلية مفعلة" if whatsapp.should_mirror() else "التنبيهات الآلية متوقفة") +
                (f" — تقرير دوري كل {config['periodic_report_interval_hours']} ساعة" if config["periodic_report_enabled"] else " — التقارير الدورية متوقفة"))
            if "whatsapp" in self.status_indicators:
                self.status_indicators["whatsapp"].config(text=f"WhatsApp: {'🟢 مفعل' if whatsapp.should_mirror() else '⚪ غير مفعل'}")
            if show_message:
                messagebox.showinfo("WhatsApp", "تم حفظ الإعدادات. اختبر الاتصال قبل الاعتماد على التنبيهات.")
            return True
        except Exception as exc:
            messagebox.showerror("WhatsApp", str(exc))
            return False

    def _run_whatsapp_task(self, task, title):
        if not self._save_whatsapp_settings(show_message=False):
            return
        self.whatsapp_status_var.set(f"جارٍ تنفيذ: {title}...")
        def worker():
            try:
                success, detail = task()
            except Exception as exc:
                success, detail = False, f"{exc.__class__.__name__}: {exc}"
            def finish():
                self.whatsapp_status_var.set(("نجاح: " if success else "فشل: ") + detail)
                if success:
                    messagebox.showinfo(title, detail)
                else:
                    messagebox.showerror(title, detail)
            self.root.after(0, finish)
        threading.Thread(target=worker, name="MITS-WhatsApp-Test", daemon=True).start()

    def _test_whatsapp_connection(self):
        self._run_whatsapp_task(whatsapp.test_connection, "اختبار اتصال WhatsApp")

    def _test_whatsapp_message(self):
        self._run_whatsapp_task(
            lambda: whatsapp.send_template("اختبار اتصال التنبيهات من نظام MITS. إذا وصلتك هذه الرسالة، فإن قالب التنبيه يعمل."),
            "اختبار إرسال WhatsApp",
        )

    def _build_risk_tab(self):
        frame = ttk.LabelFrame(self.risk_tab, text="Account Risk Governor", padding=18)
        frame.pack(fill="x", padx=18, pady=18)
        ttk.Label(frame, text="حد التراجع: 50% من أعلى Equity مسجل للحساب. عند تجاوزه يتوقف النظام، ويلغي أوامر EA المعلقة ويحاول إغلاق صفقاته المفتوحة.",
                  wraplength=900, justify="right").pack(anchor="e", pady=8)
        ttk.Label(frame, text="قاطع المخاطر يبقى مفعلاً بعد إعادة تشغيل البرنامج. لا تعِد ضبطه إلا بعد مراجعة الحساب وسبب الخسارة.",
                  wraplength=900, justify="right").pack(anchor="e", pady=8)
        ttk.Button(frame, text="إعادة ضبط قاطع المخاطر بعد المراجعة",
                   command=self._reset_account_risk_guard).pack(anchor="e", pady=12)

        pnl_frame = ttk.LabelFrame(self.risk_tab, text="Daily PnL Governor — حدود الربح والخسارة اليومية", padding=14)
        pnl_frame.pack(fill="x", padx=18, pady=(0, 18))
        ttk.Label(pnl_frame,
            text="القيم بعملة إيداع الحساب. أدخل 0 لتعطيل الحد. عند بلوغ حد الخسارة أو هدف الربح يتوقف فتح صفقات جديدة حتى اليوم التالي. لا يغلق هذا القاطع المراكز المفتوحة تلقائياً.",
            wraplength=950, justify="right").grid(row=0, column=0, columnspan=4, sticky="e", padx=6, pady=6)
        pnl_status = self.system.daily_pnl_guard.status()
        self.daily_loss_limit_var = tk.StringVar(value=str(pnl_status.get("daily_loss_limit", 0)))
        self.daily_profit_target_var = tk.StringVar(value=str(pnl_status.get("daily_profit_target", 0)))
        ttk.Label(pnl_frame, text="حد الخسارة اليومية:").grid(row=1, column=0, padx=6, pady=5, sticky="e")
        ttk.Entry(pnl_frame, textvariable=self.daily_loss_limit_var, width=16).grid(row=1, column=1, padx=6, pady=5, sticky="w")
        ttk.Label(pnl_frame, text="هدف الربح اليومي:").grid(row=1, column=2, padx=6, pady=5, sticky="e")
        ttk.Entry(pnl_frame, textvariable=self.daily_profit_target_var, width=16).grid(row=1, column=3, padx=6, pady=5, sticky="w")
        initial_pnl_status = ("موقوف حتى اليوم التالي: " + pnl_status.get("reason", "")) if pnl_status.get("halted") else ("حدود PnL معطلة" if not (pnl_status.get("daily_loss_limit") or pnl_status.get("daily_profit_target")) else "حدود PnL مهيأة")
        self.daily_pnl_guard_status_var = tk.StringVar(value=initial_pnl_status)
        ttk.Label(pnl_frame, textvariable=self.daily_pnl_guard_status_var, foreground="#f9e2af").grid(row=2, column=0, columnspan=4, sticky="e", padx=6, pady=5)
        ttk.Button(pnl_frame, text="حفظ حدود الحساب الحالي", command=self._save_daily_pnl_limits).grid(row=3, column=0, columnspan=4, sticky="e", padx=6, pady=8)
        pnl_frame.columnconfigure(3, weight=1)

    def _save_daily_pnl_limits(self):
        try:
            loss = float(self.daily_loss_limit_var.get().strip() or 0)
            target = float(self.daily_profit_target_var.get().strip() or 0)
            state = self.system.daily_pnl_guard.configure(loss, target)
            status_text = "حدود PnL معطلة" if not (loss or target) else "تم حفظ الحدود لهذا الحساب"
            if state.get("halted"):
                status_text += " — فتح الصفقات متوقف حتى اليوم التالي"
            self.daily_pnl_guard_status_var.set(status_text)
            messagebox.showinfo("Daily PnL Governor", status_text)
        except Exception as exc:
            messagebox.showerror("Daily PnL Governor", str(exc))

    def _reset_account_risk_guard(self):
        if not self.system.mt5.connected:
            messagebox.showwarning("حماية رأس المال", "اتصل بالحساب أولاً.")
            return
        answer = messagebox.askyesno("تأكيد إعادة الضبط",
            "هذا الإجراء يمسح قفل التداول المسجل ويبدأ High-Water Mark جديداً من Equity الحالي. هل راجعت الحساب وتريد المتابعة؟")
        if not answer:
            return
        info = mt5.account_info()
        if info is None:
            messagebox.showerror("حماية رأس المال", "تعذر قراءة بيانات الحساب.")
            return
        try:
            self.system.account_guard.reset(float(info.equity))
            messagebox.showinfo("حماية رأس المال", "تمت إعادة ضبط قاطع المخاطر يدوياً. يمكنك تشغيل النظام من جديد.")
            self.log("تمت إعادة ضبط قاطع المخاطر يدوياً بعد تأكيد المستخدم.", "WARNING")
        except Exception as exc:
            messagebox.showerror("حماية رأس المال", str(exc))

    def _save_and_test_telegram(self):
        token = self.telegram_token_var.get().strip()
        chat_id = self.telegram_chat_var.get().strip()
        if not token or not chat_id:
            messagebox.showwarning("Telegram","أدخل Bot Token و Chat ID.")
            return
        ok, err = _secure_set_secret("telegram:bot_token",token)
        if not ok:
            messagebox.showerror("Telegram","تعذر تخزين المفتاح بأمان: "+err)
            return
        ok, err = _secure_set_secret("telegram:chat_id",chat_id)
        if not ok:
            messagebox.showerror("Telegram","تعذر تخزين Chat ID بأمان: "+err)
            return
        telegram.token = token
        telegram.chat_id = chat_id
        telegram.enabled = True
        success = telegram.send("MITS: اختبار Telegram ناجح.")
        if success:
            messagebox.showinfo("Telegram","تم الاتصال وإرسال رسالة الاختبار بنجاح.")
        else:
            messagebox.showerror("Telegram","فشل إرسال رسالة الاختبار. تحقق من Token وChat ID وصلاحيات البوت.")

    def _test_buy(self):
        if not current_demo_orders_allowed(mt5):
            messagebox.showwarning("V8 Alpha Safety", "أوامر الاختبار مقفلة افتراضياً. لا يسمح V8 Alpha إلا باختبار DEMO بعد تفعيل MITS_V8_ENABLE_DEMO_ORDERS=1؛ الحساب الحقيقي محظور.")
            return
        self.log("🧪 BUY TEST...", "INFO")
        def task():
            try:
                if not self.system or not self.system.mt5:
                    self.root.after(0, lambda: self.log("❌ MT5 غير متاح", "ERROR"))
                    return
                if not self.system.mt5.ensure_connected():
                    self.root.after(0, lambda: self.log("❌ لا يوجد اتصال", "ERROR"))
                    return
                if not self.system.mt5.get_autotrading_status():
                    self.root.after(0, lambda: self.log("❌ التداول معطل", "ERROR"))
                    return
                success, ticket, error = self.system.orders.test_open_buy()
                if success:
                    self.root.after(0, lambda: self.log(f"✅ BUY TEST - Ticket: {ticket}", "TRADE"))
                else:
                    self.root.after(0, lambda: self.log(f"❌ فشل: {error}", "ERROR"))
            except Exception as e:
                self.root.after(0, lambda: self.log(f"❌ خطأ: {e}", "ERROR"))
        threading.Thread(target=task, daemon=True).start()

    def _test_sell(self):
        if not current_demo_orders_allowed(mt5):
            messagebox.showwarning("V8 Alpha Safety", "أوامر الاختبار مقفلة افتراضياً. لا يسمح V8 Alpha إلا باختبار DEMO بعد تفعيل MITS_V8_ENABLE_DEMO_ORDERS=1؛ الحساب الحقيقي محظور.")
            return
        self.log("🧪 SELL TEST...", "INFO")
        def task():
            try:
                if not self.system or not self.system.mt5:
                    self.root.after(0, lambda: self.log("❌ MT5 غير متاح", "ERROR"))
                    return
                if not self.system.mt5.ensure_connected():
                    self.root.after(0, lambda: self.log("❌ لا يوجد اتصال", "ERROR"))
                    return
                if not self.system.mt5.get_autotrading_status():
                    self.root.after(0, lambda: self.log("❌ التداول معطل", "ERROR"))
                    return
                success, ticket, error = self.system.orders.test_open_sell()
                if success:
                    self.root.after(0, lambda: self.log(f"✅ SELL TEST - Ticket: {ticket}", "TRADE"))
                else:
                    self.root.after(0, lambda: self.log(f"❌ فشل: {error}", "ERROR"))
            except Exception as e:
                self.root.after(0, lambda: self.log(f"❌ خطأ: {e}", "ERROR"))
        threading.Thread(target=task, daemon=True).start()

    def _update_countdown_loop(self):
        if self._closing:
            return
        try:
            scheduler = getattr(self.system, "scheduler", None)
            countdown = 0
            if scheduler:
                try:
                    countdown = scheduler.get_countdown()
                except:
                    pass
            countdown = max(0, int(countdown or 0))
            self.timer_label.config(text=f"⏳ {countdown//60:02d}:{countdown%60:02d}")
            self.timer_progress["value"] = max(0, min(300, 300 - countdown))
        except:
            pass
        if not self._closing:
            self.root.after(1000, self._update_countdown_loop)

    def _update_status_loop(self):
        if self._closing:
            return
        try:
            self._update_status()
        except:
            pass
        if not self._closing:
            self.root.after(5000, self._update_status_loop)

    def _update_status(self):
        if not self.system:
            return

        if "whatsapp" in self.status_indicators:
            self.status_indicators["whatsapp"].config(
                text=f"WhatsApp: {'🟢 تنبيه آلي' if whatsapp.should_mirror() else '⚪ غير مفعل'}")

        running = bool(getattr(self.system, "running", False))
        self.status_indicators["status"].config(text=f"الحالة: {'🟢 يعمل' if running else '🔴 متوقف'}")

        mt5_obj = getattr(self.system, "mt5", None)
        if mt5_obj:
            try:
                self.status_indicators["market"].config(text=f"📊 السوق: {mt5_obj.get_market_status_text()}")
                autotrading = bool(mt5_obj.get_autotrading_status())
                self.status_indicators["autotrading"].config(text=f"⚙️ التداول: {'🟢 مفعل' if autotrading else '🔴 معطل'}")
                self.status_indicators["account"].config(text=f"الحساب: {getattr(mt5_obj, 'account_type', 'غير معروف')}")
                guard = getattr(self.system, "account_guard", None)
                if guard and guard.high_water > 0:
                    info = mt5.account_info()
                    equity = float(getattr(info, "equity", 0.0) or 0.0) if info else 0.0
                    dd = max(0.0, (guard.high_water-equity)/guard.high_water)
                    self.status_indicators["account_risk"].config(text=f"تراجع الحساب: {dd:.1%} / حد 50%")
            except:
                pass

        overall_trend = getattr(self.system, "last_overall_trend", None)
        if isinstance(overall_trend, dict):
            trend = overall_trend.get('overall_trend', 'محايد')
            self.status_indicators["trend"].config(text=f"📈 الاتجاه: {trend}")

        adv = getattr(self.system, "last_adv_analysis", None)
        if isinstance(adv, dict):
            rsi = adv.get("rsi", {})
            if isinstance(rsi, dict):
                try:
                    value = float(rsi.get("value", 50))
                    self.status_indicators["rsi"].config(text=f"📊 RSI: {value:.1f}")
                except:
                    pass
            macd = adv.get("macd", {})
            if isinstance(macd, dict):
                crossover = macd.get("crossover", "محايد")
                self.status_indicators["macd"].config(text=f"📈 MACD: {crossover}")

        news = getattr(self.system, "last_news", None)
        if isinstance(news, dict):
            impact = news.get("impact", "محايد")
            self.status_indicators["news"].config(text=f"📰 الأخبار: {impact}")

        ai = getattr(self.system, "ai", None)
        if ai:
            try:
                count = getattr(ai, "analysis_count", 0)
                self.status_indicators["analysis_count"].config(text=f"📊 التحليلات: {count}")
            except:
                pass

        if mt5_obj:
            try:
                positions = mt5_obj.get_open_positions()
                self.status_indicators["positions_count"].config(text=f"📈 الصفقات: {len(positions)}")
            except:
                pass

    def _connect(self):
        self.log("🔗 جاري الاتصال بـ MT5...", "INFO")
        self.connect_btn.config(state="disabled", text="⏳ جاري...")
        def task():
            try:
                success = self.system.connect_mt5()
                if success:
                    self.root.after(0, self._on_connect_success)
                else:
                    self.root.after(0, self._on_connect_failed)
            except Exception as e:
                self.root.after(0, lambda: self._on_connect_failed(str(e)))
        threading.Thread(target=task, daemon=True).start()

    def _on_connect_success(self):
        try:
            state = self.system.daily_pnl_guard.status()
            if hasattr(self, "daily_loss_limit_var"):
                self.daily_loss_limit_var.set(str(state.get("daily_loss_limit", 0)))
                self.daily_profit_target_var.set(str(state.get("daily_profit_target", 0)))
                label = ("موقوف حتى اليوم التالي: " + state.get("reason", "")) if state.get("halted") else ("حدود PnL معطلة" if not (state.get("daily_loss_limit") or state.get("daily_profit_target")) else "حدود PnL مهيأة")
                self.daily_pnl_guard_status_var.set(label)
        except Exception:
            pass
        self.log("✅ تم الاتصال بـ MT5", "SUCCESS")
        self.connect_btn.config(state="disabled", text="✅ متصل")
        self.start_btn.config(state="normal")
        self._update_balance()

    def _on_connect_failed(self, error=None):
        self.connect_btn.config(state="normal", text="🔗 اتصال MT5")
        self.log(f"❌ فشل الاتصال: {error if error else 'غير معروف'}", "ERROR")

    def _start(self):
        self.log("▶️ تشغيل V8 Alpha (تحليل فقط افتراضياً)...", "INFO")
        self.start_btn.config(state="disabled", text="⏳ جاري...")
        def task():
            try:
                self.system.start()
                self.root.after(0, self._on_start_success)
            except Exception as e:
                self.root.after(0, lambda: self._on_start_failed(str(e)))
        threading.Thread(target=task, daemon=True).start()

    def _on_start_success(self):
        self.log("✅ MITS V8 Alpha يعمل — قفل الأوامر مفعل افتراضياً", "SUCCESS")
        self.start_btn.config(state="disabled", text="▶️ يعمل")
        self.stop_btn.config(state="normal")

    def _on_start_failed(self, error):
        self.start_btn.config(state="normal", text="▶️ تشغيل V8 Alpha")
        self.log(f"❌ فشل التشغيل: {error}", "ERROR")

    def _stop(self):
        self.log("⏹️ إيقاف...", "WARNING")
        try:
            self.system.stop()
            self.start_btn.config(state="normal", text="▶️ تشغيل V8 Alpha")
            self.stop_btn.config(state="disabled")
            self.log("⏹️ تم الإيقاف", "WARNING")
        except Exception as e:
            self.log(f"❌ خطأ: {e}", "ERROR")

    def _update_balance(self):
        try:
            if self.system:
                balance = self.system.get_balance()
                self.balance_label.config(text=f"💰 الرصيد: ${balance:.2f}")
        except:
            pass

    def log(self, msg: str, level: str = "INFO"):
        try:
            timestamp = datetime.now().strftime("%H:%M:%S")
            full_msg = f"[{timestamp}] {msg}"
            self.log_count += 1
            self.log_count_label.config(text=f"📊 السجلات: {self.log_count}")
            tag = level.upper() if level.upper() in ["INFO", "SUCCESS", "WARNING", "ERROR", "DECISION", "TRADE"] else "INFO"
            self.log_text.insert(tk.END, f"{full_msg}\n", tag)
            self.log_text.see(tk.END)
        except:
            pass

    def _clear_logs(self):
        try:
            self.log_text.delete("1.0", tk.END)
            self.log_count = 0
            self.log_count_label.config(text="📊 السجلات: 0")
            self.log("🗑️ تم مسح السجلات", "INFO")
        except:
            pass

    def _export_logs(self):
        try:
            file_path = filedialog.asksaveasfilename(defaultextension=".txt")
            if file_path:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(self.log_text.get("1.0", tk.END))
                self.log(f"📤 تم التصدير إلى {file_path}", "SUCCESS")
        except Exception as e:
            self.log(f"❌ فشل التصدير: {e}", "ERROR")

    def display_data(self, summary: Dict):
        try:
            if not summary:
                return
            self.tech_text.delete("1.0", tk.END)
            tech_display = f"📈 البيانات - {datetime.now().strftime('%H:%M:%S')}\n"
            tech_display += "━" * 40 + "\n"
            for tf, data in summary.items():
                if isinstance(data, dict) and 'close' in data:
                    tech_display += f"📊 {tf}: {data['close']:.2f}\n"
            self.tech_text.insert("1.0", tech_display)
        except:
            pass

    def display_positions(self, positions: Dict):
        try:
            self.positions_text.delete("1.0", tk.END)
            if positions.get('has_positions', False):
                pos_display = f"📊 {positions['count']} صفقة\n"
                pos_display += "━" * 30 + "\n"
                for pos in positions.get('positions', []):
                    emoji = "📈" if pos.get('type') == 'BUY' else "📉"
                    pos_display += f"{emoji} {pos['type']} | {pos['volume']} لوت | {pos['profit_points']:.0f} نقطة\n"
                self.positions_text.insert("1.0", pos_display)
            else:
                self.positions_text.insert("1.0", "📭 لا توجد صفقات")
        except:
            pass

    def display_analysis(self, analysis: Dict):
        try:
            if not analysis:
                return
            signal = str(analysis.get('signal', 'WAIT'))
            reason = str(analysis.get('reason', ''))
            confidence = float(analysis.get('confidence', 0) or 0)

            self.decision_text.delete("1.0", tk.END)
            decision_display = f"📊 القرار: {signal}\n"
            decision_display += "━" * 50 + "\n"
            decision_display += f"📝 {reason}\n"
            decision_display += "━" * 50 + "\n"
            decision_display += f"📊 الثقة: {confidence:.1%}\n"
            decision_display += f"⏰ {analysis.get('timestamp', '')}"
            self.decision_text.insert("1.0", decision_display)
        except:
            pass

    def _periodic_whatsapp_report_tick(self):
        try:
            settings = _load_whatsapp_settings()
            enabled = bool(settings.get("periodic_report_enabled", False))
            interval_hours = max(1, min(168, int(settings.get("periodic_report_interval_hours", 24))))
            last_value = settings.get("periodic_report_last_sent", "")
            due = True
            if last_value:
                try:
                    last_sent = datetime.fromisoformat(last_value)
                    due = (datetime.now() - last_sent).total_seconds() >= interval_hours * 3600
                except ValueError:
                    due = True
            if enabled and whatsapp.enabled and due and not self._report_inflight:
                self._report_inflight = True
                report = format_daily_report(build_daily_report(mt5, self.system))
                def worker():
                    success, detail = whatsapp.send_template(report)
                    if success:
                        settings["periodic_report_last_sent"] = datetime.now().isoformat(timespec="seconds")
                        try:
                            _save_whatsapp_settings(settings)
                        except Exception as exc:
                            logger.error("Could not persist periodic report timestamp: %s", exc.__class__.__name__)
                    else:
                        logger.warning("Periodic WhatsApp report failed: %s", detail)
                    def finish():
                        self._report_inflight = False
                        if hasattr(self, "whatsapp_status_var"):
                            self.whatsapp_status_var.set(("آخر تقرير دوري: " if success else "فشل التقرير الدوري: ") + detail)
                    try:
                        self.root.after(0, finish)
                    except Exception:
                        self._report_inflight = False
                threading.Thread(target=worker, name="MITS-Periodic-WhatsApp-Report", daemon=True).start()
        except Exception as exc:
            self._report_inflight = False
            logger.error("Periodic WhatsApp scheduler error: %s", exc)
        finally:
            try:
                if not self._closing:
                    self.root.after(60000, self._periodic_whatsapp_report_tick)
            except Exception:
                pass

    def _send_whatsapp_custom_message(self):
        if not whatsapp.enabled:
            messagebox.showwarning("WhatsApp", "أكمل إعداد WhatsApp واختبر الاتصال أولاً.")
            return
        text = self.whatsapp_custom_message.get("1.0", tk.END).strip()
        if not text:
            messagebox.showwarning("WhatsApp", "اكتب نص الرسالة أولاً.")
            return
        if len(text) > WhatsAppCloudNotifier.MAX_TEMPLATE_BODY_LENGTH:
            messagebox.showwarning("WhatsApp", f"الرسالة أطول من الحد الحالي {WhatsAppCloudNotifier.MAX_TEMPLATE_BODY_LENGTH} حرفاً.")
            return
        if not messagebox.askyesno("إرسال رسالة WhatsApp", "هل تريد إرسال الرسالة إلى الرقم المحفوظ عبر قالب WhatsApp المعتمد؟"):
            return
        self._run_whatsapp_task(lambda: whatsapp.send_template(text), "إرسال رسالة WhatsApp")

    def _send_whatsapp_report_now(self):
        if not whatsapp.enabled:
            messagebox.showwarning("WhatsApp", "أكمل إعداد WhatsApp واختبر الاتصال أولاً.")
            return
        report = format_daily_report(build_daily_report(mt5, self.system))
        if not messagebox.askyesno("إرسال تقرير WhatsApp", "هل تريد إرسال تقرير الأرباح والخسائر الآن؟"):
            return
        self.whatsapp_status_var.set("جارٍ إرسال تقرير الأداء...")
        def worker():
            success, detail = whatsapp.send_template(report)
            self.root.after(0, lambda: self.whatsapp_status_var.set(("نجاح: " if success else "فشل: ") + detail))
        threading.Thread(target=worker, name="MITS-WhatsApp-Report-Manual", daemon=True).start()

    def _on_close(self):
        if self._closing:
            return
        self._closing = True
        try:
            if getattr(self.system, "running", False):
                self.system.stop()
        except:
            pass
        try:
            self.root.destroy()
        except:
            pass

# ===================================================================
# واجهة باك تست البسيطة
# ===================================================================

class SimpleBacktestUI:
    def __init__(self, root):
        self.root = root
        self.backtest_engine = BacktestEngine()
        self._setup_ui()

    def _setup_ui(self):
        """إعداد واجهة باك تست بسيطة"""
        self.window = tk.Toplevel(self.root)
        self.window.title("🔥 نظام باك تست المتقدم")
        self.window.geometry("800x600")
        self.window.configure(bg="#1e1e2e")

        # إعدادات الباك تست
        settings_frame = ttk.LabelFrame(self.window, text="⚙️ إعدادات الباك تست", padding=15)
        settings_frame.pack(fill="x", padx=20, pady=10)

        ttk.Label(settings_frame, text="تاريخ البدء (YYYY-MM-DD):").grid(row=0, column=0, padx=5, pady=5)
        self.start_date = ttk.Entry(settings_frame, width=15)
        self.start_date.insert(0, "2024-01-01")
        self.start_date.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(settings_frame, text="تاريخ النهاية (YYYY-MM-DD):").grid(row=0, column=2, padx=5, pady=5)
        self.end_date = ttk.Entry(settings_frame, width=15)
        self.end_date.insert(0, "2024-12-31")
        self.end_date.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(settings_frame, text="الرصيد الأولي ($):").grid(row=1, column=0, padx=5, pady=5)
        self.initial_balance = ttk.Entry(settings_frame, width=15)
        self.initial_balance.insert(0, "1000")
        self.initial_balance.grid(row=1, column=1, padx=5, pady=5)

        self.run_btn = ttk.Button(settings_frame, text="🚀 تشغيل الباك تست", command=self._run_backtest)
        self.run_btn.grid(row=1, column=2, columnspan=2, padx=5, pady=5)

        # عرض النتائج
        results_frame = ttk.LabelFrame(self.window, text="📊 نتائج الباك تست", padding=15)
        results_frame.pack(fill="both", expand=True, padx=20, pady=10)

        self.results_text = scrolledtext.ScrolledText(results_frame, font=("Consolas", 10),
                                                      bg="#1e1e2e", fg="#a6e3a1", wrap=tk.WORD)
        self.results_text.pack(fill="both", expand=True)

    def _run_backtest(self):
        """تشغيل الباك تست"""
        start_date = self.start_date.get()
        end_date = self.end_date.get()
        try:
            balance = float(self.initial_balance.get())
        except:
            balance = 1000

        self.results_text.delete("1.0", tk.END)
        self.results_text.insert("1.0", "⏳ جاري تشغيل الباك تست...\n")
        self.window.update()

        def task():
            try:
                results = self.backtest_engine.run_backtest(start_date, end_date, balance)
                self.root.after(0, lambda: self._display_results(results))
            except Exception as e:
                self.root.after(0, lambda: self._display_error(str(e)))

        threading.Thread(target=task, daemon=True).start()

    def _display_results(self, results):
        """عرض النتائج مع رسوم بيانية"""
        self.results_text.delete("1.0", tk.END)

        if "error" in results:
            self.results_text.insert("1.0", f"❌ خطأ: {results['error']}")
            return

        display = f"""
🔥 نتائج الباك تست المتقدم
{'=' * 60}
📊 الإحصائيات العامة:
• إجمالي الصفقات: {results['total_trades']}
• الصفقات الرابحة: {results['winning_trades']}
• الصفقات الخاسرة: {results['losing_trades']}
• نسبة الفوز: {results['win_rate']:.1f}%

💰 الأداء المالي:
• الرصيد الأولي: ${results['initial_balance']:.2f}
• الرصيد النهائي: ${results['final_balance']:.2f}
• إجمالي الربح/الخسارة: ${results['total_profit']:.2f}
• نسبة الربح/الخسارة: {results['total_profit_percent']:.1f}%

📉 مقاييس المخاطرة:
• التراجع الأقصى: {results['max_drawdown']:.1f}%
• Profit Factor: {results['profit_factor']:.2f}
• Sharpe Ratio: {results['sharpe_ratio']:.2f}

📊 متوسط الأداء:
• متوسط الربح: ${results['avg_win']:.2f}
• متوسط الخسارة: ${results['avg_loss']:.2f}

{'=' * 60}
"""

        self.results_text.insert("1.0", display)

        # إضافة زر لعرض الرسوم البيانية
        self.chart_btn = ttk.Button(self.window, text="📊 عرض الرسوم البيانية", command=lambda: self._show_charts(results))
        self.chart_btn.pack(pady=10)

        if results['trades']:
            display += "\n📋 آخر 10 صفقات:\n"
            display += "-" * 60 + "\n"

            for trade in results['trades'][-10:]:
                emoji = "✅" if trade['profit'] > 0 else "❌"
                display += f"{emoji} {trade['type']} | {trade['entry_price']:.2f} → {trade['exit_price']:.2f} | ${trade['profit']:.2f} ({trade['points']:.0f} pts) | {trade['reason']}\n"

            self.results_text.insert("end", display)

    def _show_charts(self, results):
        """عرض الرسوم البيانية للنتائج"""
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        chart_window = tk.Toplevel(self.window)
        chart_window.title("📊 رسوم بيانية الباك تست")
        chart_window.geometry("1200x800")
        chart_window.configure(bg="#1e1e2e")

        # إعداد matplotlib
        figure = Figure(figsize=(12, 8), dpi=100)
        figure.patch.set_facecolor('#1e1e2e')

        # رسم منحنى الرصيد
        ax1 = figure.add_subplot(2, 2, 1)
        ax1.set_facecolor('#2d2d3d')

        # حساب منحنى الرصيد
        balance_curve = [results['initial_balance']]
        for trade in results['trades']:
            balance_curve.append(balance_curve[-1] + trade['profit'])

        ax1.plot(range(len(balance_curve)), balance_curve, color='#a6e3a1', linewidth=2)
        ax1.set_title('منحنى الرصيد', color='#a6e3a1', fontsize=12, fontweight='bold')
        ax1.set_xlabel('الصفقة', color='#cdd6f4')
        ax1.set_ylabel('الرصيد ($)', color='#cdd6f4')
        ax1.tick_params(colors='#cdd6f4')
        ax1.grid(True, alpha=0.3, color='#45475a')

        # رسم توزيع الصفقات
        ax2 = figure.add_subplot(2, 2, 2)
        ax2.set_facecolor('#2d2d3d')

        wins = [r['profit'] for r in results['trades'] if r['profit'] > 0]
        losses = [r['profit'] for r in results['trades'] if r['profit'] <= 0]

        ax2.hist(wins, bins=20, color='#a6e3a1', alpha=0.7, label='رابحة')
        ax2.hist(losses, bins=20, color='#f38ba8', alpha=0.7, label='خاسرة')
        ax2.set_title('توزيع الأرباح والخسائر', color='#f9e2af', fontsize=12, fontweight='bold')
        ax2.set_xlabel('الربح/الخسارة ($)', color='#cdd6f4')
        ax2.set_ylabel('التكرار', color='#cdd6f4')
        ax2.tick_params(colors='#cdd6f4')
        ax2.legend(facecolor='#2d2d3d', edgecolor='#45475a', labelcolor='#cdd6f4')
        ax2.grid(True, alpha=0.3, color='#45475a')

        # رسم دائري لنسبة الفوز
        ax3 = figure.add_subplot(2, 2, 3)
        ax3.set_facecolor('#2d2d3d')

        labels = ['رابحة', 'خاسرة']
        sizes = [results['winning_trades'], results['losing_trades']]
        colors = ['#a6e3a1', '#f38ba8']

        ax3.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90)
        ax3.set_title('نسبة الفوز', color='#89b4fa', fontsize=12, fontweight='bold')

        # رسم شريط المؤشرات
        ax4 = figure.add_subplot(2, 2, 4)
        ax4.set_facecolor('#2d2d3d')

        metrics = ['نسبة الفوز', 'Profit Factor', 'Sharpe Ratio']
        values = [results['win_rate'], results['profit_factor'], results['sharpe_ratio']]
        colors_bars = ['#a6e3a1', '#89b4fa', '#f9e2af']

        bars = ax4.bar(metrics, values, color=colors_bars)
        ax4.set_title('مقاييس الأداء', color='#cba6f7', fontsize=12, fontweight='bold')
        ax4.set_ylabel('القيمة', color='#cdd6f4')
        ax4.tick_params(colors='#cdd6f4')
        ax4.grid(True, alpha=0.3, color='#45475a', axis='y')

        for bar in bars:
            height = bar.get_height()
            ax4.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.2f}',
                    ha='center', va='bottom', color='#cdd6f4')

        figure.tight_layout()

        # إنشاء Canvas
        canvas = FigureCanvasTkAgg(figure, chart_window)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=20, pady=20)

# ===================================================================
# نظام محاكاة السيناريوهات المتقدم
# ===================================================================

class ScenarioSimulator:
    def __init__(self):
        self.scenarios = []
        self.results = {}

    def create_scenario(self, name: str, params: Dict) -> str:
        """إنشاء سيناريو جديد"""
        scenario_id = f"scenario_{len(self.scenarios) + 1}"
        self.scenarios.append({
            'id': scenario_id,
            'name': name,
            'params': params,
            'results': None
        })
        return scenario_id

    def run_scenario(self, scenario_id: str, data: pd.DataFrame, initial_balance: float = 1000) -> Dict:
        """تشغيل سيناريو محدد"""
        scenario = next((s for s in self.scenarios if s['id'] == scenario_id), None)
        if not scenario:
            return {"error": "السيناريو غير موجود"}

        params = scenario['params']

        # محاكاة التداول مع الإعدادات المخصصة
        results = self._simulate_with_params(data, initial_balance, params)

        scenario['results'] = results
        self.results[scenario_id] = results

        return results

    def _simulate_with_params(self, df: pd.DataFrame, initial_balance: float, params: Dict) -> Dict:
        """محاكاة التداول مع إعدادات مخصصة"""
        balance = initial_balance
        position = None
        entry_price = 0
        entry_time = None
        position_type = None
        lot = params.get('lot', 0.01)

        stop_loss = params.get('stop_loss', 1500)
        take_profit = params.get('take_profit', 5000)
        trailing_start = params.get('trailing_start', 3000)
        rsi_entry_min = params.get('rsi_entry_min', 30)
        rsi_entry_max = params.get('rsi_entry_max', 70)

        trades = []
        peak_balance = initial_balance
        max_drawdown = 0

        symbol_info = mt5.symbol_info(MT5_SYMBOL)
        point = symbol_info.point if symbol_info else 0.01

        for i in range(50, len(df)):
            current_candle = df.iloc[i]
            current_price = current_candle['close']
            current_time = current_candle['time']

            historical_data = df.iloc[i-50:i]

            rsi = self._calculate_rsi(historical_data)
            sma_20 = historical_data['close'].rolling(20).mean().iloc[-1]
            sma_50 = historical_data['close'].rolling(50).mean().iloc[-1]

            signal = None

            # منطق الدخول المخصص
            if rsi < rsi_entry_min and current_price > sma_20 > sma_50:
                signal = 'BUY'
            elif rsi > rsi_entry_max and current_price < sma_20 < sma_50:
                signal = 'SELL'

            if position:
                if position_type == 'BUY':
                    profit_points = (current_price - entry_price) / point
                else:
                    profit_points = (entry_price - current_price) / point

                profit = profit_points * lot * 100

                # وقف الخسارة المخصص
                if profit_points <= -stop_loss:
                    balance += profit
                    trades.append({'entry_time': entry_time, 'exit_time': current_time, 'type': position_type,
                                 'entry_price': entry_price, 'exit_price': current_price, 'profit': profit, 'points': profit_points, 'reason': 'SL'})
                    position = None

                # هدف الربح المخصص
                elif profit_points >= take_profit:
                    balance += profit
                    trades.append({'entry_time': entry_time, 'exit_time': current_time, 'type': position_type,
                                 'entry_price': entry_price, 'exit_price': current_price, 'profit': profit, 'points': profit_points, 'reason': 'TP'})
                    position = None

                # Trailing Stop المخصص
                elif profit_points >= trailing_start:
                    if position_type == 'BUY' and (current_price - entry_price) / point < profit_points * 0.7:
                        balance += profit
                        trades.append({'entry_time': entry_time, 'exit_time': current_time, 'type': position_type,
                                     'entry_price': entry_price, 'exit_price': current_price, 'profit': profit, 'points': profit_points, 'reason': 'Trailing'})
                        position = None
                    elif position_type == 'SELL' and (entry_price - current_price) / point < profit_points * 0.7:
                        balance += profit
                        trades.append({'entry_time': entry_time, 'exit_time': current_time, 'type': position_type,
                                     'entry_price': entry_price, 'exit_price': current_price, 'profit': profit, 'points': profit_points, 'reason': 'Trailing'})
                        position = None

            elif signal and balance >= initial_balance * 0.9:
                position_type = signal
                entry_price = current_price
                entry_time = current_time
                position = True

            if balance > peak_balance:
                peak_balance = balance

            current_drawdown = (peak_balance - balance) / peak_balance
            if current_drawdown > max_drawdown:
                max_drawdown = current_drawdown

        if position:
            last_price = df.iloc[-1]['close']
            if position_type == 'BUY':
                profit_points = (last_price - entry_price) / point
            else:
                profit_points = (entry_price - last_price) / point

            profit = profit_points * lot * 100
            balance += profit
            trades.append({'entry_time': entry_time, 'exit_time': df.iloc[-1]['time'], 'type': position_type,
                         'entry_price': entry_price, 'exit_price': last_price, 'profit': profit, 'points': profit_points, 'reason': 'End'})

        # حساب الإحصائيات
        total_trades = len(trades)
        winning_trades = len([t for t in trades if t['profit'] > 0])
        losing_trades = total_trades - winning_trades
        total_profit = balance - initial_balance
        win_rate = winning_trades / total_trades if total_trades > 0 else 0

        return {
            'scenario_name': params.get('name', 'مجهول'),
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'total_profit': total_profit,
            'total_profit_percent': (total_profit / initial_balance) * 100,
            'final_balance': balance,
            'initial_balance': initial_balance,
            'max_drawdown': max_drawdown * 100,
            'win_rate': win_rate * 100,
            'trades': trades,
            'params': params
        }

    def _calculate_rsi(self, df: pd.DataFrame, period: int = 14) -> float:
        """حساب RSI"""
        if len(df) < period + 1:
            return 50

        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

        if loss.iloc[-1] == 0:
            return 100

        rs = gain.iloc[-1] / loss.iloc[-1]
        rsi = 100 - (100 / (1 + rs))

        return rsi

    def compare_scenarios(self) -> Dict:
        """مقارنة جميع السيناريوهات"""
        comparison = {
            'scenarios': [],
            'best_performer': None,
            'worst_performer': None
        }

        best_profit = -float('inf')
        worst_profit = float('inf')

        for scenario in self.scenarios:
            if scenario['results']:
                results = scenario['results']
                comparison['scenarios'].append({
                    'name': scenario['name'],
                    'profit': results['total_profit'],
                    'profit_percent': results['total_profit_percent'],
                    'win_rate': results['win_rate'],
                    'max_drawdown': results['max_drawdown']
                })

                if results['total_profit'] > best_profit:
                    best_profit = results['total_profit']
                    comparison['best_performer'] = scenario['name']

                if results['total_profit'] < worst_profit:
                    worst_profit = results['total_profit']
                    comparison['worst_performer'] = scenario['name']

        return comparison

    def _display_error(self, error):
        """عرض الخطأ"""
        self.results_text.delete("1.0", tk.END)
        self.results_text.insert("1.0", f"❌ خطأ: {error}")

# ===================================================================
# تحديث الواجهة الرئيسية لإضافة زر باك تست
# ===================================================================

class DashboardV8(Dashboard):
    def __init__(self, root, system):
        self.root = root
        self.system = system
        self.log_count = 0
        self._closing = False
        self.backtest_ui = None
        self.scenario_ui = None

        self.root.title("MITS V8 Alpha — Quantitative Autonomous Core")
        self.root.geometry("1360x850")
        self.root.minsize(1024, 600)
        self.root.resizable(True, True)
        self.root.configure(bg="#1e1e2e")
        self._scroll_canvases = []
        self._scroll_targets = {}
        self._scroll_after_ids = {}
        self._scroll_wheel_remainder = 0.0
        self.language_manager = LanguageManager(V8_DATA_DIR / "ui_settings.json")
        self._language_original_text = {}
        self._language_original_tabs = {}

        # Pack the news footer first so Tk reserves its height at the bottom.
        # The Notebook is created afterwards and fills only the remaining area.
        self._build_news_ticker()
        self._setup_ui()
        self._report_inflight = False
        self.root.after(500, self._update_status_loop)
        self.root.after(500, self._update_countdown_loop)
        self.root.after(60000, self._periodic_whatsapp_report_tick)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_ui(self):
        # Keep every existing V7.3 tab/control; append the new V8 workspace.
        super()._setup_ui()
        self.gold_tab_shell, self.gold_tab, self.gold_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.main_notebook.add(self.gold_tab_shell, text="ذكاء الذهب الكمي")
        self._build_gold_intelligence_tab()
        self.quant_tab_shell, self.quant_tab, self.quant_scroll_canvas = self._create_scrollable_tab(self.main_notebook)
        self.main_notebook.add(self.quant_tab_shell, text="المحرك الكمي")
        self._build_quant_tab()
        self.root.after(1500, self._refresh_v8_views)
        self.root.after(2500, self._refresh_home_market_preview)
        self.root.after(5000, self._periodic_gold_refresh)
        self.root.after(3000, self._scheduled_news_refresh)

        # إضافة أزرار الأدوات المتقدمة في لوحة التحكم
        try:
            control_frame = self.control_frame
            tools_frame = ttk.Frame(control_frame)
            tools_frame.pack(side="left", padx=10)

            backtest_btn = ttk.Button(tools_frame, text="🔥 باك تست", command=self._open_backtest)
            backtest_btn.pack(side="left", padx=2)

            scenario_btn = ttk.Button(tools_frame, text="🎮 محاكاة", command=self._open_scenario)
            scenario_btn.pack(side="left", padx=2)
        except:
            pass
        self._setup_language_control()
        self._apply_language(self.language_manager.get_language())

    def _setup_language_control(self):
        language_frame = ttk.Frame(self.control_frame)
        language_frame.grid(row=1, column=0, columnspan=8, sticky="e", padx=5, pady=(6, 0))
        ttk.Label(language_frame, text="Language").pack(side="left", padx=(0, 6))
        self.language_choice = tk.StringVar(value=self.language_manager.get_language())
        selector = ttk.Combobox(
            language_frame, textvariable=self.language_choice, state="readonly",
            values=("en", "ar"), width=8
        )
        selector.pack(side="left")
        selector.bind("<<ComboboxSelected>>", self._on_language_selected)
        self.language_selector = selector

    def _on_language_selected(self, _event=None):
        language = self.language_choice.get()
        try:
            self.language_manager.set_language(language)
        except ValueError:
            return
        self._apply_language(language)

    def _apply_language(self, language):
        self.root.title(translate_text("MITS V8 Alpha — Quantitative Autonomous Core", language))
        for widget in self._walk_widgets(self.root):
            try:
                keys = widget.keys()
                if "text" in keys:
                    current = str(widget.cget("text"))
                    if widget not in self._language_original_text:
                        self._language_original_text[widget] = current
                    original = self._language_original_text[widget]
                    widget.configure(text=translate_text(original, language))
                if "textvariable" in keys:
                    variable_name = str(widget.cget("textvariable") or "")
                    if variable_name:
                        try:
                            current_value = str(self.root.getvar(variable_name))
                            if variable_name not in self._language_original_text:
                                self._language_original_text[variable_name] = current_value
                            original_value = self._language_original_text[variable_name]
                            self.root.setvar(variable_name, translate_text(original_value, language))
                        except tk.TclError:
                            pass
                if "justify" in keys and widget.winfo_class() in {"Label", "TLabel", "Message"}:
                    widget.configure(justify="left" if language == "en" else "right")
            except (tk.TclError, TypeError):
                continue
        for widget in self._walk_widgets(self.root):
            if isinstance(widget, ttk.Notebook):
                for tab_id in widget.tabs():
                    try:
                        current = str(widget.tab(tab_id, "text"))
                        if (widget, tab_id) not in self._language_original_tabs:
                            self._language_original_tabs[(widget, tab_id)] = current
                        original = self._language_original_tabs[(widget, tab_id)]
                        widget.tab(tab_id, text=translate_text(original, language))
                    except tk.TclError:
                        pass
        self.language_choice.set(language)

    @staticmethod
    def _walk_widgets(parent):
        for child in parent.winfo_children():
            yield child
            yield from DashboardV8._walk_widgets(child)

    def _build_gold_intelligence_tab(self):
        outer = ttk.Frame(self.gold_tab, padding=14)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text="محطة استخبارات الذهب — XAUUSD فقط", font=("Arial", 14, "bold")).pack(side="right")
        ttk.Button(header, text="تحديث التحليل", command=self._refresh_gold_metrics).pack(side="left", padx=4)
        ttk.Button(header, text="استيراد تقويم أخبار CSV", command=self._import_news_csv).pack(side="left", padx=4)

        self.gold_data_status = tk.StringVar(value="بانتظار اتصال MT5 وبيانات الشموع المغلقة.")
        ttk.Label(outer, textvariable=self.gold_data_status, foreground="#89b4fa", wraplength=1100, justify="right").pack(fill="x", pady=(0, 8))

        metrics = ttk.LabelFrame(outer, text="تقلب الذهب والانحراف المعياري المحقق", padding=10)
        metrics.pack(fill="x", pady=5)
        self.gold_metric_vars = {}
        columns = ["M5", "M15", "H1", "H4", "D1"]
        for idx, tf in enumerate(columns):
            card = ttk.LabelFrame(metrics, text=tf, padding=8)
            card.grid(row=0, column=idx, padx=4, pady=4, sticky="nsew")
            var = tk.StringVar(value="غير متاح")
            self.gold_metric_vars[tf] = var
            ttk.Label(card, textvariable=var, justify="center", font=("Arial", 9, "bold"), wraplength=150).pack(fill="both", expand=True)
            metrics.columnconfigure(idx, weight=1)

        lower = ttk.Frame(outer)
        lower.pack(fill="both", expand=True, pady=6)
        left = ttk.LabelFrame(lower, text="القيمة العادلة النموذجية", padding=10)
        left.pack(side="left", fill="both", expand=True, padx=4)
        fv_status = self.system.gold_fair_value_model.status()
        fv_initial = (
            f"النموذج مدرب على {fv_status['trained_samples']} ملاحظة تاريخية | "
            f"MAE تحقق زمني: {fv_status['validation_mae']:.3f}$ | "
            "حمّل ملف عوامل اقتصادية حديثة ومتزامنة لإظهار التقدير."
            if fv_status["trained"] and fv_status["validation_mae"] is not None
            else "غير متاح — النموذج يحتاج بيانات تاريخية متزامنة (الذهب + العوامل الاقتصادية)."
        )
        self.gold_fair_value_var = tk.StringVar(value=fv_initial)
        ttk.Label(left, textvariable=self.gold_fair_value_var, wraplength=470, justify="right").pack(fill="both", expand=True)
        fv_buttons = ttk.Frame(left)
        fv_buttons.pack(fill="x", pady=5)
        ttk.Button(fv_buttons, text="تدريب النموذج من CSV", command=self._train_fair_value_model).pack(side="right", padx=3)
        ttk.Button(fv_buttons, text="تقييم بيانات حالية CSV", command=self._score_fair_value_model).pack(side="right", padx=3)
        right = ttk.LabelFrame(lower, text="الجلسات والسيولة وجودة التنفيذ", padding=10)
        right.pack(side="left", fill="both", expand=True, padx=4)
        self.gold_context_var = tk.StringVar(value="لم يتم تحميل بيانات السوق بعد.")
        ttk.Label(right, textvariable=self.gold_context_var, wraplength=520, justify="right").pack(fill="both", expand=True)
        self.gold_macro_pressure_var = tk.StringVar(value="Macro Pressure: يحتاج ملفاً تاريخياً متزامناً للعوائد الحقيقية والدولار وتوقعات التضخم.")
        ttk.Label(right, textvariable=self.gold_macro_pressure_var, foreground="#f9e2af", wraplength=520, justify="right").pack(fill="x", pady=(6, 2))
        ttk.Button(right, text="تحليل ضغط العوامل الاقتصادية CSV", command=self._load_macro_pressure_csv).pack(anchor="e", pady=3)

        bottom = ttk.LabelFrame(outer, text="حالة المصدر وسلامة البيانات", padding=10)
        bottom.pack(fill="x", pady=5)
        self.gold_integrity_var = tk.StringVar(value="MT5: غير متصل | الأخبار: غير محملة | AI: غير مطلوب للحسابات المحلية")
        ttk.Label(bottom, textvariable=self.gold_integrity_var, wraplength=1100, justify="right").pack(anchor="e")
        ttk.Label(outer, text="تنبيه: الانحراف المعياري نطاق تاريخي احتمالي وليس هدفاً سعرياً. القيمة العادلة تقدير نموذجي وليست قيمة داخلية مؤكدة.",
                  foreground="#f9e2af", wraplength=1100, justify="right").pack(anchor="e", pady=5)

    def _build_quant_tab(self):
        outer = ttk.Frame(self.quant_tab, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="MITS Quantitative Core — بحث وتحليل محلي دون AI",
                  font=("Arial", 14, "bold")).pack(anchor="e", pady=(0, 8))
        self.quant_regime_var = tk.StringVar(value="حالة السوق: بانتظار بيانات M15 المغلقة.")
        ttk.Label(outer, textvariable=self.quant_regime_var, foreground="#89b4fa", wraplength=1100, justify="right").pack(fill="x", pady=5)
        strategy_frame = ttk.LabelFrame(outer, text="مرشحو الاستراتيجيات البحثية الثلاث", padding=10)
        strategy_frame.pack(fill="both", expand=True, pady=5)
        self.quant_strategy_text = scrolledtext.ScrolledText(strategy_frame, height=13, font=("Consolas", 10),
                                                             bg="#1e1e2e", fg="#cdd6f4", wrap=tk.WORD)
        self.quant_strategy_text.pack(fill="both", expand=True)
        self.quant_strategy_text.insert("1.0", "لا توجد بيانات كافية. هذه الاستراتيجيات تصدر مرشحين بحثيين فقط ولا تنفذ أوامر تداول في Alpha. ")
        controls = ttk.Frame(outer)
        controls.pack(fill="x", pady=5)
        ttk.Button(controls, text="تحليل شموع CSV دون اتصال", command=self._analyze_ohlc_csv).pack(side="right", padx=4)
        ttk.Button(controls, text="تحليل سجل صفقات CSV", command=self._analyze_trade_log_csv).pack(side="right", padx=4)
        self.quant_stats_var = tk.StringVar(value="إحصاءات سجل الصفقات: لم يتم تحميل بيانات.")
        ttk.Label(outer, textvariable=self.quant_stats_var, wraplength=1100, justify="right").pack(fill="x", pady=5)
        self.quant_ai_budget_var = tk.StringVar(value="AI budget: 0/3 اليوم | 0/30 هذا الشهر")
        ttk.Label(outer, textvariable=self.quant_ai_budget_var, foreground="#f9e2af").pack(anchor="e", pady=3)
        ttk.Label(outer, text="تنبيه: هذا الإصدار لا يعتبر إشارات الاستراتيجيات أدلة على وجود Edge. المحرك التاريخي الكامل مع Bid/Ask والعمولات والانزلاق وWalk-Forward ما زال قيد التطوير.",
                  foreground="#f9e2af", wraplength=1100, justify="right").pack(anchor="e", pady=6)

    def _analyze_ohlc_csv(self):
        path = filedialog.askopenfilename(
            title="بيانات OHLC للذهب بصيغة CSV",
            filetypes=[("CSV", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            frame = pd.read_csv(path)
            frame.columns = [str(column).strip().lower() for column in frame.columns]
            # Accept common MT5 export aliases without guessing missing fields.
            aliases = {"tick_volume": "volume", "datetime": "time", "date": "time"}
            frame = frame.rename(columns={key: value for key, value in aliases.items() if key in frame.columns and value not in frame.columns})
            report = classify_regime(frame)
            strategies = self.system.strategy_engine.evaluate(frame, report["regime"])
            volatility = analyze_gold_ohlc(frame, "CSV", lookback=50, percentile_window=250, horizon_bars=1)
            lines = [
                f"المصدر: {Path(path).name} | النطاق: XAUUSD المفترض — تحقق من أن الملف للذهب.",
                f"عدد الشموع: {volatility['bars']} | آخر إغلاق: {volatility['last_price']:.2f}",
                f"التقلب المحقق: {volatility['realized_volatility_pct_per_bar']:.4f}% لكل شمعة | حركة 1σ: ±{volatility['expected_move_1sigma']:.2f}$",
                f"ATR14: {volatility['atr14'] if volatility['atr14'] is not None else 'غير متاح'} | رتبة التقلب: {volatility['volatility_percentile'] if volatility['volatility_percentile'] is not None else 'غير متاحة'}",
                f"حالة السوق: {report['regime']} — تصنيف استدلالي وليس إشارة تداول.",
                "مرشحو الاستراتيجيات:",
            ]
            for name, candidate in strategies.items():
                lines.append(f"{name}: {candidate['status']} | {candidate['direction'] or 'لا يوجد'} — {candidate['rationale']}")
            lines.append("تنبيه: اعتبر آخر شمعة مغلقة فقط؛ لا يمكن للنظام معرفة ما إذا كانت آخر شمعة في CSV مكتملة ما لم تتأكد من مصدر الملف.")
            self.quant_regime_var.set(f"تحليل CSV محلي: {report['regime']} | Vol ratio: {report['recent_to_reference_volatility']:.2f}")
            self.quant_strategy_text.delete("1.0", tk.END)
            self.quant_strategy_text.insert("1.0", "\n\n".join(lines))
            messagebox.showinfo("MITS Offline Quant", "اكتمل التحليل المحلي. لم يتم استخدام AI أو إرسال أوامر تداول.")
        except Exception as exc:
            messagebox.showerror("MITS Offline Quant", str(exc))

    def _analyze_trade_log_csv(self):
        path = filedialog.askopenfilename(title="سجل نتائج الصفقات بصيغة CSV",
                                          filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            frame = pd.read_csv(path)
            column = "net_pnl" if "net_pnl" in frame.columns else "profit" if "profit" in frame.columns else None
            if column is None:
                raise ValueError("يجب أن يحتوي CSV على عمود net_pnl أو profit بالقيمة النقدية الصافية بعد التكاليف.")
            pnls = pd.to_numeric(frame[column], errors="coerce").dropna().tolist()
            summary = summarize_trade_pnls(pnls, initial_balance=float(os.getenv("MITS_STATS_INITIAL_BALANCE", "1000")))
            text = (f"الصفقات: {summary['trades']} | الفوز: {summary['win_rate']:.1%} | "
                    f"Expectancy: {summary['expectancy_per_trade']:.2f} | "
                    f"Profit Factor: {summary['profit_factor'] if summary['profit_factor'] is not None else 'غير محدود/غير متاح'} | "
                    f"Max DD: {summary['max_drawdown_pct']:.2f}% | Ending Balance: {summary['ending_balance']:.2f}")
            if len(pnls) >= 20:
                mc = bootstrap_trade_paths(pnls, initial_balance=float(os.getenv("MITS_STATS_INITIAL_BALANCE", "1000")), simulations=2000)
                text += (f"\nBootstrap 5/50/95%: {mc['ending_balance_p05']:.2f} / "
                         f"{mc['ending_balance_median']:.2f} / {mc['ending_balance_p95']:.2f} | "
                         f"95th percentile max DD: {mc['max_drawdown_pct_p95']:.2f}%")
            else:
                text += "\nMonte Carlo غير متاح: يلزم 20 صفقة على الأقل."
            self.quant_stats_var.set(text + "\nهذه إحصاءات وصفية لسجل محمّل وليست إثباتاً للربحية المستقبلية.")
        except Exception as exc:
            messagebox.showerror("Quant Analytics", str(exc))

    def _load_macro_pressure_csv(self):
        path = filedialog.askopenfilename(
            title="بيانات العوامل الاقتصادية التاريخية", filetypes=[("CSV", "*.csv"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            frame = pd.read_csv(path)
            frame.columns = [str(column).strip().lower() for column in frame.columns]
            result = analyze_macro_pressure(frame)
            details = []
            for factor, label in (("real_yield_10y", "العوائد الحقيقية"), ("usd_index", "مؤشر الدولار"), ("inflation_breakeven", "توقعات التضخم")):
                factor_result = result["factors"].get(factor)
                if factor_result:
                    details.append(f"{label}: {factor_result['direction']} (Z={factor_result['historical_zscore']:.2f})")
            self.gold_macro_pressure_var.set(
                f"Macro Pressure: {result['macro_pressure_score']:+.1f}/100 — {result['label']}\n"
                + " | ".join(details)
                + f"\nآخر مشاهدة UTC: {result['last_observation_utc'] or 'غير محدد'} | N={result['observations']}\n"
                "مؤشر وصفي تجريبي، وليس إشارة تداول أو علاقة سببية ثابتة."
            )
        except Exception as exc:
            messagebox.showerror("Gold Macro Pressure", str(exc))

    def _train_fair_value_model(self):
        path = filedialog.askopenfilename(title="بيانات التدريب التاريخية للقيمة العادلة",
                                          filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            frame = pd.read_csv(path)
            result = self.system.gold_fair_value_model.fit(frame)
            self.system.gold_fair_value_model.save(V8_DATA_DIR / "gold_fair_value_model.json")
            self.gold_fair_value_var.set(
                f"تم تدريب النموذج على {result['trained_samples']} ملاحظة. "
                f"MAE تحقق زمني: {result['validation_mae']:.3f}$ | "
                f"R² تحقق زمني: {result['validation_r2'] if result['validation_r2'] is not None else 'غير متاح'}. "
                "النموذج محفوظ؛ حمّل ملف خصائص حالية منفصلاً للتقييم."
            )
        except Exception as exc:
            messagebox.showerror("Gold Fair Value", str(exc))

    def _score_fair_value_model(self):
        path = filedialog.askopenfilename(title="ملف أحدث العوامل الاقتصادية المتزامنة",
                                          filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            frame = pd.read_csv(path)
            if frame.empty:
                raise ValueError("ملف الخصائص الحالية فارغ.")
            row = frame.iloc[-1].to_dict()
            result = self.system.gold_fair_value_model.predict(row)
            self.gold_fair_value_var.set(
                f"القيمة العادلة المقدرة: {result['estimated_fair_value']:.2f}$\n"
                f"نطاق البواقي التقريبي: {result['residual_band_low']:.2f}$ — {result['residual_band_high']:.2f}$\n"
                f"MAE تحقق زمني: {result['validation_mae']:.3f}$ | R²: {result['validation_r2']}\n"
                "تقدير نموذجي مشروط بالمدخلات؛ ليس قيمة داخلية مؤكدة ولا إشارة تداول."
            )
        except Exception as exc:
            messagebox.showerror("Gold Fair Value", str(exc))

    def _build_news_ticker(self):
        # Broadcast-style lower third inspired by TV news presentation,
        # without copying any broadcaster logo or proprietary graphics.
        self.news_ticker_canvas = tk.Canvas(
            self.root, height=52, bg="#0B1018", highlightthickness=0, bd=0
        )
        self.news_ticker_canvas.pack(side="bottom", fill="x")
        self._ticker_items = []
        self._ticker_total_width = 0
        self._ticker_speed = 1.8
        self._ticker_last_signature = None
        self._ticker_after_id = None
        self._ticker_left_reserved = 104
        self._ticker_right_reserved = 166
        self.news_ticker_canvas.bind("<Configure>", self._draw_news_ticker_frame, add="+")
        self._set_news_ticker_items([])
        self._animate_news_ticker()

    def _draw_news_ticker_frame(self, _event=None):
        canvas = self.news_ticker_canvas
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        canvas.delete("ticker_fixed")
        # Left live indicator.
        canvas.create_rectangle(
            0, 0, self._ticker_left_reserved, height,
            fill="#B5121B", outline="", tags="ticker_fixed"
        )
        canvas.create_text(
            self._ticker_left_reserved / 2, height / 2,
            text="● مباشر", fill="#FFFFFF", font=("Arial", 10, "bold"),
            tags="ticker_fixed"
        )
        # Right identity block, deliberately branded for MITS.
        right_x = max(self._ticker_left_reserved + 20, width - self._ticker_right_reserved)
        canvas.create_rectangle(
            right_x, 0, width, height,
            fill="#A90F19", outline="", tags="ticker_fixed"
        )
        canvas.create_text(
            (right_x + width) / 2, height / 2,
            text="MITS  |  الأخبار", fill="#FFFFFF",
            font=("Arial", 11, "bold"), tags="ticker_fixed"
        )
        # Fine broadcast-style separator line.
        canvas.create_rectangle(
            0, height - 3, width, height,
            fill="#D7A52B", outline="", tags="ticker_fixed"
        )
        canvas.tag_raise("ticker_fixed")

    def _set_news_ticker_items(self, events, *, stale=False, calendar_loaded=False):
        canvas = self.news_ticker_canvas
        canvas.delete("ticker_text")
        self._ticker_items = []
        pieces = []
        if stale:
            pieces.append(("⚠ التقويم المخزن قديم — البيانات ليست مباشرة     ", "#F87171"))
        if not events:
            message = (
                "لا توجد أحداث اقتصادية مجدولة اليوم وفق آخر تقويم تم تحميله     "
                if calendar_loaded else
                "لم يتم تحميل تقويم أخبار اليوم — استورد CSV أو اضبط مصدر الأخبار     "
            )
            pieces.append((message, "#F8FAFC"))
        else:
            for event in events:
                try:
                    local_time = datetime.fromisoformat(
                        event["event_time_utc"].replace("Z", "+00:00")
                    ).astimezone(ZoneInfo("Asia/Baghdad")).strftime("%H:%M")
                except Exception:
                    local_time = "--:--"
                label = arabic_impact(event.get("impact", ""))
                title = arabic_news_title(event.get("title", ""))
                text = f"{local_time} بغداد  |  {event.get('currency','')}  |  {title}  |  {label}     "
                pieces.append((text, news_impact_color(event.get("impact", ""))))
        x = self._ticker_left_reserved + 10
        for text, color in pieces:
            item = canvas.create_text(
                x, 24, text=text, anchor="w", fill=color,
                font=("Arial", 11, "bold"), tags="ticker_text"
            )
            self._ticker_items.append(item)
            x += max(120, len(text) * 8)
        self._ticker_total_width = max(1, x - self._ticker_left_reserved - 10)
        self._ticker_signature = "|".join(text for text, _ in pieces)
        self._draw_news_ticker_frame()

    def _animate_news_ticker(self):
        if self._closing:
            return
        canvas = self.news_ticker_canvas
        width = max(1, canvas.winfo_width())
        right_limit = max(self._ticker_left_reserved + 20, width - self._ticker_right_reserved)
        boxes = [canvas.bbox(item) for item in self._ticker_items]
        boxes = [box for box in boxes if box]
        if boxes:
            leftmost = min(box[0] for box in boxes)
            if leftmost > right_limit:
                shift = -(self._ticker_total_width + right_limit - self._ticker_left_reserved)
                for item in self._ticker_items:
                    canvas.move(item, shift, 0)
            else:
                for item in self._ticker_items:
                    canvas.move(item, self._ticker_speed, 0)
        self._ticker_after_id = self.root.after(35, self._animate_news_ticker)

    def _today_news_events(self):
        now_local = datetime.now(ZoneInfo("Asia/Baghdad"))
        start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        end_local = start_local.replace(day=start_local.day) + timedelta(days=1)
        return self.system.news_store.list_events(start_local.astimezone(ZoneInfo("UTC")), end_local.astimezone(ZoneInfo("UTC")))

    def _refresh_v8_views(self):
        if self._closing:
            return
        try:
            events = self._today_news_events()
            age = self.system.news_store.cache_age_seconds()
            calendar_loaded = age is not None
            stale = age is None or age > MITS_NEWS_CACHE_MAX_AGE_SECONDS
            signature = "|".join(f"{item.get('event_key')}:{item.get('actual')}" for item in events)
            signature = f"{signature}|loaded={calendar_loaded}|stale={stale}"
            if signature != self._ticker_last_signature:
                self._set_news_ticker_items(events, stale=stale and calendar_loaded, calendar_loaded=calendar_loaded)
                self._ticker_last_signature = signature
            self._render_home_news(events, stale=stale, calendar_loaded=calendar_loaded)
            if hasattr(self, "gold_integrity_var"):
                age_text = "لا توجد بيانات مخزنة" if age is None else f"آخر تحديث للتقويم منذ {age/60:.0f} دقيقة" + (" — قديم" if stale else " — حديث")
                usage = self.system.ai_request_optimizer.usage()
                ai_text = f"AI Requests: {usage['daily_used']}/{usage['daily_budget']} اليوم"
                self.gold_integrity_var.set(f"MT5: {'متصل' if self.system.mt5.connected else 'غير متصل'} | الأخبار: {age_text} | {ai_text} | التحليل الكمي المحلي لا يستهلك AI")
        except Exception as exc:
            self.log(f"News ticker refresh failed: {exc.__class__.__name__}", "WARNING")
        self.root.after(30000, self._refresh_v8_views)

    def _render_home_news(self, events, *, stale=False, calendar_loaded=False):
        if not hasattr(self, "news_text"):
            return
        self.news_text.delete("1.0", tk.END)
        if stale and calendar_loaded:
            self.news_text.insert(tk.END, "⚠ التقويم المخزن قديم؛ لا تعتمد عليه لتقييم أخبار اليوم.\n", "HIGH")
        if not events:
            message = (
                "لا توجد أحداث اليوم في آخر تقويم محمّل.\n"
                if calendar_loaded else
                "لم يُحمّل تقويم أخبار بعد. استورد CSV أو اربط MITS_NEWS_JSON_URL.\n"
            )
            self.news_text.insert(tk.END, message)
            return
        for event in events[:30]:
            try:
                local_time = datetime.fromisoformat(event["event_time_utc"].replace("Z", "+00:00")).astimezone(ZoneInfo("Asia/Baghdad")).strftime("%H:%M")
            except Exception:
                local_time = "--:--"
            impact = str(event.get("impact", "low")).lower()
            tag = impact if impact in {"low", "medium", "high"} else "LOW"
            label = arabic_impact(impact)
            title = arabic_news_title(event.get("title", ""))
            line = f"{local_time} بغداد | {event.get('currency', '')} | {label} | {title}\n"
            self.news_text.insert(tk.END, line, tag.upper())
        self.news_text.insert(tk.END, "\nالمصدر والتوقيت محفوظان في تقويم MITS المحلي؛ راجع حداثة البيانات قبل اتخاذ القرار.")

    def _refresh_home_market_preview(self):
        """Populate the technical pane from closed MT5 candles without calling AI."""
        if self._closing:
            return
        try:
            if mt5 is None or not getattr(self.system.mt5, "connected", False):
                if hasattr(self, "tech_text") and "بانتظار أول قراءة فنية" not in self.tech_text.get("1.0", "end-1c"):
                    self.tech_text.delete("1.0", tk.END)
                    self.tech_text.insert("1.0", "لا يوجد اتصال MT5 حالياً. اتصل بحساب DEMO لتظهر بيانات الشموع المغلقة والتحليل المحلي.\nلا يتم استدعاء أي نموذج AI في هذا العرض.")
                return
            symbol = str(getattr(self.system.mt5, "symbol", "") or "")
            timeframe = getattr(mt5, "TIMEFRAME_M15", None)
            rates = mt5.copy_rates_from_pos(symbol, timeframe, 1, 160) if timeframe is not None else None
            if rates is None or len(rates) < 60:
                self.tech_text.delete("1.0", tk.END)
                self.tech_text.insert("1.0", f"اتصال MT5 قائم للرمز {symbol or 'غير محدد'}، لكن بيانات M15 المغلقة غير كافية للتحليل المحلي (يلزم 60 شمعة على الأقل).")
                return
            frame = pd.DataFrame(rates)
            close_price = float(frame["close"].iloc[-1])
            regime = classify_regime(frame)
            lines = [
                "MITS LOCAL TECHNICAL SNAPSHOT — دون AI",
                f"الرمز: {symbol} | الإطار: M15 | الشموع المكتملة: {len(frame)}",
                f"آخر إغلاق مكتمل: {close_price:.5f} | حالة السوق: {regime['regime']}",
                f"نسبة التقلب الحديث/المرجعي: {regime['recent_to_reference_volatility']:.2f} | فجوة الاتجاه: {regime['trend_gap_pct']:.3f}%",
            ]
            try:
                structure = self.system.market_analyst.analyze_frame(frame, symbol, "M15", "MT5 closed candles").report
                lines.extend([
                    f"البنية: {structure.get('market_structure', 'غير متاحة')} | FVG: {structure.get('fvg', 'غير متاح')} | Liquidity Sweep: {structure.get('liquidity_sweep', 'غير متاح')}",
                    f"الدعم: {structure.get('support_levels', [])} | المقاومة: {structure.get('resistance_levels', [])}",
                ])
            except Exception as structure_error:
                lines.append(f"تحليل البنية التفصيلي غير متاح: {structure_error.__class__.__name__}")
            lines.append("هذا ملخص وصفي لشموع مغلقة، وليس إشارة شراء/بيع أو أمراً تنفيذياً.")
            self.tech_text.delete("1.0", tk.END)
            self.tech_text.insert("1.0", "\n".join(lines))
        except Exception as exc:
            logger.debug("Home technical preview unavailable: %s", exc.__class__.__name__)
        finally:
            if not self._closing:
                self.root.after(60000, self._refresh_home_market_preview)

    def _periodic_gold_refresh(self):
        if self._closing:
            return
        try:
            if self.system.mt5.connected:
                self._refresh_gold_metrics()
        except Exception as exc:
            logger.warning("Periodic Gold Intelligence refresh failed: %s", exc.__class__.__name__)
        self.root.after(60000, self._periodic_gold_refresh)

    def _refresh_gold_metrics(self):
        if mt5 is None or not self.system.mt5.connected:
            self.gold_data_status.set("لا يوجد اتصال MT5. اتصل بالمنصة ثم أعد التحديث؛ لا توجد أسعار مصطنعة.")
            return
        timeframe_labels = {"M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15,
                            "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4, "D1": mt5.TIMEFRAME_D1}
        latest_frames = {}
        try:
            for label, timeframe in timeframe_labels.items():
                rates = mt5.copy_rates_from_pos(self.system.mt5.symbol, timeframe, 1, 400)
                if rates is None or len(rates) < 60:
                    self.gold_metric_vars[label].set("بيانات غير كافية")
                    continue
                frame = pd.DataFrame(rates)
                metrics = analyze_gold_ohlc(frame, label, lookback=50, percentile_window=250,
                                            horizon_bars=(12 if label == "M5" else 4 if label == "M15" else 1))
                latest_frames[label] = frame
                percentile = "غير متاح" if metrics["volatility_percentile"] is None else f"{metrics['volatility_percentile']:.0f}%"
                horizon_text = {"M5": "ساعة", "M15": "ساعة", "H1": "ساعة", "H4": "4 ساعات", "D1": "يوم تداول"}.get(label, f"{metrics['horizon_bars']} شمعة")
                self.gold_metric_vars[label].set(
                    f"SD: {metrics['realized_volatility_pct_per_bar']:.3f}% / شمعة\n"
                    f"حركة 1σ ({horizon_text}): ±{metrics['expected_move_1sigma']:.2f}$\n"
                    f"ATR14: {metrics['atr14']:.2f}$\n"
                    f"رتبة التقلب: {percentile}"
                )
            structure_text = ""
            if "M15" in latest_frames and len(latest_frames["M15"]) >= 60:
                regime_snapshot = classify_regime(latest_frames["M15"])
                strategy_results = self.system.strategy_engine.evaluate(latest_frames["M15"], regime_snapshot["regime"])
                self.quant_regime_var.set(
                    f"Market Regime: {regime_snapshot['regime']} | "
                    f"Volatility ratio: {regime_snapshot['recent_to_reference_volatility']:.2f} | "
                    f"Trend gap: {regime_snapshot['trend_gap_pct']:.3f}%"
                )
                rows = []
                for key, result in strategy_results.items():
                    direction = result["direction"] or "لا يوجد"
                    rows.append(f"{key} | {result['status']} | {direction}\n{result['rationale']}\nتنفيذ: معطل — بحث فقط")
                self.quant_strategy_text.delete("1.0", tk.END)
                self.quant_strategy_text.insert("1.0", "\n\n".join(rows))
                try:
                    structure = self.system.market_analyst.analyze_frame(
                        latest_frames["M15"], self.system.mt5.symbol, "M15", "MT5 closed candles"
                    ).report
                    structure_text = (
                        f"\nالبنية M15: {structure['market_structure']} | FVG: {structure['fvg']} | "
                        f"Sweep: {structure['liquidity_sweep']}\n"
                        f"الدعم: {structure['support_levels']} | المقاومة: {structure['resistance_levels']} | "
                        f"Order Block: {structure['order_block_candidate']['status']}"
                    )
                except Exception as structure_error:
                    logger.debug("Market structure panel unavailable: %s", structure_error.__class__.__name__)
            usage = self.system.ai_request_optimizer.usage()
            self.quant_ai_budget_var.set(
                f"AI Budget: {usage['daily_used']}/{usage['daily_budget']} اليوم | "
                f"{usage['monthly_used']}/{usage['monthly_budget']} هذا الشهر — استهلاك التحليل المحلي = صفر"
            )
            now_utc = datetime.now(ZoneInfo("UTC"))
            if "D1" in latest_frames:
                levels = previous_day_levels(latest_frames["D1"])
                week_levels = previous_week_levels(latest_frames["D1"], now_utc)
            else:
                levels = {"date_utc": None, "high": None, "low": None}
                week_levels = {"week": None, "high": None, "low": None}
            session_names = active_sessions(now_utc)
            session_frame = latest_frames.get("M15")
            session_ranges = []
            if session_frame is not None:
                for session_name in ("Asia", "London", "New York"):
                    session_result = session_range(session_frame, session_name, now_utc)
                    if session_result["bars"]:
                        session_ranges.append(f"{session_name}: H {session_result['high']:.2f} / L {session_result['low']:.2f}")
            tick = mt5.symbol_info_tick(self.system.mt5.symbol)
            info = mt5.symbol_info(self.system.mt5.symbol)
            spread_text = "غير متاح"
            if tick and info and info.point:
                spread = self.system.execution_quality.observe_spread(float(tick.bid), float(tick.ask), float(info.point))
                spread_text = f"{spread['spread_points']:.1f} نقطة (وسيط {spread['median_spread_points']:.1f})"
            session_text = "، ".join(session_names) if session_names else "لا توجد جلسة مرجعية نشطة"
            regime_frame = latest_frames.get("M15")
            if regime_frame is None:
                regime_frame = latest_frames.get("M5")
            if regime_frame is None and latest_frames:
                regime_frame = next(iter(latest_frames.values()))
            regime_text = classify_regime(regime_frame)["regime"] if regime_frame is not None and len(regime_frame) >= 60 else "بيانات غير كافية"
            self.gold_context_var.set(
                f"الجلسات المرجعية النشطة: {session_text}\n"
                f"آخر يوم تداول مكتمل — H: {levels.get('high') if levels.get('high') is not None else 'غير متاحة'} / L: {levels.get('low') if levels.get('low') is not None else 'غير متاح'}\n"
                f"الأسبوع السابق — H: {week_levels.get('high') if week_levels.get('high') is not None else 'غير متاح'} / L: {week_levels.get('low') if week_levels.get('low') is not None else 'غير متاح'}\n"
                f"نطاقات الجلسات: {' | '.join(session_ranges) if session_ranges else 'لا توجد شموع جلسات اليوم في الكاش'}\n"
                f"السبريد الحالي: {spread_text}\n"
                f"تصنيف النظام: {regime_text}{structure_text}"
            )
            fair_status = self.system.gold_fair_value_model.status()
            if fair_status["trained"]:
                self.gold_fair_value_var.set(
                    f"النموذج مدرب على {fair_status['trained_samples']} ملاحظة تاريخية | "
                    f"MAE تحقق زمني: {fair_status['validation_mae']:.3f}$ | "
                    f"آخر تدريب: {fair_status['last_training_time'] or 'غير مسجل'}\n"
                    "حمّل ملف عوامل اقتصادية حديثة ومتزامنة لتقدير السعر. التقدير مشروط بجودة المدخلات."
                )
            else:
                self.gold_fair_value_var.set(
                    "النموذج غير مدرب. يلزم سجل متزامن تاريخياً لسعر الذهب والعوائد الحقيقية ومؤشر الدولار وتوقعات التضخم، ثم اختبار زمني منفصل قبل عرض أي تقدير."
                )
            self.gold_data_status.set(f"تم تحديث بيانات XAUUSD من MT5 — آخر تحديث {datetime.now().strftime('%H:%M:%S')} بتوقيت الجهاز. الحسابات محلية ولا تستخدم AI.")
        except Exception as exc:
            self.gold_data_status.set(f"تعذر تحديث لوحة الذهب: {exc.__class__.__name__}: {exc}")

    def _import_news_csv(self):
        path = filedialog.askopenfilename(
            title="استيراد تقويم اقتصادي CSV", filetypes=[("CSV", "*.csv"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            count = self.system.news_store.import_csv(path)
            self._ticker_last_signature = None
            events = self._today_news_events()
            self._set_news_ticker_items(events, stale=False, calendar_loaded=True)
            self._ticker_last_signature = "|".join(f"{item.get('event_key')}:{item.get('actual')}" for item in events) + "|loaded=True|stale=False"
            messagebox.showinfo("MITS News", f"تم استيراد/تحديث {count} حدثاً اقتصادياً. راجع توقيت الأحداث ومصدرها قبل تفعيل حارس الأخبار.")
        except Exception as exc:
            messagebox.showerror("MITS News", str(exc))

    def _scheduled_news_refresh(self):
        if self._closing:
            return
        url = os.getenv("MITS_NEWS_JSON_URL", "").strip()
        token = os.getenv("MITS_NEWS_API_TOKEN", "").strip()
        if url:
            def worker():
                try:
                    provider = JsonNewsFeedProvider(url, token)
                    items = provider.fetch()
                    self.system.news_store.upsert_many(items)
                    self.root.after(0, lambda: setattr(self, "_ticker_last_signature", None))
                except Exception as exc:
                    logger.warning("Configured news feed refresh failed: %s", exc.__class__.__name__)
            threading.Thread(target=worker, name="MITS-V8-News-Refresh", daemon=True).start()
        self.root.after(MITS_NEWS_REFRESH_SECONDS * 1000, self._scheduled_news_refresh)

    def _open_backtest(self):
        """فتح واجهة الباك تست"""
        if self.backtest_ui is None or not self.backtest_ui.window.winfo_exists():
            self.backtest_ui = SimpleBacktestUI(self.root)
        else:
            self.backtest_ui.window.lift()

    def _open_scenario(self):
        """فتح واجهة محاكاة السيناريوهات"""
        if self.scenario_ui is None or not self.scenario_ui.window.winfo_exists():
            self.scenario_ui = ScenarioUI(self.root)
        else:
            self.scenario_ui.window.lift()

# ===================================================================
# واجهة محاكاة السيناريوهات
# ===================================================================

class ScenarioUI:
    def __init__(self, root):
        self.root = root
        self.simulator = ScenarioSimulator()
        self._setup_ui()

    def _setup_ui(self):
        """إعداد واجهة محاكاة السيناريوهات"""
        self.window = tk.Toplevel(self.root)
        self.window.title("🎮 نظام محاكاة السيناريوهات المتقدم")
        self.window.geometry("900x700")
        self.window.configure(bg="#1e1e2e")

        # إطار إنشاء السيناريوهات
        create_frame = ttk.LabelFrame(self.window, text="🎯 إنشاء سيناريو جديد", padding=15)
        create_frame.pack(fill="x", padx=20, pady=10)

        ttk.Label(create_frame, text="اسم السيناريو:").grid(row=0, column=0, padx=5, pady=5)
        self.scenario_name = ttk.Entry(create_frame, width=20)
        self.scenario_name.insert(0, "سيناريو محافظ")
        self.scenario_name.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(create_frame, text="وقف الخسارة (نقطة):").grid(row=0, column=2, padx=5, pady=5)
        self.stop_loss = ttk.Entry(create_frame, width=10)
        self.stop_loss.insert(0, "1500")
        self.stop_loss.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(create_frame, text="هدف الربح (نقطة):").grid(row=1, column=0, padx=5, pady=5)
        self.take_profit = ttk.Entry(create_frame, width=10)
        self.take_profit.insert(0, "5000")
        self.take_profit.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(create_frame, text="Trailing (نقطة):").grid(row=1, column=2, padx=5, pady=5)
        self.trailing = ttk.Entry(create_frame, width=10)
        self.trailing.insert(0, "3000")
        self.trailing.grid(row=1, column=3, padx=5, pady=5)

        ttk.Label(create_frame, text="RSI دنيا:").grid(row=2, column=0, padx=5, pady=5)
        self.rsi_min = ttk.Entry(create_frame, width=10)
        self.rsi_min.insert(0, "30")
        self.rsi_min.grid(row=2, column=1, padx=5, pady=5)

        ttk.Label(create_frame, text="RSI عليا:").grid(row=2, column=2, padx=5, pady=5)
        self.rsi_max = ttk.Entry(create_frame, width=10)
        self.rsi_max.insert(0, "70")
        self.rsi_max.grid(row=2, column=3, padx=5, pady=5)

        create_btn = ttk.Button(create_frame, text="➕ إنشاء السيناريو", command=self._create_scenario)
        create_btn.grid(row=3, column=0, columnspan=4, pady=10)

        # إعداد البيانات
        data_frame = ttk.LabelFrame(self.window, text="📊 إعدادات البيانات", padding=15)
        data_frame.pack(fill="x", padx=20, pady=5)

        ttk.Label(data_frame, text="تاريخ البدء:").grid(row=0, column=0, padx=5, pady=5)
        self.start_date = ttk.Entry(data_frame, width=15)
        self.start_date.insert(0, "2024-01-01")
        self.start_date.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(data_frame, text="تاريخ النهاية:").grid(row=0, column=2, padx=5, pady=5)
        self.end_date = ttk.Entry(data_frame, width=15)
        self.end_date.insert(0, "2024-12-31")
        self.end_date.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(data_frame, text="الرصيد الأولي:").grid(row=1, column=0, padx=5, pady=5)
        self.initial_balance = ttk.Entry(data_frame, width=15)
        self.initial_balance.insert(0, "1000")
        self.initial_balance.grid(row=1, column=1, padx=5, pady=5)

        run_btn = ttk.Button(data_frame, text="🚀 تشغيل جميع السيناريوهات", command=self._run_all_scenarios)
        run_btn.grid(row=1, column=2, columnspan=2, pady=5)

        # عرض النتائج
        results_frame = ttk.LabelFrame(self.window, text="📊 نتائج المحاكاة", padding=15)
        results_frame.pack(fill="both", expand=True, padx=20, pady=10)

        self.results_text = scrolledtext.ScrolledText(results_frame, font=("Consolas", 9),
                                                      bg="#1e1e2e", fg="#a6e3a1", wrap=tk.WORD)
        self.results_text.pack(fill="both", expand=True)

    def _create_scenario(self):
        """إنشاء سيناريو جديد"""
        name = self.scenario_name.get()

        try:
            params = {
                'name': name,
                'stop_loss': int(self.stop_loss.get()),
                'take_profit': int(self.take_profit.get()),
                'trailing_start': int(self.trailing.get()),
                'rsi_entry_min': int(self.rsi_min.get()),
                'rsi_entry_max': int(self.rsi_max.get()),
                'lot': 0.01
            }

            scenario_id = self.simulator.create_scenario(name, params)
            self.results_text.insert("end", f"✅ تم إنشاء السيناريو: {name} (ID: {scenario_id})\n")
            self.results_text.see("end")

        except Exception as e:
            self.results_text.insert("end", f"❌ خطأ في إنشاء السيناريو: {e}\n")

    def _run_all_scenarios(self):
        """تشغيل جميع السيناريوهات"""
        if not self.simulator.scenarios:
            self.results_text.insert("end", "⚠️ لا توجد سيناريوهات للتشغيل\n")
            return

        start_date = self.start_date.get()
        end_date = self.end_date.get()
        try:
            balance = float(self.initial_balance.get())
        except:
            balance = 1000

        self.results_text.insert("end", f"⏳ جاري تشغيل {len(self.simulator.scenarios)} سيناريو...\n")
        self.window.update()

        def task():
            try:
                # سحب البيانات
                if not mt5.initialize():
                    self.root.after(0, lambda: self.results_text.insert("end", "❌ فشل الاتصال بـ MT5\n"))
                    return

                if not mt5.symbol_select(MT5_SYMBOL, True):
                    self.root.after(0, lambda: self.results_text.insert("end", "❌ فشل اختيار الرمز\n"))
                    mt5.shutdown()
                    return

                start_dt = datetime.strptime(start_date, "%Y-%m-%d")
                end_dt = datetime.strptime(end_date, "%Y-%m-%d")

                rates = mt5.copy_rates_range(MT5_SYMBOL, mt5.TIMEFRAME_M1, start_dt, end_dt)

                if rates is None or len(rates) == 0:
                    self.root.after(0, lambda: self.results_text.insert("end", "❌ فشل سحب البيانات\n"))
                    mt5.shutdown()
                    return

                df = pd.DataFrame(rates)
                df['time'] = pd.to_datetime(df['time'], unit='s')

                # تشغيل جميع السيناريوهات
                for scenario in self.simulator.scenarios:
                    results = self.simulator.run_scenario(scenario['id'], df, balance)
                    self.root.after(0, lambda r=results, s=scenario: self._display_scenario_result(r, s))

                # مقارنة السيناريوهات
                comparison = self.simulator.compare_scenarios()
                self.root.after(0, lambda: self._display_comparison(comparison))

                mt5.shutdown()

            except Exception as e:
                self.root.after(0, lambda: self.results_text.insert("end", f"❌ خطأ: {e}\n"))

        threading.Thread(target=task, daemon=True).start()

    def _display_scenario_result(self, results, scenario):
        """عرض نتيجة سيناريو"""
        display = f"""
🎯 {scenario['name']}
{'=' * 40}
• الصفقات: {results['total_trades']}
• الفوز: {results['winning_trades']} ({results['win_rate']:.1f}%)
• الربح: ${results['total_profit']:.2f} ({results['total_profit_percent']:.1f}%)
• التراجع: {results['max_drawdown']:.1f}%
{'=' * 40}
"""
        self.results_text.insert("end", display)
        self.results_text.see("end")

    def _display_comparison(self, comparison):
        """عرض مقارنة السيناريوهات"""
        display = f"""
🏆 مقارنة السيناريوهات
{'=' * 50}
• أفضل أداء: {comparison.get('best_performer', 'لا يوجد')}
• أسوأ أداء: {comparison.get('worst_performer', 'لا يوجد')}

{'=' * 50}
"""
        self.results_text.insert("end", display)

        for scenario in comparison.get('scenarios', []):
            display += f"📊 {scenario['name']}: ${scenario['profit']:.2f} ({scenario['profit_percent']:.1f}%) - فوز {scenario['win_rate']:.1f}%\n"

        self.results_text.insert("end", display)
        self.results_text.see("end")

# ===================================================================
# 19. الكائنات العامة
# ===================================================================

technical_analyzer = TechnicalAnalyzer()
advanced_analyzer = AdvancedTechnicalAnalyzer()

# ===================================================================
# 20. التشغيل الرئيسي
# ===================================================================

def main():
    system = MITSSystemV6()
    root = tk.Tk()
    dashboard = DashboardV8(root, system)  # استخدام الواجهة المحسنة مع باك تست
    system.set_dashboard(dashboard)
    root.mainloop()


# ===================================================================
# نظام باك تست متقدم على البيانات التاريخية
# ===================================================================

class BacktestEngine:
    def __init__(self):
        self.symbol = MT5_SYMBOL
        self.results = []
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0
        self.max_drawdown = 0
        self.win_rate = 0
        self.profit_factor = 0
        self.avg_win = 0
        self.avg_loss = 0
        self.sharpe_ratio = 0

    def run_backtest(self, start_date: str, end_date: str, initial_balance: float = 1000) -> Dict:
        """تشغيل باك تست متقدم على البيانات التاريخية من MT5"""
        logger.info(f"🚀 بدء باك تست من {start_date} إلى {end_date}")

        try:
            if not mt5.initialize():
                logger.error("فشل تهيئة MT5 للباك تست")
                return {"error": "فشل الاتصال بـ MT5"}

            if not mt5.symbol_select(self.symbol, True):
                logger.error(f"فشل اختيار الرمز {self.symbol}")
                return {"error": "فشل اختيار الرمز"}

            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")

            rates = mt5.copy_rates_range(self.symbol, mt5.TIMEFRAME_M1, start_dt, end_dt)

            if rates is None or len(rates) == 0:
                logger.error("فشل سحب البيانات التاريخية")
                return {"error": "فشل سحب البيانات"}

            logger.info(f"✅ تم سحب {len(rates)} شمعة تاريخية")

            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')

            results = self._simulate_trading(df, initial_balance)

            logger.info(f"✅ اكتمل الباك تست: {results['total_trades']} صفقة")

            return results

        except Exception as e:
            logger.error(f"خطأ في الباك تست: {e}")
            return {"error": str(e)}
        finally:
            mt5.shutdown()

    def _simulate_trading(self, df: pd.DataFrame, initial_balance: float) -> Dict:
        """محاكاة التداول على البيانات التاريخية"""
        balance = initial_balance
        position = None
        entry_price = 0
        entry_time = None
        position_type = None
        lot = 0.01

        self.results = []
        peak_balance = initial_balance
        max_drawdown = 0

        symbol_info = mt5.symbol_info(self.symbol)
        point = symbol_info.point if symbol_info else 0.01

        for i in range(50, len(df)):
            current_candle = df.iloc[i]
            current_price = current_candle['close']
            current_time = current_candle['time']

            historical_data = df.iloc[i-50:i]

            rsi = self._calculate_rsi(historical_data)
            sma_20 = historical_data['close'].rolling(20).mean().iloc[-1]
            sma_50 = historical_data['close'].rolling(50).mean().iloc[-1]

            signal = None

            if rsi < 30 and current_price > sma_20 > sma_50:
                signal = 'BUY'
            elif rsi > 70 and current_price < sma_20 < sma_50:
                signal = 'SELL'

            if position:
                if position_type == 'BUY':
                    profit_points = (current_price - entry_price) / point
                else:
                    profit_points = (entry_price - current_price) / point

                profit = profit_points * lot * 100

                if profit_points <= -1500:
                    balance += profit
                    self._record_trade(entry_time, current_time, position_type, entry_price, current_price, profit, profit_points, "SL")
                    position = None

                elif profit_points >= 5000:
                    balance += profit
                    self._record_trade(entry_time, current_time, position_type, entry_price, current_price, profit, profit_points, "TP")
                    position = None

                elif profit_points >= 3000:
                    if position_type == 'BUY' and (current_price - entry_price) / point < profit_points * 0.7:
                        balance += profit
                        self._record_trade(entry_time, current_time, position_type, entry_price, current_price, profit, profit_points, "Trailing")
                        position = None
                    elif position_type == 'SELL' and (entry_price - current_price) / point < profit_points * 0.7:
                        balance += profit
                        self._record_trade(entry_time, current_time, position_type, entry_price, current_price, profit, profit_points, "Trailing")
                        position = None

            elif signal and balance >= initial_balance * 0.9:
                position_type = signal
                entry_price = current_price
                entry_time = current_time
                position = True
                lot = 0.01

            if balance > peak_balance:
                peak_balance = balance

            current_drawdown = (peak_balance - balance) / peak_balance
            if current_drawdown > max_drawdown:
                max_drawdown = current_drawdown

        if position:
            last_price = df.iloc[-1]['close']
            if position_type == 'BUY':
                profit_points = (last_price - entry_price) / point
            else:
                profit_points = (entry_price - last_price) / point

            profit = profit_points * lot * 100
            balance += profit
            self._record_trade(entry_time, df.iloc[-1]['time'], position_type, entry_price, last_price, profit, profit_points, "End")

        return self._calculate_statistics(balance, initial_balance, max_drawdown)

    def _calculate_rsi(self, df: pd.DataFrame, period: int = 14) -> float:
        """حساب RSI"""
        if len(df) < period + 1:
            return 50

        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

        if loss.iloc[-1] == 0:
            return 100

        rs = gain.iloc[-1] / loss.iloc[-1]
        rsi = 100 - (100 / (1 + rs))

        return rsi

    def _record_trade(self, entry_time, exit_time, position_type, entry_price, exit_price, profit, points, reason):
        """تسجيل صفقة"""
        self.results.append({
            'entry_time': entry_time,
            'exit_time': exit_time,
            'type': position_type,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'profit': profit,
            'points': points,
            'reason': reason
        })

    def _calculate_statistics(self, final_balance, initial_balance, max_drawdown) -> Dict:
        """حساب الإحصائيات"""
        self.total_trades = len(self.results)
        self.winning_trades = len([r for r in self.results if r['profit'] > 0])
        self.losing_trades = len([r for r in self.results if r['profit'] <= 0])
        self.total_profit = final_balance - initial_balance
        self.max_drawdown = max_drawdown
        self.win_rate = self.winning_trades / self.total_trades if self.total_trades > 0 else 0

        if self.winning_trades > 0:
            self.avg_win = sum([r['profit'] for r in self.results if r['profit'] > 0]) / self.winning_trades

        if self.losing_trades > 0:
            self.avg_loss = sum([r['profit'] for r in self.results if r['profit'] <= 0]) / self.losing_trades

        total_wins = sum([r['profit'] for r in self.results if r['profit'] > 0])
        total_losses = abs(sum([r['profit'] for r in self.results if r['profit'] <= 0]))
        self.profit_factor = total_wins / total_losses if total_losses > 0 else 0

        if self.total_trades > 1:
            profits = [r['profit'] for r in self.results]
            avg_return = sum(profits) / len(profits)
            std_return = (sum([(x - avg_return) ** 2 for x in profits]) / len(profits)) ** 0.5
            self.sharpe_ratio = avg_return / std_return if std_return > 0 else 0

        return {
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'total_profit': self.total_profit,
            'total_profit_percent': (self.total_profit / initial_balance) * 100,
            'final_balance': final_balance,
            'initial_balance': initial_balance,
            'max_drawdown': max_drawdown * 100,
            'win_rate': self.win_rate * 100,
            'avg_win': self.avg_win,
            'avg_loss': self.avg_loss,
            'profit_factor': self.profit_factor,
            'sharpe_ratio': self.sharpe_ratio,
            'trades': self.results
        }

# ===================================================================
# نظام تحليل متعدد الأزواج
# ===================================================================

class MultiSymbolAnalyzer:
    def __init__(self):
        self.symbols = ["XAUUSD.m", "EURUSD.m", "GBPUSD.m", "USDJPY.m"]
        self.analysis_results = {}

    def analyze_all_symbols(self) -> Dict:
        """تحليل جميع الأزواج المتاحة"""
        results = {}

        for symbol in self.symbols:
            try:
                if not mt5.symbol_select(symbol, True):
                    results[symbol] = {"error": "الرمز غير متاح"}
                    continue

                # سحب البيانات الحديثة
                rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, 100)
                if rates is None or len(rates) == 0:
                    results[symbol] = {"error": "فشل سحب البيانات"}
                    continue

                df = pd.DataFrame(rates)
                df['time'] = pd.to_datetime(df['time'], unit='s')

                # تحليل بسيط
                analysis = self._analyze_symbol(df, symbol)
                results[symbol] = analysis

            except Exception as e:
                results[symbol] = {"error": str(e)}

        self.analysis_results = results
        return results

    def _analyze_symbol(self, df: pd.DataFrame, symbol: str) -> Dict:
        """تحليل زوج واحد"""
        current_price = df['close'].iloc[-1]
        sma_20 = df['close'].rolling(20).mean().iloc[-1]
        sma_50 = df['close'].rolling(50).mean().iloc[-1]

        # RSI
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain.iloc[-1] / loss.iloc[-1] if loss.iloc[-1] != 0 else 0
        rsi = 100 - (100 / (1 + rs))

        # تحديد الاتجاه
        if current_price > sma_20 > sma_50:
            trend = "صاعد قوي"
            signal = "شراء محتمل"
        elif current_price > sma_20:
            trend = "صاعد"
            signal = "انتظار"
        elif current_price < sma_20 < sma_50:
            trend = "هابط قوي"
            signal = "بيع محتمل"
        elif current_price < sma_20:
            trend = "هابط"
            signal = "انتظار"
        else:
            trend = "محايد"
            signal = "انتظار"

        # التحقق من التشبع
        if rsi > 70:
            rsi_status = "تشبع شرائي"
            if trend == "صاعد":
                signal = "تجنب الشراء"
        elif rsi < 30:
            rsi_status = "تشبع بيعي"
            if trend == "هابط":
                signal = "تجنب البيع"
        else:
            rsi_status = "محايد"

        return {
            "symbol": symbol,
            "current_price": current_price,
            "trend": trend,
            "rsi": rsi,
            "rsi_status": rsi_status,
            "signal": signal,
            "sma_20": sma_20,
            "sma_50": sma_50
        }

    def get_best_opportunity(self) -> Dict:
        """الحصول على أفضل فرصة بين جميع الأزواج"""
        if not self.analysis_results:
            return {"error": "لا توجد تحليلات"}

        best_opportunity = None
        best_score = -1

        for symbol, analysis in self.analysis_results.items():
            if "error" in analysis:
                continue

            # حساب نقاطة الفرصة
            score = 0
            if analysis["signal"] in ["شراء محتمل", "بيع محتمل"]:
                score += 2
            if analysis["rsi_status"] in ["تشبع شرائي", "تشبع بيعي"]:
                score += 1
            if "قوي" in analysis["trend"]:
                score += 1

            if score > best_score:
                best_score = score
                best_opportunity = analysis

        return best_opportunity if best_opportunity else {"message": "لا توجد فرص واضحة"}

# ===================================================================
# نظام تعلم آلي بسيط
# ===================================================================

class SimpleMLModel:
    def __init__(self):
        self.historical_patterns = {}
        self.pattern_weights = {}

    def learn_from_trades(self, trades: List[Dict]):
        """التعلم من الصفقات التاريخية"""
        pattern_stats = {}

        for trade in trades:
            # استخراج الأنماط من الصفقة
            if 'rsi_at_entry' in trade:
                rsi_range = self._get_rsi_range(trade['rsi_at_entry'])
                if rsi_range not in pattern_stats:
                    pattern_stats[rsi_range] = {'total': 0, 'wins': 0, 'total_profit': 0}

                pattern_stats[rsi_range]['total'] += 1
                pattern_stats[rsi_range]['total_profit'] += trade.get('profit', 0)
                if trade.get('profit', 0) > 0:
                    pattern_stats[rsi_range]['wins'] += 1

        # حساب أوزان الأنماط
        for pattern, stats in pattern_stats.items():
            if stats['total'] >= 3:  # تحتاج 3 صفقات على الأقل
                win_rate = stats['wins'] / stats['total']
                avg_profit = stats['total_profit'] / stats['total']

                # الوزن يعتمد على نسبة الفوز والربح المتوسط
                self.pattern_weights[pattern] = win_rate * 0.6 + (avg_profit / 100) * 0.4

        self.historical_patterns = pattern_stats

        return pattern_stats

    def _get_rsi_range(self, rsi: float) -> str:
        """تحويل RSI إلى نطاق"""
        if rsi < 20:
            return "تشبع بيعي شديد"
        elif rsi < 30:
            return "تشبع بيعي"
        elif rsi < 40:
            return "منخفض"
        elif rsi < 60:
            return "محايد"
        elif rsi < 70:
            return "مرتفع"
        elif rsi < 80:
            return "تشبع شرائي"
        else:
            return "تشبع شرائي شديد"

    def predict_signal(self, current_rsi: float, current_trend: str) -> Tuple[str, float]:
        """التنبؤ بالإشارة بناءً على التعلم"""
        rsi_range = self._get_rsi_range(current_rsi)

        if rsi_range in self.pattern_weights:
            confidence = self.pattern_weights[rsi_range]

            # إذا كان الوزن عالي (>0.6)، نوصي بالاتجاه
            if confidence > 0.6:
                if "تشبع بيعي" in rsi_range and current_trend in ["صاعد", "صاعد قوي"]:
                    return "BUY", confidence
                elif "تشبع شرائي" in rsi_range and current_trend in ["هابط", "هابط قوي"]:
                    return "SELL", confidence

        return "WAIT", 0.0

    def get_learning_summary(self) -> str:
        """الحصول على ملخص التعلم"""
        if not self.historical_patterns:
            return "لا توجد بيانات تعلم كافية"

        summary = "🧠 ملخص التعلم الآلي:\n"
        summary += "=" * 40 + "\n"

        for pattern, stats in self.historical_patterns.items():
            if stats['total'] >= 3:
                win_rate = stats['wins'] / stats['total']
                avg_profit = stats['total_profit'] / stats['total']
                weight = self.pattern_weights.get(pattern, 0)

                summary += f"📊 {pattern}:\n"
                summary += f"   الصفقات: {stats['total']}\n"
                summary += f"   نسبة الفوز: {win_rate:.1%}\n"
                summary += f"   متوسط الربح: ${avg_profit:.2f}\n"
                summary += f"   الوزن: {weight:.2f}\n\n"

        return summary


if __name__ == "__main__":
    main()
