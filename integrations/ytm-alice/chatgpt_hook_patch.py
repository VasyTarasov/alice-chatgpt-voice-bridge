from pathlib import Path
def apply(dst):
 p=dst/'main.go';s=p.read_text(encoding='utf-8')
 s=s.replace('func (s *Server) voiceLoop(ctx context.Context) {','func (s *Server) voiceLoop(ctx context.Context) {\n gptRouted:=false\n lastNativeState:=-1')
 s=s.replace('ev := decodeAlice(raw)\n\t\t\tif ev.HasState {','''ev := decodeAlice(raw)
            if ev.HasState {
                if ev.State==1 && lastNativeState!=1 && gptRouted {
                    _ = requestGPTVoice("GPT стоп")
                    gptRouted=false
                }
                lastNativeState=int(ev.State)
            }
			if ev.HasState {''')
 marker='''q := normalize(ev.Text)
			a, _, ok := s.voiceAction(q)'''
 replacement='''q := normalize(ev.Text)
            if ev.Final && isGPTVoice(q) && (ev.RequestID == "" || !slices.Contains(routedRequests, ev.RequestID)) && !(q == last && time.Since(lastTime) < 3*time.Second) {
                if requestGPTVoice(q) {
                    gptRouted=true
                    last, lastTime = q, time.Now()
                    if ev.RequestID != "" {routedRequests=append(routedRequests,ev.RequestID);if len(routedRequests)>64{routedRequests=routedRequests[1:]}}
                    c.SetWriteDeadline(time.Now().Add(time.Second))
                    _ = frameWrite(c,rpc(8,pi(1,3)))
                    s.mu.Lock();s.stopLocked();s.state.Status="stopped";s.state.Error="";s.state.PositionMS=0;s.mu.Unlock()
                    continue
                }
            }
			a, _, ok := s.voiceAction(q)'''
 assert marker in s
 p.write_text(s.replace(marker,replacement),encoding='utf-8')
 test='''package main
import "testing"
func TestGPTPrefixIsolation(t *testing.T){
 for _,q:=range []string{"Алиса, GPT","чатгпт стоп","алиса chatgpt вопрос","гпт: расскажи"}{if !isGPTVoice(q){t.Errorf("missed explicit prefix %q",q)}}
 for _,q:=range []string{"Алиса включи свет","включи песню с ютуба","объясни ChatGPT","чат расскажи","гптшный"}{if isGPTVoice(q){t.Errorf("intercepted ordinary request %q",q)}}
}
'''
 (dst/'gpt_voice_test.go').write_text(test,encoding='utf-8')
