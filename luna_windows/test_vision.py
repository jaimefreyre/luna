import base64
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
from PIL import Image

api = runpy.run_path(str(Path(__file__).with_name("canales.py")))
attach = api["attach"]


class Vision(unittest.TestCase):
    def setUp(self):
        self.frames = [Image.new("RGB",(100,70),color) for color in ("green","red")]

    def test_claude(self):
        args, line = attach(["claude","--output-format","text"],"consulta","Claude",self.frames,None)
        blocks = json.loads(line)["message"]["content"]
        self.assertEqual([b["type"] for b in blocks],["image","image","text"])
        self.assertTrue(base64.b64decode(blocks[0]["source"]["data"]).startswith(b"\xff\xd8"))
        self.assertIn("--input-format",args)

    def test_gemini(self):
        respond = api["respond"]
        runner = Mock(return_value="hola")
        with patch.dict(respond.__globals__,antigravity=runner):
            config=dict(cli="Gemini",model="gemini-helium-low",vision=True)
            respond(config,"hola",{},"",self.frames)
            self.assertEqual(runner.call_args.args[2],self.frames)
            config["vision"]=False
            respond(config,"hola",{},"",self.frames)
            self.assertEqual(runner.call_args.args[2],[])

    def test_opencode(self):
        with TemporaryDirectory() as folder:
            args, text = attach(["opencode","run"],"hola","OpenCode",self.frames,folder)
            self.assertEqual(args.count("--file"),2)
            self.assertTrue(Path(args[-1]).is_file())
        self.assertFalse(Path(args[-1]).exists())

    def test_disabled(self):
        respond = api["respond"]
        runner = Mock(return_value='{"type":"text","part":{"text":"hola"}}')
        with patch.dict(respond.__globals__,run=runner,executable=lambda name:name):
            respond(dict(cli="OpenCode",model="opencode/test-free",vision=False),"hola",{},"",self.frames)
            self.assertIsNone(runner.call_args.kwargs["visual"])


if __name__ == "__main__":
    unittest.main()
