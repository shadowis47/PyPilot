"""Главное окно PyPilot: жизненный цикл, навигация, статус-бар и запуск pip."""

import subprocess
import sys
import threading
import time
from datetime import datetime

import customtkinter as ctk
from tkinter import ttk

from ..config import APP_NAME, C, PIP_ENV
from ..utils.pip_manager import find_updates, get_installed_packages, get_pip_command
from ..utils.storage import load_cache, load_custom_sets, load_info_content, save_cache
from .components import SidebarButton
from .splash import SplashScreen
from .views import (
    LogsView,
    PackagesView,
    PythonView,
    SearchView,
    SetsView,
    SettingsView,
    UpdatesView,
    fix_dependencies,
)

# Настройка глобальной темы
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

VIEW_CLASSES = {
    "packages": PackagesView,
    "search": SearchView,
    "updates": UpdatesView,
    "sets": SetsView,
    "python": PythonView,
    "settings": SettingsView,
    "logs": LogsView,
}


# ═══════════════════════ ГЛАВНОЕ ПРИЛОЖЕНИЕ ═══════════════════════
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1280x800")
        self.configure(fg_color=C.BG)
        self.withdraw()

        self._views: dict[str, ctk.CTkFrame] = {}
        self._view_ctrls: dict[str, object] = {}
        self._current: ctk.CTkFrame | None = None
        self._current_key: str | None = None
        self._active_nav: str | None = None
        self._after_ids: dict[str, str] = {}
        self._last_clock: str = ""
        self._installed_packages = []

        self._is_scanning_pkgs = False
        self._is_pip_running = False
        self._python_loaded = False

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
            self._view_ctrls.pop("settings", None)
            if self._current_key == "settings":
                self._current_key = None
                self.show_view("settings")

    # ════════════════ ЛОГИ И PIP ════════════════
    def _add_log(self, text):
        logs_view = self._view_ctrls.get("logs")
        if logs_view is not None:
            logs_view.append_log(text)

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
                    get_pip_command() + cmd,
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
                self.after(0, lambda e=ex: self._add_log(f"\n[ОШИБКА] {e}\n"))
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
        updates = find_updates(
            self._installed_packages,
            progress_callback=progress_callback,
            is_cancelled=cancel_flag,
        )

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
        view_cls = VIEW_CLASSES.get(key)
        if view_cls is None:
            return ctk.CTkFrame(self.content)
        ctrl = view_cls(self)
        frame = ctrl.build()
        self._view_ctrls[key] = ctrl
        return frame

    # ════════════════ ДЕЛЕГАТЫ ПРЕДСТАВЛЕНИЙ ════════════════
    def _render_packages_list(self):
        ctrl = self._view_ctrls.get("packages")
        if ctrl is not None:
            ctrl.render_list()

    def _refresh_sets_view(self):
        ctrl = self._view_ctrls.get("sets")
        if ctrl is not None:
            ctrl.refresh_if_built()

    def _refresh_python_versions(self):
        ctrl = self._view_ctrls.get("python")
        if ctrl is not None:
            ctrl.refresh_versions()

    def _fix_dependencies(self):
        fix_dependencies(self)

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
