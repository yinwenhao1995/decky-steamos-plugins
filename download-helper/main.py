import decky
import subprocess
import threading
import json
import time
import os
import socket
import struct
import base64
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

CDP_PORT = 8080
HTTP_PORT = 8765

# Injected into the "Steam 大屏幕模式" webview: adds buttons on the downloads page.
# Placeholder args: %(port)d, %(sleep_on)d
INJECT_SCRIPT = r"""
(function () {
    if (window.__DLH_READY) return;
    window.__DLH_READY = true;
    var PORT = %(port)d;
    var SLEEP_ON = %(sleep_on)d === 1;
    var BOX = 'dsh-dlh-buttons';
    var sleepBtn = null;

    function setSleepLabel() {
        if (!sleepBtn) return;
        sleepBtn.textContent = SLEEP_ON ? '下载后睡眠：开' : '下载后睡眠：关';
        sleepBtn.style.background = SLEEP_ON ? '#1a9fff' : 'rgba(61,68,80,0.95)';
        sleepBtn.style.color = '#fff';
    }
    function toggleSleep() {
        SLEEP_ON = !SLEEP_ON;
        setSleepLabel();
        fetch('http://127.0.0.1:' + PORT + '/sleep', { mode: 'no-cors' }).catch(function () {});
    }
    function mk(label, onClick, style) {
        var b = document.createElement('button');
        b.type = 'button';
        b.textContent = label;
        b.style.cssText = 'flex:1 1 0!important;min-width:0!important;height:48px!important;padding:0 16px!important;margin:0!important;border:0!important;border-radius:4px!important;font-size:16px!important;font-weight:600!important;line-height:48px!important;font-family:"Motiva Sans",Helvetica,sans-serif!important;cursor:pointer;transition:filter .1s;';
        if (style === 'primary') {
            b.style.background = '#1a9fff';
            b.style.color = '#fff';
        } else if (style === 'secondary') {
            b.style.background = 'rgba(255,255,255,0.08)';
            b.style.color = 'rgb(220,226,232)';
        } else if (style === 'sleep') {
            b.style.background = 'rgba(61,68,80,0.95)';
            b.style.color = '#fff';
        }
        b.addEventListener('mouseenter', function () { b.style.filter = 'brightness(1.2)'; });
        b.addEventListener('mouseleave', function () { b.style.filter = 'none'; });
        b.addEventListener('click', onClick);
        return b;
    }
    function findAnchor() {
        var h3s = document.querySelectorAll('h3');
        for (var i = 0; i < h3s.length; i++) {
            var t = (h3s[i].textContent || '');
            if ((t.indexOf('即将进行') >= 0 || t.indexOf('Upcoming') >= 0) && h3s[i].getBoundingClientRect().height > 0) {
                return h3s[i];
            }
        }
        return null;
    }
    function inject() {
        if (document.getElementById(BOX)) return;
        var anchor = findAnchor();
        if (!anchor || !anchor.parentElement) return;
        var box = document.createElement('div');
        box.id = BOX;
        box.style.cssText = 'display:flex!important;flex-wrap:nowrap!important;align-items:center!important;gap:12px!important;margin:8px 0 12px!important;width:100%%!important;';
        box.appendChild(mk('全部开始', function (e) {
            e.stopPropagation();
            fetch('http://127.0.0.1:' + PORT + '/resume', { mode: 'no-cors' }).catch(function () {});
        }, 'primary'));
        box.appendChild(mk('全部移除', function (e) {
            e.stopPropagation();
            fetch('http://127.0.0.1:' + PORT + '/remove', { mode: 'no-cors' }).catch(function () {});
        }, 'secondary'));
        sleepBtn = mk('下载后睡眠：关', function (e) { e.stopPropagation(); toggleSleep(); }, 'sleep');
        box.appendChild(sleepBtn);
        setSleepLabel();
        anchor.parentElement.insertBefore(box, anchor);
    }
    var mo = new MutationObserver(function () { try { inject(); } catch (e) {} });
    mo.observe(document.documentElement, { childList: true, subtree: true });
    setInterval(inject, 1500);
    inject();
})();
"""


