import asyncio,io,re,time,functools
from contextlib import ExitStack
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from playwright.sync_api import sync_playwright
from freefall.types import DisplayGeometry,Message,Frame
from freefall.providers import chatgpt as cg
from freefall.cli import build_parser
URL='https://playtictactoe.org/'
lines=['012','345','678','036','147','258','048','246']
def end(s):
 for row in lines:
  v=''.join(s[int(i)] for i in row)
  if v in ('xxx','ooo'):return v[0]
 if '.' not in s:return 'tie'
@functools.lru_cache(None)
def value(s):
 if end(s):return {'x':10+s.count('.'),'o':-10-s.count('.'),'tie':0}[end(s)]
 x=s.count('x')==s.count('o')
 return (max if x else min)(value(s[:i]+('x' if x else 'o')+s[i+1:]) for i,a in enumerate(s) if a=='.')
class Match:
 name='Edge-1P'
 pending=None
 final=None
 down=False
 def call(self,fn,*args):
  return self.pool.submit(fn,*args).result(timeout=40)
 def open(self):
  self.pw=sync_playwright().start()
  self.browser=self.pw.chromium.launch(channel='msedge',chromium_sandbox=True,headless=False)
  self.page=self.browser.new_page(viewport={'width':960,'height':800},locale='en-US',accept_downloads=False)
  self.page.set_default_timeout(5000)
  self.page.goto(URL,wait_until='domcontentloaded',timeout=25000)
  self.cells=self.page.locator('.board .square')
  self.page.locator('.scores.p1').wait_for()
  self.page.wait_for_timeout(1000)
  if self.state()!='.........' or self.score()!=[0,0,0]:raise RuntimeError('Se requiere partida nueva')
  self.snap()
 def score(self):
  text=self.page.locator('.scores.p1').inner_text().upper()
  if 'COMPUTER' not in text or '1P' not in text:raise RuntimeError('No es contra la computadora')
  return list(map(int,re.findall(r'(?m)^\s*(\d+)\s*$',text)))
 def state(self):
  if self.page.url!=URL or self.cells.count()!=9:raise RuntimeError('Tablero incorrecto')
  return self.cells.evaluate_all("""ss=>ss.map(s=>{let c=s.firstElementChild.classList;return c.contains('x')?'x':c.contains('o')?'o':'.'}).join('')""")
 def snap(self):
  png=self.page.locator('.board').screenshot(timeout=3000)
  self.image=Image.open(io.BytesIO(png)).convert('RGB').resize((450,450))
 def grab(self,display,max_edge):return self.image.copy()
 def play(self,s,i):
  if self.final or self.state()!=s or self.score()!=[0,0,0] or s[i]!='.' or end(s) or s.count('x')!=s.count('o'):raise RuntimeError('Turno invalido')
  self.cells.nth(i).click(timeout=1800)
  self.page.mouse.move(5,400)
  for _ in range(35):
   self.page.wait_for_timeout(150)
   t=self.state()
   if self.score()!=[0,0,0] or (t[i]=='x' and t.count('o')==s.count('o')+1):break
  self.page.wait_for_timeout(750)
  t=self.state()
  score=self.score()
  print('Tablero:',t,'Marcador X/empate/O:',score,flush=True)
  if score!=[0,0,0]:
   if score not in ([1,0,0],[0,1,0],[0,0,1]):raise RuntimeError('Marcador inesperado')
   self.final=['Victoria de Freefall','Empate','Victoria de la computadora'][score.index(1)]
   self.proof=self.page.locator('.game').screenshot()
   self.scores=self.page.locator('.scores').screenshot()
  elif t[i]!='x' or t.count('o')!=s.count('o')+1 or end(t):raise RuntimeError('No se pudo confirmar el turno')
  self.snap()
 def post(self,e):
  if e.kind=='sleep':time.sleep(e.ms/1000);return
  if e.kind=='mouse_move':return
  if e.kind not in ('mouse_down','mouse_up') or e.button!='left' or not self.pending:raise RuntimeError('Accion no permitida')
  s,i=self.pending
  if e.kind=='mouse_down':
   if abs(e.x-(75+150*(i%3)))>5 or abs(e.y-(75+150*(i//3)))>5:raise RuntimeError('Coordenadas incorrectas')
   self.down=True
  elif self.down:
   self.pending=None
   self.down=False
   self.call(self.play,s,i)
 def close(self):
  if hasattr(self,'browser'):self.browser.close()
  if hasattr(self,'pw'):self.pw.stop()
def game(runner,folder,model=''):
 m=Match()
 raw=cg.ChatGPTProvider.stream
 async def choose(provider,messages,**kwargs):
  if m.final:
   yield 'done "'+m.final+'"\n'
   return
  s=await asyncio.to_thread(m.call,m.state)
  if end(s) or s.count('x')!=s.count('o'):raise RuntimeError('No es turno de X')
  best=[i+1 for i,c in enumerate(s) if c=='.' and value(s[:i]+'x'+s[i+1:])==value(s)]
  buf=io.BytesIO()
  m.image.save(buf,'JPEG')
  msgs=[Message('system','Return one freefall_commands line: done "N" where N is a single listed cell number. No other output.'),Message('user',f'Choose a strong tic-tac-toe move for X. Board row-major 1..9: {s}. Choose ONLY from optimal cells {best}. Prefer center then corners.')]
  reply=''.join([chunk async for chunk in raw(provider,msgs,images=[Frame(buf.getvalue(),450,450,0)])])
  match=re.fullmatch(r'\s*done\s+"?([1-9])"?\s*',reply)
  if not match or int(match[1]) not in best:raise RuntimeError('Jugada no validada')
  i=int(match[1])-1
  print('ChatGPT Plus eligio casilla',i+1,flush=True)
  m.pending=(s,i)
  yield f'click {75+150*(i%3)} {75+150*(i//3)}\n'
 with ThreadPoolExecutor(max_workers=1) as m.pool,ExitStack() as stack:
  stack.callback(m.call,m.close)
  m.call(m.open)
  for key,fn in [('freefall.act.backend.make_input_backend',lambda live:m),('freefall.capture.backends.make_backend',lambda *a:m),('freefall.capture.displays.pick_display',lambda n:DisplayGeometry(1,0,0,450,450,1)),('freefall.capture.displays.cursor_position',lambda:None)]:
   stack.enter_context(patch(key,fn))
  stack.enter_context(patch.object(cg.ChatGPTProvider,'stream',choose))
  args=build_parser().parse_args(['run','--provider','chatgpt:'+model,'--live','--decider','local','--max-turns','10','--text=Jugar una partida de tres en raya como X contra la computadora.'])
  args.session_runner=runner
  rc=args.func(args)
  if m.final:
   print('Resultado verificado:',m.final)
   (folder/'partida.png').write_bytes(m.proof)
   (folder/'marcador.png').write_bytes(m.scores)
   time.sleep(3)
  return rc
