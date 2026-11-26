package main
import("bytes";"context";"encoding/json";"io";"net/http";"os";"strings";"time";"unicode")
func isGPTVoice(text string)bool{
 q:=strings.TrimSpace(strings.TrimPrefix(normalize(text),"алиса "))
 for _,prefix:=range []string{"чат джи пи ти","чат джипити","чат гпт","чатгпт","джи пи ти","джипити","chatgpt","gpt","гпт"}{
  if strings.HasPrefix(q,prefix){rest:=strings.TrimPrefix(q,prefix);if rest==""{return true};r:=[]rune(rest)[0];if unicode.IsSpace(r)||strings.ContainsRune(",.:!?—-",r){return true}}
 }
 return false
}
func requestGPTVoice(text string)bool{
 if !isGPTVoice(text){return false}
 if _,err:=os.Stat("/data/opt/codex-voice/enabled");err!=nil{return false}
 raw,err:=os.ReadFile("/data/opt/codex-voice/station-id");if err!=nil{return false}
 station:=strings.TrimSpace(string(raw));if station!="1"&&station!="2"{return false}
 data,_:=json.Marshal(map[string]string{"station":station,"text":text})
 ctx,cancel:=context.WithTimeout(context.Background(),7*time.Second);defer cancel()
 req,_:=http.NewRequestWithContext(ctx,"POST","http://127.0.0.1:18885/internal/voice/request",bytes.NewReader(data));req.Header.Set("Content-Type","application/json");req.Header.Set("X-Hub-Voice","station")
 client:=&http.Client{Transport:&http.Transport{Proxy:nil,DisableKeepAlives:true}}
 response,err:=client.Do(req);if err!=nil{return false};defer response.Body.Close()
 var result struct{Accepted bool `json:"accepted"`}
 if response.StatusCode!=200||json.NewDecoder(io.LimitReader(response.Body,8192)).Decode(&result)!=nil{return false}
 return result.Accepted
}
