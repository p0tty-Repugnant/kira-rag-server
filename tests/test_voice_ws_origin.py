"""Tests for the /ws/voice Origin check (CSWSH hardening).

Run from the project root with the project virtualenv:

    .venv/bin/python -m unittest discover -s tests -v

The unit cases cover the pure origin-matching helper; the handshake cases use
Starlette's TestClient to make sure a foreign Origin is rejected before the
socket is accepted while a same-origin browser handshake still works.
"""
from __future__ import annotations

import unittest

from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import _origin_allowed, app


class OriginHelperTests(unittest.TestCase):
    def test_missing_origin_is_allowed_for_non_browser_clients(self) -> None:
        self.assertTrue(_origin_allowed(None, "192.168.1.20:8095"))
        self.assertTrue(_origin_allowed("", "192.168.1.20:8095"))

    def test_same_host_origin_is_allowed(self) -> None:
        self.assertTrue(_origin_allowed("http://192.168.1.20:8095", "192.168.1.20:8095"))
        self.assertTrue(_origin_allowed("https://kira.lan", "kira.lan"))
        self.assertTrue(_origin_allowed("http://KIRA.LAN:8095", "kira.lan:8095"))

    def test_loopback_origin_is_allowed(self) -> None:
        for origin in (
            "http://localhost:8095",
            "http://127.0.0.1:8095",
            "http://[::1]:8095",
        ):
            with self.subTest(origin=origin):
                self.assertTrue(_origin_allowed(origin, "192.168.1.20:8095"))

    def test_foreign_origin_is_rejected(self) -> None:
        self.assertFalse(_origin_allowed("http://evil.example", "192.168.1.20:8095"))
        # Different port on the same host is a different origin.
        self.assertFalse(_origin_allowed("http://192.168.1.20:3000", "192.168.1.20:8095"))
        # Host header agreement does not excuse a non-HTTP scheme.
        self.assertFalse(_origin_allowed("file://192.168.1.20:8095", "192.168.1.20:8095"))

    def test_null_origin_is_rejected(self) -> None:
        self.assertFalse(_origin_allowed("null", "192.168.1.20:8095", ("null",)))
        self.assertFalse(_origin_allowed("null", "192.168.1.20:8095"))

    def test_allowlist_accepts_reverse_proxy_origin(self) -> None:
        allowed = ("https://kira.example.com",)
        self.assertTrue(
            _origin_allowed("https://kira.example.com/", "127.0.0.1:8095", allowed)
        )
        self.assertFalse(_origin_allowed("https://other.example.com", "127.0.0.1:8095", allowed))


class VoiceHandshakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)

    def test_foreign_origin_is_rejected_before_accept(self) -> None:
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect(
                "/ws/voice", headers={"Origin": "http://evil.example"}
            ):
                pass

    def test_same_origin_handshake_succeeds(self) -> None:
        with self.client.websocket_connect(
            "/ws/voice", headers={"Origin": "http://testserver"}
        ) as ws:
            ready = ws.receive_json()
            self.assertEqual(ready["type"], "ready")
            ws.send_json({"type": "hello"})
            self.assertEqual(ws.receive_json()["type"], "listening")

    def test_missing_origin_handshake_succeeds(self) -> None:
        with self.client.websocket_connect("/ws/voice") as ws:
            self.assertEqual(ws.receive_json()["type"], "ready")


if __name__ == "__main__":
    unittest.main()
