importScripts('session-policy.js');
const VERSION='0.5.3';
let windowTag='AliceVoice-'+crypto.randomUUID().replaceAll('-','').slice(0,16),voiceWindow=null,windowExclusive=false,windowWork=null;
let socket,selected=null,reconnect,phase='idle',freshPage=null,previousPage=null,ownedPath=null,deleteSubmitted=false,cleanupStage='idle';
let session=0,sessionWanted=false,sessionActive=false,hadSession=false,cleaning=false;
const ports=new Map(),info=new Map(),preparing=new Set();
const send=data=>{if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify(data))};
const badge=(id,text)=>chrome.action.setBadgeText({tabId:id,text}).catch(()=>{});
const save=()=>chrome.storage.local.set({aliceOwnedVoice:{tab:selected,path:ownedPath,submitted:deleteSubmitted,windowTag}});
const loaded=chrome.storage.local.get('aliceOwnedVoice').then(data=>{
 const saved=data.aliceOwnedVoice;
 if(Number.isInteger(saved?.tab))selected=saved.tab;
 if(AliceVoicePolicy.ownedPath(saved?.path)){ownedPath=saved.path;deleteSubmitted=!!saved.submitted;phase='cleanup'}
});
async function ensureVoiceWindow(){
 if(windowWork)return windowWork;
 windowWork=(async()=>{
  try{
   const tab=await chrome.tabs.get(selected);
   let window=await chrome.windows.get(tab.windowId,{populate:true});
   if(voiceWindow===null&&window.tabs.length>1)window=await chrome.windows.create({tabId:selected,focused:false,type:'normal'});
   voiceWindow=window.id;
   const actual=await chrome.windows.get(voiceWindow,{populate:true});
   windowExclusive=actual.tabs.length===1&&actual.tabs[0].id===selected;
   ports.get(selected)?.postMessage({type:'window-tag',tag:windowTag});
  }catch{windowExclusive=false}
 })();
 try{await windowWork}finally{windowWork=null}
}
const refreshWindow=()=>{if(selected!==null)ensureVoiceWindow().then(announce)};
chrome.tabs.onAttached.addListener(refreshWindow);
chrome.tabs.onDetached.addListener(refreshWindow);
chrome.tabs.onCreated.addListener(refreshWindow);
function managed(s){
 if(!s||s.page_id!==freshPage||s.user_navigation||!['standby','starting','conversation'].includes(phase))return false;
 if(s.root)return true;
 if(ownedPath)return AliceVoicePolicy.chatKey(AliceVoicePolicy.conversationRoute(s.route,s.current_route))===AliceVoicePolicy.chatKey(ownedPath);
 return /^\/c\/local-chatgpt(?:%3a|:)[a-f0-9-]{32,40}$/i.test(s.route||'');
}
function announce(){
 const s=info.get(selected)||{};
 send({type:'hello',version:VERSION,protocol:4,selected_tab:selected,window_tag:windowTag,window_exclusive:windowExclusive,tab_capture:!!s.capture,microphone_requested:!!s.mic,
  managed_chat:managed(s),conversation_policy:'delete_after',page_id:s.page_id||null,audio_engine:s.engine||null,
  lifecycle:phase,fresh_document:s.page_id===freshPage,owned_conversation:!!ownedPath,user_navigation:!!s.user_navigation,
  root:!!s.root,voice_ui_open:!!s.voice_open,cleanup_submitted:deleteSubmitted,cleanup_stage:cleanupStage});
}
setInterval(()=>send({type:'heartbeat'}),15000);
async function prepare(id){
 if(!sessionWanted||preparing.has(id)||id!==selected||!ports.has(id)||!managed(info.get(id)))return;
 preparing.add(id);
 try{
  ports.get(id)?.postMessage({type:'manage-fresh-chat',session});
  if(!info.get(id).capture){
   const streamId=await chrome.tabCapture.getMediaStreamId({targetTabId:id,consumerTabId:id});
   const result=await chrome.tabs.sendMessage(id,{type:'alice-capture-tab',id:streamId});
   if(!result?.ok)throw Error('capture');
  }
  if(sessionWanted)ports.get(id)?.postMessage({type:'prepare-voice',session});
  badge(id,'WAIT');
 }catch{badge(id,'CLICK')}
 finally{preparing.delete(id)}
}
async function navigate(url){
 const tab=await chrome.tabs.get(selected);
 if(tab.url===url)await chrome.tabs.reload(selected);else await chrome.tabs.update(selected,{url});
}
async function newChat(){
 previousPage=info.get(selected)?.page_id||freshPage;phase='new';freshPage=null;
 sessionWanted=false;sessionActive=false;hadSession=false;cleanupStage='idle';announce();badge(selected,'OFF');
 await save();await navigate('https://chatgpt.com/');
}
async function cleanup(){
 await loaded;if(selected===null||cleaning)return;
 cleaning=true;
 try{
  if(!ownedPath&&['starting','standby','conversation'].includes(phase)){
   try{
    const snap=await chrome.tabs.sendMessage(selected,{type:'alice-session-snapshot'});
    if(snap?.page_id===freshPage&&!snap.user_navigation&&(snap.mic||hadSession)&&AliceVoicePolicy.ownedPath(snap.route)){ownedPath=snap.route;await save()}
   }catch{}
  }
  sessionWanted=false;sessionActive=false;
  if(freshPage&&['starting','conversation','standby'].includes(phase))phase='ending';
  ports.get(selected)?.postMessage({type:'state',active:false,ready:false,session});
  let ended=null;
  try{ended=await chrome.tabs.sendMessage(selected,{type:'alice-end-voice'})}catch{}
  if(ended?.closed&&ended.empty_draft&&ended.page_id===freshPage&&!ended.user_navigation&&AliceVoicePolicy.chatKey(ended.route)===AliceVoicePolicy.chatKey(ownedPath)&&/\/local-chatgpt(?:%3a|:)/i.test(ownedPath||'')){
   ownedPath=null;deleteSubmitted=false;await save();await newChat();return;
  }
  if(ended?.page_id===freshPage&&!ended.user_navigation&&ownedPath&&/\/local-chatgpt(?:%3a|:)/i.test(ownedPath)&&/^\/c\/[a-f0-9-]{32,40}$/i.test(ended.route))ownedPath=ended.route;
  if(ownedPath){
   const same=ended?.closed&&AliceVoicePolicy.chatKey(ended.route)===AliceVoicePolicy.chatKey(ownedPath);
   const unresolved=ended?.page_id===freshPage&&!ended.user_navigation&&/\/local-chatgpt(?:%3a|:)/i.test(ownedPath)&&!AliceVoicePolicy.serverPath(ended.route);
   phase='cleanup';if(!unresolved)freshPage=null;cleanupStage=unresolved?'failed_identity':'history';await save();announce();badge(selected,'DEL');
   if(same)ports.get(selected)?.postMessage({type:'delete-owned-chat',path:ownedPath,retry:true});
   else if(unresolved)ports.get(selected)?.postMessage({type:'manual-cleanup-check',path:ownedPath});
   else await navigate('https://chatgpt.com'+ownedPath);
  }else await newChat();
 }finally{cleaning=false}
}
function connect(){
 if(socket&&socket.readyState<2)return;
 socket=new WebSocket('ws://127.0.0.1:8770/browser');socket.binaryType='arraybuffer';
 socket.onopen=()=>{for(const port of ports.values())port.postMessage({type:'connected'});announce();if(ownedPath)cleanup().catch(()=>badge(selected,'DEL!'))};
 socket.onclose=()=>{sessionWanted=false;sessionActive=false;if(ownedPath){phase='cleanup';freshPage=null}for(const port of ports.values())port.postMessage({type:'disconnected'});clearTimeout(reconnect);reconnect=setTimeout(connect,3000)};
 socket.onerror=()=>socket.close();
 socket.onmessage=e=>{
  const port=ports.get(selected);
  if(e.data instanceof ArrayBuffer){if(port&&sessionWanted&&e.data.byteLength<=6400)port.postMessage({type:'pcm',samples:Array.from(new Int16Array(e.data))});return}
  try{
   const data=JSON.parse(e.data);
   if(data.type==='reload-extension'){
    const s=info.get(selected);
    if(!sessionWanted&&!ownedPath&&!cleaning&&['idle','standby'].includes(phase)&&s?.root&&!s.mic&&s.composer_empty)chrome.runtime.reload();
    return;
   }
   if(data.type==='start-session'){
    if(!managed(info.get(selected))||ownedPath&&phase==='cleanup')return;
    session=data.session;sessionWanted=true;hadSession=true;phase='starting';announce();prepare(selected);return;
   }
   if(data.type==='finish-session'){cleanup().catch(()=>badge(selected,'DEL!'));return}
   if(data.type==='state'){
    sessionActive=!!data.active&&sessionWanted;
    if(data.ready&&sessionWanted)badge(selected,'ON');
   }
   port?.postMessage(data);
  }catch{}
 };
}
chrome.runtime.onConnect.addListener(port=>{
 if(port.name!=='alice-voice'||!port.sender?.tab||!port.sender.url?.startsWith('https://chatgpt.com/')){port.disconnect();return}
 const id=port.sender.tab.id;ports.set(id,port);info.set(id,{});connect();
 if(socket?.readyState===WebSocket.OPEN)port.postMessage({type:'connected'});
 port.onMessage.addListener(async data=>{
  await loaded;const s=info.get(id);if(!s)return;
  if(data.type==='page-state'){
   Object.assign(s,{capture:!!data.capture,mic:!!data.mic,page_id:data.page_id,engine:data.engine,voice_open:!!data.voice_open,
    root:!!data.root,composer_empty:!!data.composer_empty,route:data.route,current_route:data.current_route,user_navigation:!!data.user_navigation});
   if(id!==selected)return;
   if(voiceWindow===null)await ensureVoiceWindow();
   port.postMessage({type:'window-tag',tag:windowTag});
   if(phase==='idle'&&!ownedPath&&s.root&&s.composer_empty&&!s.mic&&!s.user_navigation){await newChat();return}
   if(phase==='new'&&s.root&&s.page_id!==previousPage){phase='standby';freshPage=s.page_id;port.postMessage({type:'manage-fresh-chat',session:0})}
   const route=AliceVoicePolicy.conversationRoute(s.route,s.current_route);
   const lateIdentity=phase==='cleanup'&&/\/local-chatgpt(?:%3a|:)/i.test(ownedPath||'')&&AliceVoicePolicy.serverPath(route);
   if((['starting','conversation','ending'].includes(phase)||lateIdentity)&&s.page_id===freshPage&&(s.mic||phase==='ending'||lateIdentity)&&!s.user_navigation&&AliceVoicePolicy.ownedPath(route)){
    if(!ownedPath){ownedPath=route;if(phase!=='ending')phase='conversation';await save()}
    else if(/\/local-chatgpt(?:%3a|:)/i.test(ownedPath)&&AliceVoicePolicy.serverPath(route)){ownedPath=route;await save()}
   }
   if(phase==='cleanup'){
    if(AliceVoicePolicy.chatKey(route)===AliceVoicePolicy.chatKey(ownedPath)){port.postMessage({type:'delete-owned-chat',path:ownedPath});badge(id,'DEL')}
    else if(deleteSubmitted)port.postMessage({type:'verify-owned-deleted',path:ownedPath});
    else port.postMessage({type:'manual-cleanup-check',path:ownedPath});
    announce();return;
   }
   announce();
   if(managed(s)&&sessionWanted){if(!s.capture||!s.mic||!s.voice_open)prepare(id)}
   else if(managed(s))badge(id,'OFF');
   return;
  }
  if(id!==selected)return;
  if(data.type==='audio-ack'&&sessionWanted&&data.session===session){send({type:'audio-ack',session});return}
  if(data.type==='cleanup-stage'&&phase==='cleanup'&&data.path===ownedPath){cleanupStage=data.stage;announce();return}
  if(data.type==='cleanup-result'&&phase==='cleanup'&&data.path===ownedPath){
   if(data.ok){ownedPath=null;deleteSubmitted=false;cleanupStage='done';await save();await newChat()}else{cleanupStage=data.stage||cleanupStage;badge(id,'DEL!');announce()}
   return;
  }
  if(data.type==='speaker-pcm'&&sessionActive&&managed(s)&&Array.isArray(data.samples)&&data.samples.length<=3200&&socket?.readyState===WebSocket.OPEN&&socket.bufferedAmount<64000)socket.send(new Int16Array(data.samples).buffer);
 });
 port.onDisconnect.addListener(()=>{if(ports.get(id)!==port)return;ports.delete(id);info.delete(id);if(selected===id)announce()});
});
chrome.tabs.onRemoved.addListener(id=>{if(id===selected){sessionActive=false;sessionWanted=false;freshPage=null;phase=ownedPath?'cleanup':'idle';windowExclusive=false;announce()}else refreshWindow()});
chrome.action.onClicked.addListener(async tab=>{
 await loaded;if(!tab.url?.startsWith('https://chatgpt.com/'))return;
 if(sessionWanted){badge(tab.id,'BUSY');return}
 const previous=selected,old=info.get(previous);
 const disposable=previous!==tab.id&&managed(old)&&old.root&&old.composer_empty&&!old.mic&&!ownedPath;
 if(previous!==tab.id)ports.get(previous)?.postMessage({type:'clear-window-tag'});
 windowTag='AliceVoice-'+crypto.randomUUID().replaceAll('-','').slice(0,16);
 selected=tab.id;voiceWindow=null;connect();await ensureVoiceWindow();await save();
 if(disposable)await chrome.tabs.remove(previous).catch(()=>{});
 if(ownedPath){await cleanup();return}
 if(managed(info.get(selected))){badge(selected,'OFF');announce()}else await newChat();
});
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 if(msg.type!=='alice-cleanup-submit')return;
 if(sender.tab?.id!==selected||phase!=='cleanup'||msg.path!==ownedPath){reply({ok:false});return}
 deleteSubmitted=true;cleanupStage='submit';save().then(()=>{announce();reply({ok:true})}).catch(()=>reply({ok:false}));return true;
});
