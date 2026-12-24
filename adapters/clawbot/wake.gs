// Install in the owner's private Google Apps Script project. No Gmail inbox scope.
// Set private Script Properties WAKE_HMAC_KEY, WAKE_RECIPIENT, WAKE_SUBJECT.
// Fixed destination/content; callers cannot provide arbitrary mail addresses or body.
function doGet() { return response_({ok:false,reason:"POST only"}); }
function response_(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
function doPost(e) {
  try {
    const raw=e && e.postData && e.postData.contents;
    if(!raw||raw.length>1024) return response_({ok:false});
    const b=JSON.parse(raw);
    if(!Number.isInteger(b.ts)||Math.abs(Math.floor(Date.now()/1000)-b.ts)>90||
       !/^[a-f0-9]{32}$/.test(b.nonce)||!/^[a-f0-9]{64}$/.test(b.sig))return response_({ok:false});
    const props=PropertiesService.getScriptProperties();
    const key=props.getProperty("WAKE_HMAC_KEY");
    const recipient=props.getProperty("WAKE_RECIPIENT");
    const subject=props.getProperty("WAKE_SUBJECT");
    if(!/^[a-f0-9]{64}$/.test(key||"")||!recipient||!subject||/[\r\n]/.test(subject)||!/^[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+$/.test(recipient))return response_({ok:false});
    const h=Utilities.computeHmacSha256Signature(b.ts+"."+b.nonce,key).map(x=>("0"+(x&255).toString(16)).slice(-2)).join("");
    let diff=0;for(let j=0;j<64;j++)diff|=h.charCodeAt(j)^b.sig.charCodeAt(j);
    if(diff!==0)return response_({ok:false});
    const lock=LockService.getScriptLock();
    if(!lock.tryLock(3000))return response_({ok:false,reason:"busy"});
    try {
      const now=Date.now(),day=new Date().toISOString().slice(0,10);
      let state=JSON.parse(props.getProperty("WAKE_STATE")||"{}");
      const nonces=state.nonces||{};
      for(const n in nonces)if(now-nonces[n]>180000)delete nonces[n];
      if(nonces[b.nonce])return response_({ok:true,duplicate:true});
      if(now-(state.last||0)<10000)return response_({ok:false,reason:"rate"});
      const count=state.day===day?(state.count||0):0;
      if(count>=80||MailApp.getRemainingDailyQuota()<1)return response_({ok:false,reason:"quota"});
      MailApp.sendEmail(recipient,subject,"ClawBot wake signal. No message data.");
      nonces[b.nonce]=now;
      props.setProperty("WAKE_STATE",JSON.stringify({last:now,day:day,count:count+1,nonces:nonces}));
      return response_({ok:true});
    }finally{lock.releaseLock();}
  }catch(e){return response_({ok:false,reason:"service_error"});}
}
