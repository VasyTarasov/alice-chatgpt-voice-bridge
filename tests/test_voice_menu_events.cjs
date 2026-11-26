const vm=require('vm'),fs=require('fs'),path=require('path'),assert=require('assert/strict');
class UIEvent{constructor(type,options){this.type=type;Object.assign(this,options)}}
const c={PointerEvent:UIEvent,MouseEvent:UIEvent};vm.createContext(c);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../extension/ui-actions.js'),'utf8'),c);
for(const kind of ['pointer-trigger','click-trigger']){
 let expanded=false;const events=[];
 const button={disabled:false,getAttribute:()=>String(expanded),focus(){},dispatchEvent(e){events.push(e.type);if(kind==='pointer-trigger'&&e.type==='pointerdown')expanded=!expanded},click(){events.push('click');if(kind==='click-trigger')expanded=!expanded}};
 c.AliceVoiceUI.openMenu(button);assert.equal(expanded,true,kind+' opens exactly once');
 const count=events.length;c.AliceVoiceUI.openMenu(button);assert.equal(events.length,count,'an open menu must not be toggled closed');
}
console.log('pointer-triggered and click-triggered chat menus, no double toggle: passed');
