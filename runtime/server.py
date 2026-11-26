import shutil
import concurrent.futures
import atexit
import http.client
import http.server
import json
import ipaddress
import mimetypes
import re
import socketserver
import subprocess
import threading
import time
from pathlib import Path
from media_relay import serve_media, STATUS as MEDIA_STATUS
from chat_voice import Coordinator

APP = Path(__file__).resolve().parent
WORK = APP.parent / '.local'
CONFIG_PATH = APP / 'config.json'
CONFIG = json.loads((CONFIG_PATH if CONFIG_PATH.exists() else APP.parent/'configs/config.example.json').read_text(encoding='utf-8'))
CHAT_VOICE = Coordinator(json.loads((APP.parent/'configs/chat_voice.json').read_text(encoding='utf-8')))
STATIONS = {station['id']: station for station in CONFIG['stations']}
SAFE_ACTIONS = {'play','search','select','jump','queue','pause','resume','toggle','stop','next','previous','seek','shuffle-on','shuffle-off'}
POOL = concurrent.futures.ThreadPoolExecutor(max_workers=8)
HEALTH = {}
HEALTH_LOCK = threading.Lock()

def safe_text(value):
    value = re.sub(r'https?://\S+', '[ссылка]', str(value))
    value = re.sub(r'[A-Za-z0-9_+/=-]{48,}', '[скрыто]', value)
    return value[:500]

def clean_track(track):
    return {key: track.get(key) for key in ('id','title','artists','duration_ms','thumbnail_url') if key in track}

def clean_response(data):
    result = {}
    if isinstance(data.get('state'), dict):
        state = data['state']
        result['state'] = {key: state.get(key) for key in ('version','status','index','position_ms','announce','logged_in','native_media','radio','shuffle')}
        result['state']['queue'] = [clean_track(track) for track in (state.get('queue') or [])[:500]]
        if state.get('error'):
            result['state']['error'] = safe_text(state['error'])
    if isinstance(data.get('tracks'), list):
        result['tracks'] = [clean_track(track) for track in data['tracks'][:100]]
    if data.get('error'):
        result['error'] = safe_text(data['error'])
    return result

def player(station, command=None):
    connection = http.client.HTTPConnection(station['host'], station['player_port'], timeout=48 if command else 4)
    try:
        headers = {'Host': f"{station['host']}:{station['player_port']}"}
        if command:
            headers.update({'Content-Type':'application/json','X-Ytm-Client':'web','Origin':f"http://{station['host']}:{station['player_port']}"})
            connection.request('POST', '/api/command', json.dumps(command).encode(), headers)
        else:
            connection.request('GET', '/api/state', headers=headers)
        response = connection.getresponse()
        body = response.read(2 * 1024 * 1024)
        data = clean_response(json.loads(body))
        data.update(id=station['id'], name=station['name'], host=station['host'], online=True)
        return data
    except Exception as error:
        return {'id':station['id'],'name':station['name'],'host':station['host'],'online':False,'error':'Плеер недоступен' if not command else 'Не удалось связаться с плеером','error_type':type(error).__name__}
    finally:
        connection.close()

