"""Экран «Наборы»: готовые и пользовательские наборы библиотек."""

import customtkinter as ctk
from tkinter import messagebox

from ...config import BUILTIN_SETS, C
from ...utils.storage import save_custom_sets


class SetsView:
    """Контроллер экрана «Наборы библиотек»."""

    def __init__(self, app):
        self.app = app
        self.scroll = None

    # ─────────── ПОСТРОЕНИЕ ЭКРАНА ───────────
    def build(self) -> ctk.CTkFrame:
        app = self.app
        view = ctk.CTkFrame(app.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))

        ctk.CTkButton(toolbar, text="➕ Добавить свой набор", width=180, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self.add_custom_set).pack(side="left")

        self.scroll = ctk.CTkScrollableFrame(view, fg_color="transparent", scrollbar_button_color=C.BORDER, scrollbar_button_hover_color=C.BORDER_HI)
        self.scroll.pack(fill="both", expand=True, padx=24, pady=8)

        self.populate_cards()
        return view

    # ─────────── КАРТОЧКИ НАБОРОВ ───────────
    def populate_cards(self):
        app = self.app
        for w in self.scroll.winfo_children():
            w.destroy()

        ctk.CTkLabel(self.scroll, text="Готовые наборы библиотек", font=("Segoe UI", 18, "bold"), text_color=C.TEXT).pack(anchor="w", pady=(0, 16))

        installed_names = [p['name'].lower() for p in app._installed_packages]

        def render_card(title, desc, pkgs, is_custom=False):
            installed_count = sum(1 for p in pkgs if p.lower() in installed_names)
            total_count = len(pkgs)

            card = ctk.CTkFrame(self.scroll, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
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
                ctk.CTkButton(btn_frame, text="🗑", width=32, height=32, corner_radius=4, fg_color="transparent", hover_color=C.DANGER_H, text_color=C.DANGER, font=("Segoe UI", 14), command=lambda t=title: self.delete_custom_set(t)).pack(side="left", padx=(0, 8))

            if installed_count == total_count:
                ctk.CTkButton(btn_frame, text="✔ Установлено", width=120, height=32, corner_radius=4, fg_color="transparent", text_color=C.SUCCESS, border_width=1, border_color=C.SUCCESS, font=("Segoe UI", 12, "bold"), state="disabled").pack(side="left")
            elif installed_count > 0:
                ctk.CTkButton(btn_frame, text="Доустановить", width=120, height=32, corner_radius=4, fg_color=C.WARN, hover_color="#d97706", text_color=C.BG, font=("Segoe UI", 12, "bold"), command=lambda p=pkgs, t=title: self.install_set(t, p)).pack(side="left")
            else:
                ctk.CTkButton(btn_frame, text="Установить", width=120, height=32, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 12, "bold"), command=lambda p=pkgs, t=title: self.install_set(t, p)).pack(side="left")

        for title, desc, pkgs in BUILTIN_SETS:
            render_card(title, desc, pkgs)

        if app._custom_sets:
            ctk.CTkLabel(self.scroll, text="Ваши наборы", font=("Segoe UI", 18, "bold"), text_color=C.TEXT).pack(anchor="w", pady=(16, 10))
            for title, pkgs in app._custom_sets.items():
                render_card(title, ", ".join(pkgs), pkgs, is_custom=True)

    # ─────────── СВОИ НАБОРЫ ───────────
    def add_custom_set(self):
        app = self.app
        win = ctk.CTkToplevel(app)
        win.title("Новый набор")
        win.geometry("400x280")
        win.configure(fg_color=C.BG)
        win.attributes("-topmost", True)
        win.transient(app)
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
            app._custom_sets[name] = pkgs
            save_custom_sets(app._custom_sets)
            self.populate_cards()
            win.destroy()

        ctk.CTkButton(win, text="Сохранить", width=360, height=36, fg_color=C.ACCENT, hover_color=C.ACCENT_H, command=save).pack(pady=20)

    def delete_custom_set(self, title):
        app = self.app
        if messagebox.askyesno("Удаление", f"Удалить набор «{title}»?"):
            if title in app._custom_sets:
                del app._custom_sets[title]
                save_custom_sets(app._custom_sets)
                self.populate_cards()

    def install_set(self, title, pkgs):
        app = self.app
        app._run_pip(["install"] + pkgs, f"Установка набора '{title}'", on_success=app._refresh_packages)

    # ─────────── ОБНОВЛЕНИЕ ПОСЛЕ СКАНА ПАКЕТОВ ───────────
    def refresh_if_built(self):
        if self.scroll is not None and self.scroll.winfo_exists():
            self.populate_cards()
