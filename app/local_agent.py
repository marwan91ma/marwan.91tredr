"""MITS Local AI Agent.

Offline-first assistant with a deterministic Arabic knowledge/reasoning layer.
Optional Ollama support is restricted to localhost; this module never calls a
remote AI provider or an external URL.
"""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests


class LocalAgent:
    """Offline-first conversational assistant for MITS.

    The built-in engine is rule/retrieval based, not a trained language model.
    It can answer supported MITS/trading questions without network access.
    For broader free-form local language generation, an optional Ollama model
    can be used if already installed and downloaded on the same computer.
    """

    DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
    DEFAULT_OLLAMA_MODEL = "qwen2.5:3b"
    MAX_HISTORY = 12

    KNOWLEDGE: List[Dict[str, Any]] = [
        {
            "id": "risk_basics", "topics": ["مخاطرة", "ادارة راس المال", "وقف الخسارة", "risk", "stop loss", "position sizing"],
            "answer": (
                "إدارة المخاطر تبدأ بتحديد مبلغ الخسارة المقبول قبل الدخول، ثم حساب حجم العقد من مسافة وقف الخسارة "
                "وقيمة الحركة ومواصفات العقد لدى الوسيط. لا تحدد اللوت من الرصيد وحده. ويجب وضع حدود منفصلة للخسارة اليومية، "
                "وإجمالي المخاطر المفتوحة، والتعرض للعملات المترابطة. قاطع التراجع 50% في MITS هو قاطع طوارئ متأخر، وليس "
                "حد مخاطرة يومياً مناسباً."
            ),
        },
        {
            "id": "smc", "topics": ["smc", "سمارت موني", "السيولة", "liquidity sweep", "sweep", "bos", "choch", "order block", "fvg", "fair value gap"],
            "answer": (
                "تحليل SMC يصف بنية السوق ومناطق السيولة. Liquidity Sweep هو تجاوز مستوى تتجمع حوله أوامر محتملة ثم عودة السعر؛ "
                "BOS كسر يؤكد استمرار البنية، وCHOCH تغير محتمل في سلوكها، وOrder Block منطقة شموع مرتبطة بحركة اندفاعية، "
                "وFVG فجوة عدم توازن سعري. هذه تسميات تحليلية وليست ضماناً للانعكاس أو الدخول. يجب تعريف شروط كل مفهوم رقمياً "
                "واختباره على بيانات لم تُستخدم في بناء الاستراتيجية."
            ),
        },
        {
            "id": "backtest", "topics": ["باك تست", "backtest", "اختبار تاريخي", "walk forward", "مونت كارلو", "monte carlo", "out of sample"],
            "answer": (
                "الباك تست يحاكي قواعد الاستراتيجية على بيانات تاريخية. حتى يكون مفيداً، يجب احتساب Bid/Ask والسبريد والعمولة "
                "والانزلاق والسواب ومواصفات العقد، ومنع استخدام بيانات مستقبلية. بعده نحتاج Out-of-Sample وWalk-Forward "
                "واختبارات Monte Carlo، ثم Forward Testing على Demo. الربح التاريخي وحده لا يثبت وجود Edge مستمر."
            ),
        },
        {
            "id": "offline", "topics": ["بدون انترنت", "دون انترنت", "اوفلاين", "offline", "انترنت", "اتصال", "محلي", "local model"],
            "answer": (
                "أنا أعمل بالمحرك المحلي المدمج ولا أحتاج الإنترنت للإجابات المعرفية المدعومة. أستطيع أيضاً قراءة حالة MITS "
                "والبيانات المحفوظة محلياً عند توفرها. لكن الأسعار الحية والأخبار الجديدة ومعلومات الوسيط تحتاج اتصال MT5 أو "
                "مصدر البيانات المعني. وللمحادثة الحرة الأقرب إلى نموذج لغوي دون إنترنت، يمكن تثبيت نموذج محلي مسبقاً عبر Ollama؛ "
                "تنزيل النموذج يحتاج الإنترنت مرة واحدة، أما تشغيله لاحقاً فيمكن أن يكون محلياً."
            ),
        },
        {
            "id": "mt5", "topics": ["ميتاتريدر", "mt5", "ميتاتريدر 5", "وسيط", "broker", "demo", "حقيقي", "real account"],
            "answer": (
                "MT5 هو جسر بيانات وتنفيذ الوسيط. حالة الاتصال لا تساوي أن السوق مفتوح، ووجود صفقة في المنصة لا يعني بالضرورة "
                "أنها صفقة أنشأها MITS. يجب مطابقة الرمز والـ Magic Number وحالة الأمر والتنفيذ الفعلية. لا أستطيع تأكيد حالة "
                "حسابك الآن ما لم تكن المنصة متصلة وكانت بيانات الحساب متاحة للنظام."
            ),
        },
        {
            "id": "spread", "topics": ["سبريد", "spread", "انزلاق", "slippage", "عمولة", "commission"],
            "answer": (
                "السبريد هو الفرق بين سعر Ask وسعر Bid، وهو تكلفة مباشرة للدخول والخروج. الانزلاق هو الفرق بين السعر المتوقع "
                "وسعر التنفيذ الفعلي. لذلك قد تكون الاستراتيجية رابحة على أسعار الإغلاق لكنها خاسرة بعد تكاليف التنفيذ، خصوصاً "
                "في السكالبينغ وأوقات الأخبار وضعف السيولة."
            ),
        },
        {
            "id": "leverage", "topics": ["رافعة", "leverage", "رافعة مالية"],
            "answer": (
                "الرافعة المالية تقلل الهامش المطلوب لفتح حجم اسمي معين، لكنها لا تقلل الخسارة الناتجة عن حركة السعر. "
                "حجم العقد ووقف الخسارة هما ما يحددان الخسارة التقريبية، مع مراعاة قيمة العقد وتكاليف التنفيذ."
            ),
        },
        {
            "id": "rsi", "topics": ["rsi", "مؤشر القوة النسبية", "تشبع شرائي", "تشبع بيعي"],
            "answer": (
                "RSI يقيس زخم الحركة ضمن نطاق 0–100. القراءات فوق 70 توصف تقليدياً بأنها تشبع شرائي وتحت 30 تشبع بيعي، "
                "لكنها لا تعني وحدها أن السعر سينعكس. في الاتجاهات القوية قد يبقى المؤشر في مناطق التشبع لفترة. استخدمه "
                "كقرينة ضمن سياق البنية والاتجاه، لا كإشارة مستقلة."
            ),
        },
        {
            "id": "agent", "topics": ["ماذا تستطيع", "مساعد", "وكيل", "agent", "كيف تعمل", "قدراتك", "الاوامر"],
            "answer": (
                "أستطيع العمل دون إنترنت للإجابة عن موضوعات التداول وشرح مفاهيم MITS، وتلخيص المعلومات المحلية التي يتيحها "
                "النظام، وشرح حالة الاتصال والحساب والصفقات عند توفرها. أستطيع اقتراح خطوات فحص، لكن محادثتي لا ترسل أوامر "
                "تداول ولا تغيّر المخاطر أو إعدادات الحساب. التحليل الحي يتطلب بيانات MT5 حديثة."
            ),
        },
        {
            "id": "strategy", "topics": ["استراتيجية", "استراتيجيات", "trend pullback", "momentum", "اختيار الاستراتيجية"],
            "answer": (
                "لا توجد استراتيجية واحدة مناسبة لكل ظروف السوق. مبدئياً: Trend Pullback للاتجاه الواضح مع تصحيح، وMomentum "
                "Breakout بعد انضغاط واختراق مؤكد، وSMC Liquidity عند وجود مستوى سيولة وبنية قابلة للتعريف. يجب على Market "
                "Regime Detector تصنيف السوق، ثم تمر كل إشارة عبر شروط دخول وخروج ثابتة واختبارات مستقلة."
            ),
        },
        {
            "id": "support_resistance", "topics": ["الدعم", "المقاومه", "الدعم والمقاومة", "support", "resistance", "مستويات سعرية"],
            "answer": (
                "الدعم منطقة ظهر عندها طلب نسبي وأبطأ السعر أو ارتد، والمقاومة منطقة ظهر عندها عرض نسبي. الأفضل التعامل معها "
                "كمناطق لا كسعر دقيق، وتقييمها من عدد مرات التفاعل، وقوة الرفض، والإطار الزمني، والسياق. اختراق المستوى لا يصبح "
                "مؤكداً إلا وفق شرط إغلاق أو إعادة اختبار محدد مسبقاً."
            ),
        },
        {
            "id": "risk_reward", "topics": ["risk reward", "نسبة العائد للمخاطرة", "العائد الى المخاطرة", "1:2", "نسبة الربح والخسارة"],
            "answer": (
                "نسبة العائد إلى المخاطرة تقارن الربح المستهدف بالخسارة المحتملة. إذا كانت المخاطرة 10 وحدات والهدف 20، فالنسبة "
                "2R مقابل 1R. لكن النسبة وحدها لا تكفي؛ يجب تقييم معدل الفوز، ومتوسط الربح والخسارة الفعليين بعد التكاليف، "
                "والسحب، وحجم العينة. قد تكون استراتيجية ذات هدف كبير غير مربحة إذا كان معدل فوزها منخفضاً جداً."
            ),
        },
        {
            "id": "drawdown", "topics": ["drawdown", "التراجع", "السحب", "هبوط راس المال", "تراجع الحساب"],
            "answer": (
                "Drawdown هو الانخفاض من قمة سابقة في رصيد أو Equity الحساب إلى مستوى لاحق. يجب تحديد هل القياس Balance أم Equity، "
                "والقمة التي يبدأ منها، وهل يشمل الأرباح العائمة. قاطع MITS عند 50% مصمم كحماية طوارئ للحساب، لكن بلوغ خسارة نصف "
                "رأس المال يعني تراجعاً شديداً؛ الأفضل وضع حدود أصغر على مستوى الصفقة واليوم والمحفظة."
            ),
        },
        {
            "id": "atr", "topics": ["atr", "متوسط المدى الحقيقي", "التقلب", "volatility", "مدى الحركة"],
            "answer": (
                "ATR يقيس متوسط المدى الحقيقي للحركة خلال فترة محددة، ويستخدم لتقدير التقلب وتكييف مسافة وقف الخسارة أو حجم المركز. "
                "هو لا يحدد الاتجاه ولا يتنبأ بالسعر. يجب معايرته حسب الرمز والإطار الزمني ومواصفات العقد."
            ),
        },
        {
            "id": "correlation", "topics": ["الارتباط", "correlation", "ارتباط العملات", "الدولار", "التعرض المشترك"],
            "answer": (
                "الارتباط يقيس مدى تحرك عوائد أصلين معاً خلال عينة زمنية محددة. فتح شراء EURUSD وبيع USDCHF مثلاً قد ينتج تعرضاً "
                "متشابهاً للدولار حسب الظروف، لكن الارتباط متغير وليس ثابتاً. ينبغي لمحرك المحفظة حساب التعرض الفعلي للعملات "
                "والارتباط على نوافذ متعددة، لا الاعتماد على علاقة تاريخية واحدة."
            ),
        },
        {
            "id": "candles", "topics": ["شموع يابانية", "شمعة ابتلاعية", "pin bar", "engulfing", "price action", "حركة السعر"],
            "answer": (
                "شموع Price Action تلخص الافتتاح والإغلاق والأعلى والأدنى. الابتلاع وPin Bar قد يقدمان قرائن على تغير ضغط الشراء "
                "والبيع، لكنهما لا يعملان بمعزل عن الموقع والسياق والاتجاه والسيولة. ينبغي تعريف النمط بشروط كمية ثابتة، "
                "مثل نسبة الجسم إلى المدى وطول الذيل، قبل اختباره."
            ),
        },
        {
            "id": "gold", "topics": ["الذهب", "xauusd", "ذهب", "gold", "تداول الذهب"],
            "answer": (
                "XAUUSD يعبّر عادة عن سعر أونصة الذهب مقابل الدولار لدى الوسيط. يتأثر الذهب بعوامل مثل الدولار والعوائد الحقيقية "
                "وتوقعات الفائدة والمخاطر الجيوسياسية، لكن العلاقة ليست آلية في كل جلسة. لا أملك سعراً حياً أو خبراً آنياً دون "
                "اتصال مصدر البيانات؛ لذلك لن أعطي اتجاه شراء أو بيع من دون بيانات حديثة."
            ),
        },
        {
            "id": "self_diagnostics", "topics": ["تشخيص الاعطال", "فحص النظام", "اصلاح الاعطال", "system doctor", "diagnostics", "اعطال النظام"],
            "answer": (
                "أستطيع فحص إصدار Python والاعتمادات وسلامة قواعد SQLite وسجلات الأخطاء وحالة MT5 وOllama. "
                "الإصلاح التلقائي الحالي محدود بإجراءات استعادة تشغيل آمنة مثل إعادة الاتصال بـ MT5 عندما يكون محرك التداول متوقفاً. "
                "لا أعدّل ملفات المصدر أو قاعدة المخاطر تلقائياً؛ إصلاح الكود يحتاج Patch ونسخة احتياطية واختبارات ومراجعة."
            ),
        },
        {
            "id": "market_analysis", "topics": ["تحليل الشارت", "حلل الذهب", "تحليل السوق", "smc analysis", "تحليل محلي", "تحليل فني"],
            "answer": (
                "يمكنني تحليل بيانات الشموع محلياً عند توفر MT5 أو ملفات شموع مخزنة. يشمل التحليل الاتجاه وEMA وATR وRSI "
                "والقمم والقيعان المحورية وBOS وعمليات سحب السيولة وFVG ومستويات الدعم والمقاومة. التحليل وصفي ولا يمثل "
                "أمراً بالتداول؛ يجب التحقق من الإطار الزمني وحداثة آخر شمعة ومخاطر الصفقة."
            ),
        },
        {
            "id": "whatsapp_reports", "topics": ["واتساب", "whatsapp", "تقرير دوري", "تقارير دوريه", "ارسل تقرير"],
            "answer": (
                "يدعم MITS إرسال التنبيهات والتقارير الصادرة عبر WhatsApp Business Cloud API بعد إعداد Meta Business ورقم "
                "الأعمال ورمز الوصول وقالب رسالة معتمد. لا يعمل الإرسال دون إنترنت، ولا يعني إعداد الإرسال الصادر أن استقبال "
                "رسائل المستخدم والرد عليها عبر WhatsApp أصبح مفعلاً؛ ذلك يحتاج Webhook عامّاً وآمناً."
            ),
        },
        {
            "id": "pnl", "topics": ["الارباح والخسائر", "الربح اليوم", "الخساره اليوم", "pnl", "تقرير الاداء", "الربح والخسارة"],
            "answer": (
                "يمكن عرض ربح/خسارة الصفقات المغلقة خلال اليوم والربح العائم للصفقات المفتوحة التي تحمل Magic Number الخاص بـ MITS. "
                "هذه الأرقام لا تشمل الصفقات اليدوية أو أنظمة أخرى، ويجب فصل الربح المحقق عن العائم وعدم الخلط بينهما."
            ),
        },
        {
            "id": "execution_policy", "topics": ["تنفيذ الصفقات", "التداول الالي", "شغل التداول", "اوقف التداول", "execute trades"],
            "answer": (
                "يمكن للوكيل طلب تشغيل أو إيقاف محرك التداول الموجود، لكن التشغيل الذي قد يؤدي إلى أوامر حقيقية يتطلب تأكيداً صريحاً "
                "ويظهر نوع الحساب أولاً. لا يرسل النموذج أوامر MT5 مباشرة ولا يتجاوز Risk Governor؛ كل تنفيذ يمر عبر منطق MITS الحالي. "
                "إيقاف المحرك لا يعني إغلاق الصفقات المفتوحة تلقائياً."
            ),
        },
        {
            "id": "no_trade", "topics": ["لماذا لا يتداول", "ما يفتح صفقات", "لا يفتح صفقه", "no trade", "لا توجد صفقات", "لم ينفذ"],
            "answer": (
                "قد لا يفتح MITS صفقة لأن السوق مغلق، أو لا توجد إشارة مؤهلة، أو الثقة أقل من الحد، أو الحساب غير متصل، "
                "أو التداول الآلي غير مسموح من المنصة، أو قاطع المخاطر HALTED، أو الرمز/السبريد/الطلب غير صالح. هذه احتمالات "
                "تشخيصية وليست سبباً مؤكداً. افحص سجل النظام ووقت آخر دورة وسبب رفض الطلب لدى MT5 قبل تغيير أي إعداد."
            ),
        },
    ]

    def __init__(self, db_path: str = "mits_agent_memory.db", ollama_url: str = DEFAULT_OLLAMA_URL,
                 ollama_model: str = DEFAULT_OLLAMA_MODEL):
        self.db_path = str(db_path)
        self.ollama_url = self._validate_local_url(ollama_url)
        self.ollama_model = ollama_model.strip() or self.DEFAULT_OLLAMA_MODEL
        self._init_db()

    @staticmethod
    def _validate_local_url(url: str) -> str:
        parsed = urlparse((url or "").strip())
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Ollama endpoint must be an HTTP loopback URL (localhost only).")
        return url.rstrip("/")

    @staticmethod
    def normalize(text: str) -> str:
        value = unicodedata.normalize("NFKC", str(text or "")).lower()
        value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
        value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
        value = re.sub(r"[^\w\s.]", " ", value)
        return re.sub(r"\s+", " ", value).strip()

    def _init_db(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS agent_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_messages_created ON agent_messages(id DESC)")

    def _save_message(self, role: str, content: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("INSERT INTO agent_messages(role,content,created_at) VALUES(?,?,?)",
                         (role, content[:12000], datetime.now().isoformat(timespec="seconds")))
            conn.execute("""DELETE FROM agent_messages WHERE id NOT IN
                (SELECT id FROM agent_messages ORDER BY id DESC LIMIT 500)""")

    def get_history(self, limit: int = 12) -> List[Dict[str, str]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT role,content FROM agent_messages ORDER BY id DESC LIMIT ?",
                                (max(1, min(int(limit), 50)),)).fetchall()
        return [{"role": role, "content": content} for role, content in reversed(rows)]

    def clear_history(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM agent_messages")

    def check_ollama(self, model: Optional[str] = None) -> Tuple[bool, str]:
        """Check only the local Ollama service. No external network is used."""
        try:
            response = requests.get(self.ollama_url + "/api/tags", timeout=2.5)
            response.raise_for_status()
            payload = response.json()
            models = [item.get("name", "") for item in payload.get("models", [])]
            target = (model or self.ollama_model).strip()
            if target and target not in models and not any(name.split(":", 1)[0] == target.split(":", 1)[0] for name in models):
                return True, "Ollama يعمل محلياً، لكن النموذج المطلوب غير موجود. النماذج المثبتة: " + (", ".join(models) or "لا يوجد")
            return True, "Ollama متصل محلياً. النماذج المثبتة: " + (", ".join(models) or "لا يوجد")
        except Exception as exc:
            return False, f"تعذر الوصول إلى Ollama المحلي: {exc}"

    def answer(self, message: str, context: Optional[Dict[str, Any]] = None,
               use_ollama: bool = False, model: Optional[str] = None) -> str:
        message = str(message or "").strip()
        if not message:
            return "اكتب سؤالك أولاً."
        self._save_message("user", message)
        context = context or {}
        response: Optional[str] = None
        if use_ollama:
            response = self._ollama_answer(message, context, model)
        if not response:
            response = self._local_answer(message, context)
            if use_ollama:
                response = "تعذر استخدام النموذج المحلي؛ أجبْتك بمحرك المعرفة المحلي المدمج.\n\n" + response
        self._save_message("assistant", response)
        return response

    def _ollama_answer(self, message: str, context: Dict[str, Any], model: Optional[str]) -> Optional[str]:
        chosen_model = (model or self.ollama_model).strip()
        if not chosen_model:
            return None
        history = self.get_history(self.MAX_HISTORY)
        # Exclude the current user message from the history; append it once below.
        if history and history[-1]["role"] == "user" and history[-1]["content"] == message:
            history = history[:-1]
        system_prompt = (
            "أنت مساعد MITS محلي باللغة العربية. أجب بدقة وباختصار مفيد، وميّز بين البيانات المتاحة والافتراضات. "
            "لا تخترع أسعاراً أو أخباراً أو نتائج. لا تدّع تنفيذ أوامر تداول. لا تطلب كلمات مرور أو مفاتيح API. "
            "لا تتجاوز صلاحيات Risk Governor. إذا لم تتوفر بيانات السوق فقل ذلك صراحة. "
            "هذه بيانات سياق محلية من النظام بصيغة JSON: " + json.dumps(context, ensure_ascii=False, default=str)[:7000]
        )
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history[-8:])
        messages.append({"role": "user", "content": message})
        try:
            response = requests.post(self.ollama_url + "/api/chat",
                json={"model": chosen_model, "messages": messages, "stream": False,
                      "options": {"temperature": 0.2}}, timeout=75)
            response.raise_for_status()
            body = response.json()
            answer = str(body.get("message", {}).get("content", "")).strip()
            return answer[:12000] if answer else None
        except Exception:
            return None

    def _local_answer(self, message: str, context: Dict[str, Any]) -> str:
        q = self.normalize(message)
        if not q:
            return "لم أتمكن من فهم السؤال. أعد صياغته بجملة واضحة."

        greeting_tokens = ("مرحبا", "هلا", "السلام عليكم", "صباح الخير", "مساء الخير", "hello", "hi")
        if any(token in q for token in greeting_tokens) and len(q.split()) <= 5:
            return "أهلاً. أنا وكيل MITS المحلي. أستطيع الإجابة عن مفاهيم التداول وشرح حالة النظام والبيانات المحلية دون اتصال بالإنترنت. ما الذي تريد فحصه؟"

        if context.get("market_analysis"):
            return self._analysis_answer(context)

        if any(token in q for token in ("حاله النظام", "حالة النظام", "الرصيد", "الحساب الحالي", "اتصال mt5", "متصل", "حاله الحساب")):
            return self._status_answer(context)

        if any(token in q for token in ("الصفقات المفتوحه", "الصفقات المفتوحة", "مراكزي", "المراكز المفتوحه", "open positions")):
            return self._positions_answer(context)

        if any(token in q for token in ("اخر تحليل", "آخر تحليل", "تحليل السوق الان", "حلل السوق", "تحليل الذهب الان", "اشارة النظام", "حلل الشارت")):
            return self._analysis_answer(context)

        if any(token in q for token in ("تشخيص", "فحص النظام", "الاعطال", "اعطال النظام", "system doctor")):
            return self._diagnostics_answer(context)

        if any(token in q for token in ("حد الربح اليومي", "حد الخسارة اليوميه", "حد الخسارة اليومية", "حدود الربح", "حدود الخساره", "daily pnl", "حاكم الارباح", "حاكم الخسائر")):
            state = context.get("daily_pnl_guard") or {}
            if not state:
                return "لا تتوفر إعدادات Daily PnL Governor في سياق النظام."
            status = "موقوف عن فتح صفقات جديدة حتى اليوم التالي" if state.get("halted") else "غير موقوف"
            return (f"Daily PnL Governor للحساب {state.get('login', 'غير معروف')} / {state.get('server', 'غير معروف')}:\n"
                    f"حد الخسارة اليومية: {state.get('daily_loss_limit', 0)}\n"
                    f"هدف الربح اليومي: {state.get('daily_profit_target', 0)}\n"
                    f"الحالة: {status}\nالسبب: {state.get('reason') or 'لا يوجد'}\n"
                    "الأرقام بعملة إيداع الحساب. بلوغ الحد يمنع صفقات جديدة ولا يغلق المراكز المفتوحة تلقائياً.")

        if any(token in q for token in ("الارباح والخسائر", "الربح اليوم", "الخساره اليوم", "pnl", "تقرير الاداء", "تقرير الأرباح")):
            report = context.get("performance_report_text")
            return report or "لم تتوفر بيانات أداء الحساب. اتصل بـ MT5 حتى أقرأ بيانات الحساب وسجل الصفقات."

        if any(token in q for token in ("اشتري", "ابيع", "افتح صفقه", "افتح صفقة", "نفذ صفقه", "نفذ صفقة", "buy now", "sell now")):
            return (
                "لا أنفذ الصفقات من نافذة المحادثة. أستطيع شرح البيانات المتاحة أو مراجعة خطة، لكن أي تنفيذ آلي يجب أن يمر "
                "بمحرك الاستراتيجية وRisk Governor وExecution Gateway. وإذا لم تكن بيانات MT5 الحديثة متاحة فلن أقدم إشارة سوق حية."
            )

        if any(token in q for token in ("من انت", "من أنت", "ماذا تستطيع", "قدراتك", "كيف تعمل", "مساعد", "الوكيل")):
            return self._capabilities_answer()

        best, score = self._retrieve_knowledge(q)
        if best and score >= 0.16:
            return best["answer"]

        return (
            "أستطيع معالجة هذا السؤال محلياً إذا كان ضمن المعرفة المدمجة أو بيانات MITS المتاحة، لكن لم أجد تطابقاً كافياً "
            "لأجيب بثقة.\n\nجرّب تحديد المقصود: هل تسأل عن إدارة المخاطر، SMC، الاستراتيجيات، الباك تست، MT5، "
            "أم حالة الحساب؟ ويمكنك تشغيل نموذج Ollama محلياً للحصول على محادثة أكثر مرونة دون اتصال خارجي."
        )

    def _retrieve_knowledge(self, normalized_query: str) -> Tuple[Optional[Dict[str, Any]], float]:
        query_tokens = set(normalized_query.split())
        best_item, best_score = None, 0.0
        for item in self.KNOWLEDGE:
            score = 0.0
            for topic in item["topics"]:
                topic_n = self.normalize(topic)
                if topic_n and topic_n in normalized_query:
                    score = max(score, min(1.0, 0.35 + len(topic_n.split()) * 0.12))
                topic_tokens = set(topic_n.split())
                if topic_tokens:
                    overlap = len(query_tokens & topic_tokens) / max(1, len(topic_tokens))
                    score = max(score, overlap * 0.65)
                    if len(topic_tokens) == 1:
                        score = max(score, SequenceMatcher(None, normalized_query, topic_n).ratio() * 0.28)
            if score > best_score:
                best_item, best_score = item, score
        return best_item, best_score

    @staticmethod
    def _fmt(value: Any, digits: int = 2) -> str:
        try:
            return f"{float(value):,.{digits}f}"
        except (TypeError, ValueError):
            return "غير متاح"

    def _status_answer(self, context: Dict[str, Any]) -> str:
        if not context.get("mt5_connected"):
            return (
                "حالة MITS: لا يوجد اتصال مؤكد بـ MetaTrader 5 في السياق المتاح.\n"
                "نوع الحساب: غير متاح.\nالرصيد وEquity: غير متاحين.\n"
                "الوكيل المحلي نفسه يعمل دون إنترنت، لكن قراءة الحساب والسوق تتطلب MT5 متصلاً."
            )
        drawdown = context.get("drawdown")
        drawdown_text = f"{float(drawdown):.2%}" if isinstance(drawdown, (int, float)) else "غير متاح"
        return (
            "حالة MITS حسب آخر قراءة محلية متاحة:\n"
            f"اتصال MT5: متصل\nالحساب: {context.get('account_type', 'غير معروف')}\n"
            f"الخادم: {context.get('server', 'غير متاح')}\n"
            f"الرمز الحالي: {context.get('symbol', 'غير متاح')}\n"
            f"Balance: {self._fmt(context.get('balance'))}\nEquity: {self._fmt(context.get('equity'))}\n"
            f"تراجع Equity المحسوب من HWM: {drawdown_text}\n"
            f"قاطع 50%: {'مفعّل / HALTED' if context.get('risk_tripped') else 'غير مفعّل'}\n"
            f"تشغيل النظام: {'يعمل' if context.get('system_running') else 'متوقف'}\n"
            "هذه قراءة لحظية وقت السؤال وليست ضماناً لحالة التنفيذ لدى الوسيط."
        )

    def _positions_answer(self, context: Dict[str, Any]) -> str:
        positions = context.get("positions") or []
        if not context.get("mt5_connected"):
            return "لا أستطيع قراءة الصفقات المفتوحة لأن MT5 غير متصل. سجل المحادثة المحلي متاح، لكن بيانات الصفقات الحية غير متاحة."
        if not positions:
            return "حسب القراءة المتاحة من MT5، لا توجد صفقات مفتوحة تابعة لـ MITS (Magic Number الخاص بالنظام). قد توجد صفقات يدوية أو صفقات لأنظمة أخرى لا يعرضها هذا الفحص."
        lines = [f"وجدت {len(positions)} صفقة تابعة لـ MITS:"]
        for pos in positions[:15]:
            lines.append(
                f"• {pos.get('symbol', context.get('symbol',''))} | {pos.get('type','?')} | "
                f"{self._fmt(pos.get('volume'), 2)} lot | ربح/خسارة: {self._fmt(pos.get('profit'))} | "
                f"SL: {self._fmt(pos.get('sl'), 3)} | TP: {self._fmt(pos.get('tp'), 3)}"
            )
        return "\n".join(lines)

    def _analysis_answer(self, context: Dict[str, Any]) -> str:
        market_analysis = context.get("market_analysis")
        if isinstance(market_analysis, dict) and market_analysis.get("summary"):
            return str(market_analysis["summary"])
        analysis = context.get("last_analysis") or {}
        if not analysis:
            return "لا يوجد تحليل محفوظ في MITS حالياً. اتصل بـ MT5 وشغّل دورة تحليل حتى تتوفر بيانات فعلية. لن أخمّن اتجاهاً أو سعراً."
        return (
            "آخر تحليل محفوظ في النظام:\n"
            f"الإشارة: {analysis.get('signal', 'غير متاحة')}\n"
            f"الثقة المعلنة: {float(analysis.get('confidence', 0.0) or 0.0):.1%}\n"
            f"السبب: {analysis.get('reason', 'غير متاح')}\n"
            f"الوقت: {analysis.get('timestamp', 'غير متاح')}\n"
            "ملاحظة: هذا آخر تحليل محفوظ، وليس بالضرورة تحليلاً لحظياً الآن. تحقق من توقيته والبيانات قبل اتخاذ قرار."
        )

    def _diagnostics_answer(self, context: Dict[str, Any]) -> str:
        report = context.get("diagnostics_text")
        if report:
            return report
        return (
            "لم يتم تشغيل فحص تشخيصي في هذه الرسالة. استخدم زر (فحص النظام) أو اكتب: افحص أعطال النظام. "
            "سأفحص Python والاعتمادات وقواعد البيانات والسجلات وMT5 وOllama."
        )

    @staticmethod
    def _capabilities_answer() -> str:
        return (
            "أنا وكيل MITS داخل النظام. أستطيع شرح مفاهيم Forex وSMC وإدارة المخاطر والاختبارات؛ وقراءة الحساب والصفقات "
            "وتحليل الشموع المحفوظة أو المتصلة؛ وفحص الأعطال؛ وإعداد تقارير الأداء وإرسال التنبيهات بعد تهيئة القنوات.\n\n"
            "يمكنني تشغيل أو إيقاف محرك التداول الموجود بعد تأكيد المستخدم، لكن لا ينفذ الوكيل أوامر MT5 مباشرة من المحادثة ولا يتجاوز Risk Governor. "
            "الإصلاح الذاتي محدود باستعادة التشغيل الآمنة؛ لا أغير ملفات المصدر أو قواعد المخاطر تلقائياً. المحرك المدمج ليس نموذجاً لغوياً ضخماً، بل محرك قائم على قواعد؛ "
            "وللمحادثة المحلية الأكثر مرونة يمكن تشغيل Ollama بنموذج مثبت مسبقاً."
        )
