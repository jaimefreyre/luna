import runpy
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

api = runpy.run_path(str(Path(__file__).with_name("canales.py")))
respond = api["respond"]


class Channels(unittest.TestCase):
    def test_reject_paid(self):
        with self.assertRaises(ValueError):
            respond(dict(cli="OpenCode",model="provider/paid"),"hola",{},"")

    def test_plain_text(self):
        run = Mock(return_value='{"type":"text","part":{"text":"hola"}}')
        with patch.dict(respond.__globals__,run=run,executable=lambda name:name):
            self.assertEqual(respond(dict(cli="OpenCode",model="opencode/example-free"),"hola",{},"")[2],"hola")
            self.assertNotIn("hola",run.call_args.args[0])

    def test_web(self):
        with patch("ddgs.DDGS") as ddgs:
            ddgs.return_value.text.return_value = [
                dict(href="javascript:foo",title="No"),dict(href="https://example.org",title="Sí")]
            self.assertEqual(api["search"]("hola"),[("Sí","https://example.org","")])

    def test_unavailable(self):
        with patch("ddgs.DDGS",side_effect=TimeoutError), patch("urllib.request.urlopen",side_effect=OSError):
            with self.assertRaisesRegex(ValueError,"No se encontraron fuentes"):
                api["search"]("consulta")

    def test_claude(self):
        run = Mock(return_value='{"loggedIn":false}')
        with patch.dict(respond.__globals__,run=run,executable=lambda name:name):
            with self.assertRaises(ValueError):
                respond(dict(cli="Claude",model="haiku"),"hola",{},"")
            self.assertEqual(run.call_count,1)


if __name__ == "__main__":
    unittest.main()
