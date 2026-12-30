from pathlib import Path
p = Path('/mnt/data/MITS_V7_3_WHATSAPP/app/mits_v6_hardened.py')
s = p.read_text(encoding='utf-8')

s = s.replace('import logging\nimport random\n', 'import logging\nimport random\nimport re\nimport webbrowser\n')
s = s.replace('from local_agent import LocalAgent\n', 'from local_agent import LocalAgent\nfrom whatsapp_cloud import WhatsAppCloudNotifier\n')

# Add WhatsApp settings helpers after secure getter.
needle = '''def _secure_get_secret(name: str):
    try:
        import keyring
        return keyring.get_password(KEYRING_SERVICE, name) or ""
    except Exception:
        return ""

'''
insert = needle + '''WHATSAPP_SETTINGS_FILE = "mits_whatsapp_settings.json"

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

'''
assert s.count(needle) == 1
s = s.replace(needle, insert)

# Define notifier before Telegram integration and load secure token/config.
needle = '''# ===================================================================
# 4. نظام إشعارات Telegram المتكامل
# ===================================================================

class TelegramNotifier:
'''
insert = '''# ===================================================================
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
'''
assert s.count(needle) == 1
s = s.replace(needle, insert)

# Replace notifier enabled guards within TelegramNotifier class only.
start = s.index('class TelegramNotifier:')
end = s.index('\ntelegram = TelegramNotifier()', start)
block = s[start:end]
block = block.replace('''    def send(self, message: str) -> bool:
        if not self.enabled:
            return False

        try:
            url = f"https://api.telegram.org/bot{self.token}/sendMessage"
            payload = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': 'HTML'
            }
            response = requests.post(url, json=payload, timeout=10)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Telegram error: {e}")
            return False
''', '''    def _can_notify(self) -> bool:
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
''')
block = block.replace('if not self.enabled:', 'if not self._can_notify():')
assert 'if not self.enabled:' not in block
assert 'def _can_notify' in block and 'whatsapp.enqueue_alert' in block
s = s[:start] + block + s[end:]

# Add whatsapp status indicator and tab creation.
s = s.replace('''        self.agent_tab = ttk.Frame(self.main_notebook)
        self.telegram_tab = ttk.Frame(self.main_notebook)
        self.risk_tab = ttk.Frame(self.main_notebook)
''', '''        self.agent_tab = ttk.Frame(self.main_notebook)
        self.telegram_tab = ttk.Frame(self.main_notebook)
        self.whatsapp_tab = ttk.Frame(self.main_notebook)
        self.risk_tab = ttk.Frame(self.main_notebook)
''')
s = s.replace('''        self.main_notebook.add(self.telegram_tab, text="Telegram")
        self.main_notebook.add(self.risk_tab, text="حماية رأس المال")
''', '''        self.main_notebook.add(self.telegram_tab, text="Telegram")
        self.main_notebook.add(self.whatsapp_tab, text="WhatsApp")
        self.main_notebook.add(self.risk_tab, text="حماية رأس المال")
''')
s = s.replace('''            ("telegram", "📱 Telegram: ⚪"),
            ("rsi", "📊 RSI: ⚪ 50"),
''', '''            ("telegram", "📱 Telegram: ⚪"),
            ("whatsapp", "WhatsApp: ⚪"),
            ("rsi", "📊 RSI: ⚪ 50"),
''')
s = s.replace('''        self._build_telegram_tab()
        self._build_risk_tab()
''', '''        self._build_telegram_tab()
        self._build_whatsapp_tab()
        self._build_risk_tab()
''')

# Add WhatsApp UI and handlers after Telegram builder and before risk builder.
needle = '''    def _build_risk_tab(self):
'''
whatsapp_ui = '''    def _build_whatsapp_tab(self):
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

        buttons = ttk.Frame(frame)
        buttons.grid(row=8, column=1, padx=7, pady=10, sticky="e")
        ttk.Button(buttons, text="حفظ الإعدادات", command=self._save_whatsapp_settings).pack(side="right", padx=4)
        ttk.Button(buttons, text="اختبار الاتصال", command=self._test_whatsapp_connection).pack(side="right", padx=4)
        ttk.Button(buttons, text="إرسال تنبيه تجريبي", command=self._test_whatsapp_message).pack(side="right", padx=4)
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
        config = {
            "phone_number_id": self.whatsapp_phone_id_var.get().strip(),
            "recipient": self.whatsapp_recipient_var.get().strip(),
            "api_version": self.whatsapp_api_version_var.get().strip() or WhatsAppCloudNotifier.DEFAULT_API_VERSION,
            "template_name": self.whatsapp_template_var.get().strip() or WhatsAppCloudNotifier.DEFAULT_TEMPLATE_NAME,
            "language_code": self.whatsapp_language_var.get().strip() or WhatsAppCloudNotifier.DEFAULT_LANGUAGE_CODE,
            "mirror_notifications": bool(self.whatsapp_mirror_var.get()),
        }
        if not token:
            raise ValueError("أدخل Access Token أولاً.")
        if not config["phone_number_id"] or not config["recipient"]:
            raise ValueError("أدخل Phone Number ID ورقم المستلم الدولي.")
        whatsapp.configure(access_token=token, **config)
        return token, config

    def _save_whatsapp_settings(self, show_message=True):
        try:
            token, config = self._collect_whatsapp_settings()
            ok, error = _secure_set_secret("whatsapp:access_token", token)
            if not ok:
                raise RuntimeError("تعذر تخزين Access Token بأمان: " + error)
            _save_whatsapp_settings(config)
            self.whatsapp_token_var.set("")
            self.whatsapp_status_var.set("الإعدادات محفوظة — " + ("التنبيهات الآلية مفعلة" if whatsapp.should_mirror() else "التنبيهات الآلية متوقفة"))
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

'''
assert s.count(needle) == 1
s = s.replace(needle, whatsapp_ui + needle)

# Update dashboard status loop.
needle = '''        if not self.system:
            return

        running = bool(getattr(self.system, "running", False))
'''
replace = '''        if not self.system:
            return

        if "whatsapp" in self.status_indicators:
            self.status_indicators["whatsapp"].config(
                text=f"WhatsApp: {'🟢 تنبيه آلي' if whatsapp.should_mirror() else '⚪ غير مفعل'}")

        running = bool(getattr(self.system, "running", False))
'''
assert s.count(needle) == 1
s = s.replace(needle, replace)

p.write_text(s, encoding='utf-8')
print('Patched', p, 'bytes', p.stat().st_size)
