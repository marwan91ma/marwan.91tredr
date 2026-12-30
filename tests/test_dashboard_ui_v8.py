from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "app" / "mits_v6_hardened.py"


def test_home_and_advanced_tabs_use_scrollable_page_shells():
    text = SOURCE.read_text(encoding="utf-8")
    assert "self.home_tab_shell, self.home_tab, self.home_scroll_canvas = self._create_scrollable_tab(self.main_notebook)" in text
    assert "self.gold_tab_shell, self.gold_tab, self.gold_scroll_canvas = self._create_scrollable_tab(self.main_notebook)" in text
    assert "self.quant_tab_shell, self.quant_tab, self.quant_scroll_canvas = self._create_scrollable_tab(self.main_notebook)" in text


def test_news_ticker_is_packed_before_notebook_and_remains_fixed():
    text = SOURCE.read_text(encoding="utf-8")
    constructor = text.split("class DashboardV8(Dashboard):", 1)[1].split("def _setup_ui(self):", 1)[0]
    assert constructor.index("self._build_news_ticker()") < constructor.index("self._setup_ui()")
    assert 'self.news_ticker_canvas.pack(side="bottom", fill="x")' in text
    v8_setup = text.split("class DashboardV8(Dashboard):", 1)[1].split("def _build_gold_intelligence_tab", 1)[0]
    assert "self._build_news_ticker()" not in v8_setup.split("def _setup_ui(self):", 1)[1]


def test_smooth_mousewheel_scrolling_is_bound_and_text_boxes_keep_internal_scroll():
    text = SOURCE.read_text(encoding="utf-8")
    assert 'self.root.bind_all("<MouseWheel>", self._on_page_mousewheel, add="+")' in text
    assert "def _animate_page_scroll(self, canvas, units):" in text
    assert "isinstance(event.widget, (tk.Text, tk.Listbox, ttk.Treeview))" in text


def test_technical_and_news_panels_have_clear_initial_state():
    text = SOURCE.read_text(encoding="utf-8")
    assert "بانتظار أول قراءة فنية من MT5" in text
    assert "لم يتم تحميل أخبار اليوم بعد" in text
    assert "def _refresh_home_market_preview(self):" in text
    assert "def _render_home_news(self, events" in text


def test_ticker_starts_visible_and_loops_after_leaving_right_edge():
    text = SOURCE.read_text(encoding="utf-8")
    ticker_items = text.split("def _set_news_ticker_items", 1)[1].split("def _animate_news_ticker", 1)[0]
    ticker_animation = text.split("def _animate_news_ticker(self):", 1)[1].split("def _today_news_events", 1)[0]
    assert 'text="● مباشر"' in text
    assert 'text="MITS  |  الأخبار"' in text
    assert 'tags="ticker_fixed"' in text
    assert "right_limit = max(" in ticker_animation
    assert "canvas.move(item, self._ticker_speed, 0)" in ticker_animation
