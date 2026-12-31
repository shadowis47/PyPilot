"""Экран загрузки PyPilot с этапами предзагрузки и проверкой обновлений."""

import threading

import customtkinter as ctk

from ..config import APP_AUTHOR, APP_NAME, C

ASYNC_UPDATES = object()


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
