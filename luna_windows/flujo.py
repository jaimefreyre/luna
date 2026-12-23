import os,pathlib,time,threading,collections,sys,io,json,math
from PIL import Image,ImageChops,ImageStat,ImageDraw,ImageGrab
import win32gui as w,win32process
ROOT=pathlib.Path(__file__).resolve().parent
def window():
 handles=[]
 def add(h,_):
  if w.GetClassName(h)=='MozillaDialogClass' and w.IsWindowVisible(h) and not w.IsIconic(h) and w.GetWindowText(h).lower() in ('picture-in-picture','imagen en imagen','imagen sobre imagen'):handles.append(h)
 w.EnumWindows(add,None)
 if len(handles)!=1:raise ValueError('Abrí un único video flotante en Firefox (Picture-in-Picture).')
 return handles[0],win32process.GetWindowThreadProcessId(handles[0])[1]
def speech(rec,data):
 if rec.AcceptWaveform(data):return True,json.loads(rec.Result()).get('text','')
 return False,json.loads(rec.PartialResult()).get('partial','')
def recognizer(lang):
 import vosk
 vosk.SetLogLevel(-1)
 model='vosk-model-small-es-0.42' if lang=='ES' else 'vosk-model-small-en-us-0.15'
 return vosk.KaldiRecognizer(vosk.Model(str(ROOT/'.models'/model)),16000)
_model=None
_model_lock=threading.Lock()
def load_auto():
 global _model
 with _model_lock:
  if _model is None:
   from faster_whisper import WhisperModel
   _model=WhisperModel(str(ROOT/('whisper-base' if (ROOT/'whisper-base/model.bin').exists() else 'whisper-tiny')),device='cpu',compute_type='int8',cpu_threads=3,local_files_only=True)
 return _model
def boost(data):
 import numpy as np
 samples=np.frombuffer(data,dtype='<i2').astype('float32')
 if not samples.size:return data
 rms=float(np.sqrt(np.mean(samples**2)))
 if rms<30:return data
 return np.clip(samples*min(12,max(1,2500/rms)),-32000,32000).astype('<i2').tobytes()
def detect_audio(data,language=None,*,microphone=False):
 import numpy as np
 model=load_auto()
 a=np.frombuffer(boost(data),dtype='<i2').astype('float32')/32768.
 segments,info=model.transcribe(a,language=language,no_repeat_ngram_size=3,beam_size=5 if microphone else 1,best_of=1,temperature=0,condition_on_previous_text=False,without_timestamps=True,vad_filter=not microphone,vad_parameters=dict(min_silence_duration_ms=300),initial_prompt="Conversación en español rioplatense, con preguntas y respuestas breves." if microphone else None,max_new_tokens=52)
 text=' '.join(s.text.strip() for s in segments if s.avg_logprob> -1.05 and s.no_speech_prob<.73).strip()
 return info.language.upper(),info.language_probability,text
