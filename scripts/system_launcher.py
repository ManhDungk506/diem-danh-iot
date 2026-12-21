"""One local supervisor for FastAPI, Vite, Caddy and the signed Quick Tunnel."""
import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
import webbrowser

import requests

import quick_tunnel as qt
from server_config import HOST, publish_config, settings, sign_config, signing_key

FRONTEND = qt.ROOT / "frontend"
DELAYS = (2, 5, 10, 20, 30)
RENEW_AFTER = 6 * 3600
DNS_INITIAL_DELAY = 12
DNS_WAIT_LIMIT = 300


def isolated_config(stack):
    # Leave running development services, Caddy autosave, Vite cache and real data alone.
    temp = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="attendance-")))
    with ExitStack() as sockets:
        ports = []
        for _ in range(3):
            sock = sockets.enter_context(socket.socket())
            sock.bind(("127.0.0.1", 0))
            ports.append(sock.getsockname()[1])
    api, proxy, _ = ports
    config = temp / "Caddyfile"
    rules = qt.CONFIG.read_text(encoding="utf-8").replace(":8081", f":{proxy}").replace(":8000", f":{api}")
    config.write_text("{\n\tadmin off\n\tpersist_config off\n}\n" + rules, encoding="utf-8")
    env = dict(os.environ, DATABASE_URL="sqlite:///" + (temp / "test.db").as_posix(),
               SECRET_KEY=secrets.token_hex(32), CARD_READER_KEY=secrets.token_hex(32),
               CARD_READER_CODE="TEST_READER",
               UPLOAD_DIR=str(temp / "faces"), APPDATA=str(temp),
               XDG_DATA_HOME=str(temp), XDG_CONFIG_HOME=str(temp),
               ATTENDANCE_API_TARGET=f"http://127.0.0.1:{api}", ATTENDANCE_VITE_CACHE=str(temp / "vite"))
    return config, env, ports


def check_ports(ports):
    for port in ports:
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                raise RuntimeError(f"Port {port} is busy. Stop the previous launcher first.") from None


def wait_ready(http, process, url, seconds=40):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Service exited during startup.")
        try:
            if http.get(url, timeout=3, allow_redirects=False).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError(f"Not ready: {url}")


class Service:
    def __init__(self, name, args, cwd, ready):
        self.name, self.args, self.cwd, self.ready = name, args, cwd, ready
        self.process = None
        self.crashes = 0
        self.started = 0

    def stop(self):
        if self.process:
            qt.stop(self.process)
            self.process = None

    def ensure(self, http, env):
        if self.process and self.process.poll() is None:
            return
        while True:
            if self.process:
                if time.monotonic() - self.started > 120:
                    self.crashes = 0
                if self.crashes >= len(DELAYS):
                    raise RuntimeError(f"{self.name} repeatedly crashed. Check logs above.")
                print(f"[RESTART] {self.name}")
                time.sleep(DELAYS[self.crashes])
                self.crashes += 1
            self.started = time.monotonic()
            self.process = subprocess.Popen(self.args, cwd=self.cwd, env=env)
            try:
                if self.ready:
                    wait_ready(http, self.process, self.ready)
            except RuntimeError:
                if not self.crashes:
                    raise
                qt.stop(self.process)
                continue
            print(f"[OK] {self.name}")
            return


