"""Manual/CI GUI smoke test. Run with: xvfb-run -a python tests/gui_smoke_v8.py"""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import tkinter as tk
import mits_v6_hardened as app


def main():
    system = app.MITSSystemV6()
    root = tk.Tk()
    dashboard = app.DashboardV8(root, system)
    root.geometry("1360x705+0+0")
    root.update_idletasks()
    root.update()

    assert len(dashboard.main_notebook.tabs()) == 8
    assert dashboard.news_ticker_canvas.winfo_height() >= 34
    assert dashboard.news_ticker_canvas.winfo_y() + dashboard.news_ticker_canvas.winfo_height() >= root.winfo_height() - 2
    assert dashboard.main_notebook.winfo_height() + dashboard.news_ticker_canvas.winfo_height() <= root.winfo_height()

    region = dashboard.home_scroll_canvas.bbox("all")
    assert region and region[3] > dashboard.home_scroll_canvas.winfo_height()

    before = dashboard.home_scroll_canvas.yview()[0]
    dashboard.home_tab.event_generate("<MouseWheel>", delta=-120)
    time.sleep(0.08)
    root.update()
    after = dashboard.home_scroll_canvas.yview()[0]
    assert after > before, (before, after)

    # Text widgets keep their own scroll behavior and must not move the page.
    before_text = dashboard.home_scroll_canvas.yview()[0]
    dashboard._on_page_mousewheel(SimpleNamespace(widget=dashboard.tech_text, delta=-120, num=None))
    assert dashboard.home_scroll_canvas.yview()[0] == before_text

    assert "بانتظار أول قراءة فنية" in dashboard.tech_text.get("1.0", "end-1c")
    assert "لم يتم تحميل أخبار اليوم" in dashboard.news_text.get("1.0", "end-1c")
    print("GUI_SMOKE_OK", {
        "tabs": len(dashboard.main_notebook.tabs()),
        "ticker_height": dashboard.news_ticker_canvas.winfo_height(),
        "ticker_bottom": dashboard.news_ticker_canvas.winfo_y() + dashboard.news_ticker_canvas.winfo_height(),
        "root_height": root.winfo_height(),
        "home_scroll_region": region,
        "wheel_before": before,
        "wheel_after": after,
    })
    root.destroy()


if __name__ == "__main__":
    main()
