import tkinter as tk
from tkinter import ttk
import time
import winsound
import ctypes

# ── Color theme ──────────────────────────────────────────────
BG      = "#1e1e2e"
FG      = "#cdd6f4"
SURFACE = "#313244"
ACCENT  = "#45475a"
WORK_COLOR  = "#f38ba8"   # red-pink for work phase
BREAK_COLOR = "#a6e3a1"   # green for break phase


class TimerDisplay(tk.Frame):
    """Large countdown label + phase indicator."""

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.phase_label = tk.Label(
            self, text="准备开始", font=("Microsoft YaHei", 14),
            bg=BG, fg=FG)
        self.phase_label.pack(pady=(10, 0))

        self.time_label = tk.Label(
            self, text="25:00", font=("Consolas", 72, "bold"),
            bg=BG, fg=FG)
        self.time_label.pack(pady=(0, 10))

    def set_time(self, mm_ss: str):
        self.time_label.config(text=mm_ss)

    def set_phase(self, phase: str):
        if phase == "work":
            self.phase_label.config(text="工作中", fg=WORK_COLOR)
            self.time_label.config(fg=WORK_COLOR)
        elif phase == "break":
            self.phase_label.config(text="休息中", fg=BREAK_COLOR)
            self.time_label.config(fg=BREAK_COLOR)
        else:
            self.phase_label.config(text="准备开始", fg=FG)
            self.time_label.config(fg=FG)


