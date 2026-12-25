# Decky SteamOS Plugins

[English](README.md) · [中文](README.zh-CN.md) · 🌐 Auto language detection: open [`docs/index.html`](docs/index.html) (redirects by browser language).

A small collection of **Decky Loader** plugins built for SteamOS handhelds
(developed and tested on the ROG Xbox Ally X running SteamOS, Decky Loader v3.3.x).

| Plugin | What it does |
|---|---|
| [egpu-manager](egpu-manager/README.md) | Takes control of your USB4/Thunderbolt eGPU dock: re-takes the GPU after boot/hot-plug/sleep, safe eject, one-click remote debug access. |
| [download-helper](download-helper/README.md) | Adds batch buttons (Start all / Remove all / Sleep after downloads) directly onto Steam's Downloads page, plus a QAM panel and auto-sleep. |

## Description

Both plugins are written in the Decky plugin format: a Python backend
(`main.py`, runs as root inside the Decky Loader) and a prebuilt JS frontend
(`dist/index.js`, loaded into Steam's `SharedJSContext`).

- **egpu-manager** solves a real handheld problem: when the dock is attached at
  session start, gamescope can grab the eGPU as the primary GPU while the
  internal panel is wired to the iGPU, which results in a black screen.
- **download-helper** solves a UI gap: Steam's gaming-mode download page has no
  batch controls, and nothing puts the device to sleep when downloads finish.

## Usage

1. Download this repository (or a release) to your handheld.
2. Copy each plugin folder into `/home/deck/homebrew/plugins/`:
   - `egpu-manager` → `/home/deck/homebrew/plugins/egpu-manager`
   - `download-helper` → `/home/deck/homebrew/plugins/DownloadHelper`
3. Fix ownership and permissions, then restart the loader:

   ```bash
   sudo chown -R root:root /home/deck/homebrew/plugins/egpu-manager /home/deck/homebrew/plugins/DownloadHelper
   sudo chmod -R 755 /home/deck/homebrew/plugins/egpu-manager /home/deck/homebrew/plugins/DownloadHelper
   sudo systemctl restart plugin_loader
   ```

4. Open the Quick Access Menu (`...`) → the Decky plugin icon → pick a plugin.

Detailed per-plugin usage is in each plugin's README:
[egpu-manager](egpu-manager/README.md) · [download-helper](download-helper/README.md).

## Software

- Platform: SteamOS (Arch-based), Decky Loader v3.3.x, Python 3, Node.js for tooling.
- Backends use **only the Python standard library** plus `sysfs` / `systemctl`.
- Frontends are plain JavaScript bundles loaded through `window.__DECKY_SECRET_INTERNALS_...` (Decky API) with `SP_REACT` / `SP_JSX` / `DFL` provided by Steam.
- No telemetry, no network access except GitHub update checks (egpu-manager) and a loopback HTTP bridge on `127.0.0.1` (download-helper).
- Licensed under the [MIT License](LICENSE).

## Language support / 语言支持

Every document is provided in English and Simplified Chinese. Open
[`docs/index.html`](docs/index.html) to be redirected automatically based on
your browser language, or pick a language with the links at the top of each file.
