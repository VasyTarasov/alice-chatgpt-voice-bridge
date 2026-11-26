"""Local-only media fetcher. Never log request bodies or signed URLs."""
import http.server,json,urllib.request,urllib.parse
STATUS={'requests':0,'success':0,'last_error':''}
def valid_url(raw):
    try:
        u=urllib.parse.urlsplit(raw)
        return u.scheme=='https' and not u.username and not u.password and u.port in (None,443) and u.hostname.endswith('.googlevideo.com')
    except Exception:return False
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not valid_url(newurl):raise ValueError('redirect rejected')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def serve_media(handler):
    if handler.client_address[0] not in ('127.0.0.1','::1') or handler.headers.get('Origin') or handler.headers.get('X-Hub-Media')!='speaker':
        handler.send_error(403);return
    try:
        STATUS['requests']+=1
        sent=False
        size=int(handler.headers.get('Content-Length','0'))
        if not 0<size<=16384:raise ValueError()
        data=json.loads(handler.rfile.read(size));raw=data['url'];start=int(data['start']);end=int(data['end'])
        if not valid_url(raw) or not 0<=start<=end or end-start>=1048576:raise ValueError()
        req=urllib.request.Request(raw,headers={'Range':f'bytes={start}-{end}','Accept-Encoding':'identity'})
        with urllib.request.build_opener(Redirect()).open(req,timeout=15) as response:
            length=int(response.headers.get('Content-Length','0'))
            if response.status!=206 or not 0<length<=1048576:raise ValueError()
            handler.send_response(206)
            for name in ('Content-Type','Content-Range','Accept-Ranges'):
                if response.headers.get(name):handler.send_header(name,response.headers[name])
            handler.send_header('Content-Length',str(length));handler.send_header('Cache-Control','no-store');handler.end_headers();sent=True
            remaining=length
            while remaining:
                body=response.read(min(16384,remaining))
                if not body:raise ValueError()
                handler.wfile.write(body);handler.wfile.flush();remaining-=len(body)
            STATUS['success']+=1;STATUS['last_error']=''
    except Exception as error:
        STATUS['last_error']=type(error).__name__+(':'+str(error.code) if hasattr(error,'code') else '')
        if not sent:
            try:handler.send_error(502,'Media relay unavailable')
            except (BrokenPipeError,ConnectionResetError):pass
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        if self.path=='/internal/media':serve_media(self)
        else:self.send_error(404)
    def do_GET(self):
        if self.path!='/internal/media-status':self.send_error(404);return
        body=json.dumps(STATUS).encode();self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
