"""Offline contract and final-render smoke test; requires FFmpeg and ffprobe."""
import base64
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/ai-video-production/scripts"


sys.path.insert(0, str(SCRIPTS))
import media as generator


class WorkflowTest(unittest.TestCase):
    def test_reference_generation_resume_and_render(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.exercise(root)

    def exercise(self, root):
        env = dict(os.environ, OFFLINE_TEST_KEY="fixture")
        def run(*args):
            return subprocess.check_output(args, cwd=root, env=env, text=True, encoding="utf-8").strip()

        def ffmpeg(*args):
            run("ffmpeg", "-loglevel", "error", *args)

        ffmpeg("-f", "lavfi", "-i", "color=c=red:s=96x64", "-frames:v", "1", "glass.jpg")
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=96x64:r=24:d=2", "-c:v", "libx264", "source.mp4")
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=2", "music.wav")
        requests = []
        url = "https://fixture.invalid"
        def transport(request, timeout):
            if isinstance(request, str):
                return BytesIO((root / request.rsplit("/", 1)[1]).read_bytes())
            route = request.full_url[len(url):]
            if request.data:
                requests.append((route, json.loads(request.data)))
            responses = {
                "/images/generations": {"data": [{"url": url + "/glass.jpg"}]},
                "/contents/generations/tasks": {"id": "mock-task"},
                "/contents/generations/tasks/mock-task": {"status": "succeeded", "content": {"video_url": url + "/source.mp4"}}
            }
            return BytesIO(json.dumps(responses[route]).encode())

        with patch.object(generator, "urlopen", transport), patch.dict(os.environ, env):
            def write(name, value):
                (root / name).write_text(json.dumps(value), encoding="utf-8")
            cfg = dict(driver="ark", model="offline", base_url=url, key_env="OFFLINE_TEST_KEY")
            write("config.json", {"image": cfg, "video": cfg})
            def media(*args):
                fixed = [str(root / arg) if arg in {"job.json", "glass.jpg", "config.json"} else arg for arg in args]
                output = StringIO()
                with patch.object(sys, "argv", ["media", "--project", str(root / "project"), *fixed]), redirect_stdout(output):
                    generator.main()
                return output.getvalue().strip()
            def generate():
                return media("generate", "job.json", "--config", "config.json")
            media("add-ref", "glass", "glass.jpg", "--scope", "prop:glass", "--note", "stem shape")
            write("job.json", dict(id="frame", kind="image", prompt="Front view", refs=[{"id": "glass"}]))
            still = generate()
            self.assertEqual(Path(still).read_bytes(), (root / "glass.jpg").read_bytes())
            self.assertEqual(requests[0][1]["image"].split(",")[1],
                             base64.b64encode(Path(still).read_bytes()).decode())
            media("add-ref", "approved", still, "--scope", "shot:01", "--note", "first frame")
            write("job.json", dict(id="motion", kind="video", prompt="Push in",
                                  refs=[{"id": "approved", "role": "first_frame"}]))
            self.assertEqual(json.loads(generate())["task_id"], "mock-task")
            clip = generate()
            self.assertEqual(generate(), clip)
            self.assertEqual(len(requests), 2)
            self.assertEqual(requests[1][1]["content"][1]["role"], "first_frame")
            write("edit.json", {"size": [96, 128], "fps": 24, "shots": [
                {"file": clip, "in": 0.25, "out": 1.25}, {"file": clip, "in": 0.5, "out": 1.5}],
                "music": {"file": "music.wav", "gain": 0.15}})
            run(sys.executable, SCRIPTS / "render.py", "edit.json", "final.mp4")
            streams = json.loads(run("ffprobe", "-v", "error", "-show_format",
                                     "-show_streams", "-of", "json", "final.mp4"))
            self.assertAlmostEqual(float(streams["format"]["duration"]), 2, delta=0.05)
            self.assertEqual([s["codec_name"] for s in streams["streams"]], ["h264", "aac"])
            self.assertEqual(streams["streams"][0]["height"], 128)



if __name__ == "__main__":
    unittest.main()
