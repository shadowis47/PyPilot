"""Экран «Поиск на PyPI»: поиск пакетов и установка в один клик."""

import threading

import customtkinter as ctk

from ...config import C
from ...utils.pip_manager import fetch_package_info, search_pypi_fallback


class SearchView:
    """Контроллер экрана «Поиск на PyPI»."""

    def __init__(self, app):
        self.app = app
        self.entry = None
        self.results_frame = None
        self._search_gen = 0

    # ─────────── ПОСТРОЕНИЕ ЭКРАНА ───────────
    def build(self) -> ctk.CTkFrame:
        app = self.app
        view = ctk.CTkFrame(app.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        self.entry = ctk.CTkEntry(right_box, placeholder_text="Имя пакета или ключевое слово...", width=300, height=36, corner_radius=4, fg_color=C.CARD, border_color=C.BORDER, text_color=C.TEXT)
        self.entry.pack(side="left", padx=(0, 8))
        self.entry.bind("<Return>", lambda e: self.search())

        btn_search = ctk.CTkButton(right_box, text="Найти", width=100, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self.search)
        btn_search.pack(side="left")

        self.results_frame = ctk.CTkScrollableFrame(view, fg_color="transparent", scrollbar_button_color=C.BORDER, scrollbar_button_hover_color=C.BORDER_HI)
        self.results_frame.pack(fill="both", expand=True, padx=24, pady=8)

        return view

    # ─────────── ПОИСК ───────────
    def search(self):
        app = self.app
        query = self.entry.get().strip()
        if not query:
            return

        self._search_gen += 1
        gen = self._search_gen

        for w in self.results_frame.winfo_children():
            w.destroy()

        ctk.CTkLabel(self.results_frame, text="Поиск...", font=("Segoe UI", 14), text_color=C.MUTED).pack(pady=20)

        def task():
            app.after(0, lambda: app._start_task("Поиск на PyPI...", determinate=False))

            info = fetch_package_info(query, timeout=5)
            if info is not None:
                name = info['name']
                ver = info['version']
                summary = info['summary']
                if gen == self._search_gen:
                    app.after(0, lambda: self.show_result(name, ver, summary))
                    app.after(0, lambda: app._finish_task("Найдено точное совпадение", C.SUCCESS))
                return

            matches = search_pypi_fallback(query, timeout=8)
            if matches:
                if gen == self._search_gen:
                    app.after(0, lambda m=matches: self.show_fallback(m))
                    app.after(0, lambda: app._finish_task(f"Найдено результатов: {len(matches)}", C.SUCCESS))
                return

            if gen == self._search_gen:
                app.after(0, lambda: self.show_error(query))
                app.after(0, lambda: app._finish_task("Ошибка поиска", C.DANGER))

        threading.Thread(target=task, daemon=True).start()

    # ─────────── РЕЗУЛЬТАТЫ ───────────
    def show_error(self, query):
        for w in self.results_frame.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.results_frame, text=f"Пакет «{query}» не найден", font=("Segoe UI", 14), text_color=C.DANGER).pack(pady=20)

    def show_result(self, name, version, summary):
        for w in self.results_frame.winfo_children():
            w.destroy()

        card = ctk.CTkFrame(self.results_frame, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        card.pack(fill="x", pady=8)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(16, 4))

        ctk.CTkLabel(top, text=name, font=("Segoe UI", 16, "bold"), text_color=C.TEXT).pack(side="left")
        ctk.CTkLabel(top, text=f"v{version}", font=("Segoe UI", 12), text_color=C.MUTED).pack(side="left", padx=10)

        ctk.CTkLabel(card, text=summary, font=("Segoe UI", 12), text_color=C.MUTED, wraplength=600, justify="left").pack(fill="x", padx=16, pady=(0, 16))

        btn_install = ctk.CTkButton(card, text="Установить", width=120, height=32, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 12, "bold"), command=lambda: self.install_package(name))
        btn_install.pack(anchor="w", padx=16, pady=(0, 16))

    def show_fallback(self, matches):
        for w in self.results_frame.winfo_children():
            w.destroy()

        ctk.CTkLabel(self.results_frame, text="Точного совпадения нет. Возможно, вы искали:", font=("Segoe UI", 14), text_color=C.WARN).pack(anchor="w", pady=(0, 10))

        for match in matches:
            card = ctk.CTkFrame(self.results_frame, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
            card.pack(fill="x", pady=4)

            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=12)

            ctk.CTkLabel(row, text=match, font=("Segoe UI", 14, "bold"), text_color=C.TEXT).pack(side="left")

            ctk.CTkButton(row, text="Установить", width=100, height=28, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 12, "bold"), command=lambda m=match: self.install_package(m)).pack(side="right")

    # ─────────── УСТАНОВКА ───────────
    def install_package(self, pkg_name):
        app = self.app
        app._run_pip(["install", pkg_name], f"Установка {pkg_name}", on_success=app._refresh_packages)
