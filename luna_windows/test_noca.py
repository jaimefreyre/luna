"""Offline regression tests. No desktop input or provider requests."""
import asyncio
from io import BytesIO
from pathlib import Path
import runpy
import sys
import time
import unittest
from unittest.mock import Mock

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "src"))
from freefall.capture.capturer import Capturer
from freefall.capture.region import ClickWatch
from freefall.capture.gate import ChangeGate
from freefall.types import DisplayGeometry
from freefall.act.executor import Executor
from freefall.act.quartz import DryRunBackend
from freefall.brain import Brain, BrainConfig
from freefall.clock import SessionClock
from freefall.decide.fake import FakeDecider
from freefall.providers.fake import FakeProvider
from freefall.safety.gate import SafetyGate
from freefall.safety.killswitch import KillSwitch

flow = runpy.run_path(str(ROOT / "flujo.py"))
vision = flow["vision"]


class ClickTests(unittest.TestCase):
    def setUp(self):
        self.watch = ClickWatch()
        self.image = Image.new("RGB", (1280, 720), "white")
        self.clock = Mock()
        backend = Mock()
        backend.grab.return_value = self.image
        self.cap = Capturer(backend, DisplayGeometry(0, 0, 0, 1280, 720), self.clock,
                            click_watch=self.watch)
        self.before = self.grab(0)
        self.watch.start(self.before, 100, 100, .1)

    def grab(self, stamp):
        self.clock.now.return_value = stamp
        return self.cap.capture_once()

    def finish(self):
        return asyncio.run(self.watch.finish(0, lambda: False))

    def test_small_stable_change_was_filtered(self):
        baseline = ChangeGate()
        baseline.check(self.image, 0)
        self.image.paste("black", (90, 90, 110, 110))
        self.assertFalse(baseline.check(self.image, .5)[0])
        self.assertIsNone(self.grab(.25))
        self.assertTrue(self.grab(.5).changed)
        self.assertEqual(self.finish(), "stable")
        self.assertIsNone(self.grab(.75))

    def test_unrelated_motion(self):
        self.image.paste("black", (640, 0, 1280, 720))
        self.assertTrue(self.grab(.25).changed)
        self.grab(.5)
        self.assertEqual(self.finish(), "unchanged")

    def test_transient(self):
        self.image.paste("black", (90, 90, 110, 110))
        self.grab(.25)
        self.image.paste("white", (90, 90, 110, 110))
        self.assertIsNone(self.grab(.5))
        self.assertEqual(self.finish(), "unchanged")

    def test_size_change(self):
        self.assertFalse(self.watch.observe(self.image.resize((300, 300)), .3))
        self.assertEqual(self.finish(), "resized")

    def test_dry_and_old(self):
        self.assertFalse(self.watch.observe(self.image, .1))
        self.assertEqual(self.finish(), "pending")
        self.watch.start(self.before, -1, 100, .1)
        self.assertEqual(self.finish(), "")

    def test_cancel(self):
        self.assertEqual(asyncio.run(self.watch.finish(5, lambda: True)), "pending")
        self.assertIsNone(self.watch.base)

    def check_planner(self, background=False, resized=False):
        backend, clock, ks = DryRunBackend(), SessionClock(), KillSwitch()
        decider = FakeDecider({"risk": 0, "step_done": .95})
        log = []

        async def commands(*args, **kwargs):
            if resized:
                self.cap.backend.grab.return_value = self.image.resize((900,500))
                self.grab(2.5)
            yield 'click 100 100\ndone "ok"\n'

        planner = FakeProvider()
        planner.stream = commands
        brain = Brain(provider=planner,
                      decider=decider, ring=self.cap.ring, click_watch=self.watch,
                      executor=Executor(backend, clock, ks), clock=clock, killswitch=ks,
                      gate=SafetyGate(decider), printer=log.append,
                      config=BrainConfig(max_turns=1, dry_run=False, app_response_timeout_s=.4))
        self.addCleanup(brain.tasks.close)
        self.watch.reset()

        async def run():
            task = asyncio.create_task(brain.run("test"))
            while not self.watch.state and not task.done():
                await asyncio.sleep(.01)
            self.image.paste("black", (640, 0, 1280, 720) if background else (90, 90, 110, 110))
            self.grab(clock.now()+.25)
            self.grab(clock.now()+.50)
            return await task

        result = asyncio.run(asyncio.wait_for(run(), 4))
        self.assertEqual(sum(e.kind == "mouse_down" for e in backend.posted), 0 if resized else 1)
        return result, log

    def test_resolution_change_stops_before_dispatch(self):
        result, log = self.check_planner(resized=True)
        self.assertEqual(result.status, "stopped", log)

    def test_planner_click_through_gate(self):
        result, log = self.check_planner()
        self.assertEqual(result.status, "done", log)
        self.assertTrue(any("Cambio estable" in line for line in log), log)

    def test_background_only_cannot_confirm_same_turn(self):
        result, log = self.check_planner(background=True)
        self.assertEqual(result.status, "unverified", log)
        self.assertIn("Revisá la pantalla", result.error)


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.f = flow["Flow"]("No", source=(1, 1))
        self.f.valid = lambda: True
        self.f.start = time.monotonic() - 15

    def add(self, t, color, delta=0):
        img = Image.new("RGB", (640, 360), color)
        buf = BytesIO()
        img.save(buf, "JPEG")
        self.f.frames.append((self.f.start+t, delta, buf.getvalue(), np.asarray(img.resize((32, 18)))))

    def test_paused_frame_keeps_original_time(self):
        self.add(1, "green")
        imgs, text = self.f.sequence(self.f.start+5, quick=True)
        self.assertIn("1.0 a 1.0", text)
        self.assertIn("pausa", text)
        self.assertEqual(imgs[0].size, (352, 216))

    def test_last_cut_and_pair(self):
        self.add(1, "red")
        self.add(5, "green", 50)
        self.add(8, "green")
        self.add(9, "blue", 55)
        self.add(10, "blue")
        seq = vision["keyframes"](list(self.f.frames), 2)
        self.assertEqual([f[0]-self.f.start for f in seq], [8, 10])
        imgs, _ = self.f.sequence(0, quick=True, pair=True)
        self.assertEqual([im.size for im in imgs], [(512, 164)])

    def test_detail(self):
        self.add(14, "blue")
        region = vision["focus_region"]((100, 50), 99, 49)
        imgs, text = self.f.sequence(0, focus=region)
        self.assertEqual(imgs[-1].size, (256, 144))
        self.assertIn("detalle", text)
        self.assertEqual(vision["grid_region"]((640,360), region), (384,216,640,360))
        self.assertIsNone(vision["focus_region"]((100,50), -1, 3))
        with self.assertRaises(ValueError):
            vision["grid_region"]((640,360), (900,0,200,100))

    def test_black_or_closed(self):
        self.add(14, "red")
        self.f.black = 1
        with self.assertRaises(ValueError):
            self.f.sequence(0)
        self.f.black = 0
        self.f.stop.set()
        with self.assertRaises(ValueError):
            self.f.sequence(0)

    def test_noise_collapses(self):
        for i in range(12):
            self.add(i, (45+i%3,100,120))
        seq = vision["keyframes"](list(self.f.frames), 20)
        self.assertEqual(len(seq), 1)
        self.assertIs(seq[0], self.f.frames[-1])


if __name__ == "__main__":
    unittest.main()
