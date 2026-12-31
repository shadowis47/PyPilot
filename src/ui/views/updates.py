"""Экран «Обновления»: проверка новых версий пакетов и обновление."""

import threading

import customtkinter as ctk
from tkinter import ttk

from ...config import C
from ...utils.pip_manager import find_updates
from ...utils.storage import save_cache


class UpdatesView:
    """Контроллер экрана «Обновления»."""

    def __init__(self, app):
        self.app = app
        self._check_gen = 0
        self.tree_frame = None
        self.tree = None
        self.scrollbar = None
        self.empty_label = None
        self.count_label = None

    # ─────────── ПОСТРОЕНИЕ ЭКРАНА ───────────
    def build(self) -> ctk.CTkFrame:
        app = self.app
        view = ctk.CTkFrame(app.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        left_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_box.grid(row=0, column=0, sticky="w")

        btn_check = ctk.CTkButton(left_box, text="🔄 Проверить", width=120, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self.check_updates)
        btn_check.pack(side="left", padx=(0, 8))

        btn_update_all = ctk.CTkButton(left_box, text="Обновить всё", width=120, height=36, corner_radius=4, fg_color=C.ACCENT, hover_color=C.ACCENT_H, font=("Segoe UI", 13, "bold"), command=self.update_all)
        btn_update_all.pack(side="left", padx=(0, 8))

        self.count_label = ctk.CTkLabel(left_box, text="", font=("Segoe UI", 13), text_color=C.MUTED)
        self.count_label.pack(side="left", padx=8)

        right_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_box.grid(row=0, column=1, sticky="e")

        btn_update_sel = ctk.CTkButton(right_box, text="Обновить выбранные", width=160, height=36, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 13), command=self.update_selected)
        btn_update_sel.pack(side="left")

        self.tree_frame = ctk.CTkFrame(view, fg_color=C.CARD, corner_radius=6, border_width=1, border_color=C.BORDER)
        self.tree_frame.pack(fill="both", expand=True, padx=24, pady=8)

        self.tree = ttk.Treeview(self.tree_frame, columns=("name", "current", "latest"), show="headings", selectmode="extended")
        self.tree.heading("name", text="  Пакет")
        self.tree.heading("current", text="Текущая версия")
        self.tree.heading("latest", text="Новая версия")

        self.tree.column("name", width=300, anchor="w")
        self.tree.column("current", width=150, anchor="w")
        self.tree.column("latest", width=150, anchor="w")

        self.scrollbar = ctk.CTkScrollbar(self.tree_frame, command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.scrollbar.set)

        self.empty_label = ctk.CTkLabel(self.tree_frame, text="", font=("Segoe UI", 16, "bold"), text_color=C.SUCCESS)

        self.apply_cached_updates()
        return view

    # ─────────── ОТОБРАЖЕНИЕ КЭША / СПИСКА ───────────
    def apply_cached_updates(self):
        app = self.app
        if app._updates_cache is None:
            return
        try:
            if not app._updates_cache:
                self.show_no_updates_ui()
            else:
                self.populate_tree(app._updates_cache)
        except Exception:
            app._updates_cache = None
            self.show_no_updates_ui()

    def show_no_updates_ui(self):
        self.tree.pack_forget()
        self.scrollbar.pack_forget()
        self.empty_label.configure(text="🎉 Все пакеты обновлены!\nОбновлений не найдено.")
        self.empty_label.pack(expand=True)
        self.count_label.configure(text="Доступно: 0")

    def populate_tree(self, updates):
        valid_updates = []
        for item in updates:
            if isinstance(item, (list, tuple)) and len(item) == 3:
                valid_updates.append(item)

        if not valid_updates:
            self.show_no_updates_ui()
            return

        self.empty_label.pack_forget()
        if not self.tree.winfo_ismapped():
            self.tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
            self.scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)

        for item in self.tree.get_children():
            self.tree.delete(item)
        for name, curr, latest in valid_updates:
            self.tree.insert("", "end", values=(name, curr, latest))

        self.count_label.configure(text=f"Доступно: {len(valid_updates)}")

    # ─────────── ПРОВЕРКА ОБНОВЛЕНИЙ ───────────
    def check_updates(self):
        app = self.app
        self._check_gen += 1
        gen = self._check_gen
        app._updates_cache = None

        self.empty_label.pack_forget()
        for item in self.tree.get_children():
            self.tree.delete(item)
        if not self.tree.winfo_ismapped():
            self.tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
            self.scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=10)

        self.count_label.configure(text="Проверка…")
        app._start_task("Проверка версий пакетов...", determinate=False)

        def task():
            def on_result(name, curr_ver, latest):
                res = (name, curr_ver, latest)
                app.after(0, lambda r=res: self.realtime_add_update(r, gen))

            updates = find_updates(
                app._installed_packages,
                on_result=on_result,
                is_cancelled=lambda: gen != self._check_gen,
            )

            if gen != self._check_gen:
                return

            app._updates_cache = updates
            save_cache(updates)
            app.after(0, lambda: self.finish_updates_check(updates, gen))

        threading.Thread(target=task, daemon=True).start()

    def realtime_add_update(self, res, gen=None):
        if gen is not None and gen != self._check_gen:
            return
        if self.tree.winfo_exists() and self.tree.winfo_ismapped():
            self.tree.insert("", "end", values=res)

    def finish_updates_check(self, updates, gen=None):
        app = self.app
        if gen is not None and gen != self._check_gen:
            return
        self.populate_tree(updates)
        if not updates:
            app._finish_task("Обновлений не найдено (все пакеты обновлены)", C.SUCCESS)
        else:
            app._finish_task(f"Найдено обновлений: {len(updates)}", C.SUCCESS)

    # ─────────── ОБНОВЛЕНИЕ ПАКЕТОВ ───────────
    def update_selected(self):
        app = self.app
        selected = self.tree.selection()
        if not selected:
            app._set_status("Ничего не выбрано", C.WARN)
            return
        packages = [self.tree.item(item)['values'][0] for item in selected]
        app._run_pip(["install", "--upgrade"] + packages, f"Обновление {len(packages)} пакетов", on_success=lambda: app._refresh_packages(then=self.check_updates))

    def update_all(self):
        app = self.app
        if not app._updates_cache:
            app._set_status("Нет доступных обновлений для установки", C.WARN)
            return
        packages = [pkg[0] for pkg in app._updates_cache]
        app._run_pip(["install", "--upgrade"] + packages, f"Обновление {len(packages)} пакетов", on_success=lambda: app._refresh_packages(then=self.check_updates))
