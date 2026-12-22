import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).parent
sense = runpy.run_path(str(root / "sentido.py"))
command = runpy.run_path(str(root / "voz-luna.py"))["command"]


class LunaTests(unittest.TestCase):
    def test_voice(self):
        self.assertEqual(command("Luna pausa"), "stop")
        self.assertEqual(command("pausa"), "")

    def test_incomplete(self):
        frame = SimpleNamespace(words=[(0, "Me dijo que")], lang="ES", partial="")
        self.assertTrue(sense["Thread"]().wait(frame, 1))
        self.assertFalse(sense["Thread"]().wait(frame, 5))

    def test_reply(self):
        self.assertEqual(sense["parse"]("ABIERTO|duda|texto", "")[2], "")
        self.assertEqual(sense["parse"]("CIERRE|fin|Listo", "")[2], "Listo")
        self.assertEqual(sense["parse"]("NUEVO|cambio|ESPERAR", "")[2], "")


if __name__ == "__main__":
    unittest.main()
