# 下载助手（Download Helper）

[English](README.md) · [中文](README.zh-CN.md)

Decky Loader 插件：在游戏模式的 **Steam 下载页上直接添加批量按钮**，另附快捷菜单（QAM）面板和可选的自动睡眠。

## 说明

Steam 游戏模式的下载页只能一项一项管理下载。本插件在下载队列上方注入三个控件：

- **全部开始**：恢复所有未完成的下载（包括已暂停的）。
- **全部移除**：把所有项目移出下载队列（不删除游戏文件）。
- **下载后睡眠：开/关**：开启后，全部下载完成时让设备睡眠（仅在无游戏运行时）。

QAM 面板（`...` → Decky → 下载助手）提供同样的操作，支持手柄，并显示队列列表和同一个睡眠开关（状态共享）。

## 使用方法

1. 把目录以 `DownloadHelper` 为名放到 `/home/deck/homebrew/plugins/`（root:root，755），重启 `plugin_loader`。
2. 打开 Steam 的 **下载** 页。按钮会出现在「管理下载对象」下方、「即将进行」上方。
3. 用触屏（或鼠标）点击按钮。
   - Steam 的手柄焦点系统不识别注入的 DOM 元素，所以摇杆/按键点不到这些按钮。
   - 手柄操作请用 **QAM 面板**。
4. 在下载页或 QAM 面板切换 **下载后睡眠**；两边状态共享并持久保存。

自动睡眠会先检查是否有游戏进程在运行；有游戏则跳过睡眠，并弹提示说明原因。

## 软件

- **后端**（`main.py`，Python 标准库）：通过 steamwebhelper 的 DevTools 端口（`127.0.0.1:8080`）用 Chrome DevTools Protocol 向「Steam 大屏幕模式」webview 注入 DOM 脚本，并运行一个极小的 HTTP 桥（`127.0.0.1:8765`）供注入的按钮调用。
- **原因**：游戏模式页面的 `SteamClient` 是精简版，没有 `Downloads` API；完整 API 只存在于 Decky 插件运行的 `SharedJSContext`。所以批量操作通过 CDP 在那里执行：`ResumeAppUpdate`、`RemoveFromDownloadList`（用 `RegisterForDownloadItems` 枚举队列）。
- **前端**（`dist/index.js`）：Decky API + `SP_REACT`/`SP_JSX`/`DFL`；QAM 面板使用 Decky 原生组件，下载完成监听器在队列清空时通知后端。
- **设置**保存在 `/home/deck/homebrew/data/Download Helper/settings.json`。
- 需要 `package.json` 中 `"type": "module"`，Decky 才会按 ES 模块加载前端。

## 已知限制

- 注入按钮只能用触屏/鼠标（手柄用户请用 QAM 面板）。
- 睡眠只检查游戏进程；**插着显卡坞睡眠可能卡死设备**（界面有提示）。建议不接坞时使用自动睡眠。
- 注入以「即将进行」标题为锚点，Steam 大版本更新后可能需要调整。

## 安装（英文/中文通用）

解压后目录结构应为：

```
DownloadHelper/
├── plugin.json
├── package.json
├── main.py
└── dist/index.js
```
