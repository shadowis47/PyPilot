"""
PyPilot — Профессиональный менеджер библиотек Python.
Nerix's projects (2026)
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import customtkinter as ctk
import subprocess
import sys
import json
import re
import threading
import time
import concurrent.futures
import os
from datetime import datetime, timedelta

import requests
from packaging.version import Version, InvalidVersion

# Настройка глобальной темы
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Метаданные
APP_NAME = "PyPilot"
APP_VERSION = "2.2.1"
APP_AUTHOR = "Nerix's projects"

ASYNC_UPDATES = object()
CACHE_FILE = "pip_cache.json"
CUSTOM_SETS_FILE = "custom_sets.json"
INFO_FILE = "info.jh"
CACHE_TTL_HOURS = 2

# Фикс для pip на Windows: отключаем цвета и ставим UTF-8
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


# ═══════════════════════ ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ═══════════════════════
def get_installed_packages():
    try:
        output = subprocess.check_output(
            [sys.executable, "-m", "pip", "list", "--format=json", "--disable-pip-version-check"],
            stderr=subprocess.DEVNULL, env=PIP_ENV, encoding="utf-8", errors="replace"
        )
        return json.loads(output)
    except Exception:
        return []


def is_newer_version(current, latest):
    if not latest or not current:
        return False
    try:
        return Version(latest) > Version(current)
    except InvalidVersion:
        return latest != current


def _validate_updates(data):
    if not isinstance(data, list):
        return None
    valid = []
    for item in data:
        if isinstance(item, (list, tuple)) and len(item) == 3:
            if all(isinstance(x, str) for x in item):
                valid.append(tuple(item))
    return valid


def load_cache():
    if not os.path.exists(CACHE_FILE):
        return None
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or "timestamp" not in data or "updates" not in data:
            raise ValueError("Invalid cache structure")
        cached_time = datetime.fromisoformat(data["timestamp"])
        if datetime.now() - cached_time >= timedelta(hours=CACHE_TTL_HOURS):
            return None
        updates = _validate_updates(data["updates"])
        if updates is None:
            raise ValueError("Invalid updates format")
        return updates
    except Exception:
        try:
            os.remove(CACHE_FILE)
        except Exception:
            pass
        return None


def save_cache(updates):
    try:
        data = {"timestamp": datetime.now().isoformat(), "updates": updates}
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def load_custom_sets():
    if not os.path.exists(CUSTOM_SETS_FILE):
        return {}
    try:
        with open(CUSTOM_SETS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_custom_sets(data):
    try:
        with open(CUSTOM_SETS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_info_content():
    if not os.path.exists(INFO_FILE):
        text = f"{APP_NAME} v{APP_VERSION}\nby {APP_AUTHOR}\n\nУправление библиотеками Python на максималках."
        with open(INFO_FILE, "w", encoding="utf-8") as f:
            f.write(text)
        return text
    try:
        with open(INFO_FILE, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return "Не удалось загрузить информацию."


# ═══════════════════════ КАСТОМНЫЕ КНОПКИ ═══════════════════════
class SidebarButton(ctk.CTkButton):
    def __init__(self, master, text, icon, command):
        super().__init__(
            master, text=f"   {icon}    {text}",
            anchor="w", height=44, corner_radius=4,
            fg_color="transparent", hover_color=C.HOVER,
            text_color=C.TEXT, font=("Segoe UI", 14),
            border_width=1, border_color=C.SIDEBAR,
            command=command,
        )

    def set_active(self, active: bool):
        self.configure(
            fg_color=C.CARD if active else "transparent",
            text_color=C.ACCENT if active else C.TEXT,
            border_color=C.ACCENT if active else C.SIDEBAR,
        )


# ═══════════════════════ SPLASH SCREEN ═══════════════════════
class SplashScreen(ctk.CTkToplevel):
    W, H = 500, 320
    STEP_DELAY = 60
    INIT_DELAY = 200

    def __init__(self, master, on_ready):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color=C.BG)
        self._center()

        self._on_ready = on_ready
        self._anim_job = None
        self._advance_job = None
        self._destroyed = False
        self._pulse = 0.0
        self._skip_clicked = False
        self._updates_advanced = False

        self._build_ui()
        self._pulse_loop()
        self.after(self.INIT_DELAY, self._begin_preload)

    def _center(self):
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{self.W}x{self.H}+{(sw - self.W) // 2}+{(sh - self.H) // 2}")

    def _build_ui(self):
        self.shell = ctk.CTkFrame(self, fg_color=C.SIDEBAR, corner_radius=22, border_width=1, border_color=C.BORDER)
        self.shell.pack(fill="both", expand=True, padx=1, pady=1)

        self.logo = ctk.CTkLabel(self.shell, text="◆", font=("Segoe UI", 72), text_color=C.ACCENT)
        self.logo.pack(pady=(44, 4))

        ctk.CTkLabel(self.shell, text=APP_NAME, font=("Segoe UI", 30, "bold"), text_color=C.TEXT).pack()
        ctk.CTkLabel(self.shell, text=f"by {APP_AUTHOR}", font=("Segoe UI", 11), text_color=C.MUTED).pack(pady=(2, 28))

        self.progress = ctk.CTkProgressBar(self.shell, width=340, height=6, corner_radius=3, fg_color=C.BORDER, progress_color=C.ACCENT)
        self.progress.pack()
        self.progress.set(0)

        self.status = ctk.CTkLabel(self.shell, text="Инициализация…", font=("Segoe UI", 11), text_color=C.MUTED, height=20)
        self.status.pack(pady=(10, 0))

        self.skip_btn = ctk.CTkButton(
            self.shell, text="Пропустить →",
            width=100, height=24, corner_radius=4,
            fg_color="transparent", hover_color=C.HOVER,
            text_color=C.MUTED, font=("Segoe UI", 11),
            command=self._skip_updates,
        )

    def _show_skip_button(self):
        self.skip_btn.place(relx=0.95, rely=0.95, anchor="se")

    def _hide_skip_button(self):
        self.skip_btn.place_forget()

    def _skip_updates(self):
        self._skip_clicked = True
        self._advance_updates_step()

    def _pulse_loop(self):
        if self._destroyed:
            return
        self._pulse += 0.06
        v = abs((self._pulse % 2) - 1)
        c1 = (0x7c, 0x5c, 0xff)
        c2 = (0x3a, 0x2c, 0x7a)
        r = int(c2[0] + (c1[0] - c2[0]) * v)
        g = int(c2[1] + (c1[1] - c2[1]) * v)
        b = int(c2[2] + (c1[2] - c2[2]) * v)
        try:
            self.logo.configure(text_color=f"#{r:02x}{g:02x}{b:02x}")
        except Exception:
            return
        self._anim_job = self.after(50, self._pulse_loop)

    def _begin_preload(self):
        app = self.master
        self._steps = [
            ("Инициализация…",        app._preload_init),
            ("Строим навигацию…",     app._build_sidebar),
            ("Строим интерфейс…",     app._build_main),
            ("Строим статус-бар…",    app._build_statusbar),
            ("Сканируем пакеты…",     app._preload_packages),
            ("Проверяем версии пакетов…", ASYNC_UPDATES),
            ("Загружаем Пакеты…",     lambda: app._preload_view("packages")),
            ("Загружаем Поиск…",      lambda: app._preload_view("search")),
            ("Загружаем Обновления…", lambda: app._preload_view("updates")),
            ("Загружаем Наборы…",     lambda: app._preload_view("sets")),
            ("Загружаем Python…",     lambda: app._preload_view("python")),
            ("Загружаем Настройки…",  lambda: app._preload_view("settings")),
            ("Загружаем Логи…",       lambda: app._preload_view("logs")),
            ("Финальная сборка…",     app._preload_finalize),
        ]
        self._total = len(self._steps)
        self._i = 0
        self._run_step()

    def _run_step(self):
        if self._destroyed:
            return
        if self._i >= self._total:
            self._finish()
            return

        text, fn = self._steps[self._i]
        self.status.configure(text=text)

        if fn is ASYNC_UPDATES:
            self._start_updates_check_async()
            return

        try:
            fn()
        except Exception:
            import traceback
            print(f"[preload] step '{text}' failed:")
            traceback.print_exc()

        self._i += 1
        self.progress.set(self._i / self._total)
        self._advance_job = self.after(self.STEP_DELAY, self._run_step)

    def _start_updates_check_async(self):
        if self.master._updates_cache is not None:
            self.status.configure(text="Загружено из кэша!")
            self.after(100, self._advance_updates_step)
            return

        total_pkgs = len(self.master._installed_packages)
        if total_pkgs == 0:
            self.after(100, self._advance_updates_step)
            return

        self.status.configure(text=f"Проверяем версии пакетов (0/{total_pkgs})…")
        self._show_skip_button()

        def progress_cb(done, total):
            try:
                self.after(0, lambda: self.status.configure(
                    text=f"Проверяем версии пакетов ({done}/{total})…"
                ))
            except Exception:
                pass

        def task():
            try:
                self.master._preload_updates_check(
                    progress_callback=progress_cb,
                    cancel_flag=lambda: self._skip_clicked or self._destroyed,
                )
            except Exception:
                pass
            try:
                self.after(0, self._advance_updates_step)
            except Exception:
                pass

        threading.Thread(target=task, daemon=True).start()

    def _advance_updates_step(self):
        if self._updates_advanced or self._destroyed:
            return
        self._updates_advanced = True
        try:
            self._hide_skip_button()
            self._i += 1
            self.progress.set(self._i / self._total)
            self._advance_job = self.after(self.STEP_DELAY, self._run_step)
        except Exception:
            pass

    def _finish(self):
        if self._destroyed:
            return
        self._destroyed = True

        for job in (self._anim_job, self._advance_job):
            if job:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass

        try:
            self._on_ready()
            self.update()
        except Exception:
            import traceback
            traceback.print_exc()

        try:
            self.destroy()
        except Exception:
            pass


# ═══════════════════════ ГЛАВНОЕ ПРИЛОЖЕНИЕ ═══════════════════════
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1280x800")
        self.configure(fg_color=C.BG)
        self.withdraw()

        self._views: dict[str, ctk.CTkFrame] = {}
        self._current: ctk.CTkFrame | None = None
        self._current_key: str | None = None
        self._active_nav: str | None = None
        self._after_ids: dict[str, str] = {}
        self._last_clock: str = ""
        self._installed_packages = []
        
        self._is_scanning_pkgs = False
        self._is_pip_running = False
        self._python_loaded = False
        self._check_gen = 0
        self._search_gen = 0
        
        self._master_mode = False
        self._info_popup = None

        cached = load_cache()
        self._updates_cache = cached if cached is not None else None
        self._custom_sets = load_custom_sets()

        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("Treeview",
            background=C.CARD, foreground=C.TEXT, fieldbackground=C.CARD,
            borderwidth=0, font=("Segoe UI", 12), rowheight=40)
        self.style.configure("Treeview.Heading",
            background=C.SIDEBAR, foreground=C.MUTED, borderwidth=0,
            font=("Segoe UI", 11, "bold"))
        self.style.map("Treeview",
            background=[('selected', C.ACCENT)], foreground=[('selected', C.TEXT)])

        self._splash = SplashScreen(self, on_ready=self._on_splash_done)

    def _on_splash_done(self):
        self.deiconify()
        self.update_idletasks()
        w, h = 1280, 800
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

        self._splash = None
        self.show_view("packages")
        self._tick_clock()

        self.protocol("WM_DELETE_WINDOW", self._close)

    def _close(self):
        for aid in self._after_ids.values():
            try:
                self.after_cancel(aid)
            except Exception:
                pass
        self._after_ids.clear()
        self.destroy()

    def _toggle_master_mode(self):
        self._master_mode = not self._master_mode
        
        # Прячем/показываем логи
        if self._master_mode:
            self._nav_buttons["logs"].pack(fill="x", pady=2, before=self._nav_buttons["settings"])
        else:
            self._nav_buttons["logs"].pack_forget()
            if self._current_key == "logs":
                self.show_view("packages")
                
        # Перерисовываем настройки, чтобы обновить кнопку "Фикс"
        if "settings" in self._views:
            self._views["settings"].destroy()
            del self._views["settings"]
            if self._current_key == "settings":
                self.show_view("settings")

    # ════════════════ ЛОГИ И PIP ════════════════
    def _add_log(self, text):
        if hasattr(self, "log_textbox") and self.log_textbox.winfo_exists():
            self.log_textbox.configure(state="normal")
            self.log_textbox.insert("end", text)
            self.log_textbox.see("end")
            self.log_textbox.configure(state="disabled")

    def _run_pip(self, cmd, task_name, on_success=None):
        if self._is_pip_running:
            self._set_status("Дождитесь завершения текущей операции", C.WARN)
            return

        self._is_pip_running = True
        self._start_task(task_name, determinate=False)
        self.show_view("logs")
        self._add_log(f"\n[{datetime.now().strftime('%H:%M:%S')}] $ pip {' '.join(cmd)}\n")

        def worker():
            try:
                process = subprocess.Popen(
                    [sys.executable, "-m", "pip"] + cmd,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, encoding='utf-8', errors='replace',
                    env=PIP_ENV
                )
                for line in process.stdout:
                    self.after(0, lambda l=line: self._add_log(l))
                
                process.wait()
                if process.returncode == 0:
                    self.after(0, lambda: self._finish_task(f"{task_name} — Успешно", C.SUCCESS))
                    if on_success:
                        self.after(0, on_success)
                else:
                    self.after(0, lambda: self._finish_task(f"{task_name} — Ошибка (код {process.returncode})", C.DANGER))
            except Exception as ex:
                self.after(0, lambda: self._add_log(f"\n[ОШИБКА] {ex}\n"))
                self.after(0, lambda: self._finish_task(f"{task_name} — Ошибка", C.DANGER))
            finally:
                self._is_pip_running = False

        threading.Thread(target=worker, daemon=True).start()

    # ════════════════ ШАГИ ПРЕДЗАГРУЗКИ ════════════════
    def _preload_init(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

    def _preload_packages(self):
        self._installed_packages = get_installed_packages()

    def _preload_updates_check(self, progress_callback=None, cancel_flag=None):
        updates = []
        total = len(self._installed_packages)
        if total == 0:
            return updates

        completed = 0
        lock = threading.Lock()
        session = requests.Session()

        def check_pkg(pkg):
            nonlocal completed
            if cancel_flag is not None and cancel_flag():
                return None
            try:
                name = pkg['name']
                curr_ver = pkg['version']
                with session.get(f"https://pypi.org/pypi/{name}/json", timeout=3) as r:
                    if r.status_code == 200:
                        latest = r.json()['info']['version']
                        if is_newer_version(curr_ver, latest):
                            return (name, curr_ver, latest)
            except Exception:
                pass
            finally:
                with lock:
                    completed += 1
                    if progress_callback:
                        progress_callback(completed, total)
            return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
            futures = {executor.submit(check_pkg, pkg): pkg for pkg in self._installed_packages}
            for future in concurrent.futures.as_completed(futures):
                if cancel_flag is not None and cancel_flag():
                    break
                res = future.result()
                if res:
                    updates.append(res)

        session.close()

        if cancel_flag is None or not cancel_flag():
            self._updates_cache = updates
            save_cache(updates)

        return updates

    def _build_sidebar(self):
        sb = ctk.CTkFrame(self, width=240, corner_radius=0, fg_color=C.SIDEBAR, border_width=1, border_color=C.BORDER)
        sb.grid(row=0, column=0, sticky="nsw")
        sb.grid_propagate(False)

        logo = ctk.CTkFrame(sb, fg_color="transparent", height=72)
        logo.pack(fill="x", pady=(24, 8))
        ctk.CTkLabel(logo, text="◆", font=("Segoe UI", 24), text_color=C.ACCENT).pack(side="left", padx=(24, 10))
        ctk.CTkLabel(logo, text=APP_NAME, font=("Segoe UI", 20, "bold"), text_color=C.TEXT).pack(side="left")

        ctk.CTkFrame(sb, height=1, fg_color=C.BORDER, corner_radius=0).pack(fill="x", padx=16, pady=(0, 12))

        nav = ctk.CTkFrame(sb, fg_color="transparent")
        nav.pack(fill="x", padx=12)

        items = [
            ("packages", "Установленные", "📦"),
            ("search",   "Поиск на PyPI", "🔍"),
            ("updates",  "Обновления",    "⬆️"),
            ("sets",     "Наборы",        "📚"),
            ("python",   "Версии Python", "🐍"),
            ("logs",     "Логи",          "📝"),
            ("settings", "Настройки",     "⚙"),
        ]
        self._nav_buttons: dict[str, SidebarButton] = {}
        for key, label, icon in items:
            btn = SidebarButton(nav, label, icon, command=lambda k=key: self.show_view(k))
            btn.pack(fill="x", pady=2)
            self._nav_buttons[key] = btn

        if not self._master_mode:
            self._nav_buttons["logs"].pack_forget()

        user = ctk.CTkFrame(sb, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        user.pack(side="bottom", fill="x", padx=12, pady=16)
        row = ctk.CTkFrame(user, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=10)
        ctk.CTkLabel(row, text="●", font=("Segoe UI", 16), text_color=C.SUCCESS).pack(side="left")
        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", padx=8)
        ctk.CTkLabel(info, text="Python", font=("Segoe UI", 12, "bold"), text_color=C.TEXT, anchor="w").pack(fill="x")
        ctk.CTkLabel(info, text=sys.version.split()[0], font=("Segoe UI", 10), text_color=C.MUTED, anchor="w").pack(fill="x")

    def _build_main(self):
        main = ctk.CTkFrame(self, fg_color=C.BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(2, weight=1)
        main.grid_columnconfigure(0, weight=1)
        self._main = main

        header = ctk.CTkFrame(main, height=72, corner_radius=0, fg_color=C.BG)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)

        self.title_label = ctk.CTkLabel(header, text="Установленные пакеты", font=("Segoe UI", 22, "bold"), text_color=C.TEXT)
        self.title_label.pack(side="left", padx=32)

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side="right", padx=24)

        self.btn_info = ctk.CTkButton(
            right, text="i", width=32, height=32, corner_radius=16,
            fg_color="transparent", hover_color=C.HOVER,
            text_color=C.MUTED, font=("Segoe UI", 15, "bold"),
            command=self._show_info_popup
        )
        self.btn_info.pack(side="left", padx=8)

        ctk.CTkFrame(main, height=1, fg_color=C.BORDER, corner_radius=0).grid(row=1, column=0, sticky="ew")

        self.content = ctk.CTkFrame(main, fg_color="transparent")
        self.content.grid(row=2, column=0, sticky="nsew")

        ctk.CTkFrame(main, height=1, fg_color=C.BORDER, corner_radius=0).grid(row=3, column=0, sticky="ew")

        self._status_frame = ctk.CTkFrame(main, height=28, corner_radius=0, fg_color=C.SIDEBAR)
        self._status_frame.grid(row=4, column=0, sticky="ew")
        self._status_frame.grid_propagate(False)

    def _close_info_popup(self, event=None):
        if self._info_popup and self._info_popup.winfo_exists():
            self._info_popup.destroy()
        self._info_popup = None
        self.unbind("<Button-1>")

    def _show_info_popup(self):
        if self._info_popup and self._info_popup.winfo_exists():
            self._close_info_popup()
            return

        self._info_popup = ctk.CTkToplevel(self)
        self._info_popup.overrideredirect(True)
        self._info_popup.attributes("-topmost", True)
        self._info_popup.configure(fg_color=C.CARD)

        x = self.btn_info.winfo_rootx() + self.btn_info.winfo_width() - 320
        y = self.btn_info.winfo_rooty() + self.btn_info.winfo_height() + 8
        self._info_popup.geometry(f"320x260+{x}+{y}")

        frame = ctk.CTkFrame(self._info_popup, fg_color=C.CARD, corner_radius=8, border_width=1, border_color=C.BORDER)
        frame.pack(fill="both", expand=True, padx=1, pady=1)

        info_text = load_info_content()
        
        info_box = ctk.CTkTextbox(frame, fg_color="transparent", text_color=C.MUTED, font=("Segoe UI", 12), wrap="word")
        info_box.pack(fill="both", expand=True, padx=16, pady=(16, 8))
        info_box.insert("0.0", info_text)
        info_box.configure(state="disabled")

        switch_frame = ctk.CTkFrame(frame, fg_color="transparent")
        switch_frame.pack(fill="x", padx=16, pady=(0, 16))
        
        self.master_switch = ctk.CTkSwitch(
            switch_frame, text="Мастер-режим", 
            command=self._toggle_master_mode,
            font=("Segoe UI", 12), text_color=C.TEXT,
            progress_color=C.ACCENT
        )
        self.master_switch.pack(side="left")
        
        if self._master_mode:
            self.master_switch.select()
        else:
            self.master_switch.deselect()

        self.bind("<Button-1>", self._close_info_popup)
        self._info_popup.bind("<Button-1>", lambda e: None)

    def _preload_view(self, key: str):
        if key in self._views:
            return
        self._views[key] = self._make_view(key)

    def _build_statusbar(self):
        status = self._status_frame

        self.status_text = ctk.CTkLabel(status, text="  ●  Готово", font=("Segoe UI", 10), text_color=C.SUCCESS)
        self.status_text.pack(side="left", padx=(12, 0))

        self.status_progress = ctk.CTkProgressBar(status, width=200, height=6, corner_radius=3, fg_color=C.BORDER, progress_color=C.ACCENT)
        self.status_progress.pack_forget()

        self.status_time = ctk.CTkLabel(status, text="  --:--:--  ", font=("Segoe UI", 10), text_color=C.MUTED)
        self.status_time.pack(side="right", padx=12)
        ctk.CTkLabel(status, text=f"{APP_NAME}  ", font=("Segoe UI", 10), text_color=C.MUTED).pack(side="right")

    def _preload_finalize(self):
        pass

    # ════════════════ СТАТУС БАР ЛОГИКА ════════════════
    def _start_task(self, text, determinate=False):
        try:
            self.status_text.configure(text=f"  ●  {text}", text_color=C.WARN)
            self.status_progress.pack(side="left", padx=10, fill="x", expand=True)
            if determinate:
                self.status_progress.configure(mode="determinate")
                self.status_progress.set(0)
            else:
                self.status_progress.configure(mode="indeterminate")
                self.status_progress.start()
        except Exception:
            pass

    def _update_task_progress(self, value):
        try:
            self.status_progress.set(value)
        except Exception:
            pass

    def _finish_task(self, text, color=C.SUCCESS):
        try:
            self.status_progress.stop()
            self.status_progress.pack_forget()
            self.status_text.configure(text=f"  ●  {text}", text_color=color)
        except Exception:
            pass

    def _set_status(self, text, color=C.TEXT):
        try:
            self.status_text.configure(text=f"  ●  {text}", text_color=color)
        except Exception:
            pass

    # ════════════════ ГЕНЕРАТОРЫ ЭКРАНОВ ════════════════
    def _make_view(self, key: str) -> ctk.CTkFrame:
        if key == "packages":
            return self._make_packages_view()
        elif key == "search":
            return self._make_search_view()
        elif key == "updates":
            return self._make_updates_view()
        elif key == "sets":
            return self._make_sets_view()
        elif key == "python":
            return self._make_python_view()
        elif key == "settings":
            return self._make_settings_view()
        elif key == "logs":
            return self._make_logs_view()
        return ctk.CTkFrame(self.content)

    # ─────────── ПАКЕТЫ ───────────
    def _make_packages_view(self) -> ctk.CTkFrame:
        view = ctk.CTkFrame(self.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        left_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_box.grid(row=0, column=0, sticky="w")

        btn_uninstall = ctk.CTkButton(left_box, text="Удалить выбранные", width=140, height=36, corner_radius=4, fg_color="transparent", hover_color=C.DANGER_H, text_color=C.DANGER, border_width=1, border_color=C.DANGER, font=("Segoe UI", 13), command=self._uninstall_selected)
        btn_uninstall.pack(side="left", padx=(0, 8))

        btn_export = ctk.CTkButton(left_box, text="Экспорт", width=90, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self._export_requirements)
        btn_export.pack(side="left", padx=(0, 8))

        btn_import = ctk.CTkButton(left_box, text="Импорт", width=90, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self._import_requirements)
        btn_import.pack(side="left")

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        btn_refresh = ctk.CTkButton(right_box, text="🔄 Обновить", width=100, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self._refresh_packages)
        btn_refresh.pack(side="right", padx=(8, 0))

        self.search_installed = ctk.CTkEntry(right_box, placeholder_text="Фильтр по имени...", width=240, height=36, corner_radius=4, fg_color=C.CARD, border_color=C.BORDER, text_color=C.TEXT)
        self.search_installed.pack(side="right")
        self.search_installed.bind("<KeyRelease>", lambda e: self._render_packages_list())

        tree_frame = ctk.CTkFrame(view, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        tree_frame.pack(fill="both", expand=True, padx=24, pady=8)

        self.packages_tree = ttk.Treeview(tree_frame, columns=("name", "version"), show="headings", selectmode="extended")
        self.packages_tree.heading("name", text="  Пакет")
        self.packages_tree.heading("version", text="Версия")
        self.packages_tree.column("name", width=400, anchor="w")
        self.packages_tree.column("version", width=120, anchor="w")
        self.packages_tree.bind("<Double-1>", self._show_pkg_details)

        scrollbar = ctk.CTkScrollbar(tree_frame, command=self.packages_tree.yview)
        self.packages_tree.configure(yscrollcommand=scrollbar.set)

        self.packages_tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)

        self._render_packages_list()
        return view

    def _render_packages_list(self):
        for item in self.packages_tree.get_children():
            self.packages_tree.delete(item)

        query = self.search_installed.get().lower() if hasattr(self, 'search_installed') else ""
        filtered = [p for p in self._installed_packages if query in p['name'].lower()]

        for pkg in filtered:
            self.packages_tree.insert("", "end", values=(pkg['name'], f"v{pkg['version']}"))

    def _show_pkg_details(self, event):
        selected = self.packages_tree.selection()
        if not selected:
            return
        pkg_name = self.packages_tree.item(selected[0])['values'][0]

        def worker():
            try:
                out = subprocess.check_output(
                    [sys.executable, "-m", "pip", "show", pkg_name],
                    text=True, stderr=subprocess.STDOUT,
                    encoding='utf-8', errors='replace', env=PIP_ENV
                )
                self.after(0, lambda: self._open_details_window(pkg_name, out))
            except Exception as ex:
                self.after(0, lambda: messagebox.showerror("Ошибка", f"Не удалось получить информацию: {ex}"))

        threading.Thread(target=worker, daemon=True).start()

    def _open_details_window(self, pkg_name, text):
        win = ctk.CTkToplevel(self)
        win.title(f"Детали: {pkg_name}")
        win.geometry("600x450")
        win.configure(fg_color=C.BG)
        win.attributes("-topmost", True)
        win.transient(self)

        box = ctk.CTkTextbox(win, fg_color=C.CARD, text_color=C.TEXT, font=("Consolas", 12), border_width=1, border_color=C.BORDER)
        box.pack(fill="both", expand=True, padx=16, pady=16)
        box.insert("0.0", text)
        box.configure(state="disabled")

    def _uninstall_selected(self):
        selected = self.packages_tree.selection()
        if not selected:
            self._set_status("Пакеты не выбраны", C.WARN)
            return
        
        pkg_names = [self.packages_tree.item(item)['values'][0] for item in selected]
        
        if not messagebox.askyesno("Подтверждение", f"Удалить {len(pkg_names)} пакетов?\n\n" + ", ".join(pkg_names)):
            return
            
        cmd = ["uninstall", "-y"] + pkg_names
        self._run_pip(cmd, f"Удаление {len(pkg_names)} пакетов", on_success=self._refresh_packages)

    def _export_requirements(self):
        path = filedialog.asksaveasfilename(
            title="Экспорт requirements.txt",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return
        
        try:
            with open(path, "w", encoding="utf-8") as f:
                for pkg in self._installed_packages:
                    f.write(f"{pkg['name']}=={pkg['version']}\n")
            self._set_status(f"Экспортировано в {os.path.basename(path)}", C.SUCCESS)
        except Exception as ex:
            self._set_status(f"Ошибка экспорта: {ex}", C.DANGER)

    def _import_requirements(self):
        path = filedialog.askopenfilename(
            title="Импорт requirements.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return
            
        self._run_pip(["install", "-r", path], "Импорт requirements.txt", on_success=self._refresh_packages)

    # ─────────── ПОИСК ───────────
    def _make_search_view(self) -> ctk.CTkFrame:
        view = ctk.CTkFrame(self.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        self.search_entry = ctk.CTkEntry(right_box, placeholder_text="Имя пакета или ключевое слово...", width=300, height=36, corner_radius=4, fg_color=C.CARD, border_color=C.BORDER, text_color=C.TEXT)
        self.search_entry.pack(side="left", padx=(0, 8))
        self.search_entry.bind("<Return>", lambda e: self._search_pypi())

        btn_search = ctk.CTkButton(right_box, text="Найти", width=100, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self._search_pypi)
        btn_search.pack(side="left")

        self.search_results_frame = ctk.CTkScrollableFrame(view, fg_color="transparent", scrollbar_button_color=C.BORDER, scrollbar_button_hover_color=C.BORDER_HI)
        self.search_results_frame.pack(fill="both", expand=True, padx=24, pady=8)

        return view

    def _search_pypi(self):
        query = self.search_entry.get().strip()
        if not query:
            return

        self._search_gen += 1
        gen = self._search_gen

        for w in self.search_results_frame.winfo_children():
            w.destroy()

        ctk.CTkLabel(self.search_results_frame, text="Поиск...", font=("Segoe UI", 14), text_color=C.MUTED).pack(pady=20)

        def task():
            self.after(0, lambda: self._start_task("Поиск на PyPI...", determinate=False))
            
            try:
                with requests.get(f"https://pypi.org/pypi/{query}/json", timeout=5) as r:
                    if r.status_code == 200:
                        data = r.json()
                        name = data['info']['name']
                        ver = data['info']['version']
                        summary = data['info']['summary'] or "Нет описания"
                        
                        if gen == self._search_gen:
                            self.after(0, lambda: self._show_search_result(name, ver, summary))
                            self.after(0, lambda: self._finish_task("Найдено точное совпадение", C.SUCCESS))
                        return
            except Exception:
                pass

            try:
                headers = {'User-Agent': 'PyPilot/2.2.1'}
                with requests.get(f"https://pypi.org/search/?q={query}", headers=headers, timeout=8) as r:
                    if r.status_code == 200:
                        matches = re.findall(r'<a class="package-snippet" href="/project/([^/]+)/"', r.text)
                        matches = list(dict.fromkeys(matches))[:5]
                        
                        if not matches:
                            raise Exception("Not found")
                        
                        if gen == self._search_gen:
                            self.after(0, lambda m=matches: self._show_search_fallback(m))
                            self.after(0, lambda: self._finish_task(f"Найдено результатов: {len(matches)}", C.SUCCESS))
                        return
            except Exception:
                pass

            if gen == self._search_gen:
                self.after(0, lambda: self._show_search_error(query))
                self.after(0, lambda: self._finish_task("Ошибка поиска", C.DANGER))

        threading.Thread(target=task, daemon=True).start()

    def _show_search_error(self, query):
        for w in self.search_results_frame.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.search_results_frame, text=f"Пакет «{query}» не найден", font=("Segoe UI", 14), text_color=C.DANGER).pack(pady=20)

    def _show_search_result(self, name, version, summary):
        for w in self.search_results_frame.winfo_children():
            w.destroy()

        card = ctk.CTkFrame(self.search_results_frame, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        card.pack(fill="x", pady=8)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(16, 4))

        ctk.CTkLabel(top, text=name, font=("Segoe UI", 16, "bold"), text_color=C.TEXT).pack(side="left")
        ctk.CTkLabel(top, text=f"v{version}", font=("Segoe UI", 12), text_color=C.MUTED).pack(side="left", padx=10)

        ctk.CTkLabel(card, text=summary, font=("Segoe UI", 12), text_color=C.MUTED, wraplength=600, justify="left").pack(fill="x", padx=16, pady=(0, 16))

        btn_install = ctk.CTkButton(card, text="Установить", width=120, height=32, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 12, "bold"), command=lambda: self._install_package(name))
        btn_install.pack(anchor="w", padx=16, pady=(0, 16))

    def _show_search_fallback(self, matches):
        for w in self.search_results_frame.winfo_children():
            w.destroy()

        ctk.CTkLabel(self.search_results_frame, text="Точного совпадения нет. Возможно, вы искали:", font=("Segoe UI", 14), text_color=C.WARN).pack(anchor="w", pady=(0, 10))

        for match in matches:
            card = ctk.CTkFrame(self.search_results_frame, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
            card.pack(fill="x", pady=4)
            
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=12)
            
            ctk.CTkLabel(row, text=match, font=("Segoe UI", 14, "bold"), text_color=C.TEXT).pack(side="left")
            
            ctk.CTkButton(row, text="Установить", width=100, height=28, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 12, "bold"), command=lambda m=match: self._install_package(m)).pack(side="right")

    def _install_package(self, pkg_name):
        self._run_pip(["install", pkg_name], f"Установка {pkg_name}", on_success=self._refresh_packages)

    # ─────────── ОБНОВЛЕНИЯ ───────────
    def _make_updates_view(self) -> ctk.CTkFrame:
        view = ctk.CTkFrame(self.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        left_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_box.grid(row=0, column=0, sticky="w")

        btn_check = ctk.CTkButton(left_box, text="🔄 Проверить", width=120, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self._check_updates)
        btn_check.pack(side="left", padx=(0, 8))

        btn_update_all = ctk.CTkButton(left_box, text="Обновить всё", width=120, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self._update_all)
        btn_update_all.pack(side="left", padx=(0, 8))

        self.lbl_updates_count = ctk.CTkLabel(left_box, text="", font=("Segoe UI", 13), text_color=C.MUTED)
        self.lbl_updates_count.pack(side="left", padx=8)

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        btn_update_sel = ctk.CTkButton(right_box, text="Обновить выбранные", width=160, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self._update_selected)
        btn_update_sel.pack(side="left")

        self.tree_frame = ctk.CTkFrame(view, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        self.tree_frame.pack(fill="both", expand=True, padx=24, pady=8)

        self.updates_tree = ttk.Treeview(self.tree_frame, columns=("name", "current", "latest"), show="headings", selectmode="extended")
        self.updates_tree.heading("name", text="  Пакет")
        self.updates_tree.heading("current", text="Текущая версия")
        self.updates_tree.heading("latest", text="Новая версия")

        self.updates_tree.column("name", width=300, anchor="w")
        self.updates_tree.column("current", width=150, anchor="w")
        self.updates_tree.column("latest", width=150, anchor="w")

        self.updates_scrollbar = ctk.CTkScrollbar(self.tree_frame, command=self.updates_tree.yview)
        self.updates_tree.configure(yscrollcommand=self.updates_scrollbar.set)

        self.updates_empty_label = ctk.CTkLabel(self.tree_frame, text="", font=("Segoe UI", 16, "bold"), text_color=C.SUCCESS)

        self._apply_cached_updates()
        return view

    def _apply_cached_updates(self):
        if self._updates_cache is None:
            return
        try:
            if not self._updates_cache:
                self._show_no_updates_ui()
            else:
                self._populate_updates_tree(self._updates_cache)
        except Exception:
            self._updates_cache = None
            self._show_no_updates_ui()

    def _show_no_updates_ui(self):
        self.updates_tree.pack_forget()
        self.updates_scrollbar.pack_forget()
        self.updates_empty_label.configure(text="🎉 Все пакеты обновлены!\nОбновлений не найдено.")
        self.updates_empty_label.pack(expand=True)
        self.lbl_updates_count.configure(text="Доступно: 0")

    def _populate_updates_tree(self, updates):
        valid_updates = []
        for item in updates:
            if isinstance(item, (list, tuple)) and len(item) == 3:
                valid_updates.append(item)

        if not valid_updates:
            self._show_no_updates_ui()
            return

        self.updates_empty_label.pack_forget()
        if not self.updates_tree.winfo_ismapped():
            self.updates_tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
            self.updates_scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)

        for item in self.updates_tree.get_children():
            self.updates_tree.delete(item)
        for name, curr, latest in valid_updates:
            self.updates_tree.insert("", "end", values=(name, curr, latest))
        
        self.lbl_updates_count.configure(text=f"Доступно: {len(valid_updates)}")

    def _check_updates(self):
        self._check_gen += 1
        gen = self._check_gen
        self._updates_cache = None

        self.updates_empty_label.pack_forget()
        for item in self.updates_tree.get_children():
            self.updates_tree.delete(item)
        if not self.updates_tree.winfo_ismapped():
            self.updates_tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
            self.updates_scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)
        
        self.lbl_updates_count.configure(text="Проверка…")
        self._start_task("Проверка версий пакетов...", determinate=False)

        def task():
            updates = []
            session = requests.Session()

            def check_pkg(pkg):
                if gen != self._check_gen:
                    return
                name = pkg['name']
                curr_ver = pkg['version']
                try:
                    with session.get(f"https://pypi.org/pypi/{name}/json", timeout=3) as r:
                        if r.status_code == 200:
                            latest = r.json()['info']['version']
                            if is_newer_version(curr_ver, latest):
                                res = (name, curr_ver, latest)
                                updates.append(res)
                                self.after(0, lambda r=res: self._realtime_add_update(r, gen))
                except Exception:
                    pass

            with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
                list(executor.map(check_pkg, self._installed_packages))

            session.close()

            if gen != self._check_gen:
                return

            self._updates_cache = updates
            save_cache(updates)
            self.after(0, lambda: self._finish_updates_check(updates, gen))

        threading.Thread(target=task, daemon=True).start()

    def _realtime_add_update(self, res, gen=None):
        if gen is not None and gen != self._check_gen:
            return
        if self.updates_tree.winfo_exists() and self.updates_tree.winfo_ismapped():
            self.updates_tree.insert("", "end", values=res)

    def _finish_updates_check(self, updates, gen=None):
        if gen is not None and gen != self._check_gen:
            return
        self._populate_updates_tree(updates)
        if not updates:
            self._finish_task("Обновлений не найдено (все пакеты обновлены)", C.SUCCESS)
        else:
            self._finish_task(f"Найдено обновлений: {len(updates)}", C.SUCCESS)

    def _update_selected(self):
        selected = self.updates_tree.selection()
        if not selected:
            self._set_status("Ничего не выбрано", C.WARN)
            return
        packages = [self.updates_tree.item(item)['values'][0] for item in selected]
        self._run_pip(["install", "--upgrade"] + packages, f"Обновление {len(packages)} пакетов", on_success=lambda: self._refresh_packages(then=self._check_updates))

    def _update_all(self):
        if not self._updates_cache:
            self._set_status("Нет доступных обновлений для установки", C.WARN)
            return
        packages = [pkg[0] for pkg in self._updates_cache]
        self._run_pip(["install", "--upgrade"] + packages, f"Обновление {len(packages)} пакетов", on_success=lambda: self._refresh_packages(then=self._check_updates))

    # ─────────── НАБОРЫ ───────────
    def _make_sets_view(self) -> ctk.CTkFrame:
        view = ctk.CTkFrame(self.content, fg_color="transparent")
        
        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        
        ctk.CTkButton(toolbar, text="➕ Добавить свой набор", width=180, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self._add_custom_set).pack(side="left")

        self.sets_scroll = ctk.CTkScrollableFrame(view, fg_color="transparent", scrollbar_button_color=C.BORDER, scrollbar_button_hover_color=C.BORDER_HI)
        self.sets_scroll.pack(fill="both", expand=True, padx=24, pady=8)
        
        self._populate_sets_cards()
        return view

    def _populate_sets_cards(self):
        for w in self.sets_scroll.winfo_children():
            w.destroy()

        ctk.CTkLabel(self.sets_scroll, text="Готовые наборы библиотек", font=("Segoe UI", 18, "bold"), text_color=C.TEXT).pack(anchor="w", pady=(0, 16))

        built_in = [
            ("🌐 Веб-разработка", "FastAPI, Uvicorn, Requests, BeautifulSoup4", ["fastapi", "uvicorn", "requests", "beautifulsoup4"]),
            ("📊 Data Science", "Pandas, NumPy, Matplotlib, Scikit-learn", ["pandas", "numpy", "matplotlib", "scikit-learn"]),
            ("🖥 GUI Разработка", "CustomTkinter, Pillow, PyQt6", ["customtkinter", "Pillow", "PyQt6"]),
            ("🛠 Парсинг данных", "BeautifulSoup4, Selenium, Scrapy", ["beautifulsoup4", "selenium", "scrapy"]),
        ]

        installed_names = [p['name'].lower() for p in self._installed_packages]

        def render_card(title, desc, pkgs, is_custom=False):
            installed_count = sum(1 for p in pkgs if p.lower() in installed_names)
            total_count = len(pkgs)

            card = ctk.CTkFrame(self.sets_scroll, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
            card.pack(fill="x", pady=6)
            
            pad = ctk.CTkFrame(card, fg_color="transparent")
            pad.pack(fill="both", expand=True, padx=16, pady=12)

            top = ctk.CTkFrame(pad, fg_color="transparent")
            top.pack(fill="x")
            
            title_frame = ctk.CTkFrame(top, fg_color="transparent")
            title_frame.pack(side="left")
            ctk.CTkLabel(title_frame, text=title, font=("Segoe UI", 16, "bold"), text_color=C.TEXT).pack(anchor="w")
            ctk.CTkLabel(title_frame, text=desc, font=("Segoe UI", 12), text_color=C.MUTED).pack(anchor="w")

            btn_frame = ctk.CTkFrame(top, fg_color="transparent")
            btn_frame.pack(side="right")

            if is_custom:
                ctk.CTkButton(btn_frame, text="🗑", width=32, height=32, corner_radius=4, fg_color="transparent", hover_color=C.DANGER_H, text_color=C.DANGER, font=("Segoe UI", 14), command=lambda t=title: self._delete_custom_set(t)).pack(side="left", padx=(0, 8))
            
            if installed_count == total_count:
                ctk.CTkButton(btn_frame, text="✔ Установлено", width=120, height=32, corner_radius=4, fg_color="transparent", text_color=C.SUCCESS, border_width=1, border_color=C.SUCCESS, font=("Segoe UI", 12, "bold"), state="disabled").pack(side="left")
            elif installed_count > 0:
                ctk.CTkButton(btn_frame, text="Доустановить", width=120, height=32, corner_radius=4, fg_color=C.WARN, hover_color="#d97706", text_color=C.BG, font=("Segoe UI", 12, "bold"), command=lambda p=pkgs, t=title: self._install_set(t, p)).pack(side="left")
            else:
                ctk.CTkButton(btn_frame, text="Установить", width=120, height=32, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 12, "bold"), command=lambda p=pkgs, t=title: self._install_set(t, p)).pack(side="left")

        for title, desc, pkgs in built_in:
            render_card(title, desc, pkgs)

        if self._custom_sets:
            ctk.CTkLabel(self.sets_scroll, text="Ваши наборы", font=("Segoe UI", 18, "bold"), text_color=C.TEXT).pack(anchor="w", pady=(16, 10))
            for title, pkgs in self._custom_sets.items():
                render_card(title, ", ".join(pkgs), pkgs, is_custom=True)

    def _add_custom_set(self):
        win = ctk.CTkToplevel(self)
        win.title("Новый набор")
        win.geometry("400x280")
        win.configure(fg_color=C.BG)
        win.attributes("-topmost", True)
        win.transient(self)
        win.grab_set()

        ctk.CTkLabel(win, text="Название набора:", font=("Segoe UI", 13), text_color=C.TEXT).pack(anchor="w", padx=20, pady=(20, 4))
        name_entry = ctk.CTkEntry(win, width=360, height=36, fg_color=C.CARD, border_color=C.BORDER)
        name_entry.pack(padx=20)

        ctk.CTkLabel(win, text="Пакеты (через запятую):", font=("Segoe UI", 13), text_color=C.TEXT).pack(anchor="w", padx=20, pady=(12, 4))
        pkgs_entry = ctk.CTkEntry(win, width=360, height=36, fg_color=C.CARD, border_color=C.BORDER)
        pkgs_entry.pack(padx=20)

        def save():
            name = name_entry.get().strip()
            pkgs_raw = pkgs_entry.get().strip()
            if not name or not pkgs_raw:
                messagebox.showwarning("Внимание", "Заполните оба поля", parent=win)
                return
            
            pkgs = [p.strip() for p in pkgs_raw.split(",") if p.strip()]
            self._custom_sets[name] = pkgs
            save_custom_sets(self._custom_sets)
            self._populate_sets_cards()
            win.destroy()

        ctk.CTkButton(win, text="Сохранить", width=360, height=36, fg_color=C.ACCENT, hover_color=C.ACCENT_H, command=save).pack(pady=20)

    def _delete_custom_set(self, title):
        if messagebox.askyesno("Удаление", f"Удалить набор «{title}»?"):
            if title in self._custom_sets:
                del self._custom_sets[title]
                save_custom_sets(self._custom_sets)
                self._populate_sets_cards()

    def _install_set(self, title, pkgs):
        self._run_pip(["install"] + pkgs, f"Установка набора '{title}'", on_success=self._refresh_packages)

    # ─────────── PYTHON ───────────
    def _make_python_view(self) -> ctk.CTkFrame:
        view = ctk.CTkFrame(self.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        left_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_box.grid(row=0, column=0, sticky="w")

        btn_uninstall = ctk.CTkButton(left_box, text="Удалить выбранную", width=140, height=36, corner_radius=4, fg_color="transparent", hover_color=C.DANGER_H, text_color=C.DANGER, border_width=1, border_color=C.DANGER, font=("Segoe UI", 13), command=self._uninstall_python)
        btn_uninstall.pack(side="left", padx=(0, 8))

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        self.new_py_version_entry = ctk.CTkEntry(right_box, placeholder_text="Версия (напр. 3.12)", width=150, height=36, corner_radius=4, fg_color=C.CARD, border_color=C.BORDER, text_color=C.TEXT)
        self.new_py_version_entry.pack(side="left", padx=(0, 8))

        btn_install = ctk.CTkButton(right_box, text="Установить", width=100, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self._install_python_version)
        btn_install.pack(side="left")

        tree_frame = ctk.CTkFrame(view, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        tree_frame.pack(fill="both", expand=True, padx=24, pady=8)

        self.python_tree = ttk.Treeview(tree_frame, columns=("status", "version", "path"), show="headings", selectmode="browse")
        self.python_tree.heading("status", text="  Статус")
        self.python_tree.heading("version", text="Версия")
        self.python_tree.heading("path", text="Путь / Тег")
        
        self.python_tree.column("status", width=150, anchor="w")
        self.python_tree.column("version", width=120, anchor="w")
        self.python_tree.column("path", width=450, anchor="w")

        scrollbar = ctk.CTkScrollbar(tree_frame, command=self.python_tree.yview)
        self.python_tree.configure(yscrollcommand=scrollbar.set)

        self.python_tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)

        return view

    def _refresh_python_versions(self):
        def task():
            self.after(0, lambda: self._start_task("Сканируем версии Python...", determinate=False))
            versions = []
            
            current_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            versions.append(("🔒 Системный (Защищен)", current_ver, sys.executable))

            try:
                output = subprocess.check_output(["py", "list"], text=True, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", env=PIP_ENV)
                for line in output.strip().split("\n"):
                    if not line.strip() or "Tag" in line or "Company" in line:
                        continue
                    parts = line.split()
                    if len(parts) >= 2:
                        tag = parts[0].replace("-V:", "")
                        path = parts[-1] if "\\" in parts[-1] else "N/A"
                        
                        if tag == current_ver or tag in current_ver:
                            continue
                            
                        versions.append(("Доступен", tag, path))
            except Exception:
                pass

            self.after(0, lambda: self._populate_python_tree(versions))
            self.after(0, lambda: self._finish_task("Готово", C.SUCCESS))
        threading.Thread(target=task, daemon=True).start()

    def _populate_python_tree(self, versions):
        for item in self.python_tree.get_children():
            self.python_tree.delete(item)
        for status, ver, path in versions:
            self.python_tree.insert("", "end", values=(status, ver, path))

    def _install_python_version(self):
        version = self.new_py_version_entry.get().strip()
        if not version:
            self._set_status("Укажите версию (например, 3.12)", C.WARN)
            return

        def task():
            self.after(0, lambda: self._start_task(f"Установка Python {version}...", determinate=False))
            try:
                subprocess.check_call(["py", "install", version], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.after(0, lambda: self._finish_task(f"Python {version} установлен", C.SUCCESS))
                self.after(0, self._refresh_python_versions)
            except Exception as ex:
                err_msg = str(ex)
                self.after(0, lambda msg=err_msg: self._finish_task(f"Ошибка установки: {msg}", C.DANGER))
        threading.Thread(target=task, daemon=True).start()

    def _uninstall_python(self):
        selected = self.python_tree.selection()
        if not selected:
            self._set_status("Версия не выбрана", C.WARN)
            return

        item = self.python_tree.item(selected[0])
        status = item['values'][0]
        version = item['values'][1]

        if "Системный" in status:
            messagebox.showwarning("Защита системы", f"Нельзя удалить системный Python {version}.\n\nЭто версия, в которой прямо сейчас работает {APP_NAME}.")
            return

        if not messagebox.askyesno("Подтверждение", f"Удалить Python {version}?\n\nЭто может сломать другие программы, использующие эту версию."):
            return

        def task():
            self.after(0, lambda: self._start_task(f"Удаление Python {version}...", determinate=False))
            try:
                subprocess.check_call(["py", "uninstall", "-y", version], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.after(0, lambda: self._finish_task(f"Python {version} удалён", C.SUCCESS))
                self.after(0, self._refresh_python_versions)
            except Exception as ex:
                err_msg = str(ex)
                self.after(0, lambda msg=err_msg: self._finish_task(f"Ошибка удаления: {msg}", C.DANGER))
        threading.Thread(target=task, daemon=True).start()

    # ─────────── НАСТРОЙКИ ───────────
    def _make_settings_view(self) -> ctk.CTkFrame:
        view = ctk.CTkFrame(self.content, fg_color="transparent")
        pad = ctk.CTkFrame(view, fg_color="transparent")
        pad.pack(fill="both", expand=True, padx=24, pady=16)

        ctk.CTkLabel(pad, text="Настройки Pip", font=("Segoe UI", 18, "bold"), text_color=C.TEXT).pack(anchor="w", pady=(0, 16))

        card = ctk.CTkFrame(pad, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        card.pack(fill="x", pady=8)

        ctk.CTkLabel(card, text="Версия Pip", font=("Segoe UI", 14), text_color=C.MUTED).pack(anchor="w", padx=16, pady=(16, 4))
        self.pip_version_label = ctk.CTkLabel(card, text="Загрузка...", font=("Segoe UI", 14, "bold"), text_color=C.TEXT)
        self.pip_version_label.pack(anchor="w", padx=16, pady=(0, 16))

        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.pack(fill="x", padx=16, pady=(0, 16))

        btn_purge = ctk.CTkButton(btn_frame, text="Очистить кэш Pip", width=140, height=36, corner_radius=4, fg_color="transparent", hover_color=C.HOVER, border_width=1, border_color=C.BORDER, text_color=C.DANGER, font=("Segoe UI", 13), command=self._purge_cache)
        btn_purge.pack(side="left", padx=(0, 8))

        if self._master_mode:
            btn_check = ctk.CTkButton(btn_frame, text="Проверить зависимости", width=160, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self._pip_check)
            btn_check.pack(side="left", padx=(0, 8))

            btn_fix = ctk.CTkButton(btn_frame, text="🔧 Исправить зависимости", width=170, height=36, corner_radius=4, fg_color=C.SUCCESS, hover_color="#16a34a", font=("Segoe UI", 13, "bold"), command=self._fix_dependencies)
            btn_fix.pack(side="left")

        def load_pip_version():
            try:
                out = subprocess.check_output([sys.executable, "-m", "pip", "--version"], text=True, encoding="utf-8", errors="replace", env=PIP_ENV)
                ver = out.split(" ")[1]
                self.after(0, lambda: self.pip_version_label.configure(text=ver))
            except Exception:
                self.after(0, lambda: self.pip_version_label.configure(text="Неизвестно"))
        threading.Thread(target=load_pip_version, daemon=True).start()

        return view

    def _purge_cache(self):
        self._run_pip(["cache", "purge"], "Очистка кэша Pip")

    def _pip_check(self):
        self.show_view("logs")
        self._add_log(f"\n[{datetime.now().strftime('%H:%M:%S')}] $ pip check\n")
        
        def worker():
            self.after(0, lambda: self._start_task("Проверка зависимостей...", determinate=False))
            try:
                process = subprocess.run(
                    [sys.executable, "-m", "pip", "check"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", env=PIP_ENV
                )
                out = process.stdout
                self.after(0, lambda: self._add_log(out + "\n"))
                
                if process.returncode == 0:
                    self.after(0, lambda: self._finish_task("Зависимости в порядке", C.SUCCESS))
                else:
                    self.after(0, lambda: self._finish_task("Найдены конфликты", C.WARN))
            except Exception as ex:
                self.after(0, lambda: self._add_log(f"[ОШИБКА] {ex}\n"))
                self.after(0, lambda: self._finish_task("Ошибка проверки", C.DANGER))
        
        threading.Thread(target=worker, daemon=True).start()

    def _fix_dependencies(self):
        if self._is_pip_running:
            self._set_status("Дождитесь завершения текущей операции", C.WARN)
            return

        self.show_view("logs")
        self._add_log(f"\n[{datetime.now().strftime('%H:%M:%S')}] $ pip check (авто-исправление)\n")
        
        def worker():
            self.after(0, lambda: self._start_task("Анализ конфликтов зависимостей...", determinate=False))
            try:
                process = subprocess.run(
                    [sys.executable, "-m", "pip", "check"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", env=PIP_ENV
                )
                out = process.stdout
                
                if "No broken requirements found." in out or not out.strip():
                    self.after(0, lambda: self._add_log("Конфликтов не обнаружено. Всё отлично!\n"))
                    self.after(0, lambda: self._finish_task("Зависимости в порядке", C.SUCCESS))
                    return

                self.after(0, lambda: self._add_log(out + "\n"))

                missing_pkgs = set()
                for line in out.splitlines():
                    m1 = re.search(r"has requirement ([^,]+), but you have", line)
                    m2 = re.search(r"requires ([^,]+), which is not installed", line)
                    
                    req = None
                    if m1:
                        req = m1.group(1).strip()
                    elif m2:
                        req = m2.group(1).strip()

                    if req:
                        pkg_name = re.split(r'[<>=!~]', req)[0].strip()
                        if pkg_name:
                            missing_pkgs.add(pkg_name)

                if not missing_pkgs:
                    self.after(0, lambda: self._add_log("Не удалось автоматически распознать имена конфликтующих пакетов.\n"))
                    self.after(0, lambda: self._finish_task("Не удалось исправить", C.WARN))
                    return

                pkgs_str = " ".join(missing_pkgs)
                self.after(0, lambda: self._add_log(f"Обнаружены конфликты. Попытка установки/обновления: {pkgs_str}\n"))
                
                process = subprocess.Popen(
                    [sys.executable, "-m", "pip", "install", "--upgrade"] + list(missing_pkgs),
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, encoding='utf-8', errors='replace', env=PIP_ENV
                )
                
                for line in process.stdout:
                    self.after(0, lambda l=line: self._add_log(l))
                
                process.wait()
                if process.returncode == 0:
                    self.after(0, lambda: self._finish_task("Зависимости исправлены", C.SUCCESS))
                    self.after(0, self._refresh_packages)
                else:
                    self.after(0, lambda: self._finish_task("Ошибка при исправлении зависимостей", C.DANGER))

            except Exception as ex:
                self.after(0, lambda: self._add_log(f"[ОШИБКА] {ex}\n"))
                self.after(0, lambda: self._finish_task("Ошибка анализа", C.DANGER))

        threading.Thread(target=worker, daemon=True).start()

    # ─────────── ЛОГИ ───────────
    def _make_logs_view(self) -> ctk.CTkFrame:
        view = ctk.CTkFrame(self.content, fg_color="transparent")
        
        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        
        ctk.CTkButton(toolbar, text="🔧 Фикс", width=100, height=32, corner_radius=4, fg_color=C.SUCCESS, hover_color="#16a34a", font=("Segoe UI", 12, "bold"), command=self._fix_dependencies).pack(side="left", padx=(0, 8))
        ctk.CTkButton(toolbar, text="📋 Копировать", width=120, height=32, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 12), command=self._copy_logs).pack(side="left")
        
        ctk.CTkButton(toolbar, text="Очистить", width=100, height=32, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 12), command=self._clear_logs).pack(side="right")

        self.log_textbox = ctk.CTkTextbox(view, fg_color=C.LOG_BG, text_color="#a6e3a1", font=("Consolas", 12), border_width=1, border_color=C.BORDER, wrap="word")
        self.log_textbox.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        self.log_textbox.insert("0.0", "Добро пожаловать в PyPilot!\nЗдесь будут отображаться все операции Pip в реальном времени.\n")
        self.log_textbox.configure(state="disabled")

        return view

    def _copy_logs(self):
        text = self.log_textbox.get("1.0", "end-1c")
        if text.strip():
            self.clipboard_clear()
            self.clipboard_append(text)
            self._set_status("Логи скопированы в буфер обмена", C.SUCCESS)
        else:
            self._set_status("Нечего копировать", C.WARN)

    def _clear_logs(self):
        self.log_textbox.configure(state="normal")
        self.log_textbox.delete("0.0", "end")
        self.log_textbox.configure(state="disabled")

    # ════════════════ ОБЩАЯ ЛОГИКА ════════════════
    def _refresh_packages(self, then=None):
        if self._is_scanning_pkgs:
            return 
        
        self._is_scanning_pkgs = True

        def task():
            self.after(0, lambda: self._start_task("Сканируем пакеты...", determinate=False))
            pkgs = get_installed_packages()
            self._installed_packages = pkgs
            self.after(0, self._render_packages_list)
            self.after(0, self._refresh_sets_view)
            self.after(0, lambda: self._finish_task("Готово", C.SUCCESS))
            if then is not None:
                self.after(0, then)
            self._is_scanning_pkgs = False

        threading.Thread(target=task, daemon=True).start()

    def _refresh_sets_view(self):
        if hasattr(self, 'sets_scroll') and self.sets_scroll.winfo_exists():
            self._populate_sets_cards()

    # ════════════════ НАВИГАЦИЯ ════════════════
    def show_view(self, key: str):
        if key == self._current_key:
            return

        view = self._views.get(key)
        if view is None:
            view = self._make_view(key)
            self._views[key] = view

        if self._current is not None:
            self._current.pack_forget()
        view.pack(fill="both", expand=True)
        self._current = view
        self._current_key = key

        if self._active_nav and self._active_nav in self._nav_buttons:
            self._nav_buttons[self._active_nav].set_active(False)
        if key in self._nav_buttons:
            self._nav_buttons[key].set_active(True)
        self._active_nav = key

        titles = {"packages": "Установленные пакеты", "search": "Поиск на PyPI",
                  "updates": "Обновления", "sets": "Наборы библиотек", 
                  "python": "Версии Python", "settings": "Настройки", "logs": "Логи операций"}
        self.title_label.configure(text=titles.get(key, key.title()))

        if key == "python" and not self._python_loaded:
            self._python_loaded = True
            self.after(50, self._refresh_python_versions)

    # ════════════════ ЧАСЫ ════════════════
    def _tick_clock(self):
        now = time.strftime("%H:%M:%S")
        if now != self._last_clock:
            self._last_clock = now
            self.status_time.configure(text=f"  {now}  ")
        self._after_ids["clock"] = self.after(1000, self._tick_clock)


if __name__ == "__main__":
    app = App()
    app.mainloop()