"""Кастомные виджеты PyPilot."""

import customtkinter as ctk

from ..config import C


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
