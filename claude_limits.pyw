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
  refresh icon      refresh now (at most once a minute)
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
import tkinter.font as tkfont

__version__ = "1.2.1"

# ---------------------------------------------------------------- config
APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ClaudeLimits")
CONF_PATH = os.path.join(APP_DIR, "config.json")
CRED_PATH = os.path.join(os.path.expanduser("~"), ".claude", ".credentials.json")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
REFRESH_S = 10 * 60           # normal refresh interval (the usage API is rate-limited)
RETRY_S = 2 * 60              # retry after a network/server error
MANUAL_COOLDOWN_S = 60        # the refresh button asks at most once a minute
BACKOFF_S = [10 * 60, 20 * 60, 40 * 60, 60 * 60]  # waits after "too many requests"
INSTANCE_PORT = 47823         # used only to stop a second copy from starting
DEMO = "--demo" in sys.argv

W, H = 300, 228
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
FOOT = "#6f6a63"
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
    def __init__(self, message, kind="error", retry_after=None):
        super().__init__(message)
        self.kind = kind                # "error", "auth" or "rate"
        self.retry_after = retry_after  # seconds, from the Retry-After header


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
        raise UsageError("Claude Code login not found", "auth")
    except (KeyError, ValueError):
        raise UsageError("Claude Code login unreadable", "auth")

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
            raise UsageError("Login expired - open Claude Code", "auth")
        if e.code == 429:
            try:
                retry_after = int(e.headers.get("Retry-After", ""))
            except ValueError:
                retry_after = None
            raise UsageError("Too many requests", "rate", retry_after)
        raise UsageError(f"Server error {e.code}")
    except Exception:
        raise UsageError("No connection")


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


def fmt_clock(dt):
    """'14:32' for today, 'Mon 14:32' for another day."""
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    if dt.date() == datetime.now().date():
        return dt.strftime("%H:%M")
    return f"{days[dt.weekday()]} {dt.strftime('%H:%M')}"


