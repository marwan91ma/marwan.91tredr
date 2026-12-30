from __future__ import annotations

import hashlib
import importlib.util
import os
import platform
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
REQ = ROOT / "requirements.txt"
APP = ROOT / "app" / "mits_v6_hardened.py"
STATE_DIR = ROOT / "data" / "bootstrap"
FINGERPRINT_FILE = STATE_DIR / "requirements.sha256"
REQUIRED_FILES = [
    ROOT / "app" / "local_agent.py", ROOT / "app" / "whatsapp_cloud.py",
    ROOT / "app" / "market_analyst.py", ROOT / "app" / "system_doctor.py",
    ROOT / "app" / "performance_report.py", ROOT / "app" / "pnl_guard.py",
    ROOT / "app" / "quant" / "gold_intelligence.py",
    ROOT / "app" / "quant" / "news_intelligence.py",
    ROOT / "app" / "quant" / "news_risk_guard.py",
    ROOT / "app" / "quant" / "ai_request_optimizer.py",
    ROOT / "app" / "quant" / "execution_quality.py",
    ROOT / "app" / "quant" / "strategy_engine.py",
    ROOT / "app" / "quant" / "performance_metrics.py",
    ROOT / "app" / "quant" / "cost_model.py",
    ROOT / "app" / "quant" / "portfolio_analytics.py",
    ROOT / "app" / "quant" / "alpha_execution_gate.py",
    ROOT / "app" / "quant" / "macro_pressure.py",
]
MODULES = {
    "numpy": "numpy", "pandas": "pandas", "requests": "requests",
    "MetaTrader5": "MetaTrader5", "matplotlib": "matplotlib", "keyring": "keyring",
}


def run(cmd: list[str]) -> None:
    print("\n>", " ".join(str(x) for x in cmd), flush=True)
    subprocess.check_call(cmd, cwd=ROOT)


def venv_python() -> Path:
    return VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def requirements_fingerprint() -> str:
    return hashlib.sha256(REQ.read_bytes()).hexdigest()


def missing_modules(python: Path) -> list[str]:
    code = (
        "import importlib.util,sys; "
        f"mods={list(MODULES.keys())!r}; "
        "mods=[m for m in mods if not (m=='MetaTrader5' and sys.platform!='win32')]; "
        "missing=[m for m in mods if importlib.util.find_spec(m) is None]; "
        "print('Missing dependencies:',missing); sys.exit(1 if missing else 0)"
    )
    result = subprocess.run([str(python), "-c", code], cwd=ROOT)
    return ["unknown"] if result.returncode else []


def main() -> int:
    print("MITS V8 Alpha — environment verifier")
    print(f"OS: {platform.platform()}")
    print(f"Detected Python: {sys.version.split()[0]} ({sys.executable})")
    if sys.version_info < (3, 10):
        print("ERROR: Python 3.10 or newer is required.")
        return 2
    missing_files = [str(path.relative_to(ROOT)) for path in [APP, REQ, *REQUIRED_FILES] if not path.exists()]
    if missing_files:
        print("ERROR: Required files are missing: " + ", ".join(missing_files))
        return 2
    if os.name == "nt" and platform.machine().lower() not in ("amd64", "x86_64"):
        print("WARNING: MetaTrader5 Python integration generally requires 64-bit Windows/Python.")

    if not VENV_DIR.exists():
        print("Creating isolated virtual environment...")
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV_DIR)
    python = venv_python()
    if not python.exists():
        print("ERROR: Virtual environment Python was not created.")
        return 3

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    current_fingerprint = requirements_fingerprint()
    previous_fingerprint = FINGERPRINT_FILE.read_text(encoding="ascii").strip() if FINGERPRINT_FILE.exists() else ""
    missing = missing_modules(python)
    force_sync = os.getenv("MITS_FORCE_DEPENDENCY_SYNC", "0").strip().lower() in {"1", "true", "yes"}
    needs_sync = force_sync or not previous_fingerprint or previous_fingerprint != current_fingerprint or bool(missing)

    if needs_sync:
        print("Dependency state changed or is incomplete; installing requirements once...")
        run([str(python), "-m", "pip", "install", "-r", str(REQ)])
        check_result = subprocess.run([str(python), "-c", (
            "import importlib.util,sys; "
            "mods=['numpy','pandas','requests','matplotlib','keyring']; "
            "mods += ['MetaTrader5'] if sys.platform=='win32' else []; "
            "missing=[m for m in mods if importlib.util.find_spec(m) is None]; "
            "print('Runtime:',sys.version); print('Missing:',missing); sys.exit(1 if missing else 0)"
        )], cwd=ROOT)
        if check_result.returncode:
            print("ERROR: Dependency verification failed. The application will not start.")
            return 4
        FINGERPRINT_FILE.write_text(current_fingerprint, encoding="ascii")
    else:
        print("Dependencies already match requirements; installation skipped.")

    print("\nDependencies are ready.")
    print("V8 Alpha order lock: ON by default. Optional order testing is DEMO-only.")
    return subprocess.call([str(python), str(APP)], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
