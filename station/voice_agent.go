package main
import("encoding/binary";"encoding/json";"math";"net";"os";"os/signal";"syscall";"time")
const socketPath="/data/opt/codex-voice/microphone.sock"
func main(){
 if len(os.Args)!=2 || (os.Args[1]!="probe" && os.Args[1]!="mic"){os.Exit(2)}
 os.Remove(socketPath);addr:=&net.UnixAddr{Name:socketPath,Net:"unixgram"};c,e:=net.ListenUnixgram("unixgram",addr);if e!=nil{os.Exit(3)};defer c.Close();defer os.Remove(socketPath);os.Chmod(socketPath,0600)
 stop:=make(chan os.Signal,1);signal.Notify(stop,syscall.SIGTERM,syscall.SIGINT);go func(){<-stop;c.Close()}()
 probe:=os.Args[1]=="probe";start:=time.Now();count:=0;sum:=0.0;peak:=0.0;b:=make([]byte,8192)
 for {
  if probe {c.SetReadDeadline(start.Add(4*time.Second))}
  n,_,err:=c.ReadFromUnix(b);if err!=nil{break}
  if probe {for i:=0;i+1<n;i+=2{v:=float64(int16(binary.LittleEndian.Uint16(b[i:i+2])))/32768;sum+=v*v;peak=math.Max(peak,math.Abs(v));count++};if time.Since(start)>=2*time.Second{break}}else{if _,err=os.Stdout.Write(b[:n]);err!=nil{break}}
 }
 if probe {rms:=0.0;if count>0{rms=math.Sqrt(sum/float64(count))};json.NewEncoder(os.Stdout).Encode(map[string]any{"samples":count,"rate":16000,"rms":rms,"peak":peak,"elapsed_ms":time.Since(start).Milliseconds()});if count<16000{os.Exit(4)}}
}
