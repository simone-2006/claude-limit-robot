# Changelog

## [1.2.1] - 2026-11-30

### Fixed
- Status messages no longer get cut off: they are shorter and use up to two
  lines at the bottom (the widget is a little taller).
- Removed the last "click the robot" hint; messages now point to the refresh icon.

## [1.2.0] - 2026-11-30

### Added
- Refresh icon in the top-right corner. It asks the server at most once a
  minute, turns orange while loading and grey while it can't be used.

### Changed
- Clicking the robot no longer refreshes.
- Fewer requests to the rate-limited usage API: refresh every 10 minutes,
  reuse saved data at startup if it's less than 10 minutes old, and back off
  10, 20, 40, then 60 minutes after "too many requests".
- The back-off survives restarts, so reopening the widget doesn't ask again.
- "Server busy" is shown in yellow, not as a red error.

## [1.1.0] - 2026-11-29

### Fixed
- "Too many requests" no longer blanks the widget: it keeps showing the last
  known values and says when it will try again.

### Changed
- Refresh every 5 minutes instead of 2.
- After a "too many requests" reply, wait 5, 10, 20, then 30 minutes (or what
  the server's `Retry-After` header asks for) before trying again.
- The last good values are saved and shown immediately at startup.
- Only one copy of the widget can run at a time.

## [1.0.0] - 2026-11-29

First release.

- Desktop widget showing the Claude 5-hour and weekly usage limits.
- Progress bars: green up to 80%, yellow above 80%, red above 90%.
- Countdown and local time of the next reset for each limit.
- Pixel robot that blinks, sweats above 90%, and sleeps at 100%.
- Click the robot to refresh; data also refreshes every 2 minutes (changed in 1.2.0).
- Draggable, remembers its position, optional "always on top".
- `--demo` mode with fake data.
- `ClaudeLimits.exe`: a standalone Windows build that doesn't need Python.
- `install.ps1` creates a desktop shortcut with the robot icon.
