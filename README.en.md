# spotify_auto by coulon luke

[Version française](README.md)

A Spotify companion for **Linux and Windows**. Its system tray menu provides play, pause, next-track, and Spotify-restart controls.

The application attempts to detect ads only when an explicit marker appears in the metadata. Some ads will therefore not be detected.

## Requirements

- Spotify installed for your user.
- Python 3.10 or later when installing from source.
- Internet access while installing dependencies.
- A graphical desktop session with a system tray.
- On Linux: MPRIS support and `playerctl`.

## Linux installation

The installer supports Arch/CachyOS and Debian/Ubuntu.

```bash
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
python3 linux_setup.py
```

The installer creates `.venv`, installs the required system packages and the Python dependencies from `requirements-linux.txt` (which must include `filelock>=3.12` alongside `psutil`, `pystray`, and `Pillow`), adds **spotify_auto by coulon luke** to the applications menu, and configures autostart at login.

To install without launching the companion immediately:

```bash
python3 linux_setup.py --no-launch
```

After installation, launch it from the applications menu or run:

```bash
spotify_auto start
```

To check its status or stop it:

```bash
spotify_auto status
spotify_auto stop
```

To show or change configurable settings:

```bash
spotify_auto config
```

Without additional arguments, `config` opens an interactive terminal menu. To
change a setting directly from a script or the command line:

```bash
spotify_auto config ad_confirmation_time 6
spotify_auto config --reset ad_confirmation_time
```

`ad_confirmation_time` controls how many seconds an advertisement must be
confirmed before Spotify Auto sends its configured action.

## Updates

The application can retrieve updates from the tracked GitHub branch and apply
them using a fast-forward merge:

```bash
spotify_auto update --check
spotify_auto update
```

Automatic checks are enabled by default and can be disabled from
`spotify_auto config` (`auto_update`). Updates are not applied if tracked local
changes exist, local history has diverged, or GitHub is unavailable.

The command is installed in `~/.local/bin`, which must be in your `PATH`.

The application shortcut is stored in `~/.local/share/applications/spotify-auto.desktop` (or under `$XDG_DATA_HOME/applications`). Autostart is stored in `~/.config/autostart/spotify-auto.desktop` (or under `$XDG_CONFIG_HOME/autostart`).

## Windows 10/11 installation

1. Install Python 3.10 or later from [python.org](https://www.python.org/downloads/). Make sure Python is available on your `PATH`.
2. Download or clone the repository:

```powershell
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
```

3. Run the installer:

```powershell
py -3 windows_setup.py
```

The installer creates `.venv`, installs the Windows dependencies (including the WinRT components), creates a desktop shortcut, and configures autostart at login. It then launches the companion in the background.

To install without launching the companion immediately:

```powershell
py -3 windows_setup.py --no-launch
```

To skip automatic startup at login:

```powershell
py -3 windows_setup.py --no-autostart
```

Both options can be combined:

```powershell
py -3 windows_setup.py --no-launch --no-autostart
```

You can then launch **spotify_auto by coulon luke** from the desktop shortcut. The green tray icon provides access to the controls.

### Manual Windows installation

You can also install and run the project manually:

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install psutil pystray Pillow winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control
.venv\Scripts\pythonw.exe spotify_auto.pyw
```

## Process management menu

The interactive menu lists Spotify and Spotify Auto processes, their PIDs and memory usage, and lets you start, stop, or restart the companion.

On Linux:

```bash
.venv/bin/python menu.py
```

On Windows:

```powershell
.venv\Scripts\python.exe menu.py
```

The menu requires `psutil`, which is installed automatically by the installers above. The `filelock` module is also installed and prevents multiple companion instances from running at the same time.

**Note:** Spotify uses multiple processes for one application (interface, audio, GPU, etc.). Do not close secondary Spotify processes indiscriminately, as this may interrupt playback.

## Behavior

- Quitting the companion does not close Spotify.
- Playback status and track details depend on metadata provided by Spotify.
- On Linux, media control uses MPRIS through `playerctl`.
- On Windows, media control uses the Windows Media Session API through WinRT.
- The companion remains accessible from the system tray without an open terminal.

## Logs

- Linux: `~/.local/share/auto-spotify/auto_spotify.log`
- Windows: `%LOCALAPPDATA%\AutoSpotify\auto_spotify.log`

## Moving or removing the repository

The shortcuts point to the project folder. If you move the repository, rerun the appropriate installer from its new location to recreate the shortcuts.

To disable Windows autostart, remove `spotify_auto by coulon luke.lnk` from the `shell:startup` folder.
