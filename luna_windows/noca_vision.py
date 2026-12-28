# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Luna adaptation of grid_point/grid_region from NVIDIA/NOCA agent interaction.py.

Uses local validation instead of ModelRetry, returns Pillow bounds and adds
preview focus, temporal selection and rendering. See NOCA-NOTICE.txt.
"""
from io import BytesIO
from PIL import Image, ImageDraw


def grid_region(size, region, scale=1000):
    x, y, width, height = region
    if not (min(size) > 0 and 0 <= x < scale and 0 <= y < scale and width > 0
            and height > 0 and x + width <= scale and y + height <= scale):
        raise ValueError("La región debe quedar dentro del video.")
    w, h = size
    left = min(w-1, round(x*w/scale))
    top = min(h-1, round(y*h/scale))
    return (left, top, max(left+1, round((x+width)*w/scale)),
            max(top+1, round((y+height)*h/scale)))


def focus_region(size, x, y):
    w, h = size
    if not (0 <= x < w and 0 <= y < h):
        return None
    return (min(600, max(0, round(1000*x/w)-200)),
            min(600, max(0, round(1000*y/h)-200)), 400, 400)


def different(before, after):
    import numpy as np
    diff = np.abs(before.astype(np.int16) - after).max(axis=2)
    return float((diff > 20).mean()) >= .025 or diff.mean() > 5


def keyframes(frames, limit):
    """Preserve the newest view and the lead-in to the last cut, then fill gaps."""
    if limit < 1 or not frames:
        return []
    selected = {len(frames)-1}
    cuts = [i for i, frame in enumerate(frames) if i and frame[1] > 30]
    candidates = [i-1 for i in reversed(cuts)] + [0] + cuts[::-1]
    # Sample by time, including slow changes that escaped the cut detector.
    stride = max(1, len(frames)//(limit*3))
    from collections import deque
    gaps = deque([(0, len(frames)-1)])
    while gaps:
        left, right = gaps.popleft()
        if right-left > stride:
            mid=(left+right)//2
            candidates.append(mid)
            gaps.extend(((left,mid),(mid,right)))
    for i in dict.fromkeys(candidates):
        if len(selected) >= limit:
            break
        if i in selected:
            continue
        near = min(selected, key=lambda j: abs(frames[j][0]-frames[i][0]))
        if different(frames[near][3], frames[i][3]):
            selected.add(i)
    return [frames[i] for i in sorted(selected)]


def sheet(seq, start, quick, pair):
    cols = min(len(seq), 2 if quick else 4)
    width, height = (256, 164) if pair else (352, 216) if quick else (320, 202)
    result = Image.new("RGB", (width*cols, height*((len(seq)+cols-1)//cols)), "#101520")
    pen = ImageDraw.Draw(result)
    for i, (t, _, data, _) in enumerate(seq):
        with Image.open(BytesIO(data)) as im:
            im.thumbnail((width-2, height-20))
            x, y = (i % cols)*width, (i // cols)*height
            result.paste(im, (x+(width-im.width)//2, y))
            pen.text((x+6, y+height-18), f"{t-start:.1f} s", fill="white")
    return result
