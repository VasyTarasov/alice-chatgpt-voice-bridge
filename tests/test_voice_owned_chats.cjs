const vm=require('vm'),fs=require('fs'),path=require('path'),assert=require('assert/strict');
const base=path.join(__dirname,'../extension');
let own='/c/local-chatgpt%3Aaaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',resolvedWindowTab=7;
const other='/c/11111111-2222-3333-4444-555555555555';
const listeners={},actions=[],stored={};
const event=name=>({addListener:fn=>{listeners[name]=fn}});
const chrome={
 storage:{local:{get:async()=>stored,set:async data=>Object.assign(stored,data)}},
 action:{setBadgeText:async data=>actions.push(['badge',data.text]),onClicked:event('click')},
 tabCapture:{getMediaStreamId:async()=> 'synthetic-stream'},
 tabs:{onRemoved:event('removed'),onAttached:event('attached'),onDetached:event('detached'),onCreated:event('created'),get:async id=>{resolvedWindowTab=id;return {url:'https://chatgpt.com'+other,windowId:9}},remove:async id=>actions.push(['close-tab',id]),update:async(id,data)=>actions.push(['navigate',data.url]),reload:async()=>actions.push(['reload']),sendMessage:async()=>({ok:true})},
 windows:{get:async()=>({id:9,tabs:[{id:resolvedWindowTab}]}),create:async()=>({id:9})},
 runtime:{onConnect:event('connect'),onMessage:event('message'),reload:()=>actions.push(['extension-reload'])}
};
class WebSocket {static OPEN=1;constructor(){this.readyState=1}send(){} }
const c={chrome,URL,WebSocket,crypto:require('crypto').webcrypto,setInterval(){},clearTimeout(){},setTimeout(){}};
vm.createContext(c);c.importScripts=file=>vm.runInContext(fs.readFileSync(path.join(base,file),'utf8'),c);
vm.runInContext(fs.readFileSync(path.join(base,'background.js'),'utf8'),c);
const evaluate=source=>vm.runInContext(source,c);
let receive;const sent=[];
const port={name:'alice-voice',sender:{tab:{id:7},url:'https://chatgpt.com/'},postMessage:data=>sent.push(data),onMessage:{addListener:fn=>receive=fn},onDisconnect:{addListener(){}}};
const state=(route,extras={})=>({type:'page-state',page_id:'fresh-page',route,root:route==='/',temporary:false,capture:true,mic:true,engine:'worklet',user_navigation:false,...extras});
(async()=>{
 await evaluate('loaded');listeners.connect(port);
 await receive(state('/',{page_id:'old-page'}));
 await listeners.click({id:7,url:'https://chatgpt.com'+other});
 assert.equal(evaluate('ownedPath'),null,'existing selected chat is never claimed');
 assert.equal(actions.at(-1)[1],'https://chatgpt.com/','start from a fresh page');
 await receive(state('/',{page_id:'old-page'}));assert.equal(evaluate('phase'),'new','old root document cannot win navigation race');
 await receive(state('/'));assert.equal(evaluate('phase'),'standby');
 await receive(state(other,{user_navigation:true}));
 assert.equal(evaluate('ownedPath'),null,'user navigation cannot authorize deletion');
 assert.equal(evaluate('managed(info.get(7))'),false);
 await receive(state('/'));
 assert.equal(sent.filter(m=>m.type==='prepare-voice').length,0,'standby must not open Voice');
 evaluate("socket.onmessage({data:JSON.stringify({type:'start-session',session:17})})");
 await receive(state(own));assert.equal(evaluate('ownedPath'),own,'new voice conversation tracked');
 assert.equal(stored.aliceOwnedVoice.path,own,'persist only our deletion target');
 await receive(state(other,{user_navigation:true}));assert.equal(evaluate('ownedPath'),own,'manual navigation cannot promote ownership');
 await receive(state(own));
 const serverPath='/c/eeeeeeee-dddd-cccc-bbbb-aaaaaaaaaaaa';
 await receive(state(own,{current_route:serverPath}));assert.equal(evaluate('ownedPath'),serverPath,'selected visible chat can acquire its server ID before the URL');
 assert.equal(evaluate('managed(info.get(7))'),true,'local URL remains managed after server identity is confirmed');
 evaluate("phase='ending';ownedPath='/c/local-chatgpt%3Aaaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'");
 await receive(state(own,{current_route:serverPath,mic:false}));
 assert.equal(evaluate('ownedPath'),serverPath,'late server ID is preserved while Voice is closing');
 assert.equal(evaluate('phase'),'ending','a closing session cannot be reopened by an identity update');
 await receive(state(serverPath));own=serverPath;
 await evaluate('cleanup()');assert.equal(evaluate('phase'),'cleanup');
 assert.equal(actions.at(-1)[1],'https://chatgpt.com'+own,'cleanup targets our chat, even if another is selected');
 const submit=(tab,target)=>new Promise(resolve=>listeners.message({type:'alice-cleanup-submit',path:target},{tab:{id:tab}},resolve));
 assert.equal((await submit(99,own)).ok,false,'other tab cannot confirm deletion');
 assert.equal((await submit(7,other)).ok,false,'other chat cannot confirm deletion');
 assert.equal((await submit(7,own)).ok,true);assert.equal(stored.aliceOwnedVoice.submitted,true,'intent persisted before navigation');
 await receive(state('/',{page_id:'after-delete',mic:false,capture:false}));
 assert.ok(sent.some(m=>m.type==='verify-owned-deleted'&&m.path===own),'new document can verify submitted deletion');
 await receive({type:'cleanup-result',path:other,ok:true});
 assert.equal(evaluate('ownedPath'),own,'wrong chat acknowledgment ignored');
 await receive({type:'cleanup-result',path:own,ok:false});
 assert.equal(evaluate('phase'),'cleanup');assert.equal(evaluate('ownedPath'),own,'failed deletion blocks reuse');
 await receive({type:'cleanup-result',path:own,ok:true});
 assert.equal(evaluate('ownedPath'),null);assert.equal(stored.aliceOwnedVoice.path,null);
 assert.equal(stored.aliceOwnedVoice.submitted,false);
 assert.equal(evaluate('phase'),'new');assert.equal(actions.at(-1)[1],'https://chatgpt.com/');
 const launches=sent.filter(m=>m.type==='prepare-voice').length;
 await receive(state('/',{page_id:'next-idle',mic:false,capture:false}));
 assert.equal(evaluate('phase'),'standby');
 assert.equal(sent.filter(m=>m.type==='prepare-voice').length,launches,'no reopening Voice after cleanup');
 evaluate("phase='idle';freshPage=null");
 await receive(state('/',{page_id:'draft-root',composer_empty:false,mic:false,capture:false}));
 assert.equal(evaluate('phase'),'idle','a draft cannot be reloaded automatically');
 await receive(state('/',{page_id:'empty-root',composer_empty:true,mic:false,capture:false}));
 assert.equal(evaluate('phase'),'new','restore only the explicitly selected empty tab after extension reload');
 await receive(state('/',{page_id:'rearmed-root',composer_empty:true,mic:false,capture:false}));
 assert.equal(evaluate('phase'),'standby');
 assert.equal(sent.filter(m=>m.type==='prepare-voice').length,launches,'restoring selection must leave Voice closed');
 evaluate("socket.onmessage({data:JSON.stringify({type:'reload-extension'})})");
 assert.equal(actions.at(-1)[0],'extension-reload');
 const reloadCount=actions.filter(a=>a[0]==='extension-reload').length;
 evaluate("sessionWanted=true;socket.onmessage({data:JSON.stringify({type:'reload-extension'})})");
 assert.equal(actions.filter(a=>a[0]==='extension-reload').length,reloadCount,'never reload during a conversation');
 evaluate('sessionWanted=false');
 const previousTag=evaluate('windowTag');
 await listeners.click({id:8,url:'https://chatgpt.com/'});
 assert.notEqual(evaluate('windowTag'),previousTag,'selecting another tab rotates its unique window identity');
 assert.ok(sent.some(m=>m.type==='clear-window-tag'),'the old tab must stop impersonating the selected window');
 assert.ok(actions.some(a=>a[0]==='close-tab'&&a[1]===7),'only the previously managed empty tab can be discarded');
 const emptyPath='/c/local-chatgpt%3Abbbbbbbb-cccc-dddd-eeee-ffffffffffff';
 evaluate("phase='conversation';freshPage='empty-page';ownedPath="+JSON.stringify(emptyPath));
 chrome.tabs.sendMessage=async()=>({closed:true,empty_draft:true,page_id:'empty-page',route:emptyPath,user_navigation:false});
 await evaluate('cleanup()');assert.equal(evaluate('ownedPath'),null,'same-document unsaved empty draft cannot deadlock cleanup');
 evaluate("phase='conversation';freshPage='empty-page';ownedPath="+JSON.stringify(other));
 chrome.tabs.sendMessage=async()=>({closed:true,empty_draft:true,page_id:'empty-page',route:other,user_navigation:false});
 await evaluate('cleanup()');assert.equal(evaluate('ownedPath'),other,'empty flag never discards a saved server conversation');
 console.log('owned-chat creation, navigation isolation, persistent target, cleanup failure/success: passed');
})().catch(e=>{console.error(e);process.exitCode=1});
