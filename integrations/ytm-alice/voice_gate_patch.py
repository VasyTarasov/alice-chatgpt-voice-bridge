from pathlib import Path
def apply(directory):
 p=directory/'playback_options.go'
 s=p.read_text(encoding='utf-8')
 marker='func (s *Server) voiceAction(text string) (string, string, bool) {'
 assert s.count(marker)==1
 wrapper='''// Explicit-only mode keeps ordinary music requests with native Alice.
func (s *Server) voiceAction(text string) (string, string, bool) {
 action, query, ok := s.voiceActionUnrestricted(text)
 if ok && (action == "play" || action == "recommendations") && !s.getSettings().YouTubeOnly && !mentionsYouTube(normalize(text)) {
  return "", "", false
 }
 return action, query, ok
}

func (s *Server) voiceActionUnrestricted(text string) (string, string, bool) {'''
 p.write_text(s.replace(marker,wrapper),encoding='utf-8')
 test=directory/'explicit_youtube_test.go'
 test.write_text('''package main
import "testing"
func TestExplicitYouTubeRouting(t *testing.T) {
 s:=&Server{settings:&Settings{YouTubeOnly:false,VoiceCommands:map[string]string{"моя подборка":"play"}}}
 for _,text:=range []string{"Алиса, включи музыку","включи песню Get Lucky","поставь Daft Punk","включи альбом Discipline","включи рекомендации","включи мои лайки","моя подборка"} {
  if a,q,ok:=s.voiceAction(text);ok {t.Errorf("ordinary request intercepted: %q action=%s query=%s",text,a,q)}
 }
 for _,text:=range []string{"Алиса, включи песню Get Lucky с ютуба","включи на ютубе Daft Punk","включи альбом Discipline на ютубе","включи музыку в youtube music"} {
  if _,_,ok:=s.voiceAction(text);!ok {t.Errorf("explicit request rejected: %q",text)}
 }
 for _,text:=range []string{"пауза","следующий трек","стоп","продолжи"} {
  if _,_,ok:=s.voiceAction(text);!ok {t.Errorf("active-player control rejected: %q",text)}
 }
}
''',encoding='utf-8')
 p=directory/'playback_options_test.go';s=p.read_text(encoding='utf-8')
 s=s.replace('if a, q, ok := off.voiceAction("поставь song one"); !ok || a != "play" || q != "song one" {','if a, q, ok := off.voiceAction("поставь song one"); ok {')
 p.write_text(s,encoding='utf-8')
