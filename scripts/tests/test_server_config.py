import base64
from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server_config as config
import system_launcher as launcher

URL = "https://demo-2.trycloudflare.com"
DEVICE = "DEV_ESP32_S3"
TOKEN = "fake-key-never-print"
VERSION = 1797869613554


def response(body="", status=200, location=None):
    result = requests.Response()
    result._content = body.encode()
    result.status_code = status
    if location is not None:
        result.headers["Location"] = location
    return result


class SigningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.key = config.signing_key(self.path)

    def test_public_der_round_trip_and_tampering(self):
        signed = config.sign_config(self.key, DEVICE, URL, VERSION)
        self.assertLessEqual(len(signed), 320)
        body, encoded = signed.rsplit("|", 1)
        self.assertEqual(body, f"v1|{DEVICE}|{VERSION}|{URL}")
        public = serialization.load_der_public_key((self.path / "public.der").read_bytes())
        signature = base64.b64decode(encoded, validate=True)
        public.verify(signature, body.encode(), ec.ECDSA(hashes.SHA256()))
        for field in (DEVICE, URL, str(VERSION)):
            with self.assertRaises(InvalidSignature):
                public.verify(signature, body.replace(field, "changed").encode(), ec.ECDSA(hashes.SHA256()))

    def test_never_replace_existing_pair(self):
        self.assertEqual(self.key.public_key(), config.signing_key(self.path).public_key())
        (self.path / "public.der").write_bytes(b"corrupted")
        with self.assertRaises(RuntimeError):
            config.signing_key(self.path)
        (self.path / "private.pem").unlink()
        with self.assertRaises(RuntimeError):
            config.signing_key(self.path)

    def test_access_denied_never_triggers_key_generation(self):
        with patch.object(Path, "read_bytes", side_effect=PermissionError()), \
                patch.object(ec, "generate_private_key") as generate:
            with self.assertRaisesRegex(RuntimeError, "Access denied"):
                config.signing_key(self.path)
            generate.assert_not_called()

    def test_unreliable_exists_does_not_recreate_keys(self):
        with patch.object(Path, "exists", return_value=False), \
                patch.object(ec, "generate_private_key") as generate:
            self.assertEqual(self.key.public_key(), config.signing_key(self.path).public_key())
            generate.assert_not_called()

    def test_existing_pair_wins_concurrent_creation(self):
        with patch.object(config, "_read_key", return_value=None):
            self.assertEqual(self.key.public_key(), config.signing_key(self.path).public_key())

    def test_invalid_origins(self):
        for value in ("http://demo.trycloudflare.com", URL + ".net", URL + "/",
                      URL + ":443", "https://a.b.trycloudflare.com", "https://x@demo.trycloudflare.com",
                      "https://-demo.trycloudflare.com", "https://" + "x"*64 + ".trycloudflare.com"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                config.sign_config(self.key, DEVICE, value)
        with self.assertRaises(ValueError):
            config.sign_config(self.key, "bad|device", URL)
        with self.assertRaises(ValueError):
            config.sign_config(self.key, DEVICE, URL, 0)


class BlynkTests(unittest.TestCase):
    def test_regional_redirect_and_readback(self):
        http = Mock()
        payload = "v1|encoded+/="
        http.get.side_effect = [response(status=308, location="https://sgp1.blynk.cloud/path"),
                                response(), response('["v1|encoded+/="]')]
        config.publish_config(http, TOKEN, payload)
        _, update, get = http.get.call_args_list
        self.assertEqual(update.args[0], "https://sgp1.blynk.cloud/external/api/update")
        self.assertFalse(update.kwargs["allow_redirects"])
        self.assertEqual(parse_qs(update.kwargs["params"]), {"v6": [payload], "token": [TOKEN]})
        self.assertEqual(get.kwargs["params"], "token=" + TOKEN + "&v6")

    def test_bad_responses_never_leak_token(self):
        for sequence in ([response(TOKEN, 400)], [requests.ConnectionError(TOKEN)],
                         [response(status=302, location="https://blynk.cloud.evil.test/" + TOKEN)],
                         [response(status=307, location="http://blynk.cloud")],
                         [response(), response("old " + TOKEN)]):
            http = Mock()
            http.get.side_effect = sequence
            with self.assertRaises(RuntimeError) as error:
                config.publish_config(http, TOKEN, "new")
            self.assertNotIn(TOKEN, str(error.exception))
            self.assertEqual(http.get.call_count, len(sequence))


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.tunnel = launcher.Tunnel("fake", DEVICE, TOKEN, ec.generate_private_key(ec.SECP256R1()))
        self.http = Mock()
        self.process = Mock()
        self.process.poll.return_value = None
        self.tunnel.process = self.process
        self.tunnel.url = URL
        self.tunnel.next_check = float("inf")
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    @patch("system_launcher.publish_config", side_effect=[RuntimeError("missing V6"), None])
    def test_retry_publication_preserves_tunnel(self, publish):
        self.tunnel.tick(self.http)
        self.assertIs(self.tunnel.process, self.process)
        self.tunnel.tick(self.http)
        self.assertEqual(publish.call_count, 1)
        self.tunnel.next_publish = 0
        self.tunnel.tick(self.http)
        self.tunnel.tick(self.http)
        self.assertEqual(publish.call_count, 2)
        self.assertEqual(self.tunnel.publish_retries, 0)

    @patch("system_launcher.publish_config")
    @patch("system_launcher.qt.check_routes", side_effect=RuntimeError("offline"))
    def test_route_failures_restart_tunnel_after_three_checks(self, check, publish):
        for i in range(3):
            self.tunnel.next_check = 0
            self.tunnel.tick(self.http)
            self.assertEqual(self.tunnel.process is None, i == 2)
        publish.assert_not_called()
        self.process.terminate.assert_called_once()
        self.assertIsNone(self.tunnel.url)

    @patch("system_launcher.socket.getaddrinfo")
    @patch("system_launcher.publish_config")
    @patch("system_launcher.qt.check_routes")
    @patch("system_launcher.qt.tunnel_url", return_value="https://new.trycloudflare.com")
    @patch("system_launcher.subprocess.Popen")
    def test_restart_publishes_new_url_only(self, popen, get_url, check, publish, resolve):
        self.process.poll.return_value = 1
        self.tunnel.tick(self.http)
        publish.assert_not_called()
        self.tunnel.next_connect = 0
        popen.return_value.poll.return_value = None
        self.tunnel.tick(self.http)
        self.tunnel.tick(self.http)
        resolve.assert_not_called()
        publish.assert_not_called()
        self.tunnel.next_check = 0
        self.tunnel.tick(self.http)
        resolve.assert_called_once()
        check.assert_called_once()
        self.assertIn("|https://new.trycloudflare.com|", publish.call_args.args[2])

    @patch("system_launcher.publish_config")
    @patch("system_launcher.qt.check_routes")
    @patch("system_launcher.socket.getaddrinfo", side_effect=[launcher.socket.gaierror(11001, "DNS"), []])
    def test_dns_delay_keeps_tunnel_and_waits_for_https(self, resolve, check, publish):
        self.tunnel.pending_url, self.tunnel.url = URL, None
        self.tunnel.dns_deadline = launcher.time.monotonic() + 180
        self.tunnel.next_check = 0
        self.tunnel.tick(self.http)
        self.tunnel.tick(self.http)
        resolve.assert_called_once()
        self.process.terminate.assert_not_called()
        check.assert_not_called()
        publish.assert_not_called()
        self.tunnel.next_check = 0
        self.tunnel.tick(self.http)
        check.assert_called_once_with(self.http, URL, [self.process], 90)
        publish.assert_called_once()
        self.assertIsNone(self.tunnel.pending_url)

    @patch("system_launcher.publish_config")
    @patch("system_launcher.socket.getaddrinfo", side_effect=launcher.socket.gaierror(11001, "DNS"))
    def test_dns_expiry_restarts_without_publication(self, resolve, publish):
        self.tunnel.pending_url, self.tunnel.url = URL, None
        self.tunnel.next_check = self.tunnel.dns_deadline = 0
        self.tunnel.tick(self.http)
        self.process.terminate.assert_called_once()
        self.assertIsNone(self.tunnel.pending_url)
        publish.assert_not_called()

    @patch("system_launcher.time.sleep")
    @patch("system_launcher.subprocess.Popen")
    def test_service_restarts_and_stops_only_owned_process(self, popen, sleep):
        service = launcher.Service("web", ["node"], ".", None)
        service.ensure(self.http, None)
        first = service.process
        first.poll.return_value = 1
        popen.return_value = Mock()
        service.ensure(self.http, None)
        sleep.assert_called_once_with(2)
        first.terminate.assert_not_called()
        service.process.poll.return_value = None
        service.stop()
        popen.return_value.terminate.assert_called_once()