class Tunnel:
    def __init__(self, binary, device, token, key):
        self.binary, self.device, self.token, self.key = binary, device, token, key
        self.process = self.payload = self.url = None
        self.pending_url = None
        self.dns_deadline = 0
        self.next_check = self.next_publish = self.next_connect = 0
        self.failures = self.retries = self.publish_retries = 0

    def stop(self):
        if self.process:
            qt.stop(self.process)
        self.process = self.payload = self.url = self.pending_url = None

    def connect(self):
        self.process = subprocess.Popen(
            [self.binary, "tunnel", "--protocol", "http2", "--url", qt.ORIGIN],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        url = qt.tunnel_url(self.process)
        if not HOST.fullmatch(url):
            raise RuntimeError("Unexpected Quick Tunnel URL.")
        # Avoid caching NXDOMAIN by querying a newly allocated name too early.
        # Keep supervising the local services while DNS catches up.
        self.pending_url = url
        now = time.monotonic()
        self.dns_deadline = now + DNS_WAIT_LIMIT
        self.next_check = now + DNS_INITIAL_DELAY
        print(f"[WAIT] New Quick Tunnel. First DNS check in {DNS_INITIAL_DELAY}s.")

    def verify_pending(self, http):
        url = self.pending_url
        try:
            socket.getaddrinfo(urlsplit(url).hostname, 443, type=socket.SOCK_STREAM)
        except socket.gaierror:
            now = time.monotonic()
            if now >= self.dns_deadline:
                raise RuntimeError("Quick Tunnel DNS unavailable for 5 minutes. Check laptop DNS.")
            self.next_check = min(now + 15, self.dns_deadline)
            print("[WAIT] DNS not ready. Keeping this tunnel open. V6 has not been updated.")
            return
        qt.check_routes(http, url, [self.process], 90)
        self.url = url
        self.pending_url = None
        self.next_check = time.monotonic() + 60
        self.failures = self.retries = self.publish_retries = self.next_publish = 0
        print("[OK] HTTPS and route checks")

    def tick(self, http):
        now = time.monotonic()
        if now < self.next_connect:
            return
        try:
            if self.process and self.process.poll() is not None:
                self.stop()
                raise RuntimeError("cloudflared exited.")
            if not self.process:
                self.connect()
                return
            if self.pending_url:
                if now < self.next_check:
                    return
                self.verify_pending(http)
                if self.pending_url:
                    return
            elif now >= self.next_check:
                try:
                    qt.check_routes(http, self.url, [self.process], 6)
                    self.failures = 0
                    self.next_check = time.monotonic() + 60
                except RuntimeError:
                    self.failures += 1
                    if self.failures >= 3:
                        raise
                    self.next_check = time.monotonic() + 15
                    print("[WAIT] Checking tunnel recovery...")
                    return
        except (RuntimeError, OSError) as error:
            self.stop()
            delay = DELAYS[min(self.retries, len(DELAYS) - 1)]
            self.retries += 1
            self.next_connect = time.monotonic() + delay
            print(f"[WAIT] {error} Retry tunnel in {delay}s.")
            return

        if self.failures or time.monotonic() < self.next_publish:
            return
        if self.payload is None:
            self.payload = sign_config(self.key, self.device, self.url)
        try:
            publish_config(http, self.token, self.payload)
        except RuntimeError as error:
            # Preserve a working tunnel even if V6 hasn't been created yet.
            delay = DELAYS[min(self.publish_retries, len(DELAYS) - 1)]
            self.publish_retries += 1
            self.next_publish = time.monotonic() + delay
            print(f"[WAIT] {error} Retry V6 in {delay}s.")
            self.payload = None
            return
        self.next_publish = time.monotonic() + RENEW_AFTER
        self.payload = None
        self.publish_retries = 0
        print("[READY] HTTPS + Blynk V6 verified. Keep this window open. Ctrl+C to stop.")


def run(check=False, browser=True):
    with ExitStack() as stack:
        launch(stack, check, browser)


def launch(stack, check, browser):
    caddy = qt.find_tool("caddy", Path.home() / "Downloads/caddy_windows_amd64.exe")
    node = qt.find_tool("node")
    vite = FRONTEND / "node_modules/vite/bin/vite.js"
    if not vite.is_file():
        raise RuntimeError("Missing Vite. Run npm ci in frontend.")
    if check:
        config, env, ports = isolated_config(stack)
    else:
        config, env, ports = qt.CONFIG, None, [8000, 8081, 5173]
        check_ports([*ports, 2019])
        binary = qt.find_tool("cloudflared", Path("C:/Program Files (x86)/cloudflared/cloudflared.exe"))
        device, token = settings()
        tunnel = Tunnel(binary, device, token, signing_key())
    api_port, proxy_port, web_port = ports
    cfg = ["--config", str(config), "--adapter", "caddyfile"]
    subprocess.run([caddy, "validate", *cfg], check=True, env=env)
    web = f"http://127.0.0.1:{web_port}"
    origin = f"http://127.0.0.1:{proxy_port}"
    api = Service("FastAPI + DB + AI", [sys.executable, "-m", "uvicorn", "app.main:app",
                  "--host", "127.0.0.1", "--port", str(api_port), "--no-proxy-headers"],
                  qt.BACKEND, f"http://127.0.0.1:{api_port}/health/ready")
    ui = Service("React", [node, str(vite), "--host", "127.0.0.1", "--port", str(web_port), "--strictPort"],
                 FRONTEND, web)
    proxy = Service("Caddy", [caddy, "run", *cfg], qt.ROOT, None)
    with requests.Session() as http:
        http.trust_env = False
        for service in [api, ui, proxy]:
            stack.callback(service.stop)
        if not check:
            stack.callback(tunnel.stop)
        first = True
        while True:
            api.ensure(http, env)
            ui.ensure(http, env)
            if not proxy.process or proxy.process.poll() is not None:
                proxy.ensure(http, env)
                qt.check_routes(http, origin, [api.process, proxy.process], 20)
            if first:
                print(f"[LOCAL] {web}  |  Reader proxy OK")
                if check:
                    qt.check_routes(http, web, [ui.process, api.process], 8, backend_only=True)
                    headers = {"X-Reader-Code": env["CARD_READER_CODE"], "X-Reader-Key": env["CARD_READER_KEY"]}
                    reply = http.get(origin + qt.STATUS, headers=headers, timeout=5, allow_redirects=False)
                    if reply.status_code != 200 or reply.json().get("online") is not True:
                        raise RuntimeError("Test reader could not authenticate through Caddy.")
                    if http.get(origin + "/health/ready", timeout=3, allow_redirects=False).status_code != 404:
                        raise RuntimeError("Caddy should block local health checks.")
                    print("[OK] Test reader authenticated, health and admin routes blocked.")
                    print("[OK] Isolated check passed. No tunnel or Blynk update.")
                    return
                if browser:
                    webbrowser.open(web)
                first = False
            tunnel.tick(http)
            time.sleep(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Test local services without a public tunnel.")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        run(args.check, not args.no_browser)
    except KeyboardInterrupt:
        print("Stopped.")
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"[ERROR] {error}")
