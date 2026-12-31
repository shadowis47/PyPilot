"""Конфигурация PyPilot: метаданные, пути к файлам, окружение pip, палитра и наборы."""

import os
import shutil
import sys

# ─── Метаданные ───────────────────────────────────────────
APP_NAME = "PyPilot"
APP_VERSION = "2.2.1"
APP_AUTHOR = "Nerix's projects"

# ─── Пути к файлам данных (рядом с приложением) ───────────
# Обычный запуск: src/config.py → src/ → корень проекта (директория с main.py).
# Сборка PyInstaller (--onefile): директория рядом с .exe, чтобы info.jh,
# pip_cache.json и custom_sets.json сохранялись между запусками.
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
    # В --onefile info.jh лежит внутри бандла (_MEIPASS); при первом запуске
    # копируем его рядом с .exe, чтобы файл был доступен и сохранялся.
    bundled_info = os.path.join(getattr(sys, "_MEIPASS", ""), "info.jh")
    target_info = os.path.join(BASE_DIR, "info.jh")
    if os.path.exists(bundled_info) and not os.path.exists(target_info):
        try:
            shutil.copyfile(bundled_info, target_info)
        except OSError:
            pass
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CACHE_FILE = os.path.join(BASE_DIR, "pip_cache.json")
CUSTOM_SETS_FILE = os.path.join(BASE_DIR, "custom_sets.json")
INFO_FILE = os.path.join(BASE_DIR, "info.jh")
CACHE_TTL_HOURS = 2

# ─── Окружение pip (Windows: без цветов, UTF-8) ───────────
PIP_ENV = os.environ.copy()
PIP_ENV["NO_COLOR"] = "1"
PIP_ENV["PYTHONIOENCODING"] = "utf-8"
PIP_ENV["PYTHONUTF8"] = "1"

# ═══════════════════════════ ПАЛИТРА ═══════════════════════════
class C:
    BG        = "#0d0d12"
    SIDEBAR   = "#131319"
    CARD      = "#1a1a22"
    HOVER     = "#202028"
    BORDER    = "#26262f"
    BORDER_HI = "#3a3a48"
    TEXT      = "#e8e8ea"
    MUTED     = "#7a7a85"
    ACCENT    = "#7c5cff"
    ACCENT_H  = "#6a4ce0"
    SUCCESS   = "#22c55e"
    DANGER    = "#ef4444"
    DANGER_H  = "#3d1515"
    WARN      = "#f59e0b"
    LOG_BG    = "#050508"

# ═══════════════════════ ГОТОВЫЕ НАБОРЫ ═══════════════════════
BUILTIN_SETS = [
    ("🌐 Веб-разработка", "FastAPI, Uvicorn, Requests, BeautifulSoup4", ["fastapi", "uvicorn", "requests", "beautifulsoup4"]),
    ("📊 Data Science", "Pandas, NumPy, Matplotlib, Scikit-learn", ["pandas", "numpy", "matplotlib", "scikit-learn"]),
    ("🖥 GUI Разработка", "CustomTkinter, Pillow, PyQt6", ["customtkinter", "Pillow", "PyQt6"]),
    ("🛠 Парсинг данных", "BeautifulSoup4, Selenium, Scrapy", ["beautifulsoup4", "selenium", "scrapy"]),
]
