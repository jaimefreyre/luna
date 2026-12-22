import os,subprocess,sys,pathlib
from freefall.providers import chatgpt
from freefall.cli import main
ps=r"""
$ErrorActionPreference='Stop'
$env:PSModulePath="$PSHOME\Modules"
$app=Get-AppxPackage OpenAI.Codex
if($app.PackageFamilyName -ne 'OpenAI.Codex_2p2nqsd0c76g0'){throw 'Paquete inesperado'}
$file=Join-Path $app.InstallLocation 'app\resources\codex.exe'
$s=Get-AuthenticodeSignature -LiteralPath $file
if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notlike '*OpenAI OpCo, LLC*'){throw 'Firma incorrecta'}
$file
"""
root=pathlib.Path(__file__).parent
os.chdir(root)
exe=subprocess.check_output([os.environ['SystemRoot']+r'\System32\WindowsPowerShell\v1.0\powershell.exe','-NoProfile','-NonInteractive','-Command',ps],text=True).strip()
if not chatgpt.trusted_executable(exe): sys.exit('Codex no supera el control de permisos.')
for key in list(os.environ):
 if key.startswith('FREEFALL_') or key.endswith('_API_KEY'): del os.environ[key]
os.environ.update(FREEFALL_CODEX_BIN=exe,FREEFALL_PROVIDER='chatgpt:',FREEFALL_DECIDER='local',FREEFALL_GROUNDER='')
if sys.argv[1:]==['test']:
 import runpy
 runpy.run_path(str(root/'probe.py'))
 sys.exit()
print('Freefall con ChatGPT Plus. Simula acciones sin controlar el equipo.')
print('Al enviar una tarea se comparte la pantalla con ChatGPT. Oculta datos privados.')
task=input('Tarea (Enter para cancelar): ').strip()
if task:
 sys.argv=['freefall','run','--provider','chatgpt:','--decider','local','--dry-run','--text='+task]
 sys.exit(main())
