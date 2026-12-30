"""WhatsApp Cloud API integration for MITS.

Outbound notifications only. Uses Meta's versioned Graph API, Bearer token
stored by the caller in the OS credential vault, and approved message templates
for automated notifications outside the customer-service window.
"""
from __future__ import annotations

import logging
import queue
import re
import threading
from typing import Any, Dict, Optional, Tuple

import requests

logger = logging.getLogger("MITS.WhatsApp")


class WhatsAppCloudNotifier:
    DEFAULT_API_VERSION = "v27.0"
    DEFAULT_TEMPLATE_NAME = "mits_alert"
    DEFAULT_LANGUAGE_CODE = "ar"
    MAX_TEMPLATE_BODY_LENGTH = 900

    def __init__(self) -> None:
        self.access_token = ""
        self.phone_number_id = ""
        self.recipient = ""
        self.api_version = self.DEFAULT_API_VERSION
        self.template_name = self.DEFAULT_TEMPLATE_NAME
        self.language_code = self.DEFAULT_LANGUAGE_CODE
        self.mirror_notifications = False
        self.enabled = False
        self._queue: "queue.Queue[str]" = queue.Queue(maxsize=100)
        self._worker_started = False
        self._worker_lock = threading.Lock()

    @staticmethod
    def normalize_phone(value: str) -> str:
        """Return an international WhatsApp number as digits only."""
        return re.sub(r"[^0-9]", "", str(value or ""))

    @staticmethod
    def _valid_api_version(value: str) -> bool:
        return bool(re.fullmatch(r"v\d+\.\d+", str(value or "").strip()))

    def configure(
        self,
        *,
        access_token: str,
        phone_number_id: str,
        recipient: str,
        api_version: str = DEFAULT_API_VERSION,
        template_name: str = DEFAULT_TEMPLATE_NAME,
        language_code: str = DEFAULT_LANGUAGE_CODE,
        mirror_notifications: bool = False,
    ) -> None:
        version = (api_version or self.DEFAULT_API_VERSION).strip()
        if not self._valid_api_version(version):
            raise ValueError("إصدار Graph API يجب أن يكون مثل v27.0.")
        number_id = str(phone_number_id or "").strip()
        if number_id and not number_id.isdigit():
            raise ValueError("Phone Number ID يجب أن يحتوي أرقاماً فقط.")
        phone = self.normalize_phone(recipient)
        if phone and not 8 <= len(phone) <= 15:
            raise ValueError("رقم المستلم يجب أن يكون دولياً ويتكون من 8 إلى 15 رقماً.")
        name = (template_name or self.DEFAULT_TEMPLATE_NAME).strip()
        if name and not re.fullmatch(r"[a-z0-9_]{1,512}", name):
            raise ValueError("اسم قالب WhatsApp يجب أن يستخدم أحرفاً صغيرة وأرقاماً وشرطة سفلية فقط.")
        language = (language_code or self.DEFAULT_LANGUAGE_CODE).strip()
        if not re.fullmatch(r"[a-zA-Z]{2,3}(?:_[a-zA-Z0-9]{2,8})?", language):
            raise ValueError("رمز لغة القالب غير صالح، مثال: ar أو en_US.")

        self.access_token = (access_token or "").strip()
        self.phone_number_id = number_id
        self.recipient = phone
        self.api_version = version
        self.template_name = name
        self.language_code = language
        self.mirror_notifications = bool(mirror_notifications)
        self.enabled = bool(self.access_token and self.phone_number_id and self.recipient)

    def _base_url(self) -> str:
        return f"https://graph.facebook.com/{self.api_version}"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _error_message(response: Any) -> str:
        try:
            payload = response.json()
            error = payload.get("error", {}) if isinstance(payload, dict) else {}
            message = error.get("message") if isinstance(error, dict) else None
            if message:
                return str(message)[:700]
        except Exception:
            pass
        return str(getattr(response, "text", "تعذر قراءة رد Meta."))[:700]

    def _validate_ready(self, require_template: bool = False) -> Optional[str]:
        if not self.access_token:
            return "لم يتم إدخال Access Token."
        if not self.phone_number_id:
            return "لم يتم إدخال Phone Number ID."
        if not self.recipient:
            return "لم يتم إدخال رقم المستلم الدولي."
        if require_template and not self.template_name:
            return "أدخل اسم قالب الرسائل المعتمد أولاً."
        return None

    def test_connection(self) -> Tuple[bool, str]:
        error = self._validate_ready()
        if error:
            return False, error
        url = f"{self._base_url()}/{self.phone_number_id}"
        try:
            response = requests.get(
                url,
                headers=self._headers(),
                params={"fields": "display_phone_number,verified_name"},
                timeout=20,
            )
            if response.status_code == 200:
                try:
                    data = response.json()
                except Exception:
                    data = {}
                display = data.get("display_phone_number", "") if isinstance(data, dict) else ""
                verified = data.get("verified_name", "") if isinstance(data, dict) else ""
                details = " — ".join(part for part in (str(verified), str(display)) if part)
                return True, "نجح الاتصال بـ WhatsApp Cloud API." + (f" الرقم: {details}" if details else "")
            return False, f"Meta API HTTP {response.status_code}: {self._error_message(response)}"
        except requests.RequestException as exc:
            return False, f"تعذر الاتصال بـ Meta: {exc.__class__.__name__}"
        except Exception as exc:
            return False, f"خطأ غير متوقع أثناء اختبار WhatsApp: {exc.__class__.__name__}"

    def send_text(self, text: str, recipient: Optional[str] = None) -> Tuple[bool, str]:
        """Send a free-form message; Meta generally requires an open 24h window."""
        error = self._validate_ready()
        if error:
            return False, error
        to = self.normalize_phone(recipient or self.recipient)
        if not 8 <= len(to) <= 15:
            return False, "رقم المستلم غير صالح. استخدم الصيغة الدولية مع رمز الدولة."
        body = str(text or "").strip()
        if not body:
            return False, "نص الرسالة فارغ."
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": body[:4096]},
        }
        return self._post_message(payload)

    def send_template(self, text: str, recipient: Optional[str] = None) -> Tuple[bool, str]:
        """Send an approved template containing exactly one body text variable."""
        error = self._validate_ready(require_template=True)
        if error:
            return False, error
        to = self.normalize_phone(recipient or self.recipient)
        if not 8 <= len(to) <= 15:
            return False, "رقم المستلم غير صالح. استخدم الصيغة الدولية مع رمز الدولة."
        body_text = str(text or "").strip()
        if not body_text:
            return False, "نص الرسالة فارغ."
        body_text = body_text[: self.MAX_TEMPLATE_BODY_LENGTH]
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "template",
            "template": {
                "name": self.template_name,
                "language": {"code": self.language_code},
                "components": [{
                    "type": "body",
                    "parameters": [{"type": "text", "text": body_text}],
                }],
            },
        }
        return self._post_message(payload)

    def _post_message(self, payload: Dict[str, Any]) -> Tuple[bool, str]:
        url = f"{self._base_url()}/{self.phone_number_id}/messages"
        try:
            response = requests.post(url, headers=self._headers(), json=payload, timeout=25)
            if response.status_code in (200, 201):
                try:
                    data = response.json()
                except Exception:
                    data = {}
                message_id = ""
                if isinstance(data, dict):
                    messages = data.get("messages") or []
                    if messages and isinstance(messages[0], dict):
                        message_id = str(messages[0].get("id", ""))
                return True, "قبلت Meta الرسالة للإرسال." + (f" Message ID: {message_id}" if message_id else "")
            return False, f"Meta API HTTP {response.status_code}: {self._error_message(response)}"
        except requests.RequestException as exc:
            return False, f"تعذر إرسال رسالة WhatsApp: {exc.__class__.__name__}"
        except Exception as exc:
            return False, f"خطأ غير متوقع أثناء إرسال WhatsApp: {exc.__class__.__name__}"

    def should_mirror(self) -> bool:
        return bool(self.enabled and self.mirror_notifications and self.template_name)

    def enqueue_alert(self, text: str) -> bool:
        """Queue an automated alert without blocking the trading thread."""
        if not self.should_mirror():
            return False
        body = str(text or "").strip()
        if not body:
            return False
        try:
            self._queue.put_nowait(body[: self.MAX_TEMPLATE_BODY_LENGTH])
        except queue.Full:
            logger.error("WhatsApp notification queue is full; an alert was dropped.")
            return False
        self._start_worker()
        return True

    def _start_worker(self) -> None:
        with self._worker_lock:
            if self._worker_started:
                return
            worker = threading.Thread(target=self._worker_loop, name="MITS-WhatsApp-Alerts", daemon=True)
            worker.start()
            self._worker_started = True

    def _worker_loop(self) -> None:
        while True:
            text = self._queue.get()
            try:
                ok, detail = self.send_template(text)
                if not ok:
                    logger.warning("WhatsApp alert was not delivered: %s", detail)
            except Exception:
                logger.exception("Unexpected WhatsApp alert worker error.")
            finally:
                self._queue.task_done()
