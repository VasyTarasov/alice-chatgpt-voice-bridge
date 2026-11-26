(()=>{
 const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
 let ready=false,ctx,node,sink,moduleURL,build,engine=null;
 const tracks=new Set();
 const notify=type=>window.postMessage({source:'alice-voice-main',type,engine},location.origin);
 const clear=()=>node?.port?.postMessage({type:'clear'});
 window.addEventListener('message',e=>{
  if(e.source!==window||e.origin!==location.origin||e.data?.source!=='alice-voice-extension')return;
  if(e.data.type==='connected'){
   ready=true;
   if(typeof e.data.worklet==='string'&&e.data.worklet.startsWith('chrome-extension://'))moduleURL=e.data.worklet;
   if(tracks.size)notify('mic-open');
  }
  if(e.data.type==='disconnected'){ready=false;clear()}
  if(e.data.type==='clear')clear();
  if(e.data.type==='pcm'&&e.data.buffer instanceof ArrayBuffer&&e.data.buffer.byteLength<=6400){
   const b=e.data.buffer;node?.port?.postMessage({type:'pcm',buffer:b},[b]);
  }
 });
 async function initialize(){
  ctx=new AudioContext({sampleRate:48000,latencyHint:'interactive'});
  try{
   if(!moduleURL)throw Error('worklet unavailable');
   await ctx.audioWorklet.addModule(moduleURL);
   node=new AudioWorkletNode(ctx,'alice-pcm',{numberOfInputs:0,numberOfOutputs:1,outputChannelCount:[1]});
   node.port.onmessage=e=>{if(e.data?.type==='consumed')notify('mic-delivery')};
   engine='worklet';sink=ctx.createMediaStreamDestination();node.connect(sink);
   const silent=ctx.createGain();silent.gain.value=0;node.connect(silent);silent.connect(ctx.destination);
   ctx.onstatechange=()=>notify(ctx.state==='running'&&tracks.size?'mic-open':'mic-close');
  }catch(error){await ctx.close();ctx=null;throw new DOMException('Alice audio engine could not start','NotReadableError')}
 }
 navigator.mediaDevices.getUserMedia=async constraints=>{
  if(!constraints?.audio)return original(constraints);
  if(constraints.video)throw new DOMException('Audio bridge supports audio only','NotSupportedError');
  if(!ready)throw new DOMException('Alice audio bridge is not connected','NotAllowedError');
  if(!build)build=initialize().catch(e=>{build=null;throw e});
  await build;await ctx.resume();
  if(ctx.state!=='running')throw new DOMException('Alice audio engine is suspended','NotReadableError');
  if(!tracks.size)clear();
  const stream=sink.stream.clone();
  for(const track of stream.getAudioTracks()){
   tracks.add(track);const stop=track.stop.bind(track);
   const ended=()=>{tracks.delete(track);if(!tracks.size){clear();notify('mic-close')}};
   track.stop=()=>{stop();ended()};track.addEventListener('ended',ended,{once:true});
  }
  notify('mic-open');return stream;
 };
})();
