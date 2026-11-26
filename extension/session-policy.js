/* Pure policy. No chat contents. */
globalThis.AliceVoicePolicy=Object.freeze({
 currentMenu(candidates){
  const safe=candidates.filter(c=>c.visible&&!c.blocked);
  const direct=safe.filter(c=>c.testId==='conversation-options-button'||c.testId==='chat-options-button');
  if(direct.length===1)return direct[0].index;
  const named=safe.filter(c=>c.header&&/conversation.*(option|menu)|chat.*(option|menu)|(?:опции|меню|действия).*чат|чат.*(?:опции|меню|действия)/i.test(c.label));
  if(named.length===1)return named[0].index;
  const header=safe.filter(c=>c.header&&c.popup==='menu');
  return header.length===1?header[0].index:null;
 },
 ownedPath(path){return typeof path==='string'&&/^\/c\/(?:local-chatgpt(?:%3a|:))?[a-f0-9-]{32,40}$/i.test(path)},
 serverPath(path){return typeof path==='string'&&/^\/c\/[a-f0-9-]{32,40}$/i.test(path)},
 emptyDraft(route,current,ready,hasTurns){return /\/local-chatgpt(?:%3a|:)/i.test(route||'')&&!this.serverPath(current)&&ready&&!hasTurns},
 conversationRoute(route,current){return /\/local-chatgpt(?:%3a|:)/i.test(route||'')&&this.serverPath(current)?current:route},
 historyButton(label,expanded,root,idle){
  if(expanded!=='false')return false;
  if(/^переключить боковую панель$/i.test(label.trim()))return true;
  return root&&idle&&/^главная$/i.test(label.trim());
 },
 chatKey(path){try{return this.ownedPath(path)?decodeURIComponent(path).toLowerCase():null}catch{return null}},
 temporaryURL:'https://chatgpt.com/?temporary-chat=true',
 temporary(url,markers){
  const u=new URL(url);if(u.origin!=='https://chatgpt.com')return false;
  const explicit=u.searchParams.get('temporary-chat')==='true';
  return markers.some(m=>{
   if(!m.visible||m.pressed==='false')return false;
   const label=m.label.toLowerCase().replace(/\s+/g,' ').trim();
   const named=/^(temporary( chat)?|временный( чат)?)$/.test(label);
   const banner=/won[’']t appear in (your )?history|не (появится|сохранится|будет отображаться) в истории/.test(label);
   return banner||(named&&(m.pressed==='true'||explicit));
  });
 },
 endButton(label){
  return /^(end voice( chat| conversation)?|end conversation|exit voice( mode)?|close voice|завершить (разговор|голосовой (чат|разговор)|работу в голосовом режиме)|выйти из голосового режима)$/i.test(label.trim());
 },
 startButton(label,testId){
  if(/end|exit|stop|close|завершить|выйти|остановить/i.test(label))return false;
  if(testId==='composer-speech-button')return true;
  return /^(start voice( mode| chat| conversation)?|use voice( mode)?|voice mode|начать голосовой (чат|режим|разговор)|включить голосовой режим|голосовой (режим|разговор))$/i.test(label.trim());
 }
});
