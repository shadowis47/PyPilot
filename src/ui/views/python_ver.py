"""Экран «Версии Python»: просмотр, установка и удаление версий через py launcher."""

import subprocess
import sys
import threading

import customtkinter as ctk
from tkinter import ttk, messagebox

from ...config import APP_NAME, C, PIP_ENV


class PythonView:
    """Контроллер экрана «Версии Python»."""

    def __init__(self, app):
        self.app = app
        self.version_entry = None
        self.tree = None

    # ─────────── ПОСТРОЕНИЕ ЭКРАНА ───────────
    def build(self) -> ctk.CTkFrame:
        app = self.app
        view = ctk.CTkFrame(app.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        left_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_box.grid(row=0, column=0, sticky="w")

        btn_uninstall = ctk.CTkButton(left_box, text="Удалить выбранную", width=140, height=36, corner_radius=4, fg_color="transparent", hover_color=C.DANGER_H, text_color=C.DANGER, border_width=1, border_color=C.DANGER, font=("Segoe UI", 13), command=self.uninstall_python)
        btn_uninstall.pack(side="left", padx=(0, 8))

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        self.version_entry = ctk.CTkEntry(right_box, placeholder_text="Версия (напр. 3.12)", width=150, height=36, corner_radius=4, fg_color=C.CARD, border_color=C.BORDER, text_color=C.TEXT)
        self.version_entry.pack(side="left", padx=(0, 8))

        btn_install = ctk.CTkButton(right_box, text="Установить", width=100, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self.install_version)
        btn_install.pack(side="left")

        tree_frame = ctk.CTkFrame(view, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        tree_frame.pack(fill="both", expand=True, padx=24, pady=8)

        self.tree = ttk.Treeview(tree_frame, columns=("status", "version", "path"), show="headings", selectmode="browse")
        self.tree.heading("status", text="  Статус")
        self.tree.heading("version", text="Версия")
        self.tree.heading("path", text="Путь / Тег")

        self.tree.column("status", width=150, anchor="w")
        self.tree.column("version", width=120, anchor="w")
        self.tree.column("path", width=450, anchor="w")

        scrollbar = ctk.CTkScrollbar(tree_frame, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)

        return view

    # ─────────── СПИСОК ВЕРСИЙ ───────────
    def refresh_versions(self):
        app = self.app

        def task():
            app.after(0, lambda: app._start_task("Сканируем версии Python...", determinate=False))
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

            app.after(0, lambda: self.populate_tree(versions))
            app.after(0, lambda: app._finish_task("Готово", C.SUCCESS))

        threading.Thread(target=task, daemon=True).start()

    def populate_tree(self, versions):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for status, ver, path in versions:
            self.tree.insert("", "end", values=(status, ver, path))

    # ─────────── УСТАНОВКА / УДАЛЕНИЕ ───────────
    def install_version(self):
        app = self.app
        version = self.version_entry.get().strip()
        if not version:
            app._set_status("Укажите версию (например, 3.12)", C.WARN)
            return

        def task():
            app.after(0, lambda: app._start_task(f"Установка Python {version}...", determinate=False))
            try:
                subprocess.check_call(["py", "install", version], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                app.after(0, lambda: app._finish_task(f"Python {version} установлен", C.SUCCESS))
                app.after(0, self.refresh_versions)
            except Exception as ex:
                err_msg = str(ex)
                app.after(0, lambda msg=err_msg: app._finish_task(f"Ошибка установки: {msg}", C.DANGER))

        threading.Thread(target=task, daemon=True).start()

    def uninstall_python(self):
        app = self.app
        selected = self.tree.selection()
        if not selected:
            app._set_status("Версия не выбрана", C.WARN)
            return

        item = self.tree.item(selected[0])
        status = item['values'][0]
        version = item['values'][1]

        if "Системный" in status:
            messagebox.showwarning("Защита системы", f"Нельзя удалить системный Python {version}.\n\nЭто версия, в которой прямо сейчас работает {APP_NAME}.")
            return

        if not messagebox.askyesno("Подтверждение", f"Удалить Python {version}?\n\nЭто может сломать другие программы, использующие эту версию."):
            return

        def task():
            app.after(0, lambda: app._start_task(f"Удаление Python {version}...", determinate=False))
            try:
                subprocess.check_call(["py", "uninstall", "-y", version], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                app.after(0, lambda: app._finish_task(f"Python {version} удалён", C.SUCCESS))
                app.after(0, self.refresh_versions)
            except Exception as ex:
                err_msg = str(ex)
                app.after(0, lambda msg=err_msg: app._finish_task(f"Ошибка удаления: {msg}", C.DANGER))

        threading.Thread(target=task, daemon=True).start()
