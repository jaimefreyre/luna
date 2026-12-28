"""Local implementation of NOCA's region_changed / region_stable conditions.

Observe the last click in a batch. A visual change is evidence, never an
authorization or proof that the requested operation succeeded.
"""
from __future__ import annotations

import asyncio
from io import BytesIO
import threading

from PIL import Image, ImageChops

from ..types import Frame


def pixel_ratio(a: Image.Image, b: Image.Image) -> float:
    diff = ImageChops.difference(a, b)
    return sum(diff.histogram()[40:]) / (a.width * a.height)


class ClickWatch:
    def __init__(self):
        self.lock = threading.Lock()
        self.base = None
        self.previous = None
        self.state = ""

    def reset(self):
        with self.lock:
            self.base = self.previous = None
            self.state = ""

    def start(self, frame: Frame, x: int, y: int, posted: float):
        self.reset()
        if not (0 <= x < frame.width and 0 <= y < frame.height):
            return
        box = (max(0, x-56), max(0, y-36), min(frame.width, x+57), min(frame.height, y+37))
        try:
            with Image.open(BytesIO(frame.jpeg)) as image:
                if image.size != (frame.width, frame.height):
                    return
                base = image.crop(box).convert("L")
        except (OSError, ValueError):
            return
        with self.lock:
            self.base, self.box, self.size = base, box, image.size
            self.previous_t = posted
            self.state = "pending"

    def observe(self, image: Image.Image, t: float) -> bool:
        """Called before global change filtering. Keep a small, stable change once."""
        with self.lock:
            if self.base is None or t <= self.previous_t:
                return False
            if image.size != self.size:
                self.base = self.previous = None
                self.state = "resized"
                return False
            sample = image.crop(self.box).convert("L")
            changed = pixel_ratio(self.base, sample) >= .025
            stable = (self.previous is not None and t - self.previous_t >= .12
                      and pixel_ratio(self.previous, sample) <= .008)
            if self.previous is None or t - self.previous_t >= .12:
                self.previous, self.previous_t = sample, t
            if changed and stable:
                self.state = "stable"
                self.base = self.previous = None
                return True
            self.state = "moving" if changed else "unchanged"
            return False

    async def finish(self, timeout, stopping):
        loop = asyncio.get_running_loop()
        deadline = loop.time() + min(.55, timeout)
        while not stopping() and loop.time() < deadline:
            with self.lock:
                if self.state in ("", "stable", "resized"):
                    break
            await asyncio.sleep(.025)
        with self.lock:
            result = self.state
            self.base = self.previous = None
            self.state = ""
            return result