def monitor_audio(flow):
 import numpy as np,winaudio
 blocks=collections.deque(maxlen=20)
 def decode():
  try:
   load_auto()
   previous=0;pending='';checked=0
   while not flow.stop.wait(.06):
    data=list(blocks)
    if len(data)<10 or data[-1][0]-previous<1.55:continue
    previous=data[-1][0]
    if max(b[2] for b in data[-11:])<30:continue
    hint=flow.detected.lower() if flow.detected and previous-checked<18 else None
    lang,prob,text=detect_audio(b''.join(b[1] for b in data),hint)
    if not hint and text and prob>=.8:checked=previous
    if flow.stop.is_set():return
    if not text or prob<.42:continue
    import re
    text=re.sub(r'(?i)\b((?:\w+\s+){0,5}\w+)(?:\s+\1\b){2,}', '', text).strip()
    if not text:continue
    if lang!=flow.detected and prob<.80 and pending!=lang:
     pending=lang;continue
    if lang!=flow.detected:
     flow.detected=lang;flow.words.clear()
    flow.confidence=prob
    pending=''
    if flow.words and previous-flow.words[-1][0]<5.5:
     import re
     from difflib import SequenceMatcher
     prev=' '.join(v for t,v in list(flow.words)[-3:] if previous-t<7).split()
     parts=text.split()
     clean=lambda word:re.sub(r'[^\w]','',word.casefold())
     left=list(map(clean,prev));right=list(map(clean,parts))
     match=SequenceMatcher(None,left,right,autojunk=False).find_longest_match()
     if match.size>=3 and match.b<=4 and len(left)-match.a-match.size<=1:
      text=' '.join(parts[match.b+match.size:])
     else:
      for n in range(min(len(prev),len(parts)),1,-1):
       if left[-n:]==right[:n]:
        text=' '.join(parts[n:]);break
    if text:
     flow.words.append((previous,text))
     flow.last_voice=previous
     flow.asr_delay=time.monotonic()-previous
  except Exception as e:
   flow.audio_error=str(e);flow.audio='Error automático · probá ES o EN'
 threading.Thread(target=decode,daemon=True).start()
 with winaudio.Capture(pid=flow.pid,sample_rate=16000,channels=1) as cap:
  if cap.target_pid!=flow.pid:raise RuntimeError('No se aisló Firefox')
  buf=bytearray()
  while not flow.stop.is_set() and not flow.audio_error:
   x=cap.read_frame(180)
   if not x:continue
   buf.extend(x)
   if len(buf)<6400:continue
   data=bytes(buf);buf.clear()
   flow.level=float(np.sqrt(np.mean(np.frombuffer(data,dtype='<i2').astype('float32')**2)))
   t=time.monotonic()
   blocks.append((t,data,flow.level))
   label={'ES':'Español','EN':'Inglés','FR':'Francés','PT':'Portugués','IT':'Italiano','DE':'Alemán','JA':'Japonés','KO':'Coreano'}.get(flow.detected,flow.detected or 'Detectando…')
   flow.audio='Auto · '+label+(' · silencio' if flow.level<25 else '')

