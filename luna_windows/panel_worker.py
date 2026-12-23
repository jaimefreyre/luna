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


def parse_input(raw, task):
    raw=raw.strip()
    fenced=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",raw,re.S|re.I)
    if fenced:raw=fenced[1]
    try:
        plan=json.loads(raw)
    except ValueError:
        plan=None
    if isinstance(plan,dict):
        if plan.get("type")=="type":
            text=plan.get("text")
            if isinstance(text,str) and 0<len(text)<=500 and text in task and not any(ord(c)<32 for c in text):
                return "type "+json.dumps(text,ensure_ascii=False)
        if plan.get("type")=="click":
            x,y=plan.get("x"),plan.get("y")
            if type(x) is int and type(y) is int and min(x,y)>=0 and max(x,y)<=32767:
                coords=re.findall(r"(?<![\w-])(\d+)\s*[,;]\s*(\d+)(?!\w)",task)
                if (str(x),str(y)) in coords:
                    return f"click {x} {y}"
    return 'done "No hay una acción única verificable. Indicá texto literal o coordenadas X,Y."'


def main():
    wire = sys.stdout
    sys.stdout = sys.stderr
    for stream in (sys.stdin, wire, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    request = json.loads(sys.stdin.readline())
    task = request["task"].strip()
    model = request["model"]
    deepseek = model == "opencode/deepseek-v4.1-flash-free"
    if not task or not (deepseek or re.fullmatch(r"[a-zA-Z0-9._-]+", model)):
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
        if deepseek:
            from freefall.providers.chatgpt import ChatGPTProvider
            adapter = runpy.run_path(str(ROOT/"canales.py"))
            async def input_stream(self, messages, **kwargs):
                if getattr(self, "_luna_input_sent", False):
                    yield 'done "Terminó el paso. Revisá el resultado en pantalla."\n'
                    return
                self._luna_input_sent = True
                output = await asyncio.to_thread(adapter["respond"], dict(cli="OpenCode",model=model),
                    "Convertí la orden a una sola acción. Devolvé JSON puro con "
                    '{"type":"type","text":"texto literal"} o {"type":"click","x":100,"y":200}. '
                    'Usá clic solo si la orden incluye coordenadas explícitas. '
                    'Si hay más de una acción o no es posible, devolvé {}. Orden: '+json.dumps(task),
                    {}, "Control de PC sin imágenes")
                command = parse_input(output[2],task)
                yield command+"\n"
            ChatGPTProvider.stream = input_stream
        runpy.run_path(str(ROOT/"live.py"), init_globals={"panel_model":"" if deepseek else model,"panel_runner":Runner},run_name="__main__")
    except asyncio.CancelledError:
        raise SystemExit(130)


if __name__=="__main__":
    main()
