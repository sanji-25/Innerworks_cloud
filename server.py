"""Private authenticated HTTP render service; no public video or user data endpoints."""
import hmac,json,os,re,shutil,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from engine import build,writejson
STORE=Path(os.getenv('WORK_DIR','/tmp/innerworks-jobs'));STORE.mkdir(parents=True,exist_ok=True)
LOCK=threading.Lock();JOBS={}
def jobdir(j):return STORE/j
def worker(j,used):
 try:
  m=build(jobdir(j),used)
  with LOCK:JOBS[j]={'state':'ready','metadata':m}
 except Exception as e:
  print('Job failed:',type(e).__name__,str(e)[:240],flush=True)
  with LOCK:JOBS[j]={'state':'failed','message':str(e)[:240]}
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass # do not log secrets or request metadata
 def respond(self,code,content):
  b=json.dumps(content).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def auth(self):
  secret=os.getenv('RENDER_SECRET','')
  return len(secret)>=32 and hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+secret)
 def parse_job(self):
  m=re.fullmatch(r'/jobs/(\d{4}-\d{2}-\d{2})(/video)?',self.path)
  return m.groups() if m else None
 def do_GET(self):
  if self.path=='/health':return self.respond(200,{'ok':True})
  if not self.auth():return self.respond(401,{'error':'Unauthorized'})
  parsed=self.parse_job()
  if not parsed:return self.respond(404,{'error':'not found'})
  j,video=parsed
  with LOCK:status=JOBS.get(j)
  if not status:return self.respond(404,{'state':'missing'})
  if not video:return self.respond(200,status)
  p=jobdir(j)/'final.mp4'
  if status['state']!='ready' or not p.exists():return self.respond(409,{'error':'video not ready'})
  self.send_response(200);self.send_header('Content-Type','video/mp4');self.send_header('Content-Length',str(p.stat().st_size));self.send_header('Cache-Control','no-store');self.end_headers()
  with p.open('rb') as f:shutil.copyfileobj(f,self.wfile)
 def do_POST(self):
  if not self.auth():return self.respond(401,{'error':'Unauthorized'})
  parsed=self.parse_job()
  if not parsed or parsed[1]:return self.respond(404,{'error':'not found'})
  j=parsed[0]
  if j!=datetime.now(ZoneInfo('Asia/Kolkata')).strftime('%Y-%m-%d'):return self.respond(400,{'error':'Only today’s scheduled job may be started'})
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 2<=n<=50000:raise ValueError()
   data=json.loads(self.rfile.read(n));used=data.get('used',[])
   if not isinstance(used,list) or len(used)>400 or any(not isinstance(x,str) or not re.fullmatch('[a-z0-9-]{1,100}',x) for x in used):raise ValueError()
  except (ValueError,TypeError):return self.respond(400,{'error':'invalid job payload'})
  with LOCK:
   if j in JOBS:return self.respond(200,JOBS[j])
   if any(x['state']=='running' for x in JOBS.values()):return self.respond(409,{'error':'Another render running'})
   # Remove only old job directories, never the active job.
   for key in list(JOBS):
    JOBS.pop(key);shutil.rmtree(jobdir(key),ignore_errors=True)
   JOBS[j]={'state':'running'}
  threading.Thread(target=worker,args=(j,used),daemon=True).start()
  return self.respond(202,{'state':'running'})
if __name__=='__main__':
 if len(os.getenv('RENDER_SECRET',''))<32:raise SystemExit('RENDER_SECRET must be 32+ random characters')
 ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler).serve_forever()
