#!/usr/bin/env python3
"""
番茄钟 (Pomodoro Timer) — 一个简洁的番茄工作法计时器

功能:
  - 正向计时：从 0 开始计时，上限 3 小时
  - 倒计时：预设 15 分钟 / 30 分钟 / 1 小时，到点停止并提醒
"""

import tkinter as tk
from tkinter import ttk
import threading
import time
import subprocess
import platform

# ── 常量 ──────────────────────────────────────────────
FORWARD_MAX_SECONDS = 3 * 3600  # 正向计时上限：3 小时
COUNTDOWN_PRESETS = [
    ("15 分钟", 15 * 60),
    ("30 分钟", 30 * 60),
    ("1 小时", 60 * 60),
]

# 配色
COLOR_BG = "#1e1e2e"
COLOR_SURFACE = "#2a2a3c"
COLOR_PRIMARY = "#f38ba8"
COLOR_ACCENT = "#a6e3a1"
COLOR_TEXT = "#cdd6f4"
COLOR_SUBTEXT = "#9399b2"
COLOR_WARN = "#fab387"
COLOR_STOP = "#f38ba8"
COLOR_BUTTON_BG = "#45475a"
COLOR_BUTTON_ACTIVE = "#585b70"


class PomodoroApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("番茄钟 · Pomodoro")
        self.root.geometry("480x520")
        self.root.resizable(True, True)
        self.root.minsize(400, 460)
        self.root.configure(bg=COLOR_BG)

        # 状态变量
        self.mode = tk.StringVar(value="countdown")       # "countdown" | "forward"
        self.countdown_preset = tk.IntVar(value=15 * 60)  # 当前倒计时时长（秒）
        self.custom_minutes = tk.StringVar(value="25")     # 自定义分钟输入
        self.running = False
        self.paused = False
        self.elapsed = 0          # 已经过的秒数（正向计时）
        self.remaining = 15 * 60  # 剩余秒数（倒计时）
        self._timer_id = None     # after() 的 id
        self._flash_id = None
        self._flash_on = False

        # ── 构建 UI ──
        self._build_ui()

        # 关闭窗口时清理
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── UI 构建 ──────────────────────────────────────

    def _build_ui(self):
        """搭建全部界面组件"""

        # ─── 标题 ───
        title = tk.Label(
            self.root, text="🍅 番茄钟",
            font=("Helvetica", 28, "bold"),
            fg=COLOR_PRIMARY, bg=COLOR_BG,
        )
        title.pack(pady=(28, 6))

        subtitle = tk.Label(
            self.root, text="专注此刻，高效工作",
            font=("Helvetica", 13),
            fg=COLOR_SUBTEXT, bg=COLOR_BG,
        )
        subtitle.pack(pady=(0, 16))

        # ─── 模式切换 ───
        mode_frame = tk.Frame(self.root, bg=COLOR_SURFACE)
        mode_frame.pack(pady=(0, 12))

        self.btn_countdown = tk.Label(
            mode_frame, text="倒计时", padx=18, pady=6,
            font=("Helvetica", 13, "bold"), cursor="hand2",
            bg=COLOR_PRIMARY, fg=COLOR_BG,
        )
        self.btn_countdown.pack(side=tk.LEFT, padx=(4, 0))
        self.btn_countdown.bind("<Button-1>", lambda e: self._switch_mode("countdown"))

        self.btn_forward = tk.Label(
            mode_frame, text="正向计时", padx=18, pady=6,
            font=("Helvetica", 13), cursor="hand2",
            bg=COLOR_BUTTON_BG, fg=COLOR_TEXT,
        )
        self.btn_forward.pack(side=tk.LEFT, padx=(0, 4))
        self.btn_forward.bind("<Button-1>", lambda e: self._switch_mode("forward"))

        # ─── 时间显示器 ───
        self.time_label = tk.Label(
            self.root, text="15:00",
            font=("Helvetica Neue", 72, "bold"),
            fg=COLOR_TEXT, bg=COLOR_BG,
        )
        self.time_label.pack(pady=(10, 4))

        self.progress_bar = ttk.Progressbar(
            self.root, orient="horizontal", length=340, mode="determinate",
            style="custom.Horizontal.TProgressbar",
        )
        self.progress_bar.pack(pady=(0, 12))

        # ─── 倒计时预设按钮 ───
        self.preset_frame = tk.Frame(self.root, bg=COLOR_BG)
        self.preset_frame.pack(pady=(0, 10))

        for label, seconds in COUNTDOWN_PRESETS:
            btn = tk.Label(
                self.preset_frame, text=label, padx=14, pady=5,
                font=("Helvetica", 12), cursor="hand2",
                bg=COLOR_BUTTON_BG, fg=COLOR_TEXT,
                relief="flat", borderwidth=0,
            )
            btn.pack(side=tk.LEFT, padx=5)
            btn.bind("<Button-1>", lambda e, s=seconds: self._set_preset(s))
            # hover 效果
            btn.bind("<Enter>", lambda e, w=btn: w.configure(bg=COLOR_BUTTON_ACTIVE))
            btn.bind("<Leave>", lambda e, w=btn: w.configure(bg=COLOR_BUTTON_BG))

            # 保存引用以便更新高亮
            if not hasattr(self, "_preset_widgets"):
                self._preset_widgets = []
            self._preset_widgets.append((btn, seconds))

        # ─── 自定义时间 ───
        custom_frame = tk.Frame(self.root, bg=COLOR_BG)
        custom_frame.pack(pady=(0, 6))

        tk.Label(
            custom_frame, text="自定义：",
            font=("Helvetica", 12), fg=COLOR_SUBTEXT, bg=COLOR_BG,
        ).pack(side=tk.LEFT, padx=(0, 4))

        self.custom_entry = tk.Entry(
            custom_frame, textvariable=self.custom_minutes,
            font=("Helvetica", 13), width=4,
            bg=COLOR_SURFACE, fg=COLOR_TEXT,
            insertbackground=COLOR_TEXT,
            relief="flat", borderwidth=0,
            justify="center",
        )
        self.custom_entry.pack(side=tk.LEFT, padx=(0, 2))

        tk.Label(
            custom_frame, text="分钟",
            font=("Helvetica", 12), fg=COLOR_SUBTEXT, bg=COLOR_BG,
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.btn_custom_set = tk.Label(
            custom_frame, text="设定", padx=12, pady=3,
            font=("Helvetica", 11), cursor="hand2",
            bg=COLOR_BUTTON_BG, fg=COLOR_TEXT,
        )
        self.btn_custom_set.pack(side=tk.LEFT)
        self.btn_custom_set.bind("<Button-1>", lambda e: self._set_custom())
        self.btn_custom_set.bind("<Enter>", lambda e: self.btn_custom_set.configure(bg=COLOR_BUTTON_ACTIVE))
        self.btn_custom_set.bind("<Leave>", lambda e: self.btn_custom_set.configure(bg=COLOR_BUTTON_BG))

        # ─── 控制按钮 ───
        ctrl_frame = tk.Frame(self.root, bg=COLOR_BG)
        ctrl_frame.pack(pady=(16, 0))

        self.btn_start = tk.Label(
            ctrl_frame, text="▶  开始", padx=28, pady=10,
            font=("Helvetica", 14, "bold"), cursor="hand2",
            bg=COLOR_ACCENT, fg=COLOR_BG,
        )
        self.btn_start.pack(side=tk.LEFT, padx=6)
        self.btn_start.bind("<Button-1>", lambda e: self._toggle_start_pause())
        self.btn_start.bind("<Enter>", lambda e: self._hover_start())
        self.btn_start.bind("<Leave>", lambda e: self._leave_start())

        self.btn_reset = tk.Label(
            ctrl_frame, text="↺  重置", padx=28, pady=10,
            font=("Helvetica", 14), cursor="hand2",
            bg=COLOR_BUTTON_BG, fg=COLOR_TEXT,
        )
        self.btn_reset.pack(side=tk.LEFT, padx=6)
        self.btn_reset.bind("<Button-1>", lambda e: self._reset())
        self.btn_reset.bind("<Enter>", lambda e: self.btn_reset.configure(bg=COLOR_BUTTON_ACTIVE))
        self.btn_reset.bind("<Leave>", lambda e: self.btn_reset.configure(bg=COLOR_BUTTON_BG))

        # ─── 状态提示 ───
        self.status_label = tk.Label(
            self.root, text="就绪 — 选择模式后点击开始",
            font=("Helvetica", 11), fg=COLOR_SUBTEXT, bg=COLOR_BG,
        )
        self.status_label.pack(pady=(14, 10))

        # 初始化显示
        self._update_display()

    # ── 模式 & 预设切换 ──────────────────────────────

    def _switch_mode(self, mode: str):
        """切换 正向计时 / 倒计时"""
        if self.running:
            self._stop_timer()
        self.mode.set(mode)
        self._reset()

        # 更新模式按钮高亮
        if mode == "countdown":
            self.btn_countdown.configure(bg=COLOR_PRIMARY, fg=COLOR_BG, font=("Helvetica", 13, "bold"))
            self.btn_forward.configure(bg=COLOR_BUTTON_BG, fg=COLOR_TEXT, font=("Helvetica", 13))
            self._show_preset_ui()
        else:
            self.btn_forward.configure(bg=COLOR_PRIMARY, fg=COLOR_BG, font=("Helvetica", 13, "bold"))
            self.btn_countdown.configure(bg=COLOR_BUTTON_BG, fg=COLOR_TEXT, font=("Helvetica", 13))
            self._hide_preset_ui()

        self._update_display()

    def _show_preset_ui(self):
        """显示倒计时预设按钮和自定义输入"""
        self.preset_frame.pack(pady=(0, 10))
        # 自定义输入行始终可见（倒计时时才有意义）
        self.custom_entry.master.pack(pady=(0, 6))

    def _hide_preset_ui(self):
        """正向计时模式下隐藏预设选择"""
        self.preset_frame.pack_forget()
        self.custom_entry.master.pack_forget()

    def _set_preset(self, seconds: int):
        """选择倒计时预设"""
        if self.running:
            self._stop_timer()
        self.countdown_preset.set(seconds)
        self.remaining = seconds
        self._reset()
        self._highlight_preset(seconds)
        self._update_display()

    def _set_custom(self):
        """设定自定义倒计时时间"""
        try:
            mins = int(self.custom_minutes.get())
            if mins <= 0 or mins > 180:
                self._set_status("请输入 1–180 之间的分钟数", COLOR_WARN)
                return
            seconds = mins * 60
            if self.running:
                self._stop_timer()
            self.countdown_preset.set(seconds)
            self.remaining = seconds
            self._reset()
            self._highlight_preset(None)  # 自定义不属于预设
            self._update_display()
            self._set_status(f"自定义 {mins} 分钟已设定")
        except ValueError:
            self._set_status("请输入有效的数字", COLOR_WARN)

    def _highlight_preset(self, active_seconds: int | None):
        """高亮当前选中的预设按钮"""
        for widget, secs in (getattr(self, "_preset_widgets", []) or []):
            if secs == active_seconds:
                widget.configure(bg=COLOR_PRIMARY, fg=COLOR_BG)
            else:
                widget.configure(bg=COLOR_BUTTON_BG, fg=COLOR_TEXT)

    # ── 控制逻辑 ────────────────────────────────────

    def _toggle_start_pause(self):
        """开始 / 暂停切换"""
        if not self.running:
            self._start()
        elif self.paused:
            self._resume()
        else:
            self._pause()

    def _start(self):
        """开始计时"""
        self.running = True
        self.paused = False
        self._set_status("计时中…", COLOR_ACCENT)
        self.btn_start.configure(text="⏸  暂停", bg=COLOR_WARN)
        self._disable_mode_switch()
        self._tick()

    def _pause(self):
        """暂停计时"""
        self.paused = True
        if self._timer_id:
            self.root.after_cancel(self._timer_id)
            self._timer_id = None
        self._set_status("已暂停", COLOR_WARN)
        self.btn_start.configure(text="▶  继续", bg=COLOR_ACCENT)

    def _resume(self):
        """继续计时"""
        self.paused = False
        self._set_status("计时中…", COLOR_ACCENT)
        self.btn_start.configure(text="⏸  暂停", bg=COLOR_WARN)
        self._tick()

    def _stop_timer(self):
        """完全停止计时器（内部使用）"""
        self.running = False
        self.paused = False
        if self._timer_id:
            self.root.after_cancel(self._timer_id)
            self._timer_id = None

    def _reset(self):
        """重置计时器到初始状态"""
        self._stop_timer()
        self._stop_flash()
        if self.mode.get() == "forward":
            self.elapsed = 0
        else:
            self.remaining = self.countdown_preset.get()
        self._set_status("就绪")
        self.btn_start.configure(text="▶  开始", bg=COLOR_ACCENT)
        self._enable_mode_switch()
        self._update_display()

    # ── 计时 tick ────────────────────────────────────

    def _tick(self):
        """每秒钟 tick"""
        if not self.running or self.paused:
            return

        mode = self.mode.get()

        if mode == "forward":
            self.elapsed += 1
            if self.elapsed >= FORWARD_MAX_SECONDS:
                self.elapsed = FORWARD_MAX_SECONDS
                self._time_up()
                return
        else:
            self.remaining -= 1
            if self.remaining <= 0:
                self.remaining = 0
                self._time_up()
                return

        self._update_display()

        # 倒计时最后 60 秒进度条变红
        if mode == "countdown" and self.remaining <= 60:
            style = ttk.Style()
            style.configure("custom.Horizontal.TProgressbar", troughcolor=COLOR_SURFACE, background=COLOR_STOP)

        self._timer_id = self.root.after(1000, self._tick)

    # ── 时间到 ───────────────────────────────────────

    def _time_up(self):
        """时间到！停止并提醒"""
        self._stop_timer()
        self._update_display()
        self._set_status("⏰ 时间到！", COLOR_PRIMARY)
        self.btn_start.configure(text="▶  开始", bg=COLOR_ACCENT)
        self._enable_mode_switch()
        self._play_alert()
        self._start_flash()

    def _play_alert(self):
        """播放提示音（跨平台）"""
        def _play():
            system = platform.system()
            try:
                if system == "Darwin":
                    # macOS 系统提示音
                    subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"], capture_output=True)
                    time.sleep(0.3)
                    subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"], capture_output=True)
                elif system == "Linux":
                    subprocess.run(["paplay", "/usr/share/sounds/freedesktop/stereo/complete.oga"], capture_output=True)
                else:
                    # Windows fallback
                    import winsound
                    winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception:
                # 兜底：系统蜂鸣
                print("\a")

        thread = threading.Thread(target=_play, daemon=True)
        thread.start()

    def _start_flash(self):
        """时间到后闪烁时间显示"""
        if self.running or self._flash_id:
            return
        self._flash_on = True

        def _flash():
            if not self._flash_on:
                self.time_label.configure(fg=COLOR_TEXT)
                self._flash_id = None
                return
            current = self.time_label.cget("fg")
            new_color = COLOR_PRIMARY if current == COLOR_TEXT else COLOR_TEXT
            self.time_label.configure(fg=new_color)
            self._flash_id = self.root.after(500, _flash)

        _flash()

    def _stop_flash(self):
        """停止闪烁"""
        self._flash_on = False
        if self._flash_id:
            self.root.after_cancel(self._flash_id)
            self._flash_id = None
        self.time_label.configure(fg=COLOR_TEXT)

    # ── 显示更新 ────────────────────────────────────

    def _update_display(self):
        """刷新时间标签和进度条"""
        mode = self.mode.get()

        if mode == "forward":
            seconds = self.elapsed
            total = FORWARD_MAX_SECONDS
        else:
            seconds = self.remaining
            total = self.countdown_preset.get()

        # 时间文字
        mm = seconds // 60
        ss = seconds % 60
        if mm >= 60:
            hh = mm // 60
            mm = mm % 60
            self.time_label.configure(text=f"{hh:02d}:{mm:02d}:{ss:02d}")
        else:
            self.time_label.configure(text=f"{mm:02d}:{ss:02d}")

        # 进度条
        if mode == "forward":
            pct = min(seconds / total * 100, 100)
        else:
            total = max(total, 1)
            pct = seconds / total * 100

        self.progress_bar["value"] = pct

        # 进度条颜色
        style = ttk.Style()
        if mode == "forward":
            style.configure("custom.Horizontal.TProgressbar", troughcolor=COLOR_SURFACE, background=COLOR_ACCENT)
        elif self.remaining > 60:
            style.configure("custom.Horizontal.TProgressbar", troughcolor=COLOR_SURFACE, background=COLOR_ACCENT)
        else:
            style.configure("custom.Horizontal.TProgressbar", troughcolor=COLOR_SURFACE, background=COLOR_STOP)

    # ── 辅助方法 ────────────────────────────────────

    def _set_status(self, text: str, color: str = COLOR_SUBTEXT):
        """更新底部状态文本"""
        self.status_label.configure(text=text, fg=color)

    def _disable_mode_switch(self):
        """计时中禁止切换模式"""
        self.btn_countdown.configure(state="disabled")
        self.btn_forward.configure(state="disabled")
        self.btn_custom_set.configure(state="disabled")
        for widget, _ in getattr(self, "_preset_widgets", []) or []:
            widget.configure(state="disabled")

    def _enable_mode_switch(self):
        """恢复切换模式"""
        self.btn_countdown.configure(state="normal")
        self.btn_forward.configure(state="normal")
        self.btn_custom_set.configure(state="normal")
        for widget, _ in getattr(self, "_preset_widgets", []) or []:
            widget.configure(state="normal")

    def _hover_start(self):
        if not self.running:
            self.btn_start.configure(bg="#b9f0b0")
        elif self.paused:
            self.btn_start.configure(bg="#b9f0b0")
        else:
            self.btn_start.configure(bg="#fcc494")

    def _leave_start(self):
        if not self.running:
            self.btn_start.configure(bg=COLOR_ACCENT)
        elif self.paused:
            self.btn_start.configure(bg=COLOR_ACCENT)
        else:
            self.btn_start.configure(bg=COLOR_WARN)

    def _on_close(self):
        """关闭窗口清理"""
        self._stop_timer()
        self._stop_flash()
        self.root.destroy()


# ── 入口 ─────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()

    # 设置 ttk 样式
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        "custom.Horizontal.TProgressbar",
        troughcolor=COLOR_SURFACE,
        background=COLOR_ACCENT,
        darkcolor=COLOR_ACCENT,
        lightcolor=COLOR_ACCENT,
        bordercolor=COLOR_BG,
        thickness=8,
    )

    app = PomodoroApp(root)
    root.mainloop()
