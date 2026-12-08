# Spotify Skipper

[Version française](README.md)

A small Python utility for controlling Spotify on Windows and Linux. It can add a system tray icon, send media commands, and send “Next” when an advertisement is explicitly identifiable in the available metadata. Missing metadata alone never triggers an action. Ad detection depends on what Spotify exposes and may not recognize every ad.

## Install from GitHub

Clone the repository and enter its folder:

```bash
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
```

## Requirements

- Python 3.10 or later.
- Spotify installed for the current user.
- Python packages: `psutil`, `pystray`, and `Pillow`.
- Linux: `playerctl` and a desktop session that supports MPRIS. Arch Linux, Debian, and Ubuntu are recognized. Install system packages manually.
- Windows: `winrt-Windows.Foundation`, `winrt-Windows.Foundation.Collections`, and `winrt-Windows.Media.Control`.

The application does not install packages or run administrator commands automatically.

## Install and run on Windows

In PowerShell, from the cloned repository folder:

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install psutil pystray Pillow winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control
.venv\Scripts\python.exe spotify_auto.pyw
```

## Install and run on Linux

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install psutil pystray Pillow
```

Install `playerctl` with your distribution’s package manager, then run:

```bash
python spotify_auto.pyw
```

For Debian or Ubuntu, install it with `sudo apt install playerctl`. On Arch or CachyOS, use `sudo pacman -S playerctl`. These are manual system package installation steps.

## Build a Windows executable without a console window

Run these commands from the repository folder in PowerShell:

```powershell
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe exe.py
```

The builder creates `dist/SpotifySkipper.exe` with PyInstaller’s `--windowed` option. Run the builder on Windows to produce a Windows executable. It uses `spotify_auto.py` if present, otherwise the current `spotify_auto.pyw` entry point.

## Behavior and logs

- Quitting the utility does not close Spotify.
- Launch and restart actions are coordinated to avoid overlapping operations.
- Logs are written to `%LOCALAPPDATA%\AutoSpotify\auto_spotify.log` on Windows and `~/.local/share/auto-spotify/auto_spotify.log` on Linux.
- Advertisement detection uses an explicit marker in the title or media identifier. Spotify does not always provide a reliable marker.

## Tests

```bash
python -m unittest discover -s test -v
```
