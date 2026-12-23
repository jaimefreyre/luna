import os,sys,runpy,collections,json,time,threading,queue,pathlib
ROOT=pathlib.Path(__file__).resolve().parent
COMMANDS={'orden':'order','buscar':'search','ajedrez':'chess','tres en raya':'tictactoe','video':'video','control':'desktop','abrir':'open','abre':'open','abrir luna':'open','iniciar':'start','empezar':'start','detener':'stop','pausa':'stop','parar':'stop','silencio':'mute','hablar':'speak','repetir':'repeat','pregunta':'ask','cerrar':'quit','apagar micrófono':'off','nuevo video':'reset'}
def command(text):
 text=' '.join(text.lower().split())
 if not text.startswith('luna '):return ''
 return COMMANDS.get(text[5:],'')
def make_rec():
 import vosk
 vosk.SetLogLevel(-1)
 m=vosk.Model(str(ROOT/'.models/vosk-model-small-es-0.42'))
 return vosk.KaldiRecognizer(m,16000,json.dumps(['luna '+k for k in COMMANDS]+['[unk]'],ensure_ascii=False)),m
def speaker():
 import win32com.client
 voice=win32com.client.Dispatch('SAPI.SpVoice')
 voices=[v for v in voice.GetVoices() if v.GetAttribute('Language').lower() in ('80a','c0a','40a','2c0a')]
 if not voices:raise RuntimeError('Falta una voz de español de Windows')
 voice.Voice=next((v for v in voices if 'Sabina' in v.GetDescription()),voices[0])
 voice.Rate=1
 return voice
class Voice:
 def __init__(self):
  self.events=queue.Queue();self.mic=None;self.output=queue.Queue();self.talking=threading.Event()
  self.force_question=threading.Event()
  self.followup=threading.Event()
  self.shutdown=threading.Event()
  threading.Thread(target=self.read,daemon=True).start()
 def read(self):
  import pythoncom
  pythoncom.CoInitialize()
  v=None
  try:
   while not self.shutdown.is_set():
    try:text=self.output.get(timeout=.2)
    except queue.Empty:continue
    try:
     if not v:v=speaker()
     self.talking.set()
     v.Speak(text,19)
     while not v.WaitUntilDone(60):
      if not self.output.empty() or self.shutdown.is_set():v.Speak('',19);break
     time.sleep(.25)
    except Exception as e:self.events.put(('error',str(e)[:120]))
    finally:self.talking.clear()
  finally:
   v=None;pythoncom.CoUninitialize()
 def enable(self,on):
  if self.mic:self.mic.set()
  if not on:self.followup.clear();self.force_question.clear()
  if on:
   self.mic=threading.Event()
   threading.Thread(target=self.listen,args=(self.mic,),daemon=True).start()
 def listen(self,stop):
  try:
   import sounddevice as sd,vosk,numpy as np
   rec,m=make_rec()
   if stop.is_set():return
   asking=None;deadline=0;intent="ask";last_meter=0
   device=sd.query_devices(kind="input")
   rate=int(device["default_samplerate"])
   block=rate//10
   positions=np.arange(1600)*rate/16000
   source=np.arange(block)
   partial=""
   chunks=[]
   pre_roll=collections.deque(maxlen=3)
   transcribe=None
   def finish_text(fallback):
    nonlocal transcribe
    if intent not in ("ask","dictate") or not chunks:return fallback
    try:
     if transcribe is None:transcribe=runpy.run_path(str(ROOT/"flujo.py"))["detect_audio"]
     self.events.put(("transcribing",""))
     _,_,text=transcribe(bytes(3200)+b"".join(chunks)+bytes(4800),"es",microphone=True)
     text=text.strip()
     if len(text.split())<2 and len(fallback.split())>=3:return fallback
     return text or fallback
    except Exception:
     return fallback
   with sd.RawInputStream(samplerate=rate,channels=1,dtype='int16',blocksize=block) as stream:
    self.events.put(('status','Micrófono local · Decí «Luna abrir»'))
    while not stop.is_set():
     buf,_=stream.read(block)
     if stop.is_set():break
     if self.talking.is_set():
      pre_roll.clear();rec.Reset();continue
     if self.followup.is_set():
      self.followup.clear()
      rec.Reset()
      partial=""
      chunks[:]=pre_roll
      intent="ask"
      asking=vosk.KaldiRecognizer(m,16000)
      deadline=time.monotonic()+20
      self.events.put(("ask",""))
     if self.force_question.is_set():
      self.force_question.clear()
      partial=""
      chunks.clear()
      intent="dictate"
      asking=vosk.KaldiRecognizer(m,16000)
      deadline=time.monotonic()+20
      self.events.put(("ask",""))
     if asking and time.monotonic()>deadline:
      final=json.loads(asking.FinalResult()).get("text","").strip() or partial
      if final:final=finish_text(final)
      if final:
       self.events.put(({"ask":"question","order":"instruction","search":"query","dictate":"draft"}[intent],final))
      else:self.events.put(("status","Micrófono listo · Decí «Luna pregunta»"))
      asking=None
      rec.Reset()
      continue
     current=asking or rec
     pcm=np.frombuffer(buf,dtype="<i2").astype("float32")
     pcm=np.interp(positions,source,pcm)
     pcm-=pcm.mean()
     rms=float(np.sqrt(np.mean(pcm**2)))
     now=time.monotonic()
     if now-last_meter>=0.7:
      self.events.put(("meter",round(rms)))
      last_meter=now
     gain=min(20,max(1,2300/max(1,rms))) if rms>=18 else 1
     clean=np.clip(pcm,-32768,32767).astype("<i2").tobytes()
     if asking:chunks.append(clean)
     else:pre_roll.append(clean)
     if not current.AcceptWaveform(np.clip(pcm*gain,-32768,32767).astype("<i2").tobytes()):
      if asking:partial=json.loads(current.PartialResult()).get("partial","") or partial
      continue
     text=json.loads(current.Result()).get('text','')
     if asking:
      if text:text=finish_text(text)
      if text:self.events.put(({'ask':'question','order':'instruction','search':'query','dictate':'draft'}[intent],text));asking=None;rec.Reset()
      continue
     cmd=command(text)
     if not cmd:continue
     if cmd in ('ask','order','search'):
      partial=""
      chunks.clear()
      intent=cmd
      asking=vosk.KaldiRecognizer(m,16000);deadline=time.monotonic()+20
     self.events.put((cmd,''))
  except Exception as e:self.events.put(('micerror',str(e)[:140]))
