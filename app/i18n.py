"""Centralized English/Arabic localization for the MITS desktop interface.

Trading, risk, market-data and notification logic are intentionally kept outside
this module. English is the first-run default; the selected locale is persisted.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

_TRANSLATIONS = {
    "الرئيسية": "Home",
    "مزودو الذكاء الاصطناعي": "AI Providers",
    "وكيل MITS المحلي": "MITS Local Agent",
    "حماية رأس المال": "Capital Protection",
    "ذكاء الذهب الكمي": "Gold Quant Intelligence",
    "المحرك الكمي": "Quant Engine",
    "🎛️ التحكم": "Controls",
    "مزود الذكاء:": "AI Provider:",
    "🔗 اتصال MT5": "Connect MT5",
    "▶️ تشغيل V8 Alpha": "Start V8 Alpha",
    "⏹️ إيقاف": "Stop",
    "💰 الرصيد: --": "Balance: --",
    "💓 حالة النظام v6.0": "System Status v6.0",
    "الحالة: ⚪ متوقف": "Status: Stopped",
    "💓 النبض: 0": "Heartbeat: 0",
    "📊 السوق: ⚪": "Market: —",
    "⚙️ التداول: ⚪": "Trading: —",
    "الحساب: غير معروف": "Account: Unknown",
    "تراجع الحساب: 0.0% / حد 50%": "Account drawdown: 0.0% / 50% limit",
    "📈 الاتجاه: ⚪ محايد": "Trend: Neutral",
    "📊 النمط: ⚪ لا يوجد": "Pattern: None",
    "📰 الأخبار: ⚪ محايد": "News: Neutral",
    "📱 Telegram: ⚪": "Telegram: —",
    "WhatsApp: ⚪": "WhatsApp: —",
    "📊 RSI: ⚪ 50": "RSI: 50",
    "📈 MACD: ⚪ محايد": "MACD: Neutral",
    "⏰ آخر تحليل: --": "Last analysis: --",
    "📊 التحليلات: 0": "Analyses: 0",
    "📈 الصفقات: 0": "Positions: 0",
    "⏱️ عداد التحليل التالي": "Next Analysis Countdown",
    "📋 سجلات النظام": "System Logs",
    "🗑️ مسح": "Clear",
    "📤 تصدير": "Export",
    "📊 السجلات: 0": "Logs: 0",
    "📊 مركز التحليل الفني والأخبار والقرار": "Technical, News & Decision Center",
    "📈 التحليل الفني": "Technical Analysis",
    "📰 الأخبار": "News",
    "🤖 قرار AI v6.0": "AI Decision v6.0",
    "📊 الصفقات": "Positions",
    "🔥 باك تست": "Backtest",
    "🎮 محاكاة": "Simulation",
    "محطة استخبارات الذهب — XAUUSD فقط": "Gold Intelligence — XAUUSD Only",
    "تحديث التحليل": "Refresh Analysis",
    "استيراد تقويم أخبار CSV": "Import News Calendar CSV",
    "تقلب الذهب والانحراف المعياري المحقق": "Gold Volatility & Realized Standard Deviation",
    "القيمة العادلة النموذجية": "Model Fair Value",
    "الجلسات والسيولة وجودة التنفيذ": "Sessions, Liquidity & Execution Quality",
    "حالة المصدر وسلامة البيانات": "Source & Data Integrity",
    "تدريب النموذج من CSV": "Train Model from CSV",
    "تقييم بيانات حالية CSV": "Score Current Data CSV",
    "تحليل ضغط العوامل الاقتصادية CSV": "Analyze Macro Pressure CSV",
    "مرشحو الاستراتيجيات البحثية الثلاث": "Three Research Strategy Candidates",
    "تحليل شموع CSV دون اتصال": "Analyze OHLC CSV Offline",
    "تحليل سجل صفقات CSV": "Analyze Trade Log CSV",
    "لا توجد بيانات كافية": "Insufficient data",
    "بيانات غير كافية": "Insufficient data",
    "غير متاح": "Unavailable",
    "غير متاحة": "Unavailable",
    "غير معروف": "Unknown",
    "متوقف": "Stopped",
    "مفعل": "Enabled",
    "غير مفعل": "Disabled",
    "متصل": "Connected",
    "غير متصل": "Disconnected",
    "محايد": "Neutral",
    "صاعد قوي": "Strong Bullish",
    "صاعد": "Bullish",
    "هابط قوي": "Strong Bearish",
    "هابط": "Bearish",
    "لا يوجد": "None",
    "لم يتم تحميل أخبار اليوم بعد. استورد تقويم الأخبار من تبويب ذكاء الذهب الكمي أو اضبط مصدر الأخبار الاختياري.\nسيظهر هنا ملخص الأخبار، بينما يبقى الشريط السفلي ظاهراً دائماً.": "Today's news has not been loaded. Import a news calendar from Gold Quant Intelligence or configure an optional news source.\nThe news summary appears here; the bottom ticker remains visible.",
    "بانتظار أول قراءة فنية من MT5.\nسيظهر هنا الرمز والإطار الزمني وآخر شمعة مغلقة وحالة السوق ومستويات البنية الفنية.\nاتصل بحساب DEMO ثم اضغط تحديث التحليل أو شغّل دورة التحليل.": "Waiting for the first MT5 technical reading.\nThe symbol, timeframe, last closed candle, market state and structure levels will appear here.\nConnect a DEMO account, then refresh the analysis or start an analysis cycle.",
    "لا يوجد قرار تحليل بعد. لن يصدر قرار إلا بعد اكتمال دورة التحليل وتوفر بيانات صالحة.\nتذكير: نسخة Alpha لا تفتح صفقات حقيقية.": "No analysis decision yet. A decision requires a completed analysis cycle and valid data.\nReminder: the Alpha version does not open live trades.",
    "حالة المراكز: بانتظار بيانات MT5.\nإذا لم توجد صفقات مفتوحة فسيظهر ذلك صراحة هنا.": "Position status: waiting for MT5 data.\nIf there are no open positions, that will be stated here.",
    "Language": "Language",
    "الرصيد": "Balance",
    "السوق": "Market",
    "التداول": "Trading",
    "الحساب": "Account",
    "الصفقات": "Positions",
    "التحليلات": "Analyses",
    "الأخبار": "News",
    "الاتجاه": "Trend",
    "اتصال MT5": "Connect MT5",
    "طلب تحليل السوق الآن (دون تنفيذ صفقة)": "Request Market Analysis (No Trade Execution)",
    "اختبار وحفظ وتفعيل": "Test, Save & Activate",
    "الحصول على API": "Get API",
    "غير مختبر": "Not tested",
    "اختبار مزود AI": "AI Provider Test",
    "مسح المحادثة": "Clear Chat",
    "أدوات الوكيل": "Agent Tools",
    "الرمز:": "Symbol:",
    "تحليل الشارت محلياً": "Analyze Chart Locally",
    "تحديث": "Refresh",
    "حفظ": "Save",
    "إلغاء": "Cancel",
    "إغلاق": "Close",
    "نجح": "Success",
    "فشل": "Failed",
    "تجريبي": "Demo",
    "حقيقي": "Live",
    "مباشر": "Live",
    "بانتظار": "Waiting for",
    "MITS Quantitative Core — بحث وتحليل محلي دون AI": "MITS Quantitative Core — Local Research & Analysis (No AI)",
    "حالة السوق: بانتظار بيانات M15 المغلقة.": "Market state: waiting for closed M15 data.",
    "إحصاءات سجل الصفقات: لم يتم تحميل بيانات.": "Trade log statistics: no data loaded.",
    "لا توجد بيانات كافية. هذه الاستراتيجيات تصدر مرشحين بحثيين فقط ولا تنفذ أوامر تداول في Alpha. ": "Insufficient data. These strategies produce research candidates only and do not execute trades in Alpha.",
}

def translate_text(value: str, language: str) -> str:
    if language != "en" or not isinstance(value, str):
        return value
    if value in _TRANSLATIONS:
        return _TRANSLATIONS[value]
    result = value
    for source in sorted(_TRANSLATIONS, key=len, reverse=True):
        if source and source in result:
            result = result.replace(source, _TRANSLATIONS[source])
    return result

class LanguageManager:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._language = "en"
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            value = data.get("language") if isinstance(data, dict) else None
            if value in {"en", "ar"}:
                self._language = value
        except (OSError, ValueError, TypeError):
            self._language = "en"

    def get_language(self) -> str:
        return self._language

    def set_language(self, language: str) -> None:
        if language not in {"en", "ar"}:
            raise ValueError("language must be 'en' or 'ar'")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps({"language": language}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporary, self.path)
        self._language = language
