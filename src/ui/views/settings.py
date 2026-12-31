"""Экран «Настройки»: версия pip, очистка кэша, проверка и авто-исправление зависимостей."""

import re
import subprocess
import threading
from datetime import datetime

import customtkinter as ctk

from ...config import C, PIP_ENV
from ...utils.pip_manager import get_pip_command


class SettingsView:
    """Контроллер экрана «Настройки»."""

    def __init__(self, app):
        self.app = app
        self.pip_version_label = None

    # ─────────── ПОСТРОЕНИЕ ЭКРАНА ───────────
    def build(self) -> ctk.CTkFrame:
        app = self.app
        view = ctk.CTkFrame(app.content, fg_color="transparent")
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

        btn_purge = ctk.CTkButton(btn_frame, text="Очистить кэш Pip", width=140, height=36, corner_radius=4, fg_color="transparent", hover_color=C.HOVER, border_width=1, border_color=C.BORDER, text_color=C.DANGER, font=("Segoe UI", 13), command=self.purge_cache)
        btn_purge.pack(side="left", padx=(0, 8))

        if app._master_mode:
            btn_check = ctk.CTkButton(btn_frame, text="Проверить зависимости", width=160, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self.pip_check)
            btn_check.pack(side="left", padx=(0, 8))

            btn_fix = ctk.CTkButton(btn_frame, text="🔧 Исправить зависимости", width=170, height=36, corner_radius=4, fg_color=C.SUCCESS, hover_color="#16a34a", font=("Segoe UI", 13, "bold"), command=app._fix_dependencies)
            btn_fix.pack(side="left")

        def load_pip_version():
            try:
                out = subprocess.check_output(get_pip_command() + ["--version"], text=True, encoding="utf-8", errors="replace", env=PIP_ENV)
                ver = out.split(" ")[1]
                app.after(0, lambda: self.pip_version_label.configure(text=ver))
            except Exception:
                app.after(0, lambda: self.pip_version_label.configure(text="Неизвестно"))
        threading.Thread(target=load_pip_version, daemon=True).start()

        return view

    # ─────────── ДЕЙСТВИЯ ───────────
    def purge_cache(self):
        self.app._run_pip(["cache", "purge"], "Очистка кэша Pip")

    def pip_check(self):
        app = self.app
        app.show_view("logs")
        app._add_log(f"\n[{datetime.now().strftime('%H:%M:%S')}] $ pip check\n")

        def worker():
            app.after(0, lambda: app._start_task("Проверка зависимостей...", determinate=False))
            try:
                process = subprocess.run(
                    get_pip_command() + ["check"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", env=PIP_ENV
                )
                out = process.stdout
                app.after(0, lambda: app._add_log(out + "\n"))

                if process.returncode == 0:
                    app.after(0, lambda: app._finish_task("Зависимости в порядке", C.SUCCESS))
                else:
                    app.after(0, lambda: app._finish_task("Найдены конфликты", C.WARN))
            except Exception as ex:
                app.after(0, lambda e=ex: app._add_log(f"[ОШИБКА] {e}\n"))
                app.after(0, lambda: app._finish_task("Ошибка проверки", C.DANGER))

        threading.Thread(target=worker, daemon=True).start()


# ─────────── АВТО-ИСПРАВЛЕНИЕ ЗАВИСИМОСТЕЙ ───────────
def fix_dependencies(app):
    """Анализирует вывод `pip check` и пытается обновить/установить конфликтующие пакеты."""
    if app._is_pip_running:
        app._set_status("Дождитесь завершения текущей операции", C.WARN)
        return

    app.show_view("logs")
    app._add_log(f"\n[{datetime.now().strftime('%H:%M:%S')}] $ pip check (авто-исправление)\n")

    def worker():
        app.after(0, lambda: app._start_task("Анализ конфликтов зависимостей...", determinate=False))
        try:
            process = subprocess.run(
                get_pip_command() + ["check"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", env=PIP_ENV
            )
            out = process.stdout

            if "No broken requirements found." in out or not out.strip():
                app.after(0, lambda: app._add_log("Конфликтов не обнаружено. Всё отлично!\n"))
                app.after(0, lambda: app._finish_task("Зависимости в порядке", C.SUCCESS))
                return

            app.after(0, lambda: app._add_log(out + "\n"))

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
                app.after(0, lambda: app._add_log("Не удалось автоматически распознать имена конфликтующих пакетов.\n"))
                app.after(0, lambda: app._finish_task("Не удалось исправить", C.WARN))
                return

            pkgs_str = " ".join(missing_pkgs)
            app.after(0, lambda: app._add_log(f"Обнаружены конфликты. Попытка установки/обновления: {pkgs_str}\n"))

            process = subprocess.Popen(
                get_pip_command() + ["install", "--upgrade"] + list(missing_pkgs),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, encoding='utf-8', errors='replace', env=PIP_ENV
            )

            for line in process.stdout:
                app.after(0, lambda l=line: app._add_log(l))

            process.wait()
            if process.returncode == 0:
                app.after(0, lambda: app._finish_task("Зависимости исправлены", C.SUCCESS))
                app.after(0, app._refresh_packages)
            else:
                app.after(0, lambda: app._finish_task("Ошибка при исправлении зависимостей", C.DANGER))

        except Exception as ex:
            app.after(0, lambda e=ex: app._add_log(f"[ОШИБКА] {e}\n"))
            app.after(0, lambda: app._finish_task("Ошибка анализа", C.DANGER))

    threading.Thread(target=worker, daemon=True).start()
