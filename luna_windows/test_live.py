import asyncio
import runpy
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

root = Path(__file__).parent
luna = runpy.run_path(str(root/"luna.py"))
cli = luna["channels"]["respond"]


class LiveTests(unittest.TestCase):
    def test_catalog(self):
        client = Mock()
        client.request = AsyncMock(side_effect=[
            {"data":[{"model":"a","inputModalities":["text"]}],"nextCursor":"p2"},
            {"data":[{"model":"b","hidden":True}]}])
        self.assertEqual(list(asyncio.run(luna["codex_catalog"](client))),["a","b"])
        self.assertEqual(client.request.call_args.args[1]["cursor"],"p2")
        self.assertTrue(client.request.call_args.args[1]["includeHidden"])

    def test_silence(self):
        self.assertEqual(luna["pipeline"]["boost"](bytes(6400)),bytes(6400))

    def test_skip_unfinished(self):
        for text in ["...","ESPERAR","No se entiende. ESPERAR."]:
            runner=Mock(return_value='{"type":"text","part":{"text":"'+text+'"}}')
            with patch.dict(cli.__globals__,run=runner,executable=lambda name:name):
                self.assertFalse(cli(dict(cli="OpenCode",model="opencode/mimo-free"),"",{},"")[2])


if __name__ == "__main__":
    unittest.main()
