"""MuAPI provider tests — fully mocked, no key, no spend.

Run: .venv/bin/python -m unittest tests.test_muapi -v
"""
import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx

from config.settings import settings
from services import muapi_service as mu


def mock_client(handler):
    return mu.MuAPIClient(transport=httpx.MockTransport(handler),
                          poll_interval=0, poll_timeout=5)


class MuAPITests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._key = settings.MUAPI_API_KEY
        settings.MUAPI_API_KEY = "test-key-not-real"

    def tearDown(self):
        settings.MUAPI_API_KEY = self._key

    async def test_missing_key_honest_error(self):
        settings.MUAPI_API_KEY = ""
        self.assertFalse(mu.configured())
        with self.assertRaises(mu.MuAPIError) as ctx:
            await mu.generate_image("a cat", Path("/tmp/x.png"))
        self.assertIn("MUAPI_API_KEY", str(ctx.exception))

    async def test_image_submit_poll_download(self):
        seen = {}

        def handler(request):
            if request.method == "POST":
                seen["url"] = str(request.url)
                seen["key"] = request.headers.get("x-api-key")
                seen["body"] = json.loads(request.content)
                return httpx.Response(200, json={"request_id": "req1"})
            if "predictions" in str(request.url):
                return httpx.Response(200, json={
                    "status": "completed",
                    "outputs": ["https://cdn.example/img.png"]})
            seen["download_key"] = request.headers.get("x-api-key")
            return httpx.Response(200, content=b"PNGDATA")

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "img.png"
            result = await mu.generate_image(
                "a cat", out, size="1080x1920", client=mock_client(handler))
            self.assertEqual(result.read_bytes(), b"PNGDATA")
        self.assertTrue(seen["url"].endswith("/flux-schnell-image"))
        self.assertEqual(seen["key"], "test-key-not-real")
        self.assertEqual(seen["body"]["width"] % 64, 0)
        self.assertEqual(seen["body"]["height"], 1920)
        self.assertIsNone(seen["download_key"])  # key never sent to CDN

    async def test_video_payload_fookin_hd(self):
        seen = {}

        def handler(request):
            if request.method == "POST":
                seen["url"] = str(request.url)
                seen["body"] = json.loads(request.content)
                return httpx.Response(200, json={"request_id": "req2"})
            if "predictions" in str(request.url):
                return httpx.Response(200, json={
                    "status": "completed",
                    "outputs": [{"url": "https://cdn.example/v.mp4"}]})
            return httpx.Response(200, content=b"MP4DATA")

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "v.mp4"
            await mu.generate_video("a dog runs", out, duration=5,
                                    resolution="1080x1920",
                                    client=mock_client(handler))
            self.assertEqual(out.read_bytes(), b"MP4DATA")
        self.assertTrue(seen["url"].endswith("/kling-4.0-text-to-video"))
        self.assertEqual(seen["body"]["aspect_ratio"], "9:16")
        self.assertEqual(seen["body"]["resolution"], "1080p")
        self.assertEqual(seen["body"]["duration"], 5)

    async def test_failed_status_raises(self):
        def handler(request):
            if request.method == "POST":
                return httpx.Response(200, json={"request_id": "req3"})
            return httpx.Response(200, json={"status": "failed",
                                             "error": "bad prompt"})
        with self.assertRaises(mu.MuAPIError) as ctx:
            await mu.generate_video("x", Path("/tmp/v.mp4"),
                                    client=mock_client(handler))
        self.assertIn("bad prompt", str(ctx.exception))

    async def test_model_validation(self):
        with self.assertRaises(mu.MuAPIError):
            mu.validate_model("../etc/passwd")
        self.assertEqual(mu.validate_model("kling-4.0-text-to-video"),
                         "kling-4.0-text-to-video")

    async def test_extract_output_shapes(self):
        self.assertEqual(mu.extract_output_url({"outputs": ["https://a/b.png"]}),
                         "https://a/b.png")
        self.assertEqual(mu.extract_output_url({"data": {"url": "https://a/c.mp4"}}),
                         "https://a/c.mp4")
        self.assertIsNone(mu.extract_output_url({"status": "processing"}))

    async def test_endpoint_gate_and_status(self):
        from fastapi.testclient import TestClient
        import main
        settings.MUAPI_API_KEY = ""
        with TestClient(main.app, raise_server_exceptions=False) as c:
            r = c.get("/generate/status")
            self.assertEqual(r.status_code, 200)
            self.assertFalse(r.json()["configured"])
            r = c.post("/generate/image", json={"prompt": "a cat"})
            self.assertEqual(r.status_code, 503)  # honest not-configured
            settings.MUAPI_API_KEY = "test-key-not-real"
            settings.MUAPI_ALLOW_ANONYMOUS = False
            r = c.post("/generate/video", json={"prompt": "a dog"})
            self.assertEqual(r.status_code, 401)  # no anonymous spend
            r = c.get("/generate/deadbeef")
            self.assertEqual(r.status_code, 404)

    async def test_lipsync_payload_and_validation(self):
        seen = {}
        def handler(request):
            if request.method == "POST":
                seen["url"] = str(request.url)
                seen["body"] = json.loads(request.content)
                return httpx.Response(200, json={"request_id": "req9"})
            if "predictions" in str(request.url):
                return httpx.Response(200, json={
                    "status": "completed",
                    "outputs": ["https://cdn.example/talk.mp4"]})
            return httpx.Response(200, content=b"TALKDATA")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "talk.mp4"
            await mu.generate_lipsync(
                "", out, model="infinitetalk-image-to-video",
                image_url="https://x/face.jpg",
                audio_url="https://x/voice.mp3",
                client=mock_client(handler))
            self.assertEqual(out.read_bytes(), b"TALKDATA")
        self.assertTrue(seen["url"].endswith("/infinitetalk-image-to-video"))
        self.assertEqual(seen["body"]["image_url"], "https://x/face.jpg")
        self.assertEqual(seen["body"]["audio_url"], "https://x/voice.mp3")
        with self.assertRaises(mu.MuAPIError):
            await mu.generate_lipsync("", Path("/tmp/t.mp4"),
                                      image_url="https://x/face.jpg")


if __name__ == "__main__":
    unittest.main()
