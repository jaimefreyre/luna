import os,sys,json,time,threading,queue,pathlib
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
  if on:
   self.mic=threading.Event()
   threading.Thread(target=self.listen,args=(self.mic,),daemon=True).start()
 def listen(self,stop):
  try:
   import sounddevice as sd,vosk
   rec,m=make_rec()
   if stop.is_set():return
   asking=None;deadline=0;intent="ask"
   with sd.RawInputStream(samplerate=16000,channels=1,dtype='int16',blocksize=1600) as stream:
    self.events.put(('status','Micrófono local · Decí «Luna abrir»'))
    while not stop.is_set():
     buf,_=stream.read(1600)
     if stop.is_set():break
     if self.talking.is_set():
      rec.Reset();continue
     if asking and time.monotonic()>deadline:
      asking=None;self.events.put(('status','Tiempo agotado · Micrófono activo'));continue
     current=asking or rec
     if not current.AcceptWaveform(bytes(buf)):continue
     text=json.loads(current.Result()).get('text','')
     if asking:
      if text:self.events.put(({'ask':'question','order':'instruction','search':'query'}[intent],text));asking=None;rec.Reset()
      continue
     cmd=command(text)
     if not cmd:continue
     if cmd in ('ask','order','search'):
      intent=cmd
      asking=vosk.KaldiRecognizer(m,16000);deadline=time.monotonic()+12
     self.events.put((cmd,''))
  except Exception as e:self.events.put(('micerror',str(e)[:140]))
