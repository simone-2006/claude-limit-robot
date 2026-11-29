# Claude Limits

A tiny desktop widget that shows how much of your **Claude 5-hour** and **weekly** usage limits you have used, with a pixel robot for company.

<p align="center"><img src="assets/screenshot-green.png" alt="Claude Limits widget" width="300"></p>

## Features

- Two progress bars: the 5-hour window and the weekly window.
- Colors you can read at a glance: **green** up to 80%, **yellow** above 80%, **red** above 90%.
- Countdown to each reset, plus the local time it happens.
- The robot blinks, sweats when you pass 90%, and falls asleep at 100%.
- Refreshes every 2 minutes. Click the robot to refresh right away.
- Small and borderless. Drag it anywhere and it remembers its position.
- No dependencies: plain Python and Tkinter.

## Screenshots

The robot and the bars change as you use up your limits.

| All good (up to 80%) | Careful (above 80%) |
| :---: | :---: |
| ![Green state](assets/screenshot-green.png) | ![Yellow state](assets/screenshot-yellow.png) |
| **Running out (above 90%): the robot sweats** | **Limit reached (100%): the robot sleeps** |
| ![Red state](assets/screenshot-red.png) | ![Sleeping state](assets/screenshot-sleeping.png) |

## Requirements

- Windows 10 or 11. The code is plain Tkinter, so macOS and Linux may work, but only Windows has been tested.
- Python 3.9 or newer, with Tkinter. The python.org installer and the Microsoft Store version both include Tkinter.
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code), logged in with your Claude subscription. The widget reuses that login.

## Install

1. Download the [latest release](https://github.com/simone-2006/claude-limit-robot/releases/latest), or clone the repository:

   ```powershell
   git clone https://github.com/simone-2006/claude-limit-robot.git
   ```

2. Put the folder somewhere outside `AppData`, for example `C:\Users\<you>\claude-limit-robot`. The Microsoft Store build of Python can't see files inside `AppData`.
3. Create the desktop shortcut:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

   Add `-Startup` to also start the widget when you log in.

You can also double-click `claude_limits.pyw` to start the widget without a shortcut.

## Usage

| Action | What it does |
| --- | --- |
| Drag | Move the widget |
| Click the robot | Refresh now |
| Right-click | Menu: Refresh now, Always on top, Quit |
| `x` in the corner | Quit |

To try it with fake data:

```powershell
pythonw claude_limits.pyw --demo
```

## How it works

The widget reads the OAuth access token that Claude Code stores in `~/.claude/.credentials.json`. Every 2 minutes it calls `https://api.anthropic.com/api/oauth/usage`, the same endpoint the `/usage` command uses, and shows the `five_hour` and `seven_day` values.

- The token stays on your computer and is sent only to `api.anthropic.com`.
- The widget only reads the credentials file and never changes it.
- If the token has expired, the widget says so. Open Claude Code once to renew it, then click the robot.

The widget saves its window position in `%APPDATA%\ClaudeLimits\config.json`.

> The usage endpoint isn't a documented public API. It may change or stop working without notice.

## Troubleshooting

| Message | Fix |
| --- | --- |
| `Claude Code login not found` | Install Claude Code and log in with `claude`. |
| `Token expired` | Open Claude Code once, then click the robot. |
| The shortcut does nothing | Move the folder outside `AppData`, then run `install.ps1` again. |

## Regenerating the icon

```powershell
python tools/make_icon.py
```

## Disclaimer

This is an unofficial fan project. It is not affiliated with, endorsed by, or supported by Anthropic. "Claude" is a trademark of Anthropic.

## License

[MIT](LICENSE)
