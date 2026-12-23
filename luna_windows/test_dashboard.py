from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, patch

root = Path(__file__).parent
desk = runpy.run_path(str(root/"escritorio.py"))
route = desk["route"]
command = runpy.run_path(str(root/"voz-luna.py"))["command"]


class DashboardTests(unittest.TestCase):
    def test_modes(self):
        for mode,kind in [("Chat","chat"),("Video","chat"),("PC","job"),("Buscar","search")]:
            self.assertEqual(route(mode,"abrí el navegador"),(kind,"abrí el navegador"))

    def test_games(self):
        self.assertEqual(route("Juegos","tres en raya"),("job","/autojugar"))
        self.assertEqual(route("Juegos","ajedrez"),("job","/ajedrez"))
        self.assertEqual(route("Chat","/jugada"),("job","/jugada"))
        with self.assertRaises(ValueError):
            route("Juegos","otra tarea")

    def test_macro_is_only_search(self):
        with patch.dict(route.__globals__,templates=lambda:{"/demo":"/pc {tema}"}):
            self.assertEqual(route("PC","/demo saludo"),("search","/pc saludo"))
            with self.assertRaises(ValueError):
                route("PC","/no-existe tarea")

    def test_commands(self):
        for text,cmd in [("orden","order"),("buscar","search"),("ajedrez","chess"),
                         ("tres en raya","tictactoe"),("video","video"),("pausa","stop")]:
            self.assertEqual(command("Luna "+text),cmd)
            self.assertFalse(command(text))

    def test_dictation_never_approves(self):
        panel=Mock(flow=None,mode="PC",job=None,busy=False)
        desk["Dashboard"].dictated(panel,"instruction","live")
        panel.entry.insert.assert_called_once_with(0,"live")
        panel.dispatch.assert_not_called()

    def test_wrong_provider(self):
        panel=Mock(job=None,busy=False,closing=False,channel="Gemini",request_visual=Mock(return_value=True))
        self.assertFalse(desk["Dashboard"].launch(panel,"abrí un documento"))
        panel.request_visual.assert_called_once_with("PC")


if __name__=="__main__":
    unittest.main()
