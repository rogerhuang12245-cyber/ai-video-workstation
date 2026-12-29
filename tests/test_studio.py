import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient

temp = tempfile.TemporaryDirectory(prefix="工作台 测试")
os.environ["STUDIO_DATA"] = temp.name
from app import app, db

client = TestClient(app, headers={"X-Studio": "1"})


class Studio(unittest.TestCase):
    def setUp(self):
        self.pid = client.post("/api/projects", json={"title": "测试"}).json()["id"]
        self.url = "/api/projects/" + self.pid

    def tearDown(self):
        self.assertEqual(client.delete("/api/project/" + self.pid).status_code, 200)

    def test_project(self):
        self.assertIn("项目总览", client.get("/").text)
        body = dict(title="新标题", script="解说", status="制作中",
                    shots=[dict(number=i, duration=1.5) for i in (2, 1)])
        self.assertEqual(client.put(self.url, json=body).status_code, 200)
        db.init()
        saved = client.get("/api").json()["projects"][0]
        self.assertEqual(saved["script"], "解说")
        self.assertEqual(saved["status"], "制作中")
        self.assertEqual(saved["shots"][0]["number"], 1)
        body["shots"][0]["number"] = 1
        self.assertEqual(client.put(self.url, json=body).status_code, 400)
        self.assertEqual(client.post(self.url + "/render").status_code, 400)

    def test_prompt(self):
        row = client.post("/api/prompts", json=dict(category="美食", content="特写")).json()
        self.assertIn(row, client.get("/api").json()["prompts"])
        client.delete("/api/prompt/" + row["id"])
        self.assertNotIn(row, client.get("/api").json()["prompts"])

    def test_invalid(self):
        self.assertEqual(client.put("/api/settings", json={"ffmpeg": "missing"}).status_code, 400)
        self.assertEqual(client.post("/api/projects", json={"title": " "}).status_code, 422)
        self.assertEqual(client.post(self.url + "/assets", data={"kind": "图片"},
                                     files={"file": ("x.exe", b"x")}).status_code, 400)
        self.assertEqual(TestClient(app).post("/api/projects", json={}).status_code, 403)

    def test_media(self):
        self.assertEqual(client.put("/api/settings", json={}).status_code, 200)

        def add(kind, name, src):
            path = Path(temp.name) / name
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src, str(path)], check=True)
            r = client.post(self.url + "/assets", data={"kind": kind},
                            files={"file": (name, path.read_bytes())})
            self.assertEqual(r.status_code, 200)
            return r.json()["id"]

        image = add("图片", "风景.png", "color=red:s=320x180:r=1:d=1")
        video = add("视频", "天空.mp4", "color=blue:s=160x120:d=0.3")
        voice = add("配音", "解说.wav", "sine=d=0.4")
        music = add("音乐", "音轨.wav", "sine=f=220:d=0.3")
        shots = [dict(number=1, visual=image, duration=1.2, narration="第一幕", voice=voice),
                 dict(number=2, visual=video, duration=1, narration="第二幕")]
        body = dict(title="试片", shots=shots, music=music)
        self.assertEqual(client.put(self.url, json=body).status_code, 200)
        self.assertEqual(client.delete("/api/asset/" + image).status_code, 409)
        with zipfile.ZipFile(BytesIO(client.post(self.url + "/export").content)) as z:
            self.assertEqual(len(z.namelist()), 7)
            self.assertIn("00:00:01,200 --> 00:00:02,200\n第二幕", z.read("字幕.srt").decode())
        r = client.post(self.url + "/render")
        self.assertEqual(r.status_code, 200, r.content[:200])
        info = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", "pipe:0"], input=r.content))
        streams = info["streams"]
        self.assertEqual([s["codec_name"] for s in streams], ["h264", "aac"])
        self.assertAlmostEqual(float(streams[0]["duration"]), 2.2, delta=.08)
        self.assertEqual(streams[0]["width"], 1280)
