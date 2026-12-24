"""A simulation agent only. It never invokes any printer."""
import argparse,json,time,urllib.request,urllib.error,getpass,base64,hashlib
p=argparse.ArgumentParser();p.add_argument("--url",default="http://127.0.0.1:8789");args=p.parse_args()
key=getpass.getpass("Private demo agent key: ")
def post(path,payload={}):
    req=urllib.request.Request(args.url.rstrip("/")+path,data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
while True:
    try:
        job=post("/api/agent/claim")["job"]
        if job:
            assert base64.b64decode(job["pdf"]).startswith(b"%PDF-")
            post("/api/agent/report/"+job["id"],{"state":"demo_printed"})
            print("Simulated job:",job["id"],"No paper used.",flush=True)
    except Exception as exc: print("Agent temporarily unavailable:",type(exc).__name__,flush=True)
    time.sleep(3)
