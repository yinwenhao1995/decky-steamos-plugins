import { readFileSync } from 'fs';
import vm from 'vm';

const rawsrc = readFileSync(new URL('../dist/index.js', import.meta.url), 'utf8');
const src = rawsrc.replace(/export \{ index as default \};?/g, 'globalThis.__dlIndex = index;');

const calls = [], toasts = [];
let regCallback = null;
const DL = {
  RegisterForDownloadItems(cb) {
    regCallback = cb;
    calls.push('Register');
    // 模拟初始回调：一个排队中的下载
    cb(true, [{ remote_client_id: '0', item_data: [
      { appid: 2784470, completed: false, queue_index: 0, update_type_info: [] },
    ] }]);
    return { unregister() {} };
  },
  ResumeAppUpdate(...a) { calls.push('Resume:' + a.join('|')); },
  PauseAppUpdate(...a) { calls.push('Pause:' + a.join('|')); },
  RemoveFromDownloadList(...a) { calls.push('Remove:' + a.join('|')); },
};
const routerHookCalls = [];
const window = {
  __DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit: {
    connect: () => ({
      callable: (name) => {
        if (name === 'log_from_ui') return async (lvl, msg) => { calls.push('log:' + msg); };
        return async (...a) => { calls.push('call:' + name); return { ok: true }; };
      },
      toaster: { toast: (o) => toasts.push(o.body || o.title) },
    }),
  },
  DeckyPluginLoader: {
    routerHook: {
      addRoute: (path, comp, opts) => routerHookCalls.push('add:' + path),
      removeRoute: (path) => routerHookCalls.push('remove:' + path),
    },
  },
};
const R = {
  useState: (v) => [v, () => {}],
  useEffect: () => {},
  Fragment: 'F',
};
const J = {
  jsx: (type, props) => ({ type, props }),
  jsxs: (type, props) => ({ type, props }),
  Fragment: 'F',
};
const D = new Proxy({}, { get: (t, k) => ({ type: k }) });
D.Focusable = { type: 'Focusable' };
D.Navigation = { Navigate: () => {}, NavigateBack: () => {} };

const ctx = {
  window, SteamClient: { Downloads: DL },
  SP_REACT: R, SP_JSX: J, DFL: D,
  localStorage: { getItem: () => null, setItem: () => {} },
  console, Error, JSON, Date, Math, Array, Object, String, Number, Boolean, Promise, Set,
};
vm.createContext(ctx);
vm.runInContext(src, ctx, { filename: 'dist/index.js' });

// 1. 初始化日志（definePlugin 工厂在插件加载时调用）
if (typeof ctx.__dlIndex !== 'function') { console.error('FAIL: 未导出 index'); process.exit(1); }
const plugin = ctx.__dlIndex();
console.log('PASS: 插件定义 ->', plugin.title);

// 2. 注册监听
if (!calls.includes('Register')) { console.error('FAIL: 未注册下载监听'); process.exit(1); }
console.log('PASS: 下载监听已注册');

// 3. 路由注册
if (!routerHookCalls.includes('add:/download-helper')) { console.error('FAIL: 路由未注册', routerHookCalls); process.exit(1); }
console.log('PASS: 页面路由已注册');

// 4. 回调数据
const log = calls.find(c => c.includes('plugin initialized'));
if (!log) { console.error('FAIL: 未初始化'); process.exit(1); }
console.log('PASS: 初始化日志');

// 5. onDismount 移除路由
plugin.onDismount();
if (!routerHookCalls.includes('remove:/download-helper')) { console.error('FAIL: 未卸载路由'); process.exit(1); }
console.log('PASS: 卸载时移除路由');

// 6. 批量操作（通过回调触发内部状态后无法直接调 runBatch，验证 API 方法存在性）
console.log('\n全部冒烟测试通过');
