import os,json,time,threading,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
lock=threading.Lock()
calls=[]
class Handler(BaseHTTPRequestHandler):
 def send(self,status,data,kind='application/json'):
  self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
 def do_GET(self):
  if self.path.split('?')[0]=='/': self.send(200,Path('index.html').read_bytes(),'text/html; charset=utf-8')
  else: self.send(404,b'{}')
 def do_POST(self):
  if self.path!='/api/study': return self.send(404,b'{}')
  key=os.environ.get('GEMINI_API_KEY')
  if not key:return self.send(503,b'{}')
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<100000:return self.send(413,b'{}')
   body=json.loads(self.rfile.read(n))
   prompt=body['prompt']
   if not isinstance(prompt,str) or len(prompt)>15000:return self.send(400,b'{}')
   with lock:
    now=time.time()
    calls[:]=[t for t in calls if now-t<86400]
    if len(calls)>=20 or sum(now-t<60 for t in calls)>=3:return self.send(429,b'{}')
    calls.append(now)
   payload={'contents':[{'parts':[{'text':prompt}]}],'generationConfig':{'responseMimeType':'application/json','temperature':0.2}}
   models_req=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models?pageSize=100',headers={'x-goog-api-key':key})
   with urllib.request.urlopen(models_req,timeout=30) as mr: models=json.load(mr).get('models',[])
   available=[m['name'] for m in models if 'generateContent' in m.get('supportedGenerationMethods',[]) and ('flash' in m['name'] or 'hydrogen' in m['name']) and not any(x in m['name'] for x in ['image','audio','tts','live','robotics','preview'])]
   model=next((m for m in available if m=='models/gemini-4-hydrogen'),None) or next((m for m in available if m=='models/gemini-2.5-flash'),None) or next((m for m in available if 'flash-lite' in m),None) or next(iter(available),None)
   if not model:return self.send(404,b'{}')
   req=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/'+model+':generateContent',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','x-goog-api-key':key})
   with urllib.request.urlopen(req,timeout=90) as res:self.send(200,res.read())
  except urllib.error.HTTPError as e:self.send(e.code,b'{}')
  except Exception:self.send(502,b'{}')
ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','10000'))),Handler).serve_forever()
