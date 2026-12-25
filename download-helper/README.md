# Download Helper (下载助手)

[English](README.md) · [中文](README.zh-CN.md)

A Decky Loader plugin that adds **batch controls directly onto Steam's Downloads
page** in gaming mode, plus a Quick Access Menu panel and optional auto-sleep.

## Description

Steam's gaming-mode download page lets you manage downloads one by one. This
plugin injects three controls above the download queue:

- **Start all** – resumes every unfinished download (including paused ones).
- **Remove all** – removes every item from the download queue (game files are
  kept).
- **Sleep after downloads: on/off** – when on, the device sleeps after all
  downloads finish (only if no game is running).

The QAM panel (`...` → Decky → Download Helper) offers the same actions with
controller support, a queue list, and the same sleep toggle (shared state).

## Usage

1. Install the folder as `DownloadHelper` under `/home/deck/homebrew/plugins/`
   (root:root, 755) and restart `plugin_loader`.
2. Open Steam's **Downloads** page. The buttons appear below
   “管理下载对象 / Managing downloads” and above “即将进行 / Upcoming”.
3. Tap a button with the touchscreen (or a mouse).
   - Steam's gamepad focus system ignores injected DOM elements, so the
     injected buttons cannot be reached with the stick/buttons.
   - Use the **QAM panel** for controller operation instead.
4. Toggle **Sleep after downloads** on the page or in the QAM panel; the state
   is shared and persisted.

Auto-sleep checks for running game processes first; if a game is running, sleep
is skipped and a toast explains why.

## Software

- **Backend** (`main.py`, Python stdlib): injects a DOM script into the
  “Steam 大屏幕模式” webview through steamwebhelper's DevTools port
  (`127.0.0.1:8080`) using the Chrome DevTools Protocol, and runs a tiny HTTP
  bridge (`127.0.0.1:8765`) that the injected buttons call.
- **Why:** in gaming mode the page's `SteamClient` is a trimmed build without
  the `Downloads` API. The full API only exists in `SharedJSContext`, where
  Decky plugins run. Batch actions are therefore executed there via CDP:
  `ResumeAppUpdate`, `RemoveFromDownloadList` (and `RegisterForDownloadItems`
  to enumerate the queue).
- **Frontend** (`dist/index.js`): Decky API + `SP_REACT`/`SP_JSX`/`DFL`; the
  QAM panel renders native Decky components, and the completion listener
  notifies the backend when the queue empties.
- **Settings** are stored in `/home/deck/homebrew/data/Download Helper/settings.json`.
- Requires `package.json` with `"type": "module"` so Decky loads the frontend as
  an ES module.

## Limitations

- Injected buttons are touch/mouse only (gamepad users: use the QAM panel).
- Sleep checks game processes only; **sleeping with an eGPU dock attached can
  hang the device** (a warning is shown). Prefer auto-sleep without the dock.
- The injection anchors on the “Upcoming” heading; a major Steam update may
  require adjusting the anchor.
