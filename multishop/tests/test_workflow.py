import os,tempfile,sys,unittest,io,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
TMP=tempfile.TemporaryDirectory()
os.environ["XEROX_DEMO_DB"]=str(Path(TMP.name)/"test.sqlite")
from app import app
from fastapi.testclient import TestClient
from PIL import Image
from layout import render
def png():
    f=io.BytesIO();Image.new("RGB",(200,300),"red").save(f,format="PNG");return f.getvalue()
class Workflow(unittest.TestCase):
    def test_full_flow(self):
        a,b,client=TestClient(app),TestClient(app),TestClient(app)
        for c,name in [(a,"Alpha"),(b,"Beta")]:
            r=c.post("/api/register",json={"name":name,"email":name+"@example.invalid","password":"fictional-password-123"});self.assertEqual(r.status_code,200)
        slug=a.get("/api/owner").json()["slug"]
        bslug=b.get("/api/owner").json()["slug"]
        self.assertNotEqual(slug,bslug)
        k=a.post("/api/owner/pair",json={}).json()["agent_key"];h={"authorization":"Bearer "+k}
        k2=b.post("/api/owner/pair",json={}).json()["agent_key"];h2={"authorization":"Bearer "+k2}
        self.assertIsNone(client.post("/api/agent/claim",headers=h,json={}).json()["job"])
        r=client.post("/api/shop/"+slug+"/preview",data={"settings":json.dumps({"per_sheet":6,"color":"color"})},files=[("files",(f"{i}.png",png(),"image/png")) for i in range(7)])
        self.assertEqual(r.status_code,200,r.text[:200]);j=r.json();self.assertEqual(j["pages"],2)
        id,tracking=j["id"],j["tracking"]
        self.assertEqual(a.get("/api/owner").json()["jobs"],[])
        self.assertEqual(client.post("/api/shop/"+bslug+"/track",json={"tracking":tracking}).status_code,404)
        self.assertEqual(client.post("/api/shop/"+slug+"/submit",json={"tracking":tracking}).json()["state"],"waiting")
        self.assertEqual(len(a.get("/api/owner").json()["jobs"]),1)
        self.assertEqual(b.get("/api/owner").json()["jobs"],[])
        self.assertEqual(b.post("/api/owner/job/"+id+"/print",json={}).status_code,404)
        self.assertIsNone(client.post("/api/agent/claim",headers=h,json={}).json()["job"])
        self.assertEqual(a.post("/api/owner/job/"+id+"/print",json={}).json()["state"],"approved")
        self.assertEqual(a.post("/api/owner/job/"+id+"/print",json={}).json()["state"],"approved")
        self.assertIsNone(client.post("/api/agent/claim",headers=h2,json={}).json()["job"])
        claim=client.post("/api/agent/claim",headers=h,json={}).json()["job"];self.assertEqual(claim["id"],id)
        self.assertIsNone(client.post("/api/agent/claim",headers=h,json={}).json()["job"])
        self.assertEqual(client.post("/api/agent/report/"+id,headers=h2,json={"state":"demo_printed"}).status_code,404)
        self.assertEqual(client.post("/api/agent/report/"+id,headers=h,json={"state":"demo_printed"}).json()["state"],"demo_printed")
        self.assertEqual(a.post("/api/owner/job/"+id+"/ready",json={}).json()["state"],"ready")
        self.assertEqual(a.get("/api/owner").json()["print_summary"],{"color":0,"mono":0,"demo_color":2,"demo_mono":0})
        self.assertEqual(client.post("/api/shop/"+slug+"/track",json={"tracking":tracking}).json()["state"],"ready")
        self.assertEqual(a.get("/api/owner/qr").headers["content-type"],"image/png")
        a.post("/api/logout",json={});self.assertEqual(a.get("/api/owner").status_code,401)
    def test_one_sheet(self):self.assertEqual(len(render([("x.png",png())],{"per_sheet":1})[1]),1)
    def test_four_layout(self):self.assertEqual(len(render([("x.png",png())]*8,{"per_sheet":4})[1]),2)
    def test_three_layout(self):self.assertEqual(len(render([("x.png",png())]*4,{"per_sheet":3})[1]),2)
    def test_color(self):
        p,_,_=render([("x.png",png())],{"color":"mono"});self.assertTrue(p.startswith(b"%PDF-"))
    def test_invalid_file(self):
        with self.assertRaises(Exception):render([("bad.png",b"invalid")],{})
    def test_invalid_layout(self):
        with self.assertRaises(ValueError):render([("x.png",png())],{"per_sheet":8})
    def test_pdf(self):
        p,_,_=render([("x.png",png())],{});self.assertEqual(len(render([("source.pdf",p)],{})[1]),1)
    def test_resize(self):self.assertEqual(len(render([("x.png",png())],{},[{"zoom":.5,"x":.2,"y":-.1}])[1]),1)
if __name__=="__main__":unittest.main(verbosity=2)