def ssh_base(station):
    key=Path(station['key']).expanduser()
    if not key.is_absolute():key=APP.parent/key
    known=Path(CONFIG.get('known_hosts','.local/known_hosts')).expanduser()
    if not known.is_absolute():known=APP.parent/known
    executable=CONFIG.get('ssh_executable') or shutil.which('ssh')
    if not executable:raise RuntimeError('OpenSSH client is required')
    return [executable,'-i',str(key),'-p',str(station.get('ssh_port',2222)),'-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','HostKeyAlias=alice-station'+station['id'],'-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(known),'-o','ConnectTimeout=5','root@'+station['host']]

def ssh(station, command, timeout=15):
    args = ssh_base(station)+[command]
    result = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:
        raise RuntimeError('SSH недоступен; проверьте адрес и ключ колонки')
    return result.stdout.decode(errors='replace')

class MediaTunnels:
    def __init__(self):
        self.stop=threading.Event();self.processes={};self.lock=threading.Lock()
    def start(self):
        for station in STATIONS.values():
            threading.Thread(target=self.keep,args=(station,),daemon=True).start()
    def keep(self,station):
        while not self.stop.is_set():
            args=ssh_base(station)
            args=args[:-1]+['-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=10','-o','ServerAliveCountMax=3','-R',f"127.0.0.1:18885:127.0.0.1:{CONFIG['port']}",'-N',args[-1]]
            try:
                process=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                with self.lock:self.processes[station['id']]=process
                while process.poll() is None and not self.stop.wait(2):pass
                if self.stop.is_set():process.terminate()
            except Exception:pass
            self.stop.wait(10)
    def close(self):
        self.stop.set()
        with self.lock:
            for process in self.processes.values():
                if process.poll() is None:process.terminate()

HEALTH_COMMAND = r"""printf 'uid='; id -u
printf 'version='; cat /system/vendor/quasar/version_full; echo
printf 'uptime='; cut -d . -f 1 /proc/uptime
printf 'free_kb='; df -Pk /data | tail -n 1 | awk '{print $4}'
printf 'memory_kb='; awk '/MemAvailable:/ {print $2}' /proc/meminfo
amixer sget Master 2>/dev/null | sed -n 's/.*\[\([0-9]*\)%\].*/volume=\1/p' | head -n 1
printf 'ota_running='; if ps | grep -q '[m]aind --updatesd'; then echo true; else echo false; fi
"""
def health(station, force=False):
    with HEALTH_LOCK:
        cached = HEALTH.get(station['id'])
    if cached and not force and time.time()-cached['checked_at'] < 45:
        return cached
    result = {'id':station['id'],'checked_at':time.time()}
    try:
        output = ssh(station, HEALTH_COMMAND)
        result['ssh_online'] = True
        for line in output.splitlines():
            key, sep, value = line.partition('=')
            if sep and key in {'uid','version','uptime','free_kb','memory_kb','volume','ota_running'}:
                result[key] = safe_text(value)
    except Exception:
        result['ssh_online'] = False
    with HEALTH_LOCK:
        HEALTH[station['id']] = result
    return result

class Handler(http.server.BaseHTTPRequestHandler):
    def valid_host(self):
        host = self.headers.get('Host','').split(':')[0].lower()
        if host == 'localhost':
            return True
        try:
            return ipaddress.ip_address(host).is_private
        except ValueError:
            return False
    def log_message(self, *args):
        pass
    def reply(self, code, data, mime='application/json; charset=utf-8'):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {'error':'Используйте локальный адрес панели'})
        path = self.path.split('?',1)[0]
        if path == '/api/stations':
            futures = [POOL.submit(player, station) for station in STATIONS.values()]
            return self.reply(200, {'stations':[future.result() for future in futures]})
        if path == '/api/relay-status':
            return self.reply(200, dict(MEDIA_STATUS))
        if path == '/api/voice/status':
            result=CHAT_VOICE.status()
            try:
                settings=json.loads((APP/'voice-runtime.json').read_text())
                connection=http.client.HTTPConnection('127.0.0.1',8771,timeout=.5)
                try:
                    connection.request('GET','/status');runtime=json.loads(connection.getresponse().read(8192))
                finally:connection.close()
                result.update(stage='browser_audio_bridge',enabled=bool(settings.get('wake_stations')),station_hook_installed=bool(settings.get('wake_stations')),adapter_ready=bool(runtime.get('ready')),audio_capture=bool(runtime.get('station')),owner_station=runtime.get('station'),stations=settings.get('wake_stations',[]),browser_connected=runtime.get('browser_connected',False))
                result.update(armed=bool(runtime.get('armed')),adapter_ready=bool(runtime.get('armed') or runtime.get('ready')),voice_running=bool(runtime.get('ready')),voice_starting=bool(runtime.get('starting')),managed_chat=bool(runtime.get('managed_chat')),conversation_policy=runtime.get('conversation_policy'),reset_pending=bool(runtime.get('reset_pending')),audio_engine=runtime.get('audio_engine'))
            except Exception:pass
            return self.reply(200,result)
        if path.startswith('/api/health/') and path.rsplit('/',1)[-1] in STATIONS:
            return self.reply(200, health(STATIONS[path.rsplit('/',1)[-1]]))
        name = 'index.html' if path == '/' else path.lstrip('/')
        if name not in {'index.html','app.js','style.css'}:
            return self.reply(404, {'error':'Не найдено'})
        file = APP / name
        self.reply(200, file.read_bytes(), (mimetypes.guess_type(name)[0] or 'application/octet-stream')+'; charset=utf-8')
    def do_POST(self):
        if not self.valid_host():
            return self.reply(403, {'error':'Используйте локальный адрес панели'})
        if self.path == '/internal/media':
            return serve_media(self)
        if self.path == '/internal/voice/request':
            if self.client_address[0]!='127.0.0.1' or self.headers.get('Origin') or self.headers.get('X-Hub-Voice')!='station':
                return self.reply(403,{'accepted':False})
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=8192:raise ValueError()
                data=json.loads(self.rfile.read(size))
                if data.get('station') not in STATIONS or not isinstance(data.get('text'),str) or len(data['text'])>2000:raise ValueError()
                connection=http.client.HTTPConnection('127.0.0.1',8771,timeout=7)
                try:
                    connection.request('POST','/request',json.dumps(data),{'Content-Type':'application/json','X-Voice-Control':'local'})
                    response=connection.getresponse();result=json.loads(response.read(8192))
                finally:connection.close()
                return self.reply(200,{k:result[k] for k in ('accepted','action','reason') if k in result})
            except Exception:
                return self.reply(200,{'accepted':False,'reason':'bridge_unavailable'})
        origin = self.headers.get('Origin','')
        host = self.headers.get('Host','')
        if self.headers.get('X-Hub-Client') != 'web' or (origin and origin not in {'http://'+host,'https://'+host}):
            return self.reply(403, {'error':'Команда разрешена только из панели'})
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0 < size <= 16384:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            selected = data.get('station')
            if selected not in STATIONS and selected != 'all':
                raise ValueError
            targets = list(STATIONS.values()) if selected == 'all' else [STATIONS[selected]]
            if self.path == '/api/voice/preview':
                return self.reply(200, CHAT_VOICE.preview(selected,data['text']))
            if self.path == '/api/action':
                action = data.get('action')
                if action not in SAFE_ACTIONS:
                    raise ValueError
                command = {'action':action}
                if 'query' in data:
                    command['query'] = str(data['query'])[:500]
                if 'index' in data:
                    command['index'] = int(data['index'])
                if 'position_ms' in data:
                    command['position_ms'] = max(0,min(7200000,int(data['position_ms'])))
                if action == 'play' and data.get('single'):
                    command['single'] = True
                futures = [POOL.submit(player, station, command) for station in targets]
                return self.reply(200, {'results':[future.result() for future in futures]})
            if self.path == '/api/volume':
                volume = int(data['volume'])
                if not 0 <= volume <= 100:
                    raise ValueError
                for station in targets:
                    ssh(station, f'amixer sset Master {volume}% >/dev/null')
                    health(station, True)
                return self.reply(200, {'ok':True})
            if self.path == '/api/maintenance':
                action = data.get('action')
                commands = {'restart-player':'/data/yam/bin/ytm-alice daemon restart >/dev/null','reboot':'sync; reboot'}
                if action not in commands:
                    raise ValueError
                for station in targets:
                    try:
                        ssh(station, commands[action], 20)
                    except Exception:
                        if action != 'reboot':
                            raise
                return self.reply(200, {'ok':True})
            return self.reply(404, {'error':'Не найдено'})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            self.reply(400, {'error':'Некорректная команда'})
        except Exception:
            self.reply(503, {'error':'Команда не выполнена. Проверьте доступность колонки.'})

class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name = 'Speaker Hub'
        self.server_port = self.server_address[1]

if __name__ == '__main__':
    if not CONFIG_PATH.exists():raise SystemExit('Run python scripts/init_config.py and edit runtime/config.json first')
    tunnels=MediaTunnels();tunnels.start();atexit.register(tunnels.close)
    print('Speaker Hub: http://127.0.0.1:'+str(CONFIG['port']),flush=True)
    Server((CONFIG.get('listen','127.0.0.1'),CONFIG['port']), Handler).serve_forever()
