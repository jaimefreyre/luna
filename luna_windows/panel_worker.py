"""Single-task Windows worker. The original Freefall safety gate owns all prompts."""
import asyncio
import builtins
import json
from pathlib import Path
import queue
import re
import runpy
import sys
import threading

ROOT = Path(__file__).resolve().parent


def main():
    wire = sys.stdout
    sys.stdout = sys.stderr
    for stream in (sys.stdin, wire, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    request = json.loads(sys.stdin.readline())
    task = request["task"].strip()
    model = request["model"]
    if not task or not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        raise ValueError("Tarea o modelo inválido")
    if task.startswith("/") and task not in ("/ajedrez", "/autojugar", "/jugada"):
        raise ValueError("Comando de control desconocido")
    replies = queue.Queue()
    stopped = threading.Event()
    current = [None]

    def listen():
        try:
            for line in sys.stdin:
                msg = json.loads(line)
                if msg.get("stop"):
                    break
                replies.put(msg)
        finally:
            stopped.set()
            replies.put({})
            job = current[0]
            if job and not job.done():
                job.get_loop().call_soon_threadsafe(job.cancel)

    class Runner(asyncio.Runner):
        def run(self, coro, **kwargs):
            if getattr(coro, "__name__", "") != "_run_async":
                return super().run(coro, **kwargs)
            async def guarded():
                current[0] = asyncio.current_task()
                try:
                    if stopped.is_set():
                        coro.close()
                        raise asyncio.CancelledError
                    return await coro
                finally:
                    current[0] = None
            return super().run(guarded(), **kwargs)

    def prompt(label=""):
        if stopped.is_set() or label.startswith("Otra tarea"):
            return ""
        if label.startswith("Tarea ("):
            return task
        import secrets
        nonce = secrets.token_hex(12)
        print(json.dumps(dict(prompt=label, nonce=nonce)), file=wire, flush=True)
        try:
            reply = replies.get(timeout=55)
        except queue.Empty:
            return ""
        return reply.get("answer", "") if reply.get("nonce")==nonce and not stopped.is_set() else ""

    threading.Thread(target=listen, daemon=True).start()
    builtins.input = prompt
    try:
        runpy.run_path(str(ROOT/"live.py"), init_globals={"panel_model":model,"panel_runner":Runner},run_name="__main__")
    except asyncio.CancelledError:
        raise SystemExit(130)


if __name__=="__main__":
    main()
