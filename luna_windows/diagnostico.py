from pathlib import Path
import runpy,time
Flow=runpy.run_path(str(Path(__file__).with_name('flujo.py')))['Flow']
f=Flow('No')
f.begin()
try:
 for i in range(10):
  time.sleep(1)
  if f.error:raise SystemExit(f.error)
  print(f.health(), '| recibidos',f.received,'| distintos',f.count,'| fps',round(f.rate(),1),flush=True)
 print('Muestras distintas en memoria:',len(set(x[2] for x in list(f.frames))))
finally:
 f.stop.set()
 time.sleep(.8)
