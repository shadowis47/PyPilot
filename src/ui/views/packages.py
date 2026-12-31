"""Экран «Установленные пакеты»: список, детали, удаление, импорт/экспорт requirements."""

import os
import subprocess
import threading

import customtkinter as ctk
from tkinter import ttk, messagebox, filedialog

from ...config import C, PIP_ENV
from ...utils.pip_manager import get_pip_command


class PackagesView:
    """Контроллер экрана «Установленные пакеты»."""

    def __init__(self, app):
        self.app = app
        self.tree = None
        self.filter_entry = None

    # ─────────── ПОСТРОЕНИЕ ЭКРАНА ───────────
    def build(self) -> ctk.CTkFrame:
        app = self.app
        view = ctk.CTkFrame(app.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        left_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_box.grid(row=0, column=0, sticky="w")

        btn_uninstall = ctk.CTkButton(left_box, text="Удалить выбранные", width=140, height=36, corner_radius=4, fg_color="transparent", hover_color=C.DANGER_H, text_color=C.DANGER, border_width=1, border_color=C.DANGER, font=("Segoe UI", 13), command=self.uninstall_selected)
        btn_uninstall.pack(side="left", padx=(0, 8))

        btn_export = ctk.CTkButton(left_box, text="Экспорт", width=90, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self.export_requirements)
        btn_export.pack(side="left", padx=(0, 8))

        btn_import = ctk.CTkButton(left_box, text="Импорт", width=90, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self.import_requirements)
        btn_import.pack(side="left")

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        btn_refresh = ctk.CTkButton(right_box, text="🔄 Обновить", width=100, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=app._refresh_packages)
        btn_refresh.pack(side="right", padx=(8, 0))

        self.filter_entry = ctk.CTkEntry(right_box, placeholder_text="Фильтр по имени...", width=240, height=36, corner_radius=4, fg_color=C.CARD, border_color=C.BORDER, text_color=C.TEXT)
        self.filter_entry.pack(side="right")
        self.filter_entry.bind("<KeyRelease>", lambda e: self.render_list())

        tree_frame = ctk.CTkFrame(view, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        tree_frame.pack(fill="both", expand=True, padx=24, pady=8)

        self.tree = ttk.Treeview(tree_frame, columns=("name", "version"), show="headings", selectmode="extended")
        self.tree.heading("name", text="  Пакет")
        self.tree.heading("version", text="Версия")
        self.tree.column("name", width=400, anchor="w")
        self.tree.column("version", width=120, anchor="w")
        self.tree.bind("<Double-1>", self.show_details)

        scrollbar = ctk.CTkScrollbar(tree_frame, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)

        self.render_list()
        return view

    # ─────────── СПИСОК ПАКЕТОВ ───────────
    def render_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        query = self.filter_entry.get().lower() if self.filter_entry is not None else ""
        filtered = [p for p in self.app._installed_packages if query in p['name'].lower()]

        for pkg in filtered:
            self.tree.insert("", "end", values=(pkg['name'], f"v{pkg['version']}"))

    # ─────────── ДЕТАЛИ ПАКЕТА ───────────
    def show_details(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        pkg_name = self.tree.item(selected[0])['values'][0]
        app = self.app

        def worker():
            try:
                out = subprocess.check_output(
                    get_pip_command() + ["show", pkg_name],
                    text=True, stderr=subprocess.STDOUT,
                    encoding='utf-8', errors='replace', env=PIP_ENV
                )
                app.after(0, lambda: self.open_details_window(pkg_name, out))
            except Exception as ex:
                app.after(0, lambda e=ex: messagebox.showerror("Ошибка", f"Не удалось получить информацию: {e}"))

        threading.Thread(target=worker, daemon=True).start()

    def open_details_window(self, pkg_name, text):
        app = self.app
        win = ctk.CTkToplevel(app)
        win.title(f"Детали: {pkg_name}")
        win.geometry("600x450")
        win.configure(fg_color=C.BG)
        win.attributes("-topmost", True)
        win.transient(app)

        box = ctk.CTkTextbox(win, fg_color=C.CARD, text_color=C.TEXT, font=("Consolas", 12), border_width=1, border_color=C.BORDER)
        box.pack(fill="both", expand=True, padx=16, pady=16)
        box.insert("0.0", text)
        box.configure(state="disabled")

    # ─────────── УДАЛЕНИЕ ───────────
    def uninstall_selected(self):
        app = self.app
        selected = self.tree.selection()
        if not selected:
            app._set_status("Пакеты не выбраны", C.WARN)
            return

        pkg_names = [self.tree.item(item)['values'][0] for item in selected]

        if not messagebox.askyesno("Подтверждение", f"Удалить {len(pkg_names)} пакетов?\n\n" + ", ".join(pkg_names)):
            return

        cmd = ["uninstall", "-y"] + pkg_names
        app._run_pip(cmd, f"Удаление {len(pkg_names)} пакетов", on_success=app._refresh_packages)

    # ─────────── REQUIREMENTS ───────────
    def export_requirements(self):
        app = self.app
        path = filedialog.asksaveasfilename(
            title="Экспорт requirements.txt",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return

        try:
            with open(path, "w", encoding="utf-8") as f:
                for pkg in app._installed_packages:
                    f.write(f"{pkg['name']}=={pkg['version']}\n")
            app._set_status(f"Экспортировано в {os.path.basename(path)}", C.SUCCESS)
        except Exception as ex:
            app._set_status(f"Ошибка экспорта: {ex}", C.DANGER)

    def import_requirements(self):
        app = self.app
        path = filedialog.askopenfilename(
            title="Импорт requirements.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return

        app._run_pip(["install", "-r", path], "Импорт requirements.txt", on_success=app._refresh_packages)