def fit(text, font, max_width):
    """Shorten text with an ellipsis only if it would not fit (safety net)."""
    if font.measure(text) <= max_width:
        return text
    while text and font.measure(text + "…") > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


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
        self.rate_hits = 0        # consecutive "too many requests" replies
        self.wait_until = None    # no requests before this time (after a 429)
        self.last_try = None      # when we last asked the server
        self.hover = None         # "refresh" or "close" while the mouse is over them
        self._refresh_job = None

        # carry the back-off over restarts, so reopening the widget doesn't ask again
        try:
            wu = datetime.fromisoformat(self.conf.get("wait_until", ""))
            if wu > datetime.now():
                self.wait_until = wu
                self.rate_hits = int(self.conf.get("rate_hits", 1))
        except ValueError:
            pass

        # show the last good data right away, while the first request runs
        last = self.conf.get("last")
        if last and not DEMO:
            self.five = parse_window(last, "five_hour")
            self.week = parse_window(last, "seven_day")
            try:
                self.updated = datetime.fromisoformat(self.conf.get("last_at", ""))
            except ValueError:
                self.updated = None
            self.mood = self.mood_for()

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
        self.menu.add_command(label="Refresh now", command=lambda: self.refresh(manual=True))
        self.menu.add_checkbutton(label="Always on top",
                                  variable=self.topmost_var, command=self.toggle_topmost)
        self.menu.add_separator()
        self.menu.add_command(label="Quit", command=self.quit)

        self.c.bind("<ButtonPress-1>", self.on_press)
        self.c.bind("<B1-Motion>", self.on_drag)
        self.c.bind("<ButtonRelease-1>", self.on_release)
        self.c.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self.c.bind("<Motion>", self.on_motion)
        self.c.bind("<Leave>", lambda e: self.set_hover(None))

        self.draw_static()
        self.start()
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
        elif self.hit(e.x, e.y) == "close":
            self.quit()
        elif self.hit(e.x, e.y) == "refresh":
            self.refresh(manual=True)

    @staticmethod
    def hit(x, y):
        if y < 22 and x > W - 22:
            return "close"
        if y < 22 and W - 46 < x <= W - 22:
            return "refresh"
        return None

    def on_motion(self, e):
        if not self.drag:
            self.set_hover(self.hit(e.x, e.y))

    def set_hover(self, what):
        if what != self.hover:
            self.hover = what
            self.c.configure(cursor="hand2" if what else "")
            self.draw_buttons()

    def toggle_topmost(self):
        val = self.topmost_var.get()
        self.root.attributes("-topmost", val)
        self.conf["topmost"] = val
        self.save_conf()

    def quit(self):
        self.root.destroy()

    # ---- data
    def schedule(self, seconds):
        if self._refresh_job:
            self.root.after_cancel(self._refresh_job)
        self._refresh_job = self.root.after(int(seconds * 1000), self.refresh)

    def start(self):
        """First request: skip it if the saved data is still fresh or we're backing off."""
        now = datetime.now()
        if self.wait_until and now < self.wait_until:
            self.message = f"Server busy - retry at {self.wait_until:%H:%M}"
            self.schedule((self.wait_until - now).total_seconds())
        elif self.updated and not DEMO and (now - self.updated).total_seconds() < REFRESH_S:
            self.schedule(REFRESH_S - (now - self.updated).total_seconds())
        else:
            self.refresh()
        self.draw_dynamic()

    def cooling_down(self):
        now = datetime.now()
        if self.wait_until and now < self.wait_until:
            return True
        return bool(self.last_try and (now - self.last_try).total_seconds() < MANUAL_COOLDOWN_S)

    def refresh(self, manual=False):
        if self.busy:
            return
        # after a "too many requests" reply, wait it out instead of asking again
        if self.wait_until and datetime.now() < self.wait_until:
            self.draw_dynamic()
            return
        # the button can't hammer the server: at most one request a minute
        if manual and self.cooling_down():
            return
        self.busy = True
        self.last_try = datetime.now()
        self.draw_buttons()

        def work():
            try:
                data, err = fetch_usage(), None
            except UsageError as ex:
                data, err = None, ex
            self.root.after(0, lambda: self.apply(data, err))

        threading.Thread(target=work, daemon=True).start()

    def mood_for(self):
        vals = [v for v in (self.five[0], self.week[0]) if v is not None]
        top = max(vals) if vals else 0
        return "empty" if top >= 100 else "worried" if top > 90 else "relax"

    def apply(self, data, err):
        self.busy = False
        if err is None:
            self.message = ""
            self.rate_hits = 0
            self.wait_until = None
            self.five = parse_window(data, "five_hour")
            self.week = parse_window(data, "seven_day")
            self.updated = datetime.now()
            self.mood = self.mood_for()
            if not DEMO:
                self.conf["last"] = data
                self.conf["last_at"] = self.updated.isoformat(timespec="seconds")
                self.conf.pop("wait_until", None)
                self.conf.pop("rate_hits", None)
                self.save_conf()
            self.schedule(REFRESH_S + random.randint(0, 30))
        elif err.kind == "rate":
            backoff = BACKOFF_S[min(self.rate_hits, len(BACKOFF_S) - 1)]
            wait = max(err.retry_after or 0, backoff) + random.randint(0, 30)
            self.rate_hits += 1
            self.wait_until = datetime.now() + timedelta(seconds=wait)
            self.message = f"Server busy - retry at {self.wait_until:%H:%M}"
            if not DEMO:
                self.conf["wait_until"] = self.wait_until.isoformat(timespec="seconds")
                self.conf["rate_hits"] = self.rate_hits
                self.save_conf()
            self.schedule(wait)
        else:
            wait = REFRESH_S if err.kind == "auth" else RETRY_S
            retry_at = datetime.now() + timedelta(seconds=wait)
            self.message = str(err) if err.kind == "auth" else f"{err} - retry at {retry_at:%H:%M}"
            self.schedule(wait)
        if self.five[0] is None and self.week[0] is None and self.message:
            self.mood = "error"   # nothing to show yet: the robot sweats
        self.draw_dynamic()

    # ---- drawing
    def draw_static(self):
        self.draw_buttons()

    def draw_buttons(self):
        c = self.c
        c.delete("btn")
        if self.busy:
            rcol = ORANGE                       # asking the server right now
        elif self.cooling_down():
            rcol = "#4a4744"                    # can't ask yet
        else:
            rcol = TEXT if self.hover == "refresh" else MUTED
        c.create_text(W - 34, 11, text="↻", fill=rcol,
                      font=("Segoe UI Symbol", 12, "bold"), tags="btn")
        c.create_text(W - 12, 10, text="x", fill=TEXT if self.hover == "close" else MUTED,
                      font=(FONT, 10, "bold"), tags="btn")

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
        self.draw_buttons()
        self.draw_footer()

    def footer_lines(self):
        """One or two short status lines for the bottom of the widget."""
        if DEMO:
            return [("demo data", FOOT)]
        when = fmt_clock(self.updated) if self.updated else None
        if not self.message:
            return [(f"updated at {when}", FOOT)] if when else []
        col = YELLOW if self.message.startswith("Server busy") else RED
        lines = [(self.message, col)]
        if when:
            lines.append((f"showing data from {when}", FOOT))
        return lines

    def draw_footer(self):
        lines = self.footer_lines()
        font = tkfont.Font(family=FONT, size=8)
        ys = [H - 11] if len(lines) == 1 else [H - 24, H - 11]
        for (text, col), y in zip(lines, ys):
            self.c.create_text(W / 2, y, text=fit(text, font, W - 20), fill=col,
                               font=font, tags="dyn")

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
        self.root.after(10_000, self.tick_text)


def already_running():
    """Hold a local port for the app's lifetime; if it's taken, another copy is open."""
    import socket
    global _instance_lock
    _instance_lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        _instance_lock.bind(("127.0.0.1", INSTANCE_PORT))
        return False
    except OSError:
        return True


def main():
    if not DEMO and already_running():
        return
    root = tk.Tk()
    root.title("Claude Limits")
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
