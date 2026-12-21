"""Launch the reader-only Quick Tunnel on Windows. Ctrl+C stops only our processes."""
import argparse
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import socket
import subprocess
import sys
from threading import Thread
import time
from contextlib import ExitStack

import requests


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
CONFIG = ROOT / "scripts/Caddyfile.reader"
SECRETS = ROOT / "hardware/esp32/IoT_Attendance_System/include/secrets.h"
ORIGIN = "http://127.0.0.1:8081"
HOST = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com\b")
STATUS = "/api/v1/attendance/esp32/status"


def find_tool(name, *paths):
    for path in paths:
        if path.is_file():
            return str(path)
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"Khong tim thay {name}.")
    return found


def stop(process):
    if process.poll() is None:
        process.terminate()
    process.wait(timeout=10)


def launch(stack, args, **options):
    process = subprocess.Popen(args, **options)
    stack.callback(stop, process)
    return process


def tunnel_url(tunnel, seconds=45):
    # A full Windows stdout pipe blocks cloudflared while it is still connecting.
    # Drain it for the lifetime of the tunnel, including during the HTTPS probes.
    urls = Queue()

    def read_log():
        found = False
        for line in tunnel.stdout:
            print(line.rstrip(), flush=True)
            if not found:
                match = HOST.search(line)
                if match:
                    urls.put(match[0])
                    found = True
        urls.put(None)

    Thread(target=read_log, daemon=True).start()
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            url = urls.get(timeout=0.5)
        except Empty:
            continue
        if url is None:
            raise RuntimeError("cloudflared da dung truoc khi cap URL. Kiem tra log phia tren.")
        return url
    raise RuntimeError("Cloudflare chua cap URL. Kiem tra mang va log phia tren.")


def check_routes(http, url, processes, seconds, *, backend_only=False):
    # No credentials, student data or camera images leave this script.
    deadline = time.monotonic() + seconds
    next_notice = time.monotonic() + 5
    reason = "chua co phan hoi"
    checks = [(STATUS, 403)]
    if not backend_only:
        checks.extend([("/docs", 404), ("/api/v1/students", 404)])
    while time.monotonic() < deadline:
        if any(p.poll() is not None for p in processes):
            raise RuntimeError("Dich vu da dung. Kiem tra log phia tren.")
        try:
            for path, expected in checks:
                response = http.get(url + path, timeout=4, allow_redirects=False)
                if response.status_code >= 500:
                    reason = f"{path} HTTP {response.status_code}"
                    break  # startup or DNS propagation
                if response.status_code != expected:
                    raise RuntimeError(f"{path} HTTP {response.status_code}, can {expected}.")
            else:
                return
        except (requests.ConnectionError, requests.Timeout) as error:
            reason = str(error)
        if time.monotonic() >= next_notice:
            print(f"[WAIT] {url}: {reason}")
            next_notice = time.monotonic() + 10
        time.sleep(1)
    raise RuntimeError(f"Het thoi gian cho {url}: {reason}. Chua cap nhat secrets.h.")


def set_origin(path, url):
    if not HOST.fullmatch(url):
        raise ValueError("URL Quick Tunnel khong hop le.")
    # Preserve the token, Wi-Fi settings, comments and original line endings.
    content = path.read_bytes()
    for name, value in [(b"SERVER_BASE_URL", b'"' + url.encode("ascii") + b'"'),
                        (b"ALLOW_LAN_HTTP", b"0")]:
        pattern = rb'(?m)^([ \t]*#define[ \t]+' + name + rb'[ \t]+)("[^\r\n"]*"|[01])(?=[ \t\r]|$)'
        content, count = re.subn(pattern, lambda m: m[1] + value, content)
        if count != 1:
            raise RuntimeError("Kiem tra khai bao " + name.decode() + " trong secrets.h.")
    tmp = path.with_name(".secrets.h.tmp")
    output = tmp.open("xb")
    try:
        with output:
            output.write(content)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check local services only, then exit.")
    parser.add_argument("--http2", action="store_true", help="Use HTTP/2 over TCP instead of QUIC.")
    args = parser.parse_args()
    caddy = find_tool("caddy", Path.home() / "Downloads/caddy_windows_amd64.exe")
    if not args.check:
        cloudflared = find_tool("cloudflared", Path("C:/Program Files (x86)/cloudflared/cloudflared.exe"))
        if not SECRETS.is_file():
            raise RuntimeError("Thieu include/secrets.h.")
    for port in (8000, 8081, 2019):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                raise RuntimeError(f"Cong {port} dang ban. Dung backend/Caddy cu bang Ctrl+C truoc.")

    cfg = ["--config", str(CONFIG), "--adapter", "caddyfile"]
    subprocess.run([caddy, "validate", *cfg], check=True)
    with ExitStack() as stack:
        http = stack.enter_context(requests.Session())
        http.trust_env = False
        api = launch(stack, [sys.executable, "-m", "uvicorn", "app.main:app", "--host",
                             "127.0.0.1", "--port", "8000", "--no-proxy-headers"], cwd=BACKEND)
        check_routes(http, "http://127.0.0.1:8000", [api], 30, backend_only=True)
        proxy = launch(stack, [caddy, "run", *cfg])
        check_routes(http, ORIGIN, [api, proxy], 30)
        print("[OK] Local API + Caddy: 403 / 404 / 404")
        if args.check:
            return

        command = [cloudflared, "tunnel"]
        if args.http2:
            command.extend(["--protocol", "http2"])
        tunnel = launch(stack, [*command, "--url", ORIGIN],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                        encoding="utf-8", errors="replace")
        url = tunnel_url(tunnel)
        check_routes(http, url, [api, proxy, tunnel], 90)
        set_origin(SECRETS, url)
        print("[READY] HTTPS OK. Da cap nhat secrets.h. Giu cua so nay mo. Ctrl+C de dung.")
        while all(p.poll() is None for p in (api, proxy, tunnel)):
            time.sleep(1)
        raise RuntimeError("Dich vu da dung. Khong nap firmware voi URL cu.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Da dung.")
    except (RuntimeError, OSError, subprocess.SubprocessError, requests.RequestException) as error:
        sys.exit(f"[ERROR] {error}")
