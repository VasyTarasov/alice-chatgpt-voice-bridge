(()=>{
 document.documentElement.dataset.aliceVoiceContentBuild='0.5.3';
 let windowTag=null,titleObserver=null;
 function tagTitle(){if(windowTag&&!document.title.startsWith(windowTag+' · '))document.title=windowTag+' · '+document.title.replace(/^AliceVoice-[a-f0-9]{16} · /,'')}
 function setWindowTag(tag){
  if(!/^AliceVoice-[a-f0-9]{16}$/.test(tag||''))return;
  windowTag=tag;tagTitle();
  if(!titleObserver&&document.querySelector('title')){titleObserver=new MutationObserver(tagTitle);titleObserver.observe(document.querySelector('title'),{subtree:true,childList:true,characterData:true})}
 }
 let port,active=false,capture,context,processor,micRequested=false,engine=null,temporary=false,opening=false,managed=false,userNavigation=false,deleting=false,deletingPath=null,cleanupRunning=false,voiceLaunched=false,verifying=false,session=0;
 const pageId=crypto.randomUUID();
 const post=(type,buffer)=>window.postMessage({source:'alice-voice-extension',type,buffer,worklet:chrome.runtime.getURL('pcm-worklet.js')},location.origin,buffer?[buffer]:[]);
 const send=data=>{try{port?.postMessage(data)}catch{}};
 function composerEmpty(){const input=document.querySelector('#prompt-textarea,textarea,form [contenteditable="true"]');return !!input&&!(input.value??input.textContent??'').trim()}
 const state=()=>send({type:'page-state',capture:!!capture&&context?.state==='running',mic:micRequested,temporary,page_id:pageId,engine,root:location.pathname==='/'&&new URL(location.href).searchParams.get('temporary-chat')!=='true',composer_empty:composerEmpty(),route:location.pathname,current_route:currentChatRoute(),user_navigation:userNavigation,voice_open:voiceOpen()});
 function currentChatRoute(){
  const links=[...document.querySelectorAll('a[aria-current="page"][href]')];
  const routes=[...new Set(links.map(a=>new URL(a.href,location.href)).filter(u=>u.origin===location.origin&&AliceVoicePolicy.serverPath(u.pathname)).map(u=>u.pathname))];
  return routes.length===1?routes[0]:null;
 }
 const conversationRoute=()=>AliceVoicePolicy.conversationRoute(location.pathname,currentChatRoute());
 function emptyLocalDraft(){
  const ready=!!document.querySelector('#prompt-textarea,textarea,form [contenteditable="true"]');
  const turns=!!document.querySelector('[data-message-author-role],article[data-testid^="conversation-turn-"]')||[...document.querySelectorAll('h1,h2,h3,h4,[role="heading"]')].some(h=>/^(вы сказали|chatgpt сказал|you said|chatgpt said)\s*:/i.test(h.textContent.trim()));
  return AliceVoicePolicy.emptyDraft(location.pathname,currentChatRoute(),ready,turns);
 }
 function revealHistory(prepare=false){
  const expand=[...document.querySelectorAll('button[aria-expanded="false"]')].filter(b=>visible(b)&&AliceVoicePolicy.historyButton(b.getAttribute('aria-label')||b.textContent||'',b.getAttribute('aria-expanded'),location.pathname==='/',prepare&&!micRequested&&!voiceLaunched));
  if(expand.length===1)expand[0].click();
 }
 function endVoiceButton(elements){const buttons=[...elements].filter(b=>visible(b)&&AliceVoicePolicy.endButton(b.getAttribute('aria-label')||b.getAttribute('title')||b.textContent||''));return buttons.length===1?buttons[0]:null}
 function voiceOpen(){
  if(!micRequested||!voiceLaunched)return false;
  const buttons=[...document.querySelectorAll('button')].filter(visible);
  const end=endVoiceButton(buttons);
  return !!end||!buttons.some(b=>AliceVoicePolicy.startButton(b.getAttribute('aria-label')||b.getAttribute('title')||b.textContent||'',b.dataset.testid));
 }
 function refreshPrivacy(){
  // Temporary mode is not used for Voice. No message text needs inspection.
  temporary=new URL(location.href).searchParams.get('temporary-chat')==='true';state();
 }
 async function prepareVoice(){
  if(opening||voiceLaunched||!managed||!capture)return;
  opening=true;
  try{
   // Home navigates: use it only on an empty root before starting Voice.
   if(location.pathname==='/'&&!micRequested&&!voiceLaunched)revealHistory(true);
   for(let i=0;i<40;i++){
    if(!managed)return;
    const buttons=[...document.querySelectorAll('button')].filter(b=>!b.disabled&&b.getAttribute('aria-pressed')!=='true'&&b.getClientRects().length&&AliceVoicePolicy.startButton(b.getAttribute('aria-label')||b.getAttribute('title')||b.textContent||'',b.dataset.testid));
    const end=endVoiceButton(document.querySelectorAll('button'));
    if(end){voiceLaunched=true;return}
    if(buttons.length===1){voiceLaunched=true;buttons[0].click();return}
    await new Promise(r=>setTimeout(r,250));
   }
  }finally{opening=false}
 }
 const connect=()=>{
  port=chrome.runtime.connect({name:'alice-voice'});state();
  port.onDisconnect.addListener(()=>{active=false;post('disconnected');setTimeout(connect,3000)});
  port.onMessage.addListener(data=>{
   if(data.type==='clear-window-tag'){titleObserver?.disconnect();titleObserver=null;windowTag=null;document.title=document.title.replace(/^AliceVoice-[a-f0-9]{16} · /,'');return}
   if(data.type==='window-tag'){setWindowTag(data.tag);return}
   if(data.type==='connected'){post('connected');return}
   if(data.type==='manage-fresh-chat'){managed=true;if(session!==data.session){session=data.session||0;voiceLaunched=false;post('clear')}state();return}
   if(data.type==='delete-owned-chat'){deleteOwned(data.path,!!data.retry);return}
   if(data.type==='verify-owned-deleted'){verifyDeleted(data.path);return}
   if(data.type==='manual-cleanup-check'){failure(data.path);return}
   if(data.type==='disconnected'){active=false;post('disconnected');return}
   if(data.type==='pcm'&&active&&managed&&Array.isArray(data.samples)&&data.samples.length<=3200){post('pcm',new Int16Array(data.samples).buffer);return}
   if(data.type==='state'){active=!!data.active&&managed;if(!active)post('clear');return}
   if(data.type==='prepare-voice'&&session>0&&data.session===session)prepareVoice();
  });
 };
 window.addEventListener('message',e=>{
  if(e.source!==window||e.origin!==location.origin||e.data?.source!=='alice-voice-main'||!['mic-open','mic-close','mic-delivery'].includes(e.data.type))return;
  if(e.data.type==='mic-delivery'){if(active&&session>0)send({type:'audio-ack',session});return}
  micRequested=e.data.type==='mic-open';engine=e.data.engine||null;state();
 });
 async function closeCapture(){
  processor?.disconnect();if(processor)processor.onaudioprocess=null;processor=null;
  if(capture){const old=capture;capture=null;old.getTracks().forEach(t=>t.stop())}
  if(context){const old=context;context=null;await old.close().catch(()=>{})}
 }
 chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
  if(msg.type==='alice-end-voice'){
   (async()=>{
    active=false;post('clear');
    // Ending Voice while its first answer is streaming can strand a nonempty
    // local draft without a server ID or a Delete action. Audio is already
    // muted above; let that answer commit before closing the Voice connection.
    if(endVoiceButton(document.querySelectorAll('button'))&&/\/local-chatgpt(?:%3a|:)/i.test(location.pathname)&&!emptyLocalDraft()){
     try{await waitFor(()=>AliceVoicePolicy.serverPath(conversationRoute())||!endVoiceButton(document.querySelectorAll('button')),60000)}catch{}
    }
    const end=endVoiceButton(document.querySelectorAll('button'));
    let closed=!voiceOpen();
    if(end)end.click();
    if(end||micRequested||voiceLaunched){
     await waitFor(()=>!endVoiceButton(document.querySelectorAll('button'))&&[...document.querySelectorAll('button')].some(b=>visible(b)&&AliceVoicePolicy.startButton(b.getAttribute('aria-label')||b.getAttribute('title')||b.textContent||'',b.dataset.testid)),10000);
     closed=true;
     await new Promise(r=>setTimeout(r,1200));
     if(emptyLocalDraft()){
      voiceLaunched=false;await closeCapture();state();
      reply({closed:true,empty_draft:true,page_id:pageId,route:location.pathname,user_navigation:userNavigation});return;
     }
     // The visible selected history link may acquire the server ID before the URL.
     if(/\/local-chatgpt(?:%3a|:)/i.test(location.pathname)){
      if(!currentChatRoute())revealHistory();
      await waitFor(()=>AliceVoicePolicy.serverPath(conversationRoute()),10000);
     }
     await new Promise(r=>setTimeout(r,1200));
    }
    if(closed){voiceLaunched=false;await closeCapture()}state();
    reply({closed,page_id:pageId,route:conversationRoute(),user_navigation:userNavigation});
   })().catch(async()=>{await closeCapture();state();reply({closed:false,page_id:pageId,route:conversationRoute(),user_navigation:userNavigation})});return true;
  }
  if(msg.type==='alice-session-snapshot'){
   reply({page_id:pageId,route:conversationRoute(),mic:micRequested,user_navigation:userNavigation});return;
  }
  if(msg.type!=='alice-capture-tab')return;
  (async()=>{
   refreshPrivacy();if(!managed)throw Error('Fresh managed chat required');
   await closeCapture();
   capture=await navigator.mediaDevices.getUserMedia({audio:{mandatory:{chromeMediaSource:'tab',chromeMediaSourceId:msg.id}},video:false});
   context=new AudioContext({sampleRate:48000});const source=context.createMediaStreamSource(capture);
   processor=context.createScriptProcessor(2048,1,1);let sum=0,n=0;const ratio=context.sampleRate/16000;
   processor.onaudioprocess=e=>{
    if(!active||!managed){sum=0;n=0;return}
    const data=e.inputBuffer.getChannelData(0),out=[];
    for(const v of data){sum+=v;n++;if(n>=ratio){out.push(Math.max(-32768,Math.min(32767,Math.round(sum/n*32768))));sum=0;n=0}}
    if(out.length)send({type:'speaker-pcm',samples:out});
   };
   source.connect(processor);const muted=context.createGain();muted.gain.value=0;processor.connect(muted);muted.connect(context.destination);
   context.onstatechange=state;
   for(const track of capture.getTracks())track.addEventListener('ended',()=>{active=false;closeCapture().then(state)},{once:true});
   await context.resume();state();reply({ok:true});
  })().catch(()=>{closeCapture().then(state);reply({ok:false})});return true;
 });

 document.addEventListener('click',e=>{
  const a=e.target.closest?.('a[href]');
  if(a&&new URL(a.href,location.href).pathname.startsWith('/c/')&&!deleting){userNavigation=true;managed=false;active=false;post('clear');state()}
 },true);
 window.addEventListener('popstate',e=>{if(e.isTrusted&&!deleting){userNavigation=true;managed=false;active=false;post('clear');state()}});
 function visible(e){return !!e?.getClientRects().length}
 function sameChat(path){return AliceVoicePolicy.chatKey(conversationRoute())===AliceVoicePolicy.chatKey(path)}
 function ownAnchors(path){
  const key=AliceVoicePolicy.chatKey(path);
  return [...document.querySelectorAll('a[href^="/c/"],a[href^="https://chatgpt.com/c/"]')].filter(a=>AliceVoicePolicy.chatKey(new URL(a.href).pathname)===key);
 }
 function exact(elements,re){const a=[...elements].filter(e=>visible(e)&&re.test((e.getAttribute('aria-label')||e.textContent||'').trim()));return a.length===1?a[0]:null}
 function currentChatMenu(){
  const buttons=[...document.querySelectorAll('button,[role="button"]')];
  const candidates=buttons.map((b,index)=>({index,visible:visible(b),
   blocked:!!b.closest('nav,aside,article,[data-message-author-role],[data-testid^="conversation-turn-"],[data-testid*="sidebar"],a[href^="/c/"]'),
   header:!!b.closest('header,[role="banner"]'),testId:b.dataset.testid||'',popup:b.getAttribute('aria-haspopup'),
   label:b.getAttribute('aria-label')||b.getAttribute('title')||''}));
  const index=AliceVoicePolicy.currentMenu(candidates);return index===null?null:buttons[index];
 }
 async function waitFor(fn,ms=8000){const end=Date.now()+ms;do{const result=fn();if(result)return result;await new Promise(r=>setTimeout(r,200))}while(Date.now()<end);throw Error('interface unavailable')}
 function failure(path){
  if(document.getElementById('alice-voice-cleanup'))return;
  const box=document.createElement('div');box.id='alice-voice-cleanup';
  Object.assign(box.style,{position:'fixed',bottom:'24px',right:'24px',maxWidth:'380px',padding:'16px',background:'#202123',color:'white',border:'2px solid #e5a34b',borderRadius:'12px',zIndex:2147483647,font:'14px sans-serif'});
  const text=document.createElement('p');text.textContent='Разговор с колонкой завершён. Автоудаление не подтвердилось. Удали текущий голосовой чат через его меню, затем подтверди ниже. Следующий разговор пока заблокирован.';
  const button=document.createElement('button');button.textContent='Я удалил этот голосовой чат';button.style.padding='10px';
  button.onclick=()=>{
   if(sameChat(path))return;
   box.remove();send({type:'cleanup-result',path,ok:true,manual:true});
  };
  box.append(text,button);document.documentElement.append(box);
 }

 async function verifyDeleted(path){
  if(verifying||!AliceVoicePolicy.ownedPath(path)||sameChat(path))return;
  verifying=true;
  send({type:'cleanup-stage',path,stage:'verify'});
  try{
   await waitFor(()=>!sameChat(path)&&ownAnchors(path).length===0&&document.querySelector('#prompt-textarea,textarea,form [contenteditable="true"]'),10000);
   send({type:'cleanup-result',path,ok:true});
  }catch{failure(path);send({type:'cleanup-result',path,ok:false,stage:'failed_verify'})}
 }
 async function deleteOwned(path,retry=false){
  if(cleanupRunning||deleting&&deletingPath===path&&!retry||!AliceVoicePolicy.ownedPath(path)||!sameChat(path))return;
  deleting=true;deletingPath=path;cleanupRunning=true;managed=false;active=false;post('clear');
  let stage='history';
  const step=name=>{stage=name;send({type:'cleanup-stage',path,stage:name})};
  try{
   // The worker supplies only a path created from this bridge's fresh page.
   step('menu');
   let menu;try{menu=await waitFor(currentChatMenu,15000)}catch{}
   if(!menu){
    step('history');
    let anchor=ownAnchors(path).find(visible);
    if(!anchor){
     const open=exact(document.querySelectorAll('button'),/^(open sidebar|show sidebar|open chat history|открыть боковую панель|показать боковую панель|открыть историю чатов|история чатов)$/i);
     if(open)open.click();
     else revealHistory();
    }
    anchor=await waitFor(()=>ownAnchors(path).find(visible));
    anchor.dispatchEvent(new MouseEvent('mouseover',{bubbles:true}));
    step('menu');
    menu=await waitFor(()=>{
     anchor=ownAnchors(path).find(visible);if(!anchor)return null;
     let row=anchor;
     for(let i=0;i<8&&row;i++,row=row.parentElement){
      const links=[...row.querySelectorAll('a[href^="/c/"]')];
      if(links.some(a=>AliceVoicePolicy.chatKey(new URL(a.href).pathname)!==AliceVoicePolicy.chatKey(path)))break;
      const buttons=[...row.querySelectorAll('button[aria-haspopup="menu"],[role="button"][aria-haspopup="menu"]')];
      if(buttons.length===1)return buttons[0];
     }
     return null;
    });
   }
   if(!sameChat(path))throw Error('navigation');AliceVoiceUI.openMenu(menu);
   step('remove');
   const remove=await waitFor(()=>exact(document.querySelectorAll('[role="menu"] [role="menuitem"]'),/^(delete( chat)?|удалить( чат)?)$/i));
   if(!sameChat(path))throw Error('navigation');remove.click();
   step('dialog');
   const confirm=await waitFor(()=>{
    const dialogs=[...document.querySelectorAll('[role="dialog"],[role="alertdialog"]')].filter(visible);
    if(dialogs.length!==1)return null;
    const title=dialogs[0].querySelector('h1,h2,h3,[role="heading"]');
    if(!title||!/delete (this )?chat|удалить (этот )?чат/i.test(title.textContent))return null;
    return exact(dialogs[0].querySelectorAll('button'),/^(delete|delete chat|удалить|удалить чат)$/i);
   });
   if(!sameChat(path))throw Error('navigation');
   step('submit');
   const grant=await chrome.runtime.sendMessage({type:'alice-cleanup-submit',path});
   if(!grant?.ok)throw Error('cleanup scope');confirm.click();
   step('verify');
   await waitFor(()=>!sameChat(path)&&ownAnchors(path).length===0,10000);
   send({type:'cleanup-result',path,ok:true});
  }catch{const failed='failed_'+stage;send({type:'cleanup-stage',path,stage:failed});failure(path);send({type:'cleanup-result',path,ok:false,stage:failed})}
  finally{cleanupRunning=false}
 }
 connect();setInterval(refreshPrivacy,750);
})();
