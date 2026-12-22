import os,sys,pathlib,subprocess,asyncio,io,json,re,time,threading,queue,collections
import tkinter as tk
from tkinter import ttk,messagebox
import win32gui as w,win32process
from PIL import Image,ImageTk,ImageGrab,ImageChops,ImageStat
from freefall.providers import chatgpt as cg
from freefall.types import Frame,Message
from freefall._win32 import ensure_dpi_aware
ensure_dpi_aware()
ROOT=pathlib.Path(__file__).resolve().parent
MODEL='gpt-6-luna'
def verify():
 ps=(ROOT/'live.py').read_text(encoding='utf8').split('ps=r"""',1)[1].split('"""',1)[0]
 exe=subprocess.check_output([os.environ['SystemRoot']+r'\System32\WindowsPowerShell\v1.0\powershell.exe','-NoProfile','-NonInteractive','-Command',ps],timeout=50,creationflags=subprocess.CREATE_NO_WINDOW,text=True).strip()
 if not cg.trusted_executable(exe):raise RuntimeError('No se pudo verificar Codex.')
 for key in list(os.environ):
  if key.startswith('FREEFALL_') or key.endswith('_API_KEY'):del os.environ[key]
 os.environ['FREEFALL_CODEX_BIN']=exe
 return cg.create(MODEL,None)
async def answer(provider,images,question,memory,scene,clip=None):
 if remote:
  return await asyncio.to_thread(notebook["respond"],remote,clip,question,memory,scene)
 client=await provider._client()
 limits=(await client.request('account/rateLimits/read',{}))['rateLimits']
 if provider.model!=MODEL or any((limits.get(k) or {}).get('usedPercent',100)>=95 for k in ('primary','secondary')):raise ValueError('Cuota Plus baja o sin verificar. Sesión en pausa.')
 frames=[]
 for i,im in enumerate(images):
  buf=io.BytesIO();im.save(buf,'JPEG',quality=85)
  frames.append(Frame(buf.getvalue(),im.width,im.height,i))
 system=sentido['RULES']
 prompt=sentido['request'](scene,question,memory)
 stream=provider.stream([Message('system',system),Message('user',prompt)],images=frames)
 try:
  async for chunk in stream:
   match=re.fullmatch(r'\s*done\s+"(.+)"\s*',str(chunk),re.S)
   if match:
    return sentido['parse'](match[1].replace('\\n',' ').strip(),question)
 finally:
  await stream.aclose()
 raise ValueError('Respuesta sin validar. Probá de nuevo.')
BG='#101520';CARD='#1b2435';INK='#f1f4fc';DIM='#a7b7d0';ACC='#a7ecd8'
def button(root,text,fn,high=False):
 return tk.Button(root,text=text,command=fn,relief='flat',bd=0,bg=ACC if high else '#2b3850',fg=BG if high else INK,activebackground='#79cbb9',activeforeground=BG,padx=10,pady=7,cursor='hand2',font=('Segoe UI',10,'bold'))

import runpy
remote=None
notebook=runpy.run_path(str(ROOT/"notebook.py"))
sentido=runpy.run_path(str(ROOT/'sentido.py'))
pipeline=runpy.run_path(str(ROOT/"flujo.py"))
Flow=pipeline["Flow"]
def preload():
 try:
  pipeline['load_auto']()
  pipeline['detect_audio'](bytes(80000))
 except Exception:pass
