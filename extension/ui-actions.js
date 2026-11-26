/* DOM events only. No account, message or network state. */
globalThis.AliceVoiceUI=Object.freeze({
 openMenu(button){
  if(button.disabled||button.getAttribute('aria-expanded')==='true')return;
  button.focus({preventScroll:true});
  for(const type of ['pointerdown','mousedown','pointerup','mouseup']){
   const down=type.endsWith('down');
   const EventType=type.startsWith('pointer')?PointerEvent:MouseEvent;
   button.dispatchEvent(new EventType(type,{bubbles:true,cancelable:true,button:0,buttons:down?1:0,pointerType:'mouse',isPrimary:true}));
  }
  button.click();
 }
});
