"""
Claude Limits - a tiny desktop widget with a pixel robot that shows how much
of your Claude 5-hour and weekly usage limits you have left.

It reads your Claude Code login (~/.claude/.credentials.json) and asks
api.anthropic.com for your usage - the same source as the /usage command.

Usage:
  double-click this file                 (opens without a console window)
  pythonw claude_limits.pyw --demo       (fake data, to try it out)

Controls:
  drag              move the widget
  click the robot   refresh now
  right-click       menu (refresh, always on top, quit)
"""

import json
import os
import random
import sys
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
import tkinter as tk

__version__ = "1.0.0"

# ---------------------------------------------------------------- config
APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ClaudeLimits")
CONF_PATH = os.path.join(APP_DIR, "config.json")
CRED_PATH = os.path.join(os.path.expanduser("~"), ".claude", ".credentials.json")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
REFRESH_MS = 2 * 60 * 1000
DEMO = "--demo" in sys.argv

W, H = 300, 214
PX = 6  # size of one robot "pixel"

BG = "#1e1e1e"
PANEL = "#2b2a28"
ORANGE = "#D97757"
EYE = "#141414"
TEXT = "#f0ebe3"
MUTED = "#8f8981"
TRACK = "#3a3835"
GREEN = "#7dbf6a"
YELLOW = "#e8b54a"
RED = "#e05d4f"
SWEAT = "#6fb7e8"
FONT = "Consolas"

# the robot: X = body, E = eye, . = empty
SPRITE = [
    "...XXXXXXXX...",
    "...XXXXXXXX...",
    "...XEXXXXEX...",
    ".XXXXXXXXXXXX.",
    ".XXXXXXXXXXXX.",
    "...XXXXXXXX...",
    "...XXXXXXXX...",
]
LEGS = "...X.X..X.X..."
ROBOT_X = (W - 14 * PX) // 2  # centered


# ---------------------------------------------------------------- data
class UsageError(Exception):
    pass


