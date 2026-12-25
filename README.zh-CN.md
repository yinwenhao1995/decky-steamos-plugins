# Decky SteamOS 插件

[English](README.md) · [中文](README.zh-CN.md) · 🌐 自动识别语言：打开 [`docs/index.html`](docs/index.html)（按浏览器语言自动跳转）。

为 SteamOS 掌机开发的一组 **Decky Loader** 插件
（在 ROG Xbox Ally X + SteamOS + Decky Loader v3.3.x 上开发和测试）。

| 插件 | 作用 |
|---|---|
| [egpu-manager（显卡屋管家）](egpu-manager/README.zh-CN.md) | 接管 USB4/雷电显卡坞：开机/热插拔/睡眠后重新抢回显卡、一键安全弹出、一键授权远程调试。 |
| [download-helper（下载助手）](download-helper/README.zh-CN.md) | 在 Steam 下载页直接添加批量按钮（全部开始 / 全部移除 / 下载后睡眠），并带 QAM 面板和自动睡眠。 |

## 说明

两个插件都遵循 Decky 插件格式：Python 后端（`main.py`，以 root 身份运行在 Decky Loader 内）+ 预构建的 JS 前端（`dist/index.js`，加载进 Steam 的 `SharedJSContext`）。

- **egpu-manager** 解决掌机的真实问题：会话启动时若插着坞，gamescope 可能把 eGPU 当主显卡，而内屏接在核显上，结果黑屏。
- **download-helper** 填补界面空缺：Steam 游戏模式下载页没有批量操作，下载完也没人让设备睡眠。

## 使用方法

1. 把本仓库（或 release）下载到掌机。
2. 把插件目录复制到 `/home/deck/homebrew/plugins/`：
   - `egpu-manager` → `/home/deck/homebrew/plugins/egpu-manager`
   - `download-helper` → `/home/deck/homebrew/plugins/DownloadHelper`
3. 修正属主和权限，然后重启 Loader：

   ```bash
   sudo chown -R root:root /home/deck/homebrew/plugins/egpu-manager /home/deck/homebrew/plugins/DownloadHelper
   sudo chmod -R 755 /home/deck/homebrew/plugins/egpu-manager /home/deck/homebrew/plugins/DownloadHelper
   sudo systemctl restart plugin_loader
   ```

4. 按 `...` 打开快捷菜单（QAM）→ Decky 插件图标 → 选择插件。

各插件的详细用法见：[egpu-manager](egpu-manager/README.zh-CN.md) · [download-helper](download-helper/README.zh-CN.md)。

## 软件

- 平台：SteamOS（Arch 系）、Decky Loader v3.3.x、Python 3，工具链使用 Node.js。
- 后端**只用 Python 标准库**，配合 `sysfs` / `systemctl`。
- 前端是普通 JS bundle，通过 `window.__DECKY_SECRET_INTERNALS_...`（Decky API）加载，使用 Steam 提供的 `SP_REACT` / `SP_JSX` / `DFL`。
- 无遥测；除 GitHub 更新检查（egpu-manager）和 `127.0.0.1` 上的本机回环 HTTP 桥（download-helper）外不联网。
- 许可证：[MIT](LICENSE)。

## 语言支持

所有文档均提供英文和简体中文。打开 [`docs/index.html`](docs/index.html) 可按浏览器语言自动跳转，或使用每个文档顶部的语言链接手动切换。
