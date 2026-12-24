import base64, io, json, unittest
from unittest.mock import patch
from PIL import Image
from fastapi.testclient import TestClient
from test_workflow import app
from layout import validate_settings
from windows_agent import local_submit

class LivePrint(unittest.TestCase):
    def test_a4_only_no_passport(self):
        with self.assertRaises(ValueError):validate_settings({"paper":"A5"})
        with self.assertRaises(ValueError):validate_settings({"mode":"passport"})
    def test_live_selection_scoped_approval_and_claim(self):
        a,b,guest=TestClient(app),TestClient(app),TestClient(app)
        with patch("app.LIVE_PRINT",True):
            for c,name in ((a,"Printer Alpha"),(b,"Printer Beta")):
                self.assertEqual(c.post("/api/register",json={"name":name,"email":name.replace(" ","").lower()+"@example.invalid","password":"local-test-password-123"}).status_code,200)
            slug=a.get("/api/owner").json()["slug"]
            key=a.post("/api/owner/pair-live",json={}).json()["agent_key"];h={"authorization":"Bearer "+key}
            other=b.post("/api/owner/pair-live",json={}).json()["agent_key"];h2={"authorization":"Bearer "+other}
            self.assertEqual(guest.post("/api/agent/claim",headers=h,json={}).status_code,401)
            self.assertEqual(guest.post("/api/agent/live-heartbeat",headers=h,json={"printers":["Office A4","Backup A4"]}).status_code,200)
            self.assertEqual(guest.post("/api/agent/live-heartbeat",headers=h2,json={"printers":["Beta A4"]}).status_code,200)
            self.assertEqual(a.post("/api/owner/select-printer",json={"printer":"Beta A4"}).status_code,409)
            self.assertEqual(a.post("/api/owner/select-printer",json={"printer":"Office A4"}).status_code,200)
            data=io.BytesIO();Image.new("RGB",(100,120),"red").save(data,format="PNG")
            r=guest.post("/api/shop/"+slug+"/preview",data={"settings":json.dumps({"paper":"A4"})},files=[("files",("sample.png",data.getvalue(),"image/png"))])
            self.assertEqual(r.status_code,200);j=r.json()
            guest.post("/api/shop/"+slug+"/submit",json={"tracking":j["tracking"]})
            self.assertIsNone(guest.post("/api/agent/live-claim",headers=h,json={}).json()["job"])
            self.assertEqual(b.post("/api/owner/job/"+j["id"]+"/print",json={}).status_code,404)
            self.assertEqual(a.post("/api/owner/job/"+j["id"]+"/print",json={}).status_code,200)
            a.post("/api/owner/select-printer",json={"printer":"Backup A4"})
            self.assertIsNone(guest.post("/api/agent/live-claim",headers=h2,json={}).json()["job"])
            job=guest.post("/api/agent/live-claim",headers=h,json={}).json()["job"]
            self.assertEqual(job["printer_name"],"Office A4")
            self.assertTrue(base64.b64decode(job["pdf"]).startswith(b"%PDF-"))
            self.assertIsNone(guest.post("/api/agent/live-claim",headers=h,json={}).json()["job"])
            self.assertEqual(guest.post("/api/agent/live-report/"+j["id"],json={"state":"sent_to_printer"},headers=h2).status_code,404)
            self.assertEqual(guest.post("/api/agent/live-report/"+j["id"],json={"state":"sent_to_printer"},headers=h).status_code,200)
            self.assertEqual(a.get("/api/owner").json()["print_summary"]["mono"],0)
            self.assertEqual(a.post("/api/owner/job/"+j["id"]+"/ready",json={}).json()["state"],"ready")
            self.assertEqual(a.get("/api/owner").json()["print_summary"]["mono"],1)
            self.assertEqual(b.get("/api/owner").json()["print_summary"]["mono"],0)
            self.assertEqual(a.post("/api/owner/job/"+j["id"]+"/ready",json={}).json()["state"],"ready")
            self.assertEqual(a.get("/api/owner").json()["print_summary"]["mono"],1)
            r2=guest.post("/api/shop/"+slug+"/preview",data={"settings":json.dumps({"paper":"A4","color":"color","copies":2})},files=[("files",("sample.png",data.getvalue(),"image/png"))])
            self.assertEqual(r2.status_code,200);j2=r2.json()
            guest.post("/api/shop/"+slug+"/submit",json={"tracking":j2["tracking"]})
            a.post("/api/owner/job/"+j2["id"]+"/print",json={})
            self.assertEqual(guest.post("/api/agent/live-claim",headers=h,json={}).json()["job"]["printer_name"],"Backup A4")
            guest.post("/api/agent/live-report/"+j2["id"],json={"state":"sent_to_printer"},headers=h)
            a.post("/api/owner/job/"+j2["id"]+"/ready",json={})
            self.assertEqual(a.get("/api/owner").json()["print_summary"],{"color":2,"mono":1,"demo_color":0,"demo_mono":0})
    def test_bridge_calls_confirm_once(self):
        calls=[]
        def fake(url,data=None,headers=None,method=None):
            calls.append((url,data,method))
            if url.endswith("/api/printers"):return {"demo":False,"printers":[{"name":"Office A4","papers":[{"id":"A4","width":827,"height":1169}],"color":True}]}
            if url.endswith("/api/drafts"):return {"id":"local-order","token":"fictional"}
            if url.endswith("/prepare"):return {"pages":1}
            if url.endswith("/confirm"):return {"state":"submitted"}
            return {}
        job={"pdf":base64.b64encode(b"%PDF-test-only").decode(),"settings":{"paper":"A4","orientation":"portrait","copies":2,"color":"mono"},"pages":1}
        out=local_submit("http://127.0.0.1:8787","Office A4",job,call=fake)
        self.assertEqual(out["local_state"],"submitted")
        self.assertEqual(sum(url.endswith("/confirm") for url,_,_ in calls),1)
        self.assertEqual(calls[1][1]["printer"],"Office A4")
    def test_live_disabled_default(self):
        with patch("app.LIVE_PRINT",False):
            self.assertEqual(TestClient(app).post("/api/owner/pair-live",json={}).status_code,409)
    def test_edit_branding_preserves_shop_link(self):
        a,b=TestClient(app),TestClient(app)
        for c,name in ((a,"Branding Alpha"),(b,"Branding Beta")):
            self.assertEqual(c.post("/api/register",json={"name":name,"email":name.replace(" ","").lower()+"@example.invalid","password":"local-test-password-123"}).status_code,200)
        before=a.get("/api/owner").json()
        self.assertEqual(a.post("/api/owner/profile",json={"name":"City Print Centre"}).status_code,200)
        after=a.get("/api/owner").json()
        self.assertEqual(after["name"],"City Print Centre")
        self.assertEqual(before["customer_path"],after["customer_path"])
        self.assertEqual(a.get("/api/shop/"+after["slug"]).json()["name"],"City Print Centre")
        self.assertEqual(b.get("/api/owner").json()["name"],"Branding Beta")
        self.assertEqual(a.post("/api/owner/profile",json={"name":"\n"}).status_code,400)
