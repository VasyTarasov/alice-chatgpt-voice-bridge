package main
import("bytes";"encoding/json";"net";"net/http";"os";"time")
func mediaRelay(req *http.Request,raw string,start,end int64)(*http.Response,error){
 endpoint:=os.Getenv("YTM_ALICE_MEDIA_RELAY")
 if endpoint=="" {endpoint="http://127.0.0.1:18885/internal/media"}
 if endpoint!="http://127.0.0.1:18885/internal/media" {return nil,os.ErrNotExist}
 payload,_:=json.Marshal(map[string]any{"url":raw,"start":start,"end":end})
 relay,err:=http.NewRequestWithContext(req.Context(),"POST",endpoint,bytes.NewReader(payload));if err!=nil{return nil,err}
 relay.Header.Set("Content-Type","application/json");relay.Header.Set("X-Hub-Media","speaker")
 c:=&http.Client{Transport:&http.Transport{Proxy:nil,DisableKeepAlives:true,ResponseHeaderTimeout:18*time.Second,DialContext:(&net.Dialer{Timeout:2*time.Second,KeepAlive:30*time.Second}).DialContext}}
 response,err:=c.Do(relay)
 if err==nil && response.StatusCode!=206 {response.Body.Close();return nil,os.ErrNotExist}
 return response,err
}