class Panel:
 def __init__(self,root):
  self.root=root;root.title('Luna · Ver juntos');root.configure(bg=BG)
  root.geometry('448x788+24+54');root.minsize(395,575);root.attributes('-topmost',True)
  self.closing=False;self.flow=None;self.busy=False;self.ready=False;self.epoch=0;self.hilo=sentido['Thread']();self.memory=[];self.n=0
  self.events=queue.Queue();self.loop=asyncio.new_event_loop()
  threading.Thread(target=self.worker,daemon=True).start()
  threading.Thread(target=preload,daemon=True).start()
  bar=tk.Frame(root,bg=BG);bar.pack(fill='x',padx=14,pady=(10,5))
  tk.Label(bar,text='◐  Luna',bg=BG,fg=INK,font=('Segoe UI',18,'bold')).pack(side='left')
  self.badge=tk.StringVar(value='EN PAUSA')
  tk.Label(bar,textvariable=self.badge,fg=ACC,bg=BG,font=('Segoe UI',9,'bold')).pack(side='right')
  self.status=tk.StringVar(value='Preparando conexión…')
  def line(var,color):
   tk.Label(root,textvariable=var,fg=color,bg=BG,wraplength=365,justify='left',anchor='w').pack(fill='x',padx=16,pady=3)
  line(self.status,DIM)
  row=tk.Frame(root,bg=BG);row.pack(fill='x',padx=14,pady=(6,8))
  self.toggle=button(row,'▶  Iniciar',self.switch,True);self.toggle.pack(side='left')
  tk.Label(row,text='Audio',bg=BG,fg=INK).pack(side='left',padx=(12,3))
  self.lang=ttk.Combobox(row,values=['Auto','ES','EN','No'],state='readonly',width=6);self.lang.current(0);self.lang.pack(side='left')
  self.freq=ttk.Combobox(row,values=['5 s','8 s','12 s','20 s','35 s','Preguntas'],state='readonly',width=10);self.freq.current(5 if remote else 0);self.freq.pack(side='right')
  self.voice=runpy.run_path(str(ROOT/'voz-luna.py'))['Voice']()
  vbar=tk.Frame(root,bg=BG);vbar.pack(fill='x',padx=14)
  self.mic=tk.BooleanVar(value='--voz' in sys.argv)
  self.spoken=tk.BooleanVar(value=self.mic.get())
  for text,var,fn in [('Micrófono',self.mic,self.listen),('Leer en voz alta',self.spoken,lambda:None)]:
   tk.Checkbutton(vbar,text=text,variable=var,command=fn,bg=BG,fg=INK,selectcolor=CARD,activeforeground=INK,activebackground=BG).pack(side='left')
  button(vbar,'Ayuda',self.help_voice).pack(side='right')
  self.voice_label=tk.StringVar(value='Micrófono apagado · Ayuda para ver comandos')
  line(self.voice_label,DIM)
  if self.mic.get():
   self.listen();self.root.after(150,self.root.iconify)
  self.preview=tk.Label(root,bg=CARD,fg=INK,font=('Segoe UI',10),text='Firefox   /   Imagen en imagen',height=3);self.preview.pack(fill='x',padx=14)
  self.audio=tk.StringVar(value='Audio de Firefox · Detección automática');line(self.audio,ACC)
  self.original=tk.BooleanVar(value=False)
  tk.Checkbutton(root,text='Mostrar transcripción original',variable=self.original,bg=BG,fg=DIM,activebackground=BG,activeforeground=INK,selectcolor=CARD,anchor='w').pack(fill='x',padx=14)
  self.speech=tk.StringVar(value='Luna responde siempre en español.');line(self.speech,INK)
  self.log=tk.Text(root,bg=CARD,fg=INK,relief='flat',wrap='word',padx=12,pady=8,font=('Segoe UI',11),height=7,state='disabled')
  self.log.pack(fill='both',expand=True,padx=14,pady=6)
  self.log.tag_config('head',foreground=ACC,font=('Segoe UI',9,'bold'))
  self.note('VER JUNTOS','Comento cuando se entiende la idea. Si falta el remate, espero. Abrí el modo imagen en imagen del video de Firefox y pulsá Iniciar.\n\nLuna sigue la escena y el diálogo. Podés hacer preguntas en cualquier momento.')
  row=tk.Frame(root,bg=BG);row.pack(fill='x',padx=14,pady=5)
  button(row,'Preguntar',self.ask,True).pack(side='right',padx=(6,0))
  self.entry=tk.Entry(row,bg=CARD,fg=INK,insertbackground=INK,relief='flat',font=('Segoe UI',11));self.entry.pack(fill='x',expand=True,ipady=8)
  self.entry.bind('<Return>',lambda e:self.ask())
  tk.Label(root,text=('Notebook externo · '+('video y texto' if remote['video'] else 'solo texto') if remote else 'Al iniciar, Luna recibe secuencias y texto por ChatGPT Plus.')+'\nEl audio puede incluir otras pestañas de Firefox. Voz opcional.\nEsc en este panel detiene la captura.',justify='left',anchor='w',bg=BG,fg=DIM,font=('Segoe UI',9)).pack(fill='x',padx=15,pady=(1,9))
  root.bind('<Escape>',lambda e:self.pause());root.protocol('WM_DELETE_WINDOW',self.close)
  root.after(100,self.tick)
 async def prepare(self):
  try:await self.provider.warm()
  except Exception:pass
 def say(self,text):
  if self.spoken.get():self.voice.output.put(text)
 def listen(self):
  self.voice.enable(self.mic.get())
  self.voice_label.set('Iniciando micrófono…' if self.mic.get() else 'Micrófono apagado · Ayuda para ver comandos')
 def help_voice(self):
  messagebox.showinfo('Luna · Voz','Activá Micrófono para comandos locales. Decí Luna y la orden en una misma frase.\n\nLuna abrir · muestra el panel\nLuna iniciar · comparte el video y la transcripción con el proveedor elegido\nLuna pausa · detiene el seguimiento\nLuna hablar / Luna silencio · activa o silencia los comentarios\nLuna repetir · lee la última reacción\nLuna pregunta · esperá el aviso y decí la pregunta en español. Se envía como texto al proveedor elegido.\nLuna nuevo video · borra el hilo y reinicia el seguimiento activo\nLuna cerrar · cierra el panel y el micrófono\n\nEl acceso Luna - Voz inicia el oyente minimizado. Usá auriculares para evitar que los parlantes activen órdenes.',parent=self.root)
 def show_panel(self):
  self.root.deiconify();self.root.lift()
 def commands(self):
  while not self.voice.events.empty():
   k,text=self.voice.events.get()
   if k=='error':self.voice_label.set(text);continue
   if not self.mic.get():continue
   if k=='micerror':
    self.mic.set(False);self.show_panel();self.voice_label.set('No se pudo abrir el micrófono: '+text);continue
   if k=='status':self.voice_label.set(text);continue
   self.voice_label.set('Micrófono activo · Esperando «Luna…»')
   if k=='open':self.show_panel()
   elif k=='start':
    self.show_panel()
    if not self.flow:self.switch()
   elif k=='stop':self.pause()
   elif k=='mute':self.spoken.set(False);self.voice.output.put('')
   elif k=='speak':self.spoken.set(True)
   elif k=='repeat' and self.memory:self.voice.output.put(self.memory[-1][1])
   elif k=='off':self.mic.set(False);self.listen()
   elif k=='reset' and self.flow:self.pause();self.switch()
   elif k=='quit':self.close();return
   elif k=='ask':
    self.show_panel();self.voice_label.set('Decí tu pregunta ahora · Se enviará como texto al proveedor elegido' if self.flow else 'Primero iniciá el video')
   elif k=='question' and self.flow and not self.queued:
    self.queued=text[:900];self.note('VOS · VOZ',self.queued)

 def worker(self):
  asyncio.set_event_loop(self.loop)
  try:
   if not remote:
    self.provider=verify()
    self.loop.create_task(self.prepare())
   else:self.provider=None
   self.events.put(('ready',None,None))
   if not self.closing:self.loop.run_forever()
  except Exception as exc:self.events.put(('error',-1,str(exc)[:160]))
  finally:
   for task in asyncio.all_tasks(self.loop):task.cancel()
   self.loop.run_until_complete(asyncio.gather(*asyncio.all_tasks(self.loop),return_exceptions=True))
   self.loop.run_until_complete(cg.close_all());self.loop.close()
 def close(self):
  self.voice.enable(False);self.voice.shutdown.set()
  self.closing=True;self.pause()
  self.root.withdraw()
  if self.loop.is_running():self.loop.call_soon_threadsafe(self.loop.stop)
  self.root.after(120,self.finish)
 def finish(self):
  if self.loop.is_closed():self.root.destroy()
  else:self.root.after(120,self.finish)
 def note(self,who,text):
  self.log.configure(state='normal');self.log.insert('end',who+'\n','head');self.log.insert('end',text+'\n\n');self.log.see('end');self.log.configure(state='disabled')
 def pause(self):
  self.voice.output.put('')
  self.epoch+=1
  if self.flow:self.flow.stop.set()
  self.flow=None;self.queued='';self.hilo=sentido['Thread']();self.memory=[];self.photo=None
  self.preview.configure(image='',height=3,text='Firefox   /   Imagen en imagen')
  if self.busy:self.future.cancel()
  self.busy=False;self.status.set('En pausa · Captura detenida');self.badge.set('EN PAUSA')
  self.lang.configure(state='readonly');self.audio.set('Audio detenido');self.speech.set('')
  self.toggle.configure(text='▶  Iniciar')
 def switch(self):
  if self.flow:self.pause();return
  if not self.ready:self.status.set('Esperá a que el proveedor esté listo.');return
  try:self.flow=Flow(self.lang.get())
  except Exception as e:self.status.set(str(e));return
  self.n=0;self.queued='';self.last=0;self.next=time.monotonic()+3.6;self.recent=0;self.lang.configure(state='disabled')
  self.last_latency=0;self.flow.begin();self.toggle.configure(text='■  Detener');self.status.set('Siguiendo la escena…')
  self.log.configure(state='normal');self.log.delete('1.0','end');self.log.configure(state='disabled')
 def ask(self):
  q=self.entry.get().strip()
  if not q:return
  if not self.flow or not self.flow.frames:self.status.set('Primero iniciá el seguimiento.');return
  if self.queued:self.status.set('Ya hay una pregunta pendiente.');return
  self.entry.delete(0,'end');self.note('VOS',q);self.queued=q[:1200]
 def send(self,q):
  now=time.monotonic()
  quick=not q and self.freq.get() in ('5 s','8 s')
  since=now-30 if q else (now-7 if quick else max(now-39,self.last-2))
  self.source_time=self.flow.frames[-1][0]
  imgs,scene=self.flow.sequence(since,quick=quick)
  self.sent_voice=self.flow.last_voice;self.last=now;self.queued='';self.busy=True;token=self.epoch;self.status.set('Luna está respondiendo · sigue la captura')
  clip=[(t-self.flow.start,v,b) for t,v,b in list(self.flow.frames) if t>=now-10] if remote and remote["video"] else []
  self.future=asyncio.run_coroutine_threadsafe(asyncio.wait_for(answer(self.provider,imgs,q,self.hilo.context(self.flow,now),scene,clip),155 if remote else 65),self.loop)
  def receive(f):
   if f.cancelled():return
   try:self.events.put(('reply',token,(q,f.result())))
   except Exception as e:self.events.put(('error',token,str(e)[:170] or 'Tiempo de espera agotado.'))
  self.future.add_done_callback(receive)
 def tick(self):
  try:self.update()
  except Exception as e:self.pause();self.note('AVISO',str(e))
  self.root.after(70,self.tick)
 def update(self):
  self.commands()
  if self.closing:return
  now=time.monotonic()
  while not self.events.empty():
   kind,token,data=self.events.get()
   if kind=='ready':
    self.ready=True;self.status.set('Configurado · Colab / Kaggle' if remote else 'Listo · GPT-6 Luna con ChatGPT Plus');continue
   if token not in (-1,self.epoch):continue
   self.busy=False
   if kind=='error':
    self.pause();self.note('AVISO',data);continue
   self.last_latency=now-self.source_time
   q,result=data
   text=self.hilo.remember(result,q,self.last)
   self.memory=self.hilo.history
   if text:
    self.note('LUNA   '+time.strftime('%H:%M:%S')+'   ·   %.1f s'%self.last_latency,text)
    self.say(text)
  f=self.flow
  if not f:return
  if f.error:raise ValueError(f.error)
  if f.preview is not None and f.count!=self.recent:
   self.recent=f.count
   im=f.preview.copy();im.thumbnail((340,142));self.photo=ImageTk.PhotoImage(im)
   self.preview.configure(image=self.photo,height=142,text='')
  self.badge.set('%s  ·  %.1f fps'%(f.health(),f.rate()))
  self.audio.set(f.audio+'   '+('▰'*min(10,int(f.level/160))) if f.lang!='No' else f.audio)
  self.speech.set(('Voz reconocida · Respuestas en español' if f.last_voice>now-7 else 'Esperando diálogo…') if f.lang!='No' else 'Solo seguimiento visual')
  if self.original.get() and f.transcript(now-12):self.speech.set(f.transcript(now-12)[-106:])
  if not self.busy:
   self.status.set('Cuadros distintos: %d  ·  %s'%(f.count,('Solo preguntas' if self.freq.get()=='Preguntas' else 'Próximo análisis en ~%d s'%max(0,self.next-now) if self.next>now else 'Esperando cambios')))
  if self.hilo.kind=='ABIERTO' and not self.busy:self.status.set('Esperando la continuación del diálogo…')
  if f.health().startswith('Imagen fija') and not f.last_voice:self.status.set('En pausa · esperando que vuelva el video')
  if f.black or f.health().startswith('Sin señal'):return
  if self.busy or not f.frames:return
  if self.queued:self.send(self.queued);return
  if f.count<2 and not f.last_voice:return
  if f.lang=='Auto' and f.level>30 and not self.last and not f.detected and now-f.start<5.2:return
  if self.freq.get()=='Preguntas':return
  if now>=self.next and (not self.last or (f.changed>self.last or f.last_voice>getattr(self,"sent_voice",0))):
   if now<self.next+2.5 and self.hilo.wait(f,now):
    self.status.set('Escuchando cómo termina la idea…');return
   if self.n>=30:self.pause();self.note('PAUSA','30 análisis completados. Pulsá Iniciar para continuar.');return
   self.send('');self.next=now+int(self.freq.get().split()[0]);self.n+=1
def main():
 global remote
 root=tk.Tk()
 if "--texto" in sys.argv or "--gradio" in sys.argv:
  root.withdraw()
  remote=notebook["configure"](root,"--gradio" in sys.argv)
  if not remote:root.destroy();return
  root.deiconify()
 Panel(root);root.mainloop()
if __name__=='__main__':main()
