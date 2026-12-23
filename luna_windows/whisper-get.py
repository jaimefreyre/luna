import sys,pathlib,os,urllib.request as req,json,shutil,hashlib
url='https://huggingface.co'
size='base' if '--base' in sys.argv else 'tiny'
repo='Systran/faster-whisper-'+size
meta=json.load(req.urlopen(url+'/api/models/'+repo+'?blobs=true',timeout=15))
folder=pathlib.Path(os.environ['LOCALAPPDATA'])/'FreefallCLI'/('whisper-'+size)
folder.mkdir(exist_ok=True)
for f in meta['siblings']:
 name=f['rfilename']
 if name not in ['config.json','tokenizer.json','vocabulary.txt','model.bin','preprocessor_config.json']:continue
 dest=folder/name
 print(name,f.get('size'),flush=True)
 if not dest.exists():
  with req.urlopen(url+'/'+repo+'/resolve/'+meta['sha']+'/'+name,timeout=60) as r, dest.with_suffix('.part').open('wb') as out:shutil.copyfileobj(r,out)
  tmp=dest.with_suffix('.part')
  assert tmp.stat().st_size==f['size']
  if f.get('lfs'):assert hashlib.sha256(tmp.read_bytes()).hexdigest()==f['lfs']['sha256']
  tmp.replace(dest)
