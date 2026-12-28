"""Shared desktop command routing and isolated Freefall job control."""
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog
import urllib.parse
import webbrowser

ROOT = Path(__file__).resolve().parent
MODES = ("Chat", "Buscar", "PC", "Juegos", "Video")
HELP = {
    "Chat":"Preguntá por texto o decí «Luna pregunta». Elegí el modelo arriba.",
    "Buscar":"Escribí un tema o decí «Luna buscar». Verás un resumen con fuentes.",
    "PC":"Describí la tarea o decí «Luna orden». LIVE comparte la pantalla con Codex y mueve el mouse. Doble Esc detiene la tarea.",
    "Juegos":"Elegí una partida contra la computadora. Freefall usa el modelo de Codex seleccionado y abre el tablero en Edge.",
    "Video":"Firefox · Imagen en imagen. Iniciar comparte la escena. Clic en la vista previa para preguntar por un detalle."
}


def templates():
    data = json.loads((ROOT/"mis-comandos.json").read_text("utf-8-sig"))
    if not isinstance(data,dict) or not all(re.fullmatch(r"/[a-z][a-z0-9_-]{0,30}",k)
        and isinstance(v,str) and v.count("{tema}")==1 and len(v)<300 for k,v in data.items()):
        raise ValueError("Revisá mis-comandos.json")
    return data


def route(mode, text):
    text=text.strip()
    key,_,arg=text.partition(" ")
    key=key.lower()
    if key in ("/luna","/video","/chat","/juegos"):
        return "mode",{"/luna":"Video","/video":"Video","/chat":"Chat","/juegos":"Juegos"}[key]
    if key in ("/ajedrez","/autojugar","/jugada"):
        return "job",key
    if key=="/jugar":return "board",""
    if key=="/miscomandos":return "help",""
    if key=="/pc":return "job",arg.strip()
    if key=="/buscar":return "search",arg.strip()
    if key.startswith("/"):
        data=templates()
        if key not in data:raise ValueError("Comando desconocido. Probá /miscomandos.")
        if not arg.strip():raise ValueError("Agregá un tema después del comando.")
        return "search",data[key].replace("{tema}",arg.strip())
    if mode=="Juegos":
        game={"ajedrez":"/ajedrez","tres en raya":"/autojugar","jugada":"/jugada"}.get(key if not arg else text.lower())
        if not game:raise ValueError("Elegí Ajedrez, Tres en raya o Jugada.")
        return "job",game
    return {"PC":"job","Buscar":"search"}.get(mode,"chat"),text


