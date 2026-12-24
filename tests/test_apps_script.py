import pathlib,shutil,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
@unittest.skipUnless(shutil.which("node"),"Node optional: Apps Script fixture")
class AppsScriptTests(unittest.TestCase):
    def test_signed_wake_replay_quota_and_fixed_mail(self):
        script=(ROOT/"adapters/clawbot/wake.gs").read_text()
        harness=r'''
const crypto=require("node:crypto");const assert=require("node:assert/strict");
let now=1798000000000;Date.now=()=>now;
const props={WAKE_HMAC_KEY:"a".repeat(64),WAKE_RECIPIENT:"owner@example.org",WAKE_SUBJECT:"fixture wake"};
const PropertiesService={getScriptProperties:()=>({getProperty:k=>props[k]||null,setProperty:(k,v)=>props[k]=v})};
const ContentService={MimeType:{JSON:"json"},createTextOutput:s=>({setMimeType:()=>JSON.parse(s)})};
const Utilities={computeHmacSha256Signature:(m,k)=>[...crypto.createHmac("sha256",k).update(m).digest()]};
const LockService={getScriptLock:()=>({tryLock:()=>true,releaseLock:()=>{}})};
let quota=1,mails=[];
const MailApp={getRemainingDailyQuota:()=>quota,sendEmail:(...args)=>mails.push(args)};
function body(nonce,key=props.WAKE_HMAC_KEY,ts=Math.floor(now/1000)){
 return {ts,nonce,sig:crypto.createHmac("sha256",key).update(ts+"."+nonce).digest("hex"),recipient:"attacker@example.org",body:"not authorized"};
}
const send=b=>doPost({postData:{contents:JSON.stringify(b)}});
assert.equal(doGet().ok,false);
assert.equal(send(body("a".repeat(32),"b".repeat(64))).ok,false);
assert.equal(mails.length,0);
const b=body("a".repeat(32));assert.equal(send(b).ok,true);
assert.equal(mails.length,1);assert.equal(mails[0][0],"owner@example.org");
assert.equal(mails[0][2],"ClawBot wake signal. No message data.");
assert.equal(send(b).duplicate,true);assert.equal(mails.length,1);
assert.equal(send(body("b".repeat(32))).reason,"rate");
now+=11000;quota=0;assert.equal(send(body("c".repeat(32))).reason,"quota");
assert.equal(mails.length,1);
assert.equal(send(body("d".repeat(32),props.WAKE_HMAC_KEY,Math.floor(now/1000)-100)).ok,false);
console.log("signed, replay, rate and quota fixtures pass");
'''
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/"test.js";p.write_text(script+"\n"+harness)
            r=subprocess.run(["node",str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
if __name__=="__main__":unittest.main()
