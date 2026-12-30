from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from i18n import LanguageManager, translate_text


def test_english_is_default_and_language_persists(tmp_path):
    settings = tmp_path / "ui_settings.json"
    manager = LanguageManager(settings)
    assert manager.get_language() == "en"
    manager.set_language("ar")
    assert LanguageManager(settings).get_language() == "ar"


def test_language_validation_rejects_unknown_locale(tmp_path):
    manager = LanguageManager(tmp_path / "ui_settings.json")
    try:
        manager.set_language("fr")
    except ValueError:
        pass
    else:
        raise AssertionError("unsupported locale must be rejected")


def test_translation_keeps_arabic_as_source_locale():
    assert translate_text("الرئيسية", "ar") == "الرئيسية"
    assert translate_text("الرئيسية", "en") == "Home"


def test_long_static_ui_messages_translate():
    message = "لا يوجد قرار تحليل بعد. لن يصدر قرار إلا بعد اكتمال دورة التحليل وتوفر بيانات صالحة.\nتذكير: نسخة Alpha لا تفتح صفقات حقيقية."
    assert "No analysis decision yet" in translate_text(message, "en")