class Job:
    def __init__(self,task,model):
        self.events=queue.Queue()
        self.task=task
        self.cancelled=False
        self.proc=subprocess.Popen([str(ROOT/"Scripts/python.exe"),"-I","-u",str(ROOT/"panel_worker.py")],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            text=True,encoding="utf8",errors="replace",cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
        self.send(dict(task=task,model=model))
        threading.Thread(target=self.read,daemon=True).start()

    def send(self,data):
        try:
            self.proc.stdin.write(json.dumps(data)+"\n")
            self.proc.stdin.flush()
        except (BrokenPipeError,OSError,ValueError):
            pass

    def read(self):
        def logs():
            for line in self.proc.stderr:
                clean=re.sub(r"\x1b\[[0-9;]*[a-zA-Z]","",line).strip()
                if clean and not clean.startswith(("Freefall con","Al enviar","/luna |")):
                    self.events.put(("log",clean[:1600]))
        logger=threading.Thread(target=logs,daemon=True)
        logger.start()
        for line in self.proc.stdout:
            try:
                req=json.loads(line)
                if isinstance(req,dict) and "nonce" in req and "prompt" in req:self.events.put(("prompt",req))
            except ValueError:
                continue
        rc=self.proc.wait()
        logger.join(1)
        self.proc.stdin.close()
        self.events.put(("end",rc))

    def stop(self):
        if self.cancelled:return
        self.cancelled=True
        self.send({"stop":True})
        def watchdog():
            try:self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:self.proc.terminate()
        threading.Thread(target=watchdog,daemon=True).start()


class Approval(simpledialog.Dialog):
    def __init__(self, parent, message):
        self.message=message
        super().__init__(parent,"Luna · Confirmación de Freefall")

    def body(self, master):
        tk.Label(master,text=self.message,wraplength=445,justify="left",padx=14,pady=12).pack()
        self.field=tk.Entry(master,width=44)
        self.field.pack(padx=12,pady=4)
        tk.Label(master,text="Sin respuesta, se cancela en 45 segundos.").pack(pady=6)
        self.after(45000,self.cancel)
        return self.field

    def apply(self):
        self.result=self.field.get()


class Dashboard:
    def navigate(self,mode):
        if self.job or self.busy and not self.flow:
            self.status.set("Detené la tarea actual antes de cambiar.");return False
        if self.flow and mode!="Video":self.pause()
        if self.mode!=mode:self.entry.delete(0,"end")
        self.mode=mode
        for name,b in self.tabs.items():
            b.configure(bg="#a7ecd8" if mode==name else "#253145",fg="#101520" if mode==name else "#f1f4fc")
        for frame in self.sections.values():frame.pack_forget()
        if mode in self.sections:self.sections[mode].pack(fill="x")
        self.hint.set(HELP[mode])
        self.notice.set(self.disclosure())
        self.submit.configure(text={"PC":"Ejecutar","Buscar":"Buscar","Juegos":"Jugar"}.get(mode,"Enviar"))
        self.web.set(mode=="Buscar")
        self.web_button.configure(state="normal" if mode in ("Chat","Video") else "disabled")
        self.entry.focus_set()
        return True

    def stop_all(self):
        if self.job:
            self.job.stop();self.status.set("Deteniendo Freefall…")
        else:self.pause()

    def dispatch(self,text=None):
        if self.job or self.closing:return
        raw=(self.entry.get() if text is None else text).strip()
        if not raw:return
        try:
            kind,value=route(self.mode,raw)
            if kind=="help":
                self.note("ATAJOS","/pc tarea · /buscar tema · /video · /jugar · /jugada · /autojugar · /ajedrez\n"+
                          "\n".join(f"{k}   {v}" for k,v in templates().items()))
            elif kind=="mode":
                if not self.navigate(value):return
            elif kind=="board":
                webbrowser.open_new_tab("https://playtictactoe.org/")
            elif not value:raise ValueError("Falta indicar la tarea o la búsqueda.")
            elif kind=="job":
                if not self.launch(value):return
            elif kind=="search":
                if not self.navigate("Buscar"):return
                if self.open_browser.get() or raw.startswith("/"):
                    webbrowser.open_new_tab("https://www.google.com/search?"+urllib.parse.urlencode({"q":value}))
                self.entry.delete(0,"end");self.entry.insert(0,value);self.web.set(True)
                self.ask();return
            else:
                self.ask();return
            if text is None:self.entry.delete(0,"end")
        except Exception as exc:self.note("AVISO",str(exc))

    def launch(self,task):
        if self.job or self.busy or self.closing:return False
        if self.channel=="OpenCode" and self.model=="opencode/deepseek-v4.1-flash-free" and not task.startswith("/"):
            if self.flow:self.pause()
            self.plan_desktop(task)
            return True
        if self.request_visual("Juegos" if task.startswith("/") else "PC"):return False
        if self.flow:self.pause()
        if not self.ready:
            self.status.set("Esperá a que Codex esté listo.")
            return False
        self.job=Job(task,self.model)
        self.status.set("Freefall · "+self.model+" · doble Esc para detener")
        self.badge.set("FREEFALL")
        self.note("TAREA",task)
        self.root.attributes("-topmost",False)
        return True

    def poll_job(self):
        job=self.job
        if not job:return
        while not job.events.empty():
            kind,data=job.events.get()
            if kind=="log":self.note("FREEFALL",data)
            elif kind=="prompt":
                answer=""
                if not job.cancelled:
                    self.show_panel()
                    label=data["prompt"]
                    if label.startswith("Type 'live'"):
                        label=("Escribí live para autorizar el control real. Se compartirán capturas con Codex. "
                               "Ocultá datos privados. Doble Esc detiene la tarea.")
                    answer=Approval(self.root,job.task[:350]+"\n\n"+label).result or ""
                    if answer.strip().lower() in ("live","y","yes") and not job.task.startswith("/"):
                        self.root.iconify()
                job.send(dict(answer=answer,nonce=data["nonce"]))
            elif kind=="end":
                self.job=None
                self.show_panel();self.root.attributes("-topmost",True)
                state="Detenida" if job.cancelled or data==130 else "Tarea finalizada" if data==0 else "Cancelada o con error"
                if data==4 and not job.cancelled and not job.task.startswith("/"):
                    state="Resultado sin verificar · Revisá la pantalla antes de repetir"
                self.status.set(state);self.badge.set("EN PAUSA");self.note("FREEFALL",state)
                break

    def dictated(self,kind,text):
        self.show_panel()
        if kind in ("order","search","ask"):
            self.voice_label.set("Te escucho · decí la tarea después de la pausa")
            return
        if kind in ("chess","tictactoe"):
            self.navigate("Juegos");self.dispatch("/ajedrez" if kind=="chess" else "/autojugar");return
        if kind=="video":self.navigate("Video");return
        if kind=="desktop":self.navigate("PC");return
        if self.job or self.busy and not self.flow:return
        mode={"instruction":"PC","query":"Buscar","question":"Video" if self.flow else "Chat"}[kind]
        if self.mode!=mode and not self.navigate(mode):return
        self.entry.delete(0,"end");self.entry.insert(0,text[:900])
        if kind=="instruction":
            self.status.set("Revisá la orden y pulsá Ejecutar.");return
        if not text.startswith("/"):self.dispatch()
