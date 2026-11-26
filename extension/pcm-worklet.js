/* Audio-thread queue independent of page rendering. Audio stays in RAM. */
class AlicePCM extends AudioWorkletProcessor {
 constructor(){
  super();this.clear();
  this.port.onmessage=e=>{
   if(e.data.type==='clear'){this.clear();return}
   if(e.data.type!=='pcm'||!(e.data.buffer instanceof ArrayBuffer))return;
   const pcm=new Int16Array(e.data.buffer);if(pcm.length>3200)return;
   this.queue.push(pcm);this.queued+=pcm.length;
   while(this.queued>4800&&this.queue.length>1){this.queued-=this.queue[0].length-this.offset;this.queue.shift();this.offset=0}
  };
 }
 clear(){this.queue=[];this.offset=0;this.queued=0;this.started=false;this.phase=0;this.hold=0;this.consumed=0;this.acknowledged=false}
 next(){
  if(!this.started){if(this.queued<960)return 0;this.started=true}
  if(!this.queue.length){this.started=false;return 0}
  const v=this.queue[0][this.offset++]/32768;this.queued--;this.consumed++;
  if(!this.acknowledged&&this.consumed>=960){this.acknowledged=true;this.port.postMessage({type:'consumed'})}
  if(this.offset===this.queue[0].length){this.queue.shift();this.offset=0}
  return v;
 }
 process(inputs,outputs){
  const out=outputs[0][0];
  for(let i=0;i<out.length;i++){
   if(this.phase<=0){this.hold=this.next();this.phase+=sampleRate/16000}
   out[i]=this.hold;this.phase--;
  }
  return true;
 }
}
registerProcessor('alice-pcm',AlicePCM);
