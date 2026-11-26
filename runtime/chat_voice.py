"""Explicit routing and session ownership for a future ChatGPT browser audio bridge.

No microphone capture, account access, network calls or transcript storage here.
The real station hook must obtain a ready adapter before cancelling native Alice.
"""
from dataclasses import dataclass
import re
import threading
import time

ALIASES = ('чат джи пи ти', 'чат джипити', 'чат гпт', 'чатгпт', 'джи пи ти', 'джипити', 'chatgpt', 'gpt', 'гпт')
EXITS = {'стоп', 'выход', 'выйди', 'закончи', 'закончить', 'верни алису', 'вернуться к алисе'}

@dataclass(frozen=True)
class Intent:
    action: str
    query: str = ''

def parse(text, short_chat_alias=False):
    if not isinstance(text,str) or not 0 < len(text) <= 2000:
        return None
    text=re.sub(r'\s+',' ',text).strip()
    text=re.sub(r'^алиса\b[\s,:—-]*','',text,flags=re.I)
    aliases=ALIASES+(('чат',) if short_chat_alias else ())
    for alias in sorted(aliases,key=len,reverse=True):
        match=re.match(re.escape(alias)+r'(?=$|[\s,:.!?—-])',text,flags=re.I)
        if not match:
            continue
        query=text[match.end():].lstrip(' ,:—-').strip()
        if query.casefold().rstrip('.!?') in EXITS:
            return Intent('exit')
        return Intent('turn' if query else 'enter',query)
    return None

class UnconfiguredBrowserVoice:
    """Adapter boundary: readiness means login, Voice, both audio paths and stop work.

    A future adapter must implement prepare(station), start(), interrupt(), stop()
    and health(). Do not derive readiness from an open browser tab alone.
    """
    def ready(self):
        return False

class Coordinator:
    def __init__(self,config,adapter=None,clock=time.monotonic):
        self.config=dict(config)
        self.adapter=adapter or UnconfiguredBrowserVoice()
        self.clock=clock
        self.owner=None
        self.deadline=0
        self.lock=threading.RLock()

    def _expire(self):
        if self.owner and self.clock()>=self.deadline:
            self.owner=None
            self.deadline=0

    def status(self):
        with self.lock:
            self._expire()
            return {'provider':self.config['provider'],'enabled':bool(self.config['enabled']),
                    'adapter_ready':bool(self.adapter.ready()),'owner_station':self.owner,
                    'audio_capture':False,'transcripts_stored':False,
                    'stage':'routing_foundation','station_hook_installed':False}

    def preview(self,station,text):
        if station not in ('1','2'):
            raise ValueError('unknown station')
        intent=parse(text,self.config.get('short_chat_alias',False))
        return {'station':station,'destination':'chatgpt' if intent else 'alice',
                'intent':intent.action if intent else None,
                'query_characters':len(intent.query) if intent else 0,
                'will_cancel_alice':False,'preview_only':True,
                'adapter_ready':bool(self.adapter.ready())}

    def reserve(self,station,text):
        """Future station adapter only. Reservation is not permission to start capture.

        Native cancellation follows successful browser/audio prepare+acknowledgement.
        Ordinary Alice commands always pass through, including during a reservation.
        """
        if station not in ('1','2'):
            raise ValueError('unknown station')
        intent=parse(text,self.config.get('short_chat_alias',False))
        with self.lock:
            self._expire()
            if not intent:
                return 'alice'
            if intent.action=='exit':
                if self.owner==station:
                    self.owner=None
                    self.deadline=0
                return 'exit'
            if not self.config.get('enabled') or not self.adapter.ready():
                return 'unavailable'
            if self.owner and self.owner!=station:
                return 'busy'
            self.owner=station
            self.deadline=self.clock()+self.config['idle_timeout_seconds']
            return 'reserved'

    def disconnect(self,station):
        with self.lock:
            if self.owner==station:
                self.owner=None
                self.deadline=0
