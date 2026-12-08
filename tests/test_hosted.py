"""Exercise both hosted adapters through the real generation/checkpoint entry point."""
import base64
from contextlib import redirect_stdout
from email.parser import BytesParser
from email.policy import default
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

SKILL = Path(__file__).resolve().parents[1] / "skills/ai-video-production"
sys.path.insert(0, str(SKILL / "scripts"))
import hosted
import media


class HostedTest(unittest.TestCase):
    def test_image_then_resumable_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.exercise(Path(tmp))

    def exercise(self, root):
        ref = root / "test.png"
        Image.new("RGB", (1200, 600), "navy").save(ref)
        def register(name, path):
            media.register(root, SimpleNamespace(id=name, file=path, scope="shot:cup", note="杯杆"))
        requests = []
        polls = iter(["rendering", "complete"])
        def transport(req, timeout):
            if isinstance(req, str):
                self.assertEqual(req, "https://cdn.invalid/video")
                return BytesIO(b"video-fixture")
            url = req.full_url
            requests.append((req.get_method(), url))
            if "api.cloudflare.com" in url:
                envelope = ("Content-Type: " + req.get_header("Content-type") + "\r\n\r\n").encode() + req.data
                parts = list(BytesParser(policy=default).parsebytes(envelope).iter_parts())
                self.assertIn("杯杆", parts[0].get_payload(decode=True).decode())
                self.assertEqual(parts[-1].get_param("name", header="content-disposition"), "input_image_0")
                with Image.open(BytesIO(parts[-1].get_payload(decode=True))) as thumb:
                    self.assertEqual(max(thumb.size), 511)
                result = {"result": {"image": base64.b64encode(ref.read_bytes()).decode()}}
                stream = BytesIO(json.dumps(result).encode())
                stream.headers = BytesParser().parsebytes(b"Content-Type: application/json\r\n\r\n")
                return stream
            if url.endswith("upload-urls"):
                self.assertEqual(json.loads(req.data)["items"], [{"type": "image", "extension": "png"}] * 2)
                result = {"items": [{"file_path": "stored/" + str(i), "upload_url": "https://storage.invalid/put"} for i in range(2)]}
            elif req.get_method() == "PUT":
                self.assertIsNone(req.get_header("Authorization"))
                self.assertTrue(req.data.startswith(b"\x89PNG"))
                return BytesIO()
            elif url.endswith("text-to-video"):
                payload = json.loads(req.data)
                self.assertNotIn("assets", payload)
                self.assertEqual(payload["references"], [{"name": "ref1", "file_path": "stored/0"},
                                                         {"name": "ref2", "file_path": "stored/1"}])
                for name in ("@ref1", "@ref2", "杯杆"):
                    self.assertIn(name, payload["style"]["prompt"])
                self.assertEqual(payload["aspect_ratio"], "9:16")
                self.assertEqual((payload["model"], payload["resolution"], payload["end_seconds"]), ("minimax-h3", "480p", 5))
                result = {"id": "video-1"}
            elif url.endswith("/video-projects/video-1"):
                result = {"status": next(polls), "downloads": [{"url": "https://cdn.invalid/video"}]}
            else:
                raise AssertionError(url)
            return BytesIO(json.dumps(result).encode())

        def run(example):
            media.generate(root, SimpleNamespace(request=SKILL / "assets" / example,
                           config=SKILL / "assets/providers.cloudflare-magichour.json", wait=False))
        with patch.object(hosted, "urlopen", transport), patch.dict(os.environ, {
                "CLOUDFLARE_API_TOKEN": "fixture", "CLOUDFLARE_ACCOUNT_ID": "id",
                "MAGIC_HOUR_API_KEY": "fixture"}), redirect_stdout(StringIO()):
            register("cup", ref)
            run("cf-frame.example.json")
            still = root / "jobs/cup-look-v1/result.png"
            with Image.open(still) as img:
                self.assertEqual(img.size, (1200, 600))
            register("cup-light", still)
            for _ in range(4):
                run("mh-motion.example.json")
            self.assertEqual((root / "jobs/cup-motion-v2/result.mp4").read_bytes(), b"video-fixture")
            self.assertEqual(sum(u.endswith("text-to-video") for _, u in requests), 1)
            self.assertEqual(sum(u.endswith("video-1") for _, u in requests), 2)

    def test_explicit_legacy_first_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.png"
            path.write_bytes(b"test")
            job = {"kind": "video", "id": "legacy", "prompt": "pan",
                   "refs": [{"file": str(path), "role": "first_frame"}]}
            slots = {"items": [{"file_path": "stored/start", "upload_url": "https://storage.invalid/put"}]}
            with patch.object(hosted, "json_response", return_value=slots), patch.object(hosted, "urlopen"), \
                    patch.dict(os.environ, {"TEST_MH": "fixture"}):
                request = hosted.prepare({"model": "default", "driver": "magic-hour", "key_env": "TEST_MH"}, job)
            self.assertTrue(request.full_url.endswith("/image-to-video"))
            self.assertEqual(json.loads(request.data)["assets"], {"image_file_path": "stored/start"})

    def test_invalid_roles_before_upload(self):
        with patch.object(hosted, "urlopen") as transport:
            with self.assertRaisesRegex(ValueError, "reference-capable"):
                hosted.prepare({"driver": "magic-hour", "model": "ltx-2.5"}, {"kind": "video", "refs": [{"role": "reference_image"}]})
            transport.assert_not_called()


if __name__ == "__main__":
    unittest.main()
