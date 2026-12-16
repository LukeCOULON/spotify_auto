# spotify_auto by coulon luke

[Version française](README.md)

A Spotify companion for Linux and Windows. Its system tray menu provides play, pause, next track, and restart controls. It also tries to skip ads **only when explicit ad markers** appear in the metadata, so some ads will not be detected.

## Linux installation

Requirements: Spotify installed for your user, a desktop session with a system tray and MPRIS support, and Internet access for dependencies. The installer supports Arch/CachyOS and Debian/Ubuntu. It may ask for your `sudo` password to install Python or `playerctl` when needed.

```bash
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
python3 linux_setup.py
```

The script creates `.venv`, installs the Python packages in `requirements-linux.txt`, adds **spotify_auto by coulon luke** to the applications menu, and starts the client in the background. It starts automatically at each login without opening a terminal. Use the green tray icon for controls.

To install without starting the client:

```bash
python3 linux_setup.py --no-launch
```

You can then open **spotify_auto by coulon luke** from the applications menu or run:

```bash
spotify_auto start
```

To stop the companion without closing Spotify:

```bash
spotify_auto stop
```

`spotify_auto status` reports whether the companion is running. The command is installed in `~/.local/bin`, which must be in your `PATH`. `stop` ends it for the current session; it starts again at the next login.

The menu entry points to this folder. If you move or remove the repository, rerun `linux_setup.py` from its new location. The shortcut is stored at `~/.local/share/applications/spotify-auto.desktop` (or under `$XDG_DATA_HOME/applications`), and autostart is stored at `~/.config/autostart/spotify-auto.desktop` (or under `$XDG_CONFIG_HOME/autostart`).

## Windows

Download `SpotifySkipper.exe` from the [GitHub repository](https://github.com/LukeCOULON/spotify_auto) and run it. The prebuilt executable does not need Python. To run from source, install Python 3.10 or later and run:

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install psutil pystray Pillow winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control
.venv\Scripts\python.exe spotify_auto.pyw
```

## Behavior

- Quitting the companion does not close Spotify.
- Menu status and track details depend on metadata provided by Spotify.
- Logs are stored at `~/.local/share/auto-spotify/auto_spotify.log` on Linux and `%LOCALAPPDATA%\AutoSpotify\auto_spotify.log` on Windows.
- The companion remains accessible from the system tray without an open terminal.