class ConfigPanel(tk.Frame):
    """Work/break duration inputs + always-on-top toggle."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app

        inner = tk.Frame(self, bg=BG)
        inner.pack(pady=5)

        tk.Label(inner, text="工作时长:", bg=BG, fg=FG,
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self.work_var = tk.StringVar(value="25")
        self.work_entry = tk.Entry(
            inner, textvariable=self.work_var, width=4,
            bg=SURFACE, fg=FG, insertbackground=FG,
            font=("Consolas", 10), justify="center",
            relief="flat", borderwidth=0)
        self.work_entry.pack(side=tk.LEFT, padx=(2, 12))

        tk.Label(inner, text="分钟", bg=BG, fg=FG,
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        tk.Label(inner, text=" ", bg=BG).pack(side=tk.LEFT)  # spacer

        tk.Label(inner, text="休息时长:", bg=BG, fg=FG,
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self.break_var = tk.StringVar(value="5")
        self.break_entry = tk.Entry(
            inner, textvariable=self.break_var, width=4,
            bg=SURFACE, fg=FG, insertbackground=FG,
            font=("Consolas", 10), justify="center",
            relief="flat", borderwidth=0)
        self.break_entry.pack(side=tk.LEFT, padx=(2, 12))

        tk.Label(inner, text="分钟", bg=BG, fg=FG,
                 font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)

        # always-on-top toggle
        topmost_inner = tk.Frame(self, bg=BG)
        topmost_inner.pack(pady=(0, 5))
        self.topmost_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            topmost_inner, text="窗口置顶", variable=self.topmost_var,
            bg=BG, fg=FG, selectcolor=SURFACE,
            font=("Microsoft YaHei", 9),
            activebackground=BG, activeforeground=FG,
            command=self._toggle_topmost,
        ).pack()

    def _toggle_topmost(self):
        self.app.attributes("-topmost", self.topmost_var.get())

    def get_work_secs(self) -> int:
        return self._parse_minutes(self.work_var.get(), 25)

    def get_break_secs(self) -> int:
        return self._parse_minutes(self.break_var.get(), 5)

    def _parse_minutes(self, text: str, default: int) -> int:
        try:
            v = int(text)
            return max(1, min(120, v)) * 60
        except ValueError:
            return default * 60


class PomodoroApp(tk.Tk):
    """Main Pomodoro timer application."""

    def __init__(self):
        super().__init__()
        self.title("番茄钟")
        self.geometry("380x420")
        self.minsize(320, 350)
        self.configure(bg=BG)

        # ── State ─────────────────────────────────────────
        self.work_secs = 25 * 60
        self.break_secs = 5 * 60
        self.remaining = self.work_secs
        self.phase = "idle"        # "idle" | "work" | "break"
        self.running = False
        self.session_count = 0
        self._after_id = None
        self._last_tick = 0.0

        # ── Dark ttk style ───────────────────────────────
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("Dark.TButton",
            background=SURFACE, foreground=FG,
            borderwidth=1, focusthickness=0,
            font=("Microsoft YaHei", 11))
        self.style.map("Dark.TButton",
            background=[("active", ACCENT), ("pressed", SURFACE)])

        # ── Build UI ─────────────────────────────────────
        self.display = TimerDisplay(self)
        self.display.pack(pady=(20, 5))

        self.counter_label = tk.Label(
            self, text="已完成: 0 个番茄", bg=BG, fg=FG,
            font=("Microsoft YaHei", 11))
        self.counter_label.pack(pady=(0, 10))

        btn_frame = tk.Frame(self, bg=BG)
        btn_frame.pack(pady=5)
        self._make_buttons(btn_frame)

        self.config = ConfigPanel(self, self)
        self.config.pack(pady=(10, 10))

    # ── Buttons ──────────────────────────────────────────

    def _make_buttons(self, parent):
        ttk.Button(parent, text="开始", style="Dark.TButton",
                   command=self.start).pack(side=tk.LEFT, padx=4)
        ttk.Button(parent, text="暂停", style="Dark.TButton",
                   command=self.pause).pack(side=tk.LEFT, padx=4)
        ttk.Button(parent, text="重置", style="Dark.TButton",
                   command=self.reset).pack(side=tk.LEFT, padx=4)
        ttk.Button(parent, text="跳过", style="Dark.TButton",
                   command=self.skip).pack(side=tk.LEFT, padx=4)

    # ── Timer state machine ──────────────────────────────

    def start(self):
        if self.running:
            return
        if self.phase == "idle":
            self.phase = "work"
            self._apply_config()
            self.remaining = self.work_secs
            self.display.set_phase("work")
        self.running = True
        self._last_tick = time.time()
        self._tick()

    def pause(self):
        self.running = False
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None

    def reset(self):
        self.pause()
        self._apply_config()
        self.phase = "idle"
        self.remaining = self.work_secs
        self.display.set_phase("idle")
        self.display.set_time(self._format_time(self.remaining))

    def skip(self):
        self.pause()
        self._phase_end()

    # ── Core tick loop ───────────────────────────────────

    def _tick(self):
        if not self.running:
            return
        now = time.time()
        elapsed = now - self._last_tick
        self._last_tick = now
        self.remaining = max(0, self.remaining - elapsed)
        self.display.set_time(self._format_time(self.remaining))

        if self.remaining <= 0:
            self._phase_end()
            return

        self._after_id = self.after(200, self._tick)

    def _phase_end(self):
        self.running = False
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None

        self._notify()

        if self.phase == "work":
            self.session_count += 1
            self.counter_label.config(
                text=f"已完成: {self.session_count} 个番茄")
            self.phase = "break"
            self.remaining = self.break_secs
            self.display.set_phase("break")
        elif self.phase == "break":
            self.phase = "work"
            self._apply_config()
            self.remaining = self.work_secs
            self.display.set_phase("work")

        self.display.set_time(self._format_time(self.remaining))
        # Auto-start next phase
        self.start()

    # ── Notification ─────────────────────────────────────

    def _notify(self):
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass

        if self.phase == "work":
            title = "工作阶段结束！"
            text = "休息一下吧。\n\n点击确定开始休息。"
        else:
            title = "休息时间结束！"
            text = "准备开始下一个番茄。\n\n点击确定开始工作。"

        try:
            ctypes.windll.user32.MessageBoxW(
                0, text, title, 0x40 | 0x1)  # MB_ICONINFORMATION | MB_OKCANCEL
        except Exception:
            pass

    # ── Helpers ──────────────────────────────────────────

    def _apply_config(self):
        self.work_secs = self.config.get_work_secs()
        self.break_secs = self.config.get_break_secs()

    @staticmethod
    def _format_time(seconds: float) -> str:
        total = int(seconds + 0.5)
        m, s = divmod(total, 60)
        return f"{m:02d}:{s:02d}"


if __name__ == "__main__":
    app = PomodoroApp()
    app.mainloop()