class Flow:
 def __init__(self,lang,source=None):
  self.detected='';self.confidence=0.;self.asr_delay=0.
  self.lang=lang;self.source=source or window();self.h,self.pid=self.source
  self.frames=collections.deque(maxlen=600);self.words=collections.deque(maxlen=40)
  self.stop=threading.Event();self.count=0;self.error='';self.audio='Iniciando audio…' if lang!='No' else 'Audio apagado';self.preview=None
  self.partial='';self.level=0;self.start=time.monotonic();self.changed=0;self.last_voice=0;self.audio_error=''
  self.updated=self.arrived=self.restarted=self.black=self.received=self.scan=0
  self.events=collections.deque(maxlen=75);self.times=collections.deque(maxlen=80)
 def begin(self):
  for fn in ([self.video,self.sound] if self.lang!='No' else [self.video]):
   threading.Thread(target=fn,daemon=True).start()
 def valid(self):
  return (w.IsWindow(self.h) and w.IsWindowVisible(self.h) and not w.IsIconic(self.h) and win32process.GetWindowThreadProcessId(self.h)[1]==self.pid and w.GetClassName(self.h)=='MozillaDialogClass' and w.GetWindowText(self.h).lower() in ('picture-in-picture','imagen en imagen','imagen sobre imagen'))
 def video(self):
  try:
   import cv2,numpy as np
   from windows_capture import WindowsCapture
   last=None
   retry=0
   while not self.stop.is_set():
    if not self.valid():raise ValueError('Reabrí el video flotante de Firefox y pulsá Iniciar.')
    cap=WindowsCapture(window_hwnd=self.h,cursor_capture=False,minimum_update_interval=70)
    started=time.monotonic()
    @cap.event
    def on_closed():
     if not self.stop.is_set() and not self.valid():
      self.error='Se cerró el video flotante.';self.stop.set()
    @cap.event
    def on_frame_arrived(frame,control):
     nonlocal last
     try:
      t=time.monotonic()
      if self.stop.is_set() or t-self.arrived<.064:return
      if not self.valid():raise ValueError('La ventana cambió. Volvé a iniciar.')
      self.arrived=t;self.received+=1
      scale=min(1.,768/frame.width,432/frame.height)
      arr=cv2.resize(frame.frame_buffer,(max(1,round(frame.width*scale)),max(1,round(frame.height*scale))),interpolation=cv2.INTER_AREA)
      grey=cv2.resize(cv2.cvtColor(arr,cv2.COLOR_BGRA2GRAY),(192,108),interpolation=cv2.INTER_AREA)
      if grey.std()<1.5:
       if not self.black:self.black=t
       return
      self.black=0
      delta=0.
      if last is not None:
       diff=cv2.absdiff(last,grey)
       if not diff.any():return
       delta=float(diff.mean())
       fraction=float((diff>18).mean())
       if fraction>.38 and delta>30:
        if not self.events or t-self.events[-1][0]>.55:self.events.append((t,'posible cambio de plano'))
       elif delta>.5 and t-self.scan>.32:
        self.scan=t
        pts=cv2.goodFeaturesToTrack(last,80,.018,6)
        if pts is not None and len(pts)>=8:
         nxt,ok,err=cv2.calcOpticalFlowPyrLK(last,grey,pts,None,winSize=(15,15),maxLevel=2)
         vectors=(nxt-pts).reshape(-1,2)[(ok.ravel()==1)&(err.ravel()<15)]
         if len(vectors)>=8:
          dx,dy=np.median(vectors,axis=0)
          if math.hypot(dx,dy)>1 and (not self.events or t-self.events[-1][0]>1):
           direction=('derecha' if dx>0 else 'izquierda') if abs(dx)>abs(dy) else ('abajo' if dy>0 else 'arriba')
           self.events.append((t,'desplazamiento aparente hacia '+direction))
       if fraction>.002 or delta>.3:self.changed=t
      last=grey
      rgb=cv2.cvtColor(arr,cv2.COLOR_BGRA2RGB)
      im=Image.fromarray(rgb)
      if self.stop.is_set():return
      self.preview=im;self.updated=t;self.count+=1;self.times.append(t)
      if not self.frames or t-self.frames[-1][0]>=.105 or delta>30:
       buf=io.BytesIO();im.save(buf,'JPEG',quality=82)
       self.frames.append((t,delta,buf.getvalue()))
       while len(self.frames)>1 and self.frames[0][0]<t-40:self.frames.popleft()
     except Exception as e:
      self.error='Captura: '+str(e);self.stop.set()
    ctrl=cap.start_free_threaded()
    try:
     while not self.stop.wait(.25):
      if not self.valid():raise ValueError('El video se cerró o se minimizó. Volvé a iniciar.')
      now=time.monotonic()
      if now-max(self.arrived,started)>5 or (now-max(self.updated,started)>7 and self.level>60 and now-self.restarted>16):
       if retry>=2 and self.preview is not None:continue
       if retry>=2:raise ValueError('Sin señal de Firefox. Reiniciá la ventana flotante.')
       retry+=1;self.restarted=now;break
      if self.updated>started+1:retry=0
    finally:ctrl.stop()
  except Exception as e:self.error=str(e);self.stop.set()
 def rate(self):
  now=time.monotonic()
  return sum(t>now-2 for t in list(self.times))/max(.25,min(2,now-self.start))
 def health(self):
  t=time.monotonic()
  if self.black and t-self.black>1:return 'Sin imagen visible'
  if t-max(self.arrived,self.start)>3:return 'Imagen fija o en pausa' if self.preview else 'Sin señal · reconectando'
  if t-max(self.updated,self.start)>3:return 'Imagen fija o en pausa'
  if not self.preview:return 'Conectando al video'
  return 'EN VIVO'
 def sound(self):
  try:
   if self.lang=='Auto':return monitor_audio(self)
   import winaudio,numpy as np
   rec=recognizer(self.lang)
   if self.stop.is_set():return
   with winaudio.Capture(pid=self.pid,sample_rate=16000,channels=1) as cap:
    if cap.target_pid!=self.pid:raise RuntimeError('No se aisló Firefox')
    block=bytearray()
    while not self.stop.is_set():
     x=cap.read_frame(180)
     if not x:continue
     block.extend(x)
     if len(block)<6400:continue
     data=bytes(block);block.clear()
     self.level=float(np.sqrt(np.mean(np.frombuffer(data,dtype='<i2').astype('float32')**2)))
     self.audio='Firefox · '+('con sonido' if self.level>25 else 'en silencio')
     final,text=speech(rec,boost(data))
     if final:
      if text:self.words.append((time.monotonic(),text));self.last_voice=time.monotonic()
      self.partial=''
     elif text!=self.partial:
      self.partial=text
      if text:self.last_voice=time.monotonic()
  except Exception as e:self.audio_error=str(e);self.audio='Audio no disponible · solo video'
 def transcript(self,since):
  return ' '.join([s for t,s in list(self.words) if t>=since]+[self.partial]).strip()[-1600:]
 def sequence(self,since,quick=False):
  now=time.monotonic()
  if not self.valid() or self.stop.is_set() or self.black:raise ValueError('Sin imagen visible del video.')
  fs=[f for f in list(self.frames) if f[0]>=since]
  if self.frames and (not fs or now-fs[-1][0]>.4):fs.append((now,0.,self.frames[-1][2]))
  if not fs:raise ValueError('Esperá a que se reúna video.')
  count=min(4 if quick else 20,len(fs))
  seq=[]
  for i in range(count):
   chunk=fs[i*len(fs)//count:(i+1)*len(fs)//count]
   seq.append(chunk[0] if i==0 else chunk[-1] if i==count-1 else max(chunk,key=lambda x:x[1]))
  if quick:
   if len(seq)<4:seq=[seq[round(j*(len(seq)-1)/3)] for j in range(4)]
   sheet=Image.new('RGB',(704,400),'#101520')
   for i,(_,_,data) in enumerate(seq):
    im=Image.open(io.BytesIO(data));im.thumbnail((352,200))
    sheet.paste(im,((i%2)*352,(i//2)*200))
   dt=' '.join(s for t,s in list(self.words) if t>=since-1.5)
   return [sheet],'Idioma '+(self.detected or self.lang)+'. Audio aproximado: '+(dt+' '+self.partial).strip()[-380:]
  sheet=Image.new('RGB',(1280,202*math.ceil(count/4)),'#101520')
  pen=ImageDraw.Draw(sheet)
  for i,(t,delta,data) in enumerate(seq):
   im=Image.open(io.BytesIO(data));im.thumbnail((318,178))
   x=(i%4)*320;y=(i//4)*202
   sheet.paste(im,(x+(320-im.width)//2,y))
   pen.text((x+6,y+181),'%.1f s'%(t-self.start),fill='white')
  now=fs[-1][0]
  motion='; '.join('%.1fs %s'%(t-self.start,msg) for t,msg in list(self.events) if t>=since)[-600:]
  dialogue=' '.join('%.1fs %s'%(t-self.start,s) for t,s in list(self.words) if t>=since-3)
  return [sheet,Image.open(io.BytesIO(fs[-1][2])).copy()],('Tramo %.1f a %.1f segundos. '%(fs[0][0]-self.start,now-self.start))+'Movimiento estimado (puede ser de cámara): '+motion+'. '+'Transcripción automática aproximada de Firefox (puede incluir otras pestañas): '+(dialogue+' '+self.partial).strip()[-1600:]
