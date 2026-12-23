import shutil
import asyncio,io,os,re,time,datetime
from contextlib import ExitStack
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from playwright.sync_api import sync_playwright
import chess,chess.pgn,chess.engine
from freefall.types import DisplayGeometry,Message
from freefall.providers import chatgpt as cg
from freefall.cli import build_parser
URL='https://zeyu2001.github.io/chess-ai/'
MODEL='gpt-6.1-terra'
def xy(sq):return (40+80*chess.square_file(sq),600-80*chess.square_rank(sq))
def signature(b):return {chess.square_name(k):v.symbol() for k,v in b.piece_map().items()}
class Chess:
 name='Edge-Chess-1P'
 final=None
 pending=None
 down=False
 def __init__(self,folder):
  self.base=folder
  self.b=chess.Board()
  self.dest=folder/'partidas'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
  self.dest.mkdir(parents=True)
 def call(self,fn,*a):return self.pool.submit(fn,*a).result(timeout=55)
 def open(self):
  self.pw=sync_playwright().start()
  self.browser=self.pw.chromium.launch(channel='msedge',chromium_sandbox=True,headless=False)
  self.page=p=self.browser.new_page(viewport={'width':1280,'height':900},locale='en-US',accept_downloads=False)
  p.set_default_timeout(6000)
  p.goto(URL,wait_until='domcontentloaded',timeout=30000)
  self.grid=p.locator('.board-b72b1')
  self.grid.wait_for()
  p.get_by_text('Settings',exact=True).first.click()
  p.locator('#search-depth').select_option('1')
  p.wait_for_timeout(600)
  if self.read()!=signature(self.b):raise RuntimeError('No es la posicion inicial')
  self.snap()
  self.sf=chess.engine.SimpleEngine.popen_uci([shutil.which('node.exe') or 'node.exe',str(self.base/'chess-tools/node_modules/stockfish/bin/stockfish-19-lite-single.js')],timeout=10)
  print('IA rival: Simple Chess AI, profundidad 1. Blancas:',MODEL,'+',self.sf.id['name'],flush=True)
 def read(self):
  if self.page.url!=URL or self.page.locator('#search-depth').input_value()!='1' or self.grid.locator('[data-square]').count()!=64:raise RuntimeError('Cambio de tablero')
  pieces=self.grid.locator('[data-square] img[data-piece]').evaluate_all('imgs=>imgs.map(i=>[i.parentElement.dataset.square,i.dataset.piece])')
  return {s:c[1] if c[0]=='w' else c[1].lower() for s,c in pieces}
 def snap(self):
  self.image=Image.open(io.BytesIO(self.grid.screenshot())).convert('RGB').resize((640,640))
 def grab(self,display,max_edge):return self.image.copy()
 def options(self):
  b=self.b
  if not b.turn or self.read()!=signature(b):raise RuntimeError('Posicion no sincronizada')
  moves=[m for m in b.legal_moves if m.promotion in (None,chess.QUEEN)]
  rows=self.sf.analyse(b,chess.engine.Limit(depth=13,time=1.2),root_moves=moves,multipv=min(3,len(moves)))
  return [(r['pv'][0].uci(),b.san(r['pv'][0]),str(r['score'].white())) for r in rows]
 def save(self):
  g=chess.pgn.Game.from_board(self.b)
  g.headers.update(Event='Freefall LIVE',Site=URL,Date=datetime.date.today().strftime('%Y.%m.%d'),White='Freefall - '+MODEL+' + Stockfish 19 Lite',Black='Simple Chess AI depth 1',Round='1')
  if self.final:g.headers['Result']=self.final
  (self.dest/'partida.pgn').write_text(str(g)+'\n',encoding='utf8')
 def play(self,fen,m):
  b=self.b
  if self.final or b.fen()!=fen or not b.turn or m not in b.legal_moves or self.read()!=signature(b):raise RuntimeError('Jugada cancelada')
  cell=lambda sq:self.grid.locator('[data-square='+chess.square_name(sq)+']')
  white=b.san(m)
  cell(m.from_square).drag_to(cell(m.to_square),timeout=4000)
  self.page.mouse.move(5,5)
  b.push(m)
  replies=[]
  for reply in b.legal_moves:
   b.push(reply)
   replies.append((signature(b),reply))
   b.pop()
  black=''
  for _ in range(55):
   self.page.wait_for_timeout(200)
   view=self.read()
   status=self.page.locator('#status').inner_text().strip()
   if view==signature(b) and (b.is_game_over() or ('draw' in status.lower() and not status.startswith('No '))):break
   reply=next((r for sig,r in replies if sig==view),None)
   if reply:
    black=b.san(reply)
    b.push(reply)
    break
  else:raise RuntimeError('Sin respuesta legal verificable')
  self.page.wait_for_timeout(500)
  if self.read()!=signature(b):raise RuntimeError('Posicion inestable')
  self.snap()
  status=self.page.locator('#status').inner_text().strip()
  print('JUGADA',len(b.move_stack)//2+(len(b.move_stack)%2),white,black,'|',status,flush=True)
  if b.is_game_over():self.final=b.result()
  elif 'draw' in status.lower() and not status.startswith('No ') and b.can_claim_draw():self.final='1/2-1/2'
  self.save()
  if self.final:
   self.page.screenshot(path=str(self.dest/'resultado.png'))
   print('FINAL',self.final,status,self.dest,flush=True)
 def post(self,e):
  if e.kind=='sleep':time.sleep(e.ms/1000);return
  if e.kind in ('mouse_move','mouse_drag'):return
  if e.kind not in ('mouse_down','mouse_up') or e.button!='left' or not self.pending:raise RuntimeError('Solo se permite arrastrar piezas')
  fen,m=self.pending
  x,y=xy(m.from_square if e.kind=='mouse_down' else m.to_square)
  if e.x is None or e.y is None or abs(x-e.x)>3 or abs(y-e.y)>3:raise RuntimeError('Casilla no validada')
  if e.kind=='mouse_down':self.down=True
  elif self.down:
   self.down=False
   self.pending=None
   self.call(self.play,fen,m)
 def close(self):
  if hasattr(self,'sf'):self.sf.close()
  if hasattr(self,'browser'):self.browser.close()
  if hasattr(self,'pw'):self.pw.stop()
def game(runner,folder,model=''):
 global MODEL
 MODEL=model or 'gpt-6.1-terra'
 m=Chess(folder)
 raw=cg.ChatGPTProvider.stream
 async def choose(provider,messages,**kwargs):
  if m.final:
   yield 'done "Partida terminada '+m.final+'"\n'
   return
  if provider.model!=MODEL:raise RuntimeError('Modelo incorrecto')
  client=await provider._client()
  limits=(await client.request('account/rateLimits/read',{}))['rateLimits']
  if any((limits.get(k) or {}).get('usedPercent',100)>=95 for k in ['primary','secondary']):raise RuntimeError('Reserva de cuota Plus alcanzada')
  options=await asyncio.to_thread(m.call,m.options)
  msgs=[Message('system','Choose White move from candidates. Output only a freefall_commands line: done "e2e4" with your chosen UCI move. Prefer forced mate, then the highest evaluation, then aggressive threats against the beginner AI.'),Message('user',f'FEN {m.b.fen()}. Ranked legal candidates (UCI,SAN,score for White): {options}')]
  reply=''.join([chunk async for chunk in raw(provider,msgs)])
  match=re.fullmatch(r'\s*done\s+"?([a-h][1-8][a-h][1-8]q?)"?\s*',reply)
  if not match or match[1] not in [a[0] for a in options]:raise RuntimeError('El modelo no devolvio una jugada validada')
  move=chess.Move.from_uci(match[1])
  print(MODEL,move,'|',options,flush=True)
  m.pending=(m.b.fen(),move)
  yield 'drag %d %d %d %d\n'%(*xy(move.from_square),*xy(move.to_square))
 with ThreadPoolExecutor(max_workers=1) as m.pool,ExitStack() as stack:
  stack.callback(m.call,m.close)
  m.call(m.open)
  for key,fn in [('freefall.act.backend.make_input_backend',lambda live:m),('freefall.capture.backends.make_backend',lambda *a:m),('freefall.capture.displays.pick_display',lambda n:DisplayGeometry(1,0,0,640,640,1)),('freefall.capture.displays.cursor_position',lambda:None)]:
   stack.enter_context(patch(key,fn))
  stack.enter_context(patch.object(cg.ChatGPTProvider,'stream',choose))
  stack.enter_context(patch.dict(os.environ,FREEFALL_MAX_SECONDS='1400'))
  args=build_parser().parse_args(['run','--provider','chatgpt:'+MODEL,'--live','--decider','local','--max-turns','130','--text=Jugar una partida de ajedrez con blancas contra la computadora.'])
  args.session_runner=runner
  rc=args.func(args)
  if m.final:time.sleep(3)
  return rc if m.final else 1
