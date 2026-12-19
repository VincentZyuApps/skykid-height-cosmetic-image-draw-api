"""离线验证外部素材的读取范围。"""
import io
import socket
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]


def png(size=(40, 30), fmt="PNG"):
    data = io.BytesIO()
    Image.new("RGB", size, "gold").save(data, format=fmt)
    return data.getvalue()


@unittest.skipUnless((ROOT / "server/config/config.yaml").exists(), "需要本地配置")
class ImagePolicyTests(unittest.TestCase):
    def setUp(self):
        from server.src import image_utils
        from server.src.app_config import CONFIG, DEFAULT_CONFIG
        self.images = image_utils
        self.enterContext(patch.dict(CONFIG, DEFAULT_CONFIG, clear=True))
        self.config = CONFIG

    def allow(self):
        self.config["remote_images"] = {"enabled": True, "allowed_hosts": ["images.example.org"]}

    def test_default_and_domain_rules(self):
        from server.src.asset_store import load_logo, load_selected

        with patch.object(socket, "getaddrinfo") as dns:
            self.assertIsNone(load_logo("https://images.example.org/logo.png"))
            self.assertIsNone(load_selected("https://images.example.org/art.png"))
            self.allow()
            for url in ("http://images.example.org/a", "https://images.example.org:8000/a",
                        "https://other.example.org/a", "https://user@images.example.org/a"):
                self.assertIsNone(self.images.load_url_image(url))
            dns.assert_not_called()

    def test_request_is_pinned_to_public_ip(self):
        self.allow()
        with patch.object(socket, "getaddrinfo") as dns, patch.object(httpx, "Client") as client:
            dns.return_value = [(socket.AF_INET, 1, 0, "", ("127.0.0.1", 443))]
            url = "https://images.example.org/sky.png"
            self.assertIsNone(self.images.load_url_image(url))
            client.assert_not_called()
            dns.return_value = [(socket.AF_INET, 1, 0, "", ("1.1.1.1", 443))]
            stream = client.return_value.__enter__.return_value.stream
            stream.return_value.__enter__.return_value = httpx.Response(200, stream=httpx.ByteStream(png()))
            self.assertEqual(self.images.load_url_image(url).size, (40, 30))
            client.assert_called_once_with(trust_env=False, follow_redirects=False, timeout=5.0)
            self.assertEqual(stream.call_args.args[1].host, "1.1.1.1")
            self.assertEqual(stream.call_args.kwargs["extensions"]["sni_hostname"], "images.example.org")
            self.assertEqual(stream.call_args.kwargs["headers"]["Host"], "images.example.org")

    def test_decoding_limits(self):
        def read(data, status=200, **headers):
            return self.images._read_remote(httpx.Response(status, stream=httpx.ByteStream(data), headers=headers),
                                            time.monotonic() + 1)

        self.assertIsNone(read(png(), 302))
        self.assertIsNone(read(png(), **{"content-encoding": "gzip"}))
        self.assertIsNone(read(png(), **{"content-length": "99999999"}))
        with patch.object(self.images, "MAX_REMOTE_BYTES", 32):
            self.assertIsNone(read(png()))
        with patch.object(self.images, "MAX_REMOTE_PIXELS", 100):
            self.assertIsNone(read(png()))
        with self.assertRaises(OSError):
            read(png(fmt="TIFF"))
        self.assertEqual(self.images.resize_and_crop(Image.new("RGB", (1, 3000)), 960, 540).size, (960, 540))

    def test_local_path_boundaries(self):
        from server.src.app_config import LOGO_DIR, asset_path
        from server.src.asset_store import load_logo

        self.assertIsNotNone(asset_path(LOGO_DIR, "selected/LOGO.光遇.png"))
        for bad in ("../image.png", "/image.png", "C:/image.png", "\\\\host\\share\\logo.png"):
            self.assertIsNone(asset_path(LOGO_DIR, bad))
        with patch("server.src.asset_store.load_local_image") as load:
            self.assertIsNone(load_logo("%2e%2e%2fimage.png"))
            self.assertIsNone(load_logo("other.txt"))
            load.assert_not_called()
