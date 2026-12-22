"""Short, silent movie clips and time-aligned screen motion. No media files on disk."""
import base64
import math
import subprocess


def describe_motion(samples):
    import cv2
    import numpy as np

    events = []
    last = None
    for point, pixels in samples:
        gray = cv2.cvtColor(pixels, cv2.COLOR_BGR2GRAY)
        if last is not None:
            start, before = last
            delta = cv2.absdiff(before, gray)
            large_change = float(np.mean(delta > 40)) > .39
            corners = cv2.goodFeaturesToTrack(before, 100, .015, 7)
            direction = None
            if corners is not None:
                new, ok, _ = cv2.calcOpticalFlowPyrLK(before, gray, corners, None)
                back, valid, _ = cv2.calcOpticalFlowPyrLK(gray, before, new, None)
                stable = (ok & valid).ravel().astype(bool) & (np.linalg.norm(back-corners, axis=2).ravel() < 1.5)
                vectors = (new-corners).reshape(-1, 2)[stable]
                moving = vectors[np.linalg.norm(vectors, axis=1) > 1.4]
                if large_change and len(vectors) < len(corners)*.3:
                    direction = 'posible corte'
                elif len(moving) >= max(3, .06*len(vectors)):
                    x, y = np.median(moving, axis=0)
                    if math.hypot(x, y) > 1:
                        direction = ('derecha' if x > 0 else 'izquierda') if abs(x) > abs(y) else ('abajo' if y > 0 else 'arriba')
            elif large_change:
                direction = 'posible corte'
            if direction:
                if events and events[-1][2] == direction and start-events[-1][1] < .25:
                    events[-1][1] = point
                else:
                    events.append([start, point, direction])
        last = point, gray
    return ' · '.join(f'{a:.2f}–{b:.2f} s {label}' for a,b,label in events
                      if b-a >= .22 or label == 'posible corte')[:700] or 'Sin dirección sostenida detectable.'


def sequence(frames, now, encode=True):
    import cv2
    import imageio_ffmpeg
    import numpy as np

    samples = []
    for frame in frames[-84:]:
        point = float(frame['time'])
        if not max(0, now-10.01) <= point <= now:
            continue
        if samples and point <= samples[-1][0]:
            continue
        buf = base64.b64decode(frame['image'].split(',', 1)[1], validate=True)
        pixels = cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)
        if pixels is None or max(pixels.shape[:2]) > 448:
            raise ValueError('Muestra de video inválida.')
        if samples and (point-samples[-1][0] > .55 or pixels.shape != samples[-1][1].shape):
            samples.clear()
        samples.append((point, pixels))
    if len(samples) < 5 or samples[-1][0]-samples[0][0] < .45 or now-samples[-1][0] > .55:
        raise ValueError('Reproducí al menos un segundo continuo para analizar la secuencia.')
    start, end = samples[0][0], samples[-1][0]
    result = dict(start=start, end=end, motion=describe_motion(samples))
    if not encode:
        return result
    # Fill a regular media-time grid, independent of browser refresh and playback speed.
    n = round((end-start)*8)+1
    h, w = samples[0][1].shape[:2]
    raw = b''.join(min(samples, key=lambda item: abs(item[0]-t))[1].tobytes()
                   for t in np.linspace(start, end, n))
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), '-loglevel', 'error', '-f', 'rawvideo',
           '-pix_fmt', 'bgr24', '-s', f'{w}x{h}', '-r', '8', '-i', 'pipe:0', '-an',
           '-vcodec', 'libx264', '-threads', '2', '-preset', 'veryfast', '-crf', '23',
           '-pix_fmt', 'yuv420p', '-bf', '0', '-movflags', 'frag_keyframe+empty_moov+default_base_moof',
           '-f', 'mp4', 'pipe:1']
    video = subprocess.run(cmd, input=raw, capture_output=True, check=True, timeout=15,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    result['video'] = base64.b64encode(video).decode('ascii')
    return result
