import asyncio,io
from PIL import Image
from freefall.providers import chatgpt as c
from freefall.types import Frame,Message
async def main():
 try:
  provider=c.create('',None)
  client=await provider._client()
  print('account',client.account.get('type'),client.account.get('planType'))
  assert client.account.get('type')=='chatgpt'
  b=io.BytesIO()
  Image.new('RGB',(240,160),'blue').save(b,'JPEG')
  async for s in provider.stream([Message('system','Use freefall_commands with one line: done "COLOR" replacing COLOR with the English name of the color of this image.'),Message('user','Identify the color.')],images=[Frame(b.getvalue(),240,160,0)]): print(s)
 finally: await c.close_all()
asyncio.run(main())
