import base64
import io
import json
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

api = runpy.run_path(str(Path(__file__).with_name("notebook.py")))


class NotebookTests(unittest.TestCase):
    @patch("urllib.request.build_opener")
    def test_video(self, opener):
        connection = opener.return_value.open
        connection.side_effect = [io.BytesIO(b'{"event_id":"test"}'),
            io.BytesIO(("event: complete\ndata: "+json.dumps([json.dumps({"answer":"hola"})])+"\n").encode())]
        frames = []
        for i in range(12):
            buf = io.BytesIO()
            Image.new("RGB", (640,360), (i*12,32,16)).save(buf,"JPEG")
            frames.append((i/8,0,buf.getvalue()))
        cfg = dict(video=True, url="https://example.gradio.live", key="a"*24)
        self.assertEqual(api["respond"](cfg, frames, "¿Qué pasa?", {}, "")[2],"hola")
        req = connection.call_args_list[0].args[0]
        payload = json.loads(json.loads(req.data)["data"][1])
        self.assertEqual(base64.b64decode(payload["video"])[4:8], b"ftyp")
        self.assertNotIn("audio", payload)
        self.assertTrue(req.full_url.endswith("/call/scene"))

    @patch("urllib.request.build_opener")
    def test_text(self, opener):
        connection = opener.return_value.open
        connection.return_value = io.BytesIO(b'{"choices":[{"message":{"content":"hola"}}]}')
        cfg = dict(video=False, url="https://example.org", model="demo", key="test")
        self.assertEqual(api["respond"](cfg, [], "Hola", {}, "escena")[2],"hola")
        req = connection.call_args.args[0]
        self.assertEqual(req.full_url,"https://example.org/v1/chat/completions")
        self.assertNotIn(b"video_url", req.data)

    def test_reject(self):
        with self.assertRaises(ValueError):
            api["endpoint"]("http://example.org")


if __name__ == "__main__":
    unittest.main()