class _WS:
    """Minimal WebSocket client for the Chrome DevTools Protocol."""

    def __init__(self, url):
        assert url.startswith("ws://"), url
        rest = url[5:]
        hostport, _, path = rest.partition("/")
        host, _, port = hostport.partition(":")
        self.sock = socket.create_connection((host, int(port or 80)), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            "GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n" % (path, hostport, key)
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("ws handshake closed")
            buf += chunk
        head = buf.split(b"\r\n\r\n", 1)[0]
        if b"101" not in head.split(b"\r\n")[0]:
            raise ConnectionError("ws handshake failed: " + head[:120].decode(errors="replace"))
        self._buf = buf.split(b"\r\n\r\n", 1)[1]
        self._id = 0

    def _read_exact(self, n):
        while len(self._buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("ws closed")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def send_text(self, text):
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        ln = len(payload)
        if ln < 126:
            header.append(0x80 | ln)
        elif ln < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", ln)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", ln)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def recv_text(self):
        while True:
            b1 = self._read_exact(1)[0]
            b2 = self._read_exact(1)[0]
            opcode = b1 & 0x0F
            ln = b2 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._read_exact(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._read_exact(8))[0]
            if b2 & 0x80:
                mask = self._read_exact(4)
                raw = self._read_exact(ln)
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(raw))
            else:
                payload = self._read_exact(ln)
            if opcode == 0x8:
                raise ConnectionError("ws close frame")
            if opcode in (0x1, 0x2):
                return payload.decode("utf-8", errors="replace")

    def request(self, method, params=None, timeout=10):
        self._id += 1
        msg_id = self._id
        self.send_text(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.sock.settimeout(max(0.5, deadline - time.time()))
            raw = self.recv_text()
            try:
                data = json.loads(raw)
            except Exception:
                continue
            if data.get("id") == msg_id:
                return data
        raise TimeoutError("cdp timeout")

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def _settings_path():
    base = os.environ.get("DECKY_PLUGIN_DATA_DIR") or "/home/deck/homebrew/data/Download Helper"
    try:
        os.makedirs(base, exist_ok=True)
    except Exception:
        pass
    return os.path.join(base, "settings.json")


def _load_settings():
    try:
        with open(_settings_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
            return {"auto_sleep": bool(data.get("auto_sleep", False))}
    except Exception:
        return {"auto_sleep": False}


def _save_settings(s):
    try:
        with open(_settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f)
    except Exception as e:
        decky.logger.error("[dlh] save settings failed: %s" % e)


settings = _load_settings()


def _cdp_tab(title_kw="大屏幕"):
    try:
        data = json.loads(
            urllib.request.urlopen("http://127.0.0.1:%d/json/list" % CDP_PORT, timeout=5).read()
        )
    except Exception as e:
        decky.logger.warning("[dlh] cdp unavailable: %s" % e)
        return None
    for t in data:
        if title_kw in (t.get("title") or ""):
            return t
    for t in data:
        if "index.html" in (t.get("url") or ""):
            return t
    return None


def _cdp_eval(ws_url, expression, timeout=15):
    ws = _WS(ws_url)
    try:
        return ws.request(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
            timeout=timeout,
        )
    finally:
        ws.close()


def _inject_buttons():
    tab = _cdp_tab()
    if not tab:
        decky.logger.warning("[dlh] gamepadui tab not found, skip injection")
        return False
    script = INJECT_SCRIPT % {"port": HTTP_PORT, "sleep_on": 1 if settings.get("auto_sleep") else 0}
    try:
        ws = _WS(tab["webSocketDebuggerUrl"])
        try:
            ws.request("Page.enable", timeout=8)
            # clear any previous injection so the new version replaces it
            ws.request("Runtime.evaluate", {"expression": "try{window.__DLH_READY=false;var b=document.getElementById('dsh-dlh-buttons');if(b)b.remove();}catch(e){}", "returnByValue": True}, timeout=8)
            ws.request("Page.addScriptToEvaluateOnNewDocument", {"source": script}, timeout=8)
            ws.request("Runtime.evaluate", {"expression": script, "returnByValue": True}, timeout=10)
        finally:
            ws.close()
        decky.logger.info("[dlh] download page buttons injected")
        return True
    except Exception as e:
        decky.logger.error("[dlh] injection failed: %s" % e)
        return False


def _batch(kind):
    """Run a batch action in the SharedJSContext (where SteamClient.Downloads lives)."""
    try:
        data = json.loads(
            urllib.request.urlopen("http://127.0.0.1:%d/json/list" % CDP_PORT, timeout=5).read()
        )
        tab = None
        for t in data:
            if (t.get("title") or "") == "SharedJSContext":
                tab = t
                break
        if not tab:
            return -1
        js = r"""
        (function () {
            return new Promise(function (resolve) {
                try {
                    var reg = SteamClient.Downloads.RegisterForDownloadItems(function (initial, groups) {
                        try { reg.unregister(); } catch (e) {}
                        var arr = Array.isArray(groups) ? groups : [];
                        var local = arr.filter(function (g) { return g && g.remote_client_id === '0'; })[0];
                        var items = local ? (local.item_data || []) : arr;
                        var ok = 0;
                        items.forEach(function (d) {
                            if (!d || d.completed) return;
                            try {
                                if ('%s' === 'resume') SteamClient.Downloads.ResumeAppUpdate(d.appid, '0');
                                else if ('%s' === 'remove') SteamClient.Downloads.RemoveFromDownloadList(d.appid, '0');
                                ok++;
                            } catch (e) {}
                        });
                        resolve(ok);
                    });
                    setTimeout(function () { resolve(-2); }, 4000);
                } catch (e) { resolve(-3); }
            });
        })()
        """ % (kind, kind)
        resp = _cdp_eval(tab["webSocketDebuggerUrl"], js)
        val = ((resp or {}).get("result") or {}).get("result") or {}
        return val.get("value")
    except Exception as e:
        decky.logger.error("[dlh] batch %s failed: %s" % (kind, e))
        return -4


def _sleep_now():
    try:
        game = _game_running()
        if game.get("running"):
            return {"slept": False, "reason": "game_running"}
        subprocess.Popen(["systemctl", "suspend"])
        return {"slept": True}
    except Exception as e:
        return {"slept": False, "reason": str(e)}


def _game_running():
    try:
        out = subprocess.run(
            ["bash", "-c", "ps -eo args | grep -E 'SteamLaunch AppId=|/proton/|reaper AppId=' | grep -v grep"],
            capture_output=True, text=True, timeout=5,
        )
        lines = [l.strip() for l in out.stdout.splitlines() if l.strip()]
        return {"running": len(lines) > 0, "detail": lines[:8]}
    except Exception as e:
        return {"running": False, "error": str(e)}


class _Handler(BaseHTTPRequestHandler):
    def _json(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        try:
            if path in ("/resume", "/remove"):
                kind = path[1:]
                result = _batch(kind)
                decky.logger.info("[dlh] %s -> %s" % (kind, result))
                self._json({"ok": result != -1, "handled": result})
            elif path == "/sleep":
                settings["auto_sleep"] = not settings.get("auto_sleep")
                _save_settings(settings)
                decky.logger.info("[dlh] auto_sleep -> %s" % settings["auto_sleep"])
                self._json({"auto_sleep": settings["auto_sleep"]})
            elif path == "/sleep/status":
                self._json({"auto_sleep": settings.get("auto_sleep", False)})
            else:
                self._json({"error": "unknown"})
        except Exception as e:
            decky.logger.error("[dlh] http handler error: %s" % e)
            try:
                self._json({"error": str(e)})
            except Exception:
                pass

    def log_message(self, *a):
        pass


def _start_http():
    try:
        srv = HTTPServer(("127.0.0.1", HTTP_PORT), _Handler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        decky.logger.info("[dlh] http bridge on 127.0.0.1:%d" % HTTP_PORT)
    except OSError as e:
        decky.logger.error("[dlh] http bridge failed: %s" % e)


class Plugin:
    async def log_from_ui(self, level: str, message: str) -> dict:
        log_func = getattr(decky.logger, level.lower(), decky.logger.info)
        log_func("[UI] %s" % message)
        return {"success": True}

    async def get_settings(self) -> dict:
        return {"auto_sleep": settings.get("auto_sleep", False)}

    async def set_auto_sleep(self, value: bool) -> dict:
        settings["auto_sleep"] = bool(value)
        _save_settings(settings)
        return {"auto_sleep": settings["auto_sleep"]}

    async def on_all_done(self) -> dict:
        """Called by the frontend when every download finished."""
        if not settings.get("auto_sleep"):
            return {"slept": False, "reason": "disabled"}
        return _sleep_now()

    async def check_game_running(self) -> dict:
        return _game_running()

    async def sleep_after_downloads(self) -> dict:
        if not settings.get("auto_sleep"):
            return {"ok": False, "reason": "disabled"}
        r = _sleep_now()
        return {"ok": r.get("slept", False), "reason": r.get("reason", "")}

    async def inject_download_buttons(self) -> dict:
        return {"ok": _inject_buttons()}

    async def _main(self):
        decky.logger.info("Download Helper plugin loaded")
        _start_http()
        for i in range(6):
            try:
                if _inject_buttons():
                    break
            except Exception as e:
                decky.logger.warning("[dlh] inject retry %d: %s" % (i, e))
            time.sleep(5)

    async def _unload(self):
        decky.logger.info("Download Helper plugin unloaded")