def fetch_usage():
    """Return the usage JSON, or raise UsageError with a short message."""
    if DEMO:
        now = datetime.now(timezone.utc)
        return {
            "five_hour": {
                "utilization": random.choice([8, 34, 57, 85, 96, 100]),
                "resets_at": (now + timedelta(hours=2, minutes=random.randint(1, 59))).isoformat(),
            },
            "seven_day": {
                "utilization": random.choice([12, 41, 66, 88]),
                "resets_at": (now + timedelta(days=3, hours=random.randint(1, 20))).isoformat(),
            },
        }

    try:
        with open(CRED_PATH, encoding="utf-8") as f:
            token = json.load(f)["claudeAiOauth"]["accessToken"]
    except FileNotFoundError:
        raise UsageError("Claude Code login not found. Run 'claude' and log in.")
    except (KeyError, ValueError):
        raise UsageError("Login file looks odd. Log in again with 'claude'.")

    req = urllib.request.Request(
        USAGE_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": "oauth-2025-04-20",
            "Content-Type": "application/json",
            "User-Agent": f"claude-limits-widget/{__version__}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise UsageError("Token expired: open Claude Code once, then click the robot.")
        if e.code == 429:
            raise UsageError("Too many requests. Retrying soon.")
        raise UsageError(f"Server replied {e.code}. Retrying soon.")
    except Exception:
        raise UsageError("No connection? Retrying soon.")


def parse_window(data, key):
    win = (data or {}).get(key) or {}
    util = win.get("utilization")
    reset = win.get("resets_at")
    try:
        util = float(util) if util is not None else None
    except (TypeError, ValueError):
        util = None
    try:
        reset = datetime.fromisoformat(reset.replace("Z", "+00:00")) if reset else None
    except (AttributeError, ValueError):
        reset = None
    return util, reset


def fmt_left(reset):
    if not reset:
        return "no reset scheduled"
    secs = int((reset - datetime.now(timezone.utc)).total_seconds())
    if secs <= 0:
        return "resetting..."
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        txt = f"{d}d {h}h"
    elif h:
        txt = f"{h}h {m:02d}m"
    else:
        txt = f"{max(m, 1)}m"
    local = reset.astimezone()
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    when = local.strftime("%H:%M") if local.date() == datetime.now().date() \
        else f"{days[local.weekday()]} {local.strftime('%H:%M')}"
    return f"resets in {txt}  ({when})"


def color_for(util):
    if util is None:
        return MUTED
    if util <= 80:
        return GREEN
    if util <= 90:
        return YELLOW
    return RED


# ---------------------------------------------------------------- app
class App:
    def __init__(self, root):
        self.root = root
        self.conf = self.load_conf()
        self.five = (None, None)
        self.week = (None, None)
        self.mood = "loading"
        self.message = ""
        self.updated = None
        self.frame = 0
        self.jump = 0
        self.blink = 0
        self.busy = False
        self.drag = None

        root.overrideredirect(True)
        root.configure(bg=BG)
        root.attributes("-topmost", self.conf.get("topmost", True))
        x = self.conf.get("x", root.winfo_screenwidth() - W - 24)
        y = self.conf.get("y", 60)
        root.geometry(f"{W}x{H}+{x}+{y}")

        self.c = tk.Canvas(root, width=W, height=H, bg=BG, highlightthickness=1,
                           highlightbackground="#3a3835")
        self.c.pack()

        self.topmost_var = tk.BooleanVar(value=self.conf.get("topmost", True))
        self.menu = tk.Menu(root, tearoff=0, bg=PANEL, fg=TEXT,
                            activebackground=ORANGE, activeforeground=EYE)
        self.menu.add_command(label="Refresh now", command=self.refresh)
        self.menu.add_checkbutton(label="Always on top",
                                  variable=self.topmost_var, command=self.toggle_topmost)
        self.menu.add_separator()
        self.menu.add_command(label="Quit", command=self.quit)

        self.c.bind("<ButtonPress-1>", self.on_press)
        self.c.bind("<B1-Motion>", self.on_drag)
        self.c.bind("<ButtonRelease-1>", self.on_release)
        self.c.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))

        self.draw_static()
        self.refresh()
        self.animate()
        self.tick_text()

    # ---- config
    def load_conf(self):
        try:
            with open(CONF_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def save_conf(self):
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            with open(CONF_PATH, "w", encoding="utf-8") as f:
                json.dump(self.conf, f)
        except OSError:
            pass

    # ---- interaction
    def on_press(self, e):
        self.drag = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(), False)

    def on_drag(self, e):
        if not self.drag:
            return
        sx, sy, wx, wy, moved = self.drag
        dx, dy = e.x_root - sx, e.y_root - sy
        if moved or abs(dx) > 3 or abs(dy) > 3:
            self.drag = (sx, sy, wx, wy, True)
            self.root.geometry(f"+{wx + dx}+{wy + dy}")

    def on_release(self, e):
        if not self.drag:
            return
        moved = self.drag[4]
        self.drag = None
        if moved:
            self.conf["x"], self.conf["y"] = self.root.winfo_x(), self.root.winfo_y()
            self.save_conf()
        elif e.x > W - 22 and e.y < 20:
            self.quit()
        elif ROBOT_X - 6 < e.x < ROBOT_X + 14 * PX + 6 and e.y < 80:
            self.jump = 4
            self.refresh()

    def toggle_topmost(self):
        val = self.topmost_var.get()
        self.root.attributes("-topmost", val)
        self.conf["topmost"] = val
        self.save_conf()

    def quit(self):
        self.root.destroy()

    # ---- data
    def refresh(self):
        if self.busy:
            return
        self.busy = True
        if hasattr(self, "_refresh_job"):
            self.root.after_cancel(self._refresh_job)
        self._refresh_job = self.root.after(REFRESH_MS, self.refresh)

        def work():
            try:
                data, err = fetch_usage(), None
            except UsageError as ex:
                data, err = None, str(ex)
            self.root.after(0, lambda: self.apply(data, err))

        threading.Thread(target=work, daemon=True).start()

    def apply(self, data, err):
        self.busy = False
        if err:
            self.mood = "error"
            self.message = err
        else:
            self.message = ""
            self.five = parse_window(data, "five_hour")
            self.week = parse_window(data, "seven_day")
            self.updated = datetime.now()
            vals = [v for v in (self.five[0], self.week[0]) if v is not None]
            top = max(vals) if vals else 0
            self.mood = "empty" if top >= 100 else "worried" if top > 90 else "relax"
        self.draw_dynamic()

    # ---- drawing
    def draw_static(self):
        self.c.create_text(W - 12, 10, text="x", fill=MUTED, font=(FONT, 10, "bold"))

    def draw_bar(self, y, label, util, reset):
        c = self.c
        col = color_for(util)
        pct = "--" if util is None else f"{util:.0f}%"
        c.create_text(14, y, text=label, anchor="w", fill=TEXT,
                      font=(FONT, 10, "bold"), tags="dyn")
        c.create_text(W - 14, y, text=pct, anchor="e", fill=col,
                      font=(FONT, 11, "bold"), tags="dyn")
        blocks, gap, x0, bw = 20, 2, 14, (W - 28 - 19 * 2) / 20
        filled = 0 if util is None else min(blocks, round(util / 5))
        for i in range(blocks):
            x = x0 + i * (bw + gap)
            c.create_rectangle(x, y + 11, x + bw, y + 22,
                               fill=col if i < filled else TRACK, outline="", tags="dyn")
        c.create_text(14, y + 33, text=fmt_left(reset), anchor="w", fill=MUTED,
                      font=(FONT, 8), tags="dyn")

    def draw_dynamic(self):
        c = self.c
        c.delete("dyn")
        self.draw_bar(96, "5 HOURS", *self.five)
        self.draw_bar(150, "WEEKLY", *self.week)
        if self.mood == "error":
            foot, fcol = self.message, RED
        else:
            fcol = "#5f5a54"
            foot = "demo data" if DEMO else (
                f"updated at {self.updated:%H:%M}" if self.updated else "")
        c.create_text(W / 2, H - 9, text=foot, fill=fcol, font=(FONT, 7), tags="dyn")

    def draw_robot(self):
        c = self.c
        c.delete("robot")
        f = self.frame
        sleeping = self.mood == "empty"
        worried = self.mood in ("worried", "error")
        bob = -[0, 6, 10, 6][self.jump - 1] if 0 < self.jump <= 4 else 0
        ox, oy = ROBOT_X, 20 + bob
        eyes_closed = sleeping or self.blink > 0

        for r, row in enumerate(SPRITE + [LEGS]):
            for col, ch in enumerate(row):
                if ch == ".":
                    continue
                x, y = ox + col * PX, oy + r * PX
                fill = ORANGE
                if ch == "E":
                    if eyes_closed:
                        c.create_rectangle(x, y, x + PX, y + PX, fill=ORANGE,
                                           outline="", tags="robot")
                        c.create_rectangle(x, y + PX - 2, x + PX, y + PX,
                                           fill=EYE, outline="", tags="robot")
                        continue
                    fill = EYE
                c.create_rectangle(x, y, x + PX, y + PX, fill=fill, outline="", tags="robot")

        # shadow
        c.create_rectangle(ox + 3 * PX, 20 + 8 * PX + 3, ox + 11 * PX, 20 + 8 * PX + 5,
                           fill="#2a2826", outline="", tags="robot")

        if sleeping:
            for i, (dx, dy, s) in enumerate([(0, 0, 8), (10, -10, 10), (22, -22, 12)]):
                if (f // 2 + i) % 3 != 2:
                    c.create_text(ox + 13 * PX + dx, oy + 4 + dy, text="z", fill=MUTED,
                                  font=(FONT, s, "bold"), tags="robot")
        elif worried:
            drop_y = oy + 2 + (f % 4) * 4
            c.create_rectangle(ox + 12 * PX, drop_y, ox + 12 * PX + 4, drop_y + 6,
                               fill=SWEAT, outline="", tags="robot")

    def animate(self):
        self.frame += 1
        if self.jump:
            self.jump -= 1
        if self.blink:
            self.blink -= 1
        elif random.random() < 0.08:
            self.blink = 1
        self.draw_robot()
        self.root.after(150 if self.jump else 600, self.animate)

    def tick_text(self):
        if self.mood != "loading":
            self.draw_dynamic()
        self.root.after(30_000, self.tick_text)


def main():
    root = tk.Tk()
    root.title("Claude Limits")
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
