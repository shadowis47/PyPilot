"""Экран «Логи»: вывод операций pip в реальном времени."""

import customtkinter as ctk

from ...config import C


class LogsView:
    """Контроллер экрана «Логи операций»."""

    def __init__(self, app):
        self.app = app
        self.textbox = None

    # ─────────── ПОСТРОЕНИЕ ЭКРАНА ───────────
    def build(self) -> ctk.CTkFrame:
        app = self.app
        view = ctk.CTkFrame(app.content, fg_color="transparent")

        toolbar = ctk.CTkFrame(view, fg_color="transparent")
        toolbar.pack(fill="x", padx=24, pady=(16, 8))

        ctk.CTkButton(toolbar, text="🔧 Фикс", width=100, height=32, corner_radius=4, fg_color=C.SUCCESS, hover_color="#16a34a", font=("Segoe UI", 12, "bold"), command=app._fix_dependencies).pack(side="left", padx=(0, 8))
        ctk.CTkButton(toolbar, text="📋 Копировать", width=120, height=32, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 12), command=self.copy_logs).pack(side="left")

        ctk.CTkButton(toolbar, text="Очистить", width=100, height=32, corner_radius=4, fg_color=C.CARD, hover_color=C.HOVER, border_width=1, border_color=C.BORDER, font=("Segoe UI", 12), command=self.clear_logs).pack(side="right")

        self.textbox = ctk.CTkTextbox(view, fg_color=C.LOG_BG, text_color="#a6e3a1", font=("Consolas", 12), border_width=1, border_color=C.BORDER, wrap="word")
        self.textbox.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        self.textbox.insert("0.0", "Добро пожаловать в PyPilot!\nЗдесь будут отображаться все операции Pip в реальном времени.\n")
        self.textbox.configure(state="disabled")

        return view

    # ─────────── ВЫВОД / КОПИРОВАНИЕ / ОЧИСТКА ───────────
    def append_log(self, text):
        if self.textbox is not None and self.textbox.winfo_exists():
            self.textbox.configure(state="normal")
            self.textbox.insert("end", text)
            self.textbox.see("end")
            self.textbox.configure(state="disabled")

    def copy_logs(self):
        app = self.app
        text = self.textbox.get("1.0", "end-1c")
        if text.strip():
            app.clipboard_clear()
            app.clipboard_append(text)
            app._set_status("Логи скопированы в буфер обмена", C.SUCCESS)
        else:
            app._set_status("Нечего копировать", C.WARN)

    def clear_logs(self):
        self.textbox.configure(state="normal")
        self.textbox.delete("0.0", "end")
        self.textbox.configure(state="disabled")
