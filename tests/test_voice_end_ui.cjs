const fs=require('fs'),vm=require('vm'),assert=require('assert/strict'),path=require('path');
const base=path.join(__dirname,'../extension');
const local='/c/local-chatgpt%3Aaaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee';
const server='/c/11111111-2222-3333-4444-555555555555';
let ended=false,identified=false,homeClicks=0,endClicks=0,receive,emptyCase=false;
const button=(label,click,expanded=null)=>({textContent:label,dataset:{},disabled:false,
 getAttribute(name){return name==='aria-label'?label:name==='aria-expanded'?expanded:null},
 getClientRects(){return [1]},click});
const home=button('Главная',()=>{homeClicks++},'false');
const end=button('Завершить работу в голосовом режиме',()=>{if(!emptyCase)assert.equal(identified,true,'let a first streaming answer commit before disconnecting Voice');endClicks++;ended=true});
const start=button('Начать голосовой разговор',()=>{});
const location={href:'https://chatgpt.com'+local,origin:'https://chatgpt.com',pathname:local};
const document={documentElement:{dataset:{}},addEventListener(){},
 querySelector(selector){return emptyCase&&selector.startsWith('#prompt-textarea')?{textContent:''}:null},
 querySelectorAll(selector){
  if(selector==='button')return [home,ended?start:end];
  if(selector==='button[aria-expanded="false"]')return [home];
  if(selector==='a[aria-current="page"][href]')return identified?[{href:'https://chatgpt.com'+server}]:[];
  return [];
 }};
const port={postMessage(){},onDisconnect:{addListener(){}},onMessage:{addListener(){}}};
const chrome={runtime:{getURL:file=>'chrome-extension://test/'+file,connect:()=>port,onMessage:{addListener:fn=>receive=fn}}};
const c={document,location,chrome,URL,crypto:require('crypto').webcrypto,
 window:{postMessage(){},addEventListener(){}},setInterval(){},setTimeout:(fn,ms)=>setTimeout(fn,Math.min(ms,4)),Date};
vm.createContext(c);
for(const file of ['session-policy.js','transport.js'])vm.runInContext(fs.readFileSync(path.join(base,file),'utf8'),c);
(async()=>{
 setTimeout(()=>identified=true,12);
 const reply=await new Promise(resolve=>receive({type:'alice-end-voice'},{},resolve));
 assert.equal(endClicks,1,'use the actual localized Voice end button');
 assert.equal(homeClicks,0,'closing Voice cannot navigate through Home');
 assert.equal(reply.closed,true);
 assert.equal(reply.route,server,'wait for the selected chat server ID while the URL is still local');
 emptyCase=true;ended=false;identified=false;
 const emptyReply=await new Promise(resolve=>receive({type:'alice-end-voice'},{},resolve));
 assert.equal(emptyReply.empty_draft,true,'an empty local Voice draft must not wait for a nonexistent history row');
 assert.equal(emptyReply.closed,true);assert.equal(homeClicks,0);
 console.log('Voice end UI, delayed server identity and no Home navigation: passed');
})().catch(e=>{console.error(e);process.exitCode=1});
