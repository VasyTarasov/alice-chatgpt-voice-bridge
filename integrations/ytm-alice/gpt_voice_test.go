package main
import "testing"
func TestGPTPrefixIsolation(t *testing.T){
 for _,q:=range []string{"Алиса, GPT","чатгпт стоп","алиса chatgpt вопрос","гпт: расскажи"}{if !isGPTVoice(q){t.Errorf("missed explicit prefix %q",q)}}
 for _,q:=range []string{"Алиса включи свет","включи песню с ютуба","объясни ChatGPT","чат расскажи","гптшный"}{if isGPTVoice(q){t.Errorf("intercepted ordinary request %q",q)}}
}
