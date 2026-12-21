"""Sign Quick Tunnel announcements. Only the DER public key goes into the firmware."""
import base64
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode, urlsplit

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

ROOT = Path(__file__).resolve().parents[1]
KEY_DIR = ROOT / "backend/.reader-signing"
INCLUDE = ROOT / "hardware/esp32/IoT_Attendance_System/include"
HOST = re.compile(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.trycloudflare\.com")
REGION = re.compile(r"(?:[a-z0-9-]+\.)?blynk\.cloud")
STREAM = "v6"


def _read_key(path):
    # On Windows, Path.exists() can also be false if access is denied.
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _create_key_file(path, data):
    try:
        with path.open("xb") as out:
            out.write(data)
    except FileExistsError:
        # Another launcher may have provisioned the pair in the meantime.
        return path.read_bytes()
    return data


def signing_key(directory=KEY_DIR):
    try:
        return _load_or_create_pair(directory)
    except PermissionError:
        raise RuntimeError(
            f"Access denied to {directory}. Check the Windows account's permissions "
            "on the folder, private.pem and public.der. Do not delete the keys."
        ) from None


def _load_or_create_pair(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    private = directory / "private.pem"
    public = directory / "public.der"
    pem = _read_key(private)
    stored_der = _read_key(public)
    if pem is None:
        if stored_der is not None:
            raise RuntimeError("Missing private.pem. Restore the paired signing key from backup.")
        key = ec.generate_private_key(ec.SECP256R1())
        pem = _create_key_file(private, key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    key = serialization.load_pem_private_key(pem, password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey) or key.curve.name != "secp256r1":
        raise RuntimeError("Expected a P-256 signing key.")
    der = key.public_key().public_bytes(serialization.Encoding.DER,
                                       serialization.PublicFormat.SubjectPublicKeyInfo)
    if stored_der is None:
        stored_der = _create_key_file(public, der)
    if stored_der != der:
        raise RuntimeError("Signing key mismatch. Restore the original key pair.")
    return key


def settings():
    def define(file, name):
        text = (INCLUDE / file).read_text(encoding="utf-8-sig")
        match = re.search(r'(?m)^\s*#define\s+' + name + r'\s+"([^"]+)"', text)
        if not match:
            raise RuntimeError(f"Set {name} in {file}.")
        return match[1]

    token = os.getenv("BLYNK_AUTH_TOKEN") or define("secrets.h", "BLYNK_AUTH_TOKEN")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", token):
        raise RuntimeError("Invalid BLYNK_AUTH_TOKEN format.")
    return define("config.h", "DEVICE_CODE"), token


def sign_config(key, device, url, version=None):
    if not HOST.fullmatch(url) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", device):
        raise ValueError("Invalid tunnel origin or reader code.")
    # UTC milliseconds double as the increasing version. Firmware enforces a 24 h lease.
    version = time.time_ns() // 1_000_000 if version is None else version
    if not re.fullmatch(r"[0-9]{13}", str(version)):
        raise ValueError("Expected a UTC timestamp in milliseconds.")
    message = f"v1|{device}|{version}|{url}"
    signature = key.sign(message.encode("ascii"), ec.ECDSA(hashes.SHA256()))
    return message + "|" + base64.b64encode(signature).decode("ascii")


def publish_config(http, token, payload):
    """Never log the token-bearing URL, response body or a requests exception."""
    host = "blynk.cloud"
    for action in ("update", "get"):
        params = (urlencode({"token": token, STREAM: payload}) if action == "update"
                  else urlencode({"token": token}) + "&" + STREAM)
        for _ in range(3):
            try:
                response = http.get(f"https://{host}/external/api/{action}", params=params,
                                    timeout=8, allow_redirects=False)
            except requests.RequestException:
                raise RuntimeError("Blynk HTTPS unreachable. Check network and TLS.") from None
            if response.is_redirect:
                try:
                    dest = urlsplit(response.headers["Location"])
                except ValueError:
                    raise RuntimeError("Invalid Blynk redirect.") from None
                if dest.scheme != "https" or not REGION.fullmatch(dest.netloc):
                    raise RuntimeError("Refusing unexpected Blynk redirect.")
                host = dest.netloc
                continue
            if response.status_code != 200:
                raise RuntimeError(f"Blynk {action} HTTP {response.status_code}. Check Device token and V6.")
            break
        else:
            raise RuntimeError("Too many Blynk redirects.")
    try:
        value = response.json()
    except ValueError:
        value = response.text.strip()
    if value not in (payload, [payload]):
        raise RuntimeError("V6 readback mismatch. Check Server Config is a String datastream.")


if __name__ == "__main__":
    signing_key()
