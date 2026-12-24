"""No real account or network. Test long-poll/ack state and signed HTTP handling."""
import contextlib,io,json,os,pathlib,sys,tempfile,time,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"adapters/clawbot"))
class ClawbotFixture(unittest.TestCase):
    def test_quota_failure_restart_event_fallback_and_dedup(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ,{"SECOND_BRAIN_CLAWBOT_HOME":td}):
            import importlib
            import bridge as b, brain_inbox as i, official_listener as o, wake_listener as w
            for m in (b,i,w,o):importlib.reload(m)
            p=pathlib.Path(td)
            b.save(b.CRED,{"token":"fixture","owner":"owner","bot":"bot","base":b.ROOT})
            b.save(b.STATE,{"cursor":"","pending":{},"seen":[],"context_token":None,"last_inbound":0,"sent":{}})
            def msg(mid,owner="owner"):return {"from_user_id":owner,"message_type":1,"message_id":mid,"context_token":"fixture","create_time_ms":int(time.time()*1000),"item_list":[{"type":1,"text_item":{"text":"fixture"}}]}
            responses=[{"ret":0,"get_updates_buf":"cursor1","msgs":[msg("one"),msg("ignore","other")]},{"ret":0,"get_updates_buf":"cursor2","msgs":[msg("one"),msg("two")]}]
            sends=[]
            def api(method,path,*args,**kw):
                if path.endswith("getupdates"):return responses.pop(0)
                if path.endswith("sendmessage"):sends.append(path);return {"ret":0,"message_id":"fixture-receipt"}
                raise RuntimeError()
            b.api=api
            self.assertEqual(o.receive(),"ok");self.assertEqual(len(i.pending()),1)
            def deny(_):raise RuntimeError("quota")
            o.signal=deny
            st,reason=o.wake_once({}, {},now=100)
            self.assertTrue(reason.startswith("wake_error"));self.assertEqual(len(i.pending()),1)
            self.assertEqual(o.receive(),"ok");self.assertEqual(len(i.pending()),2)
            st=w.load(o.STATE,{})
            wakes=[];o.signal=lambda _:wakes.append(1)
            st,reason=o.wake_once({},st,now=116);self.assertEqual(reason,"signal_accepted");self.assertEqual(len(wakes),1)
            st2,reason=o.wake_once({},w.load(o.STATE,{}),now=130);self.assertEqual(reason,"idle")
            def send(key):
                with patch("sys.stdin",io.StringIO(json.dumps({"key":key,"body":"fixture"}))), contextlib.redirect_stdout(io.StringIO()) as f:b.send()
                return json.loads(f.getvalue())
            self.assertEqual(send("event-one")["status"],"accepted")
            s=b.load(b.STATE);s["last_inbound"]=0;b.save(b.STATE,s)
            self.assertEqual(send("event-one"),{"status":"accepted","duplicate":True})
            self.assertEqual(len(sends),1)
            ids=[x["id"] for x in i.pending()]
            with contextlib.redirect_stdout(io.StringIO()):i.ack([ids[0]])
            st,reason=o.wake_once({},st2,now=145);self.assertEqual(reason,"idle");self.assertEqual(len(wakes),1)
            c={"transport":"https","http_endpoint":"https://script.google.com/macros/s/fixture/exec","http_signing_key":"a"*64}
            class Resp:
                def __init__(self,code,location=""):self.status_code=code;self.headers={"Location":location}
                def json(self):return {"ok":True}
            with patch.object(w.requests,"post",return_value=Resp(302,"https://bad.example.org/redirect")),patch.object(w.requests,"get") as get:
                with self.assertRaises(RuntimeError):w.signal(c)
                get.assert_not_called()
            with patch.object(w.requests,"post",return_value=Resp(302,"https://script.googleusercontent.com/content?q=fixture")) as post,patch.object(w.requests,"get",return_value=Resp(200)) as get:
                w.signal(c)
                data=post.call_args.kwargs["json"]
                self.assertEqual(set(data),{"ts","nonce","sig"});self.assertFalse(post.call_args.kwargs["allow_redirects"])
                get.assert_called_once()
if __name__=="__main__":unittest.main()
