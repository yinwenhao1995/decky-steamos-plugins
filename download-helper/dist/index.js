const manifest = {"name": "Download Helper"};
const API_VERSION = 2;
const internalAPIConnection = window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;
if (!internalAPIConnection) {
    throw new Error('[@decky/api]: loader API not initialized');
}
let api;
try {
    api = internalAPIConnection.connect(API_VERSION, manifest.name);
}
catch {
    api = internalAPIConnection.connect(1, manifest.name);
}
const callable = api.callable;
const toaster = api.toaster;
const definePlugin = (fn) => fn;

const R = SP_REACT;
const J = SP_JSX;
const D = DFL;
const Navigation = DFL.Navigation;
const routerHook = window.DeckyPluginLoader ? window.DeckyPluginLoader.routerHook : null;

const logInfo = (msg) => {
    try { callable("log_from_ui")("info", msg); } catch (e) { }
};

// ---------- download state store ----------
let downloadItems = [];
let didHavePending = false;
let lastDoneAt = 0;
const subscribers = new Set();
const setItems = (items) => {
    downloadItems = items;
    subscribers.forEach((fn) => { try { fn(items); } catch (e) { } });
};
const useItems = () => {
    const [items, setLocal] = R.useState(downloadItems);
    R.useEffect(() => {
        const fn = (it) => setLocal(it);
        subscribers.add(fn);
        fn(downloadItems);
        return () => { subscribers.delete(fn); };
    }, []);
    return items;
};

const onAllDone = () => {
    const now = Date.now();
    if (now - lastDoneAt < 30000) return;
    lastDoneAt = now;
    logInfo("All downloads finished");
    // 不弹"全部下载已完成"提示（Steam 自身会提示）；只处理自动睡眠
    try {
        callable("on_all_done")().then((r) => {
            if (r && r.slept) {
                toaster.toast({ title: "下载助手", body: "下载完成，即将睡眠" });
            }
            else if (r && r.reason === "game_running") {
                toaster.toast({ title: "下载助手", body: "有游戏正在运行，跳过睡眠" });
            }
        }).catch(() => { });
    }
    catch (e) { logInfo("on_all_done call failed: " + e); }
};

if (!window.__dlhRegistered) {
    window.__dlhRegistered = true;
    try {
        SteamClient.Downloads.RegisterForDownloadItems((isInitial, groups) => {
            const arr = Array.isArray(groups) ? groups : [];
            let data = arr;
            if (arr.length > 0 && arr[0] && arr[0].item_data !== undefined) {
                const local = arr.find((g) => g && g.remote_client_id === "0");
                data = local ? (local.item_data || []) : [];
            }
            const pending = data.filter((d) => d && !d.completed);
            setItems(pending);
            if (didHavePending && pending.length === 0) onAllDone();
            didHavePending = pending.length > 0;
        });
    }
    catch (e) { logInfo("RegisterForDownloadItems failed: " + e); }
}

const queuedItems = () => downloadItems.filter((d) => d && !d.completed && (d.queue_index ?? -1) >= 0);

const runBatch = (kind) => {
    const all = downloadItems.filter((d) => d && !d.completed);
    const target = kind === "resume" ? all : all.filter((d) => (d.queue_index ?? -1) >= 0);
    if (target.length === 0) {
        toaster.toast({ title: "下载助手", body: kind === "resume" ? "没有未完成的下载" : "当前没有排队中的下载" });
        return kind === "resume" ? "没有未完成的下载" : "没有排队中的下载";
    }
    let ok = 0;
    for (const d of target) {
        try {
            if (kind === "resume") SteamClient.Downloads.ResumeAppUpdate(d.appid, "0");
            else SteamClient.Downloads.RemoveFromDownloadList(d.appid, "0");
            ok++;
        }
        catch (e) { logInfo(`batch ${kind} ${d.appid} failed: ${e}`); }
    }
    const label = kind === "resume" ? "恢复" : "移除";
    if (ok === 0) {
        toaster.toast({ title: "下载助手", body: `批量${label}失败` });
        return `批量${label}失败`;
    }
    toaster.toast({ title: "下载助手", body: `已${label} ${ok} 个下载` });
    return `已${label} ${ok} 个`;
};

const appName = (appid) => {
    try {
        const o = window.appStore ? window.appStore.GetAppOverviewByAppID(appid) : null;
        return (o && (o.display_name || o.localized_name)) || String(appid);
    }
    catch (e) { return String(appid); }
};

// ---------- QAM panel ----------
const Panel = () => {
    const items = useItems();
    const [autoSleep, setAutoSleep] = R.useState(null);
    const [busy, setBusy] = R.useState(false);
    R.useEffect(() => {
        try {
            callable("get_settings")().then((s) => {
                setAutoSleep(!!(s && s.auto_sleep));
            }).catch(() => setAutoSleep(false));
        }
        catch (e) { setAutoSleep(false); }
    }, []);
    const toggleAs = (v) => {
        setAutoSleep(v);
        try { callable("set_auto_sleep")(v).catch(() => { }); } catch (e) { }
    };
    const act = (kind) => {
        setBusy(true);
        runBatch(kind);
        setTimeout(() => setBusy(false), 900);
    };
    return J.jsxs(J.Fragment, { children: [
        J.jsxs(D.PanelSection, { title: `下载队列（排队 ${items.length} 个）`, children: [
            J.jsx(D.PanelSectionRow, { children: J.jsxs(D.ButtonItem, { layout: "below", disabled: busy, onClick: () => act("resume"), children: ["全部开始"] }) }),
            J.jsx(D.PanelSectionRow, { children: J.jsxs(D.ButtonItem, { layout: "below", disabled: busy, onClick: () => act("remove"), children: ["全部移除"] }) }),
            items.length > 0 && J.jsx(D.PanelSectionRow, { children: J.jsx("span", { style: { fontSize: "12px", color: "#8b929a" }, children: items.map((d) => appName(d.appid)).join("、") }) }),
        ] }),
        J.jsxs(D.PanelSection, { title: "设置", children: [
            J.jsx(D.PanelSectionRow, { children: J.jsx(D.ToggleField, {
                label: "下载完成后自动睡眠",
                checked: autoSleep === null ? false : autoSleep,
                onChange: toggleAs,
            }) }),
            J.jsx(D.PanelSectionRow, { children: J.jsx("span", { style: { fontSize: "11px", color: "#8b929a" }, children: "睡眠前检查游戏是否在运行；插着显卡坞时睡眠可能卡死。" }) }),
        ] }),
    ] });
};

// ---------- plugin entry ----------
var index = definePlugin(() => {
    logInfo("Download Helper plugin initialized");
    return {
        title: "下载助手",
        content: J.jsx(Panel, {}),
        icon: SP_JSX.jsx("span", { style: { fontSize: 20, lineHeight: "20px" } }, "⬇️"),
    };
});

export { index as default };
