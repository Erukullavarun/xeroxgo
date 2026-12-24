"""Windows bridge to the existing Xerox Go Windows kiosk.
Start the original kiosk and permit a printer in its local operator dashboard first.
Only approved cloud jobs are claimed. This bridge never automatically retries an
ambiguous print, and a spooler submission is not proof of physical output.
"""
import argparse, base64, getpass, json, time, urllib.request, urllib.parse
PAPERS={"A4":(210,297)}

def request(url, data=None, headers=None, method=None):
    h=dict(headers or {})
    if isinstance(data,dict):
        data=json.dumps(data).encode();h["Content-Type"]="application/json"
    req=urllib.request.Request(url,data=data,headers=h,method=method)
    with urllib.request.urlopen(req,timeout=190) as response:return json.load(response)

def local_submit(base,printer_name,job,call=request):
    pdf=base64.b64decode(job["pdf"],validate=True)
    if not pdf.startswith(b"%PDF-"):raise ValueError("Not a valid prepared PDF")
    snapshot=call(base+"/api/printers")
    if snapshot.get("demo") is not False:raise RuntimeError("Switch the local kiosk to real Windows printer mode first.")
    printers=snapshot["printers"]
    printer=next((p for p in printers if p["name"]==printer_name),None)
    if not printer:raise RuntimeError("Configured printer is offline or not allowed")
    settings=job["settings"]; width,height=PAPERS[settings["paper"]]
    # The original engine describes papers in hundredths of an inch.
    paper=next((p for p in printer["papers"] if abs(p["width"]-width/25.4*100)<8 and abs(p["height"]-height/25.4*100)<8),None)
    if not paper:raise RuntimeError("Requested paper is not supported by the selected printer")
    if settings["color"]=="color" and not printer["color"]:raise RuntimeError("Printer is not colour-capable")
    ticket=call(base+"/api/drafts",{"printer":printer_name,"paper":paper["id"],"orientation":settings["orientation"],"color":settings["color"],"duplex":"single","layout":"single","copies":settings["copies"],"margin":0,"fit":"fit","files":[{"kind":"pdf","size":len(pdf),"pages":"all","rotate":0}]})
    url=base+"/api/jobs/"+ticket["id"];h={"x-xerox-ticket":ticket["token"]}
    call(url+"/upload/0",pdf,{**h,"Content-Type":"application/octet-stream"},"PUT")
    prepared=call(url+"/prepare",{},h);assert prepared["pages"]==job["pages"]
    result=call(url+"/confirm",{},h)
    if result["state"] not in ("queued","sending","submitted","printing","released","demo"):raise RuntimeError("Check local spooler before reprinting")
    # Poll the local job, but do not confirm again.
    return {"local_id":ticket["id"],"local_token":ticket["token"],"local_state":result["state"]}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cloud",required=True);p.add_argument("--local",default="http://127.0.0.1:8787");args=p.parse_args()
    if urllib.parse.urlparse(args.cloud).scheme!="https":raise SystemExit("HTTPS cloud URL required.")
    if args.local!="http://127.0.0.1:8787":raise SystemExit("Use the local loopback kiosk.")
    key=getpass.getpass("Private agent key: ");h={"Authorization":"Bearer "+key}
    # Live printing is disabled in the demo server. Activation requires a verified production release.
    while True:
        job=None
        try:
            snapshot=request(args.local+"/api/printers")
            if snapshot.get("demo") is not False:raise RuntimeError("Switch the local kiosk to real Windows printer mode first.")
            local_printers=snapshot["printers"]
            names=[printer["name"] for printer in local_printers if printer.get("name")]
            request(args.cloud.rstrip("/")+"/api/agent/live-heartbeat",{"printers":names},h)
            response=request(args.cloud.rstrip("/")+"/api/agent/live-claim",{},h);job=response.get("job")
            if job:
                local=local_submit(args.local,job["printer_name"],job)
                for _ in range(90):
                    if local["local_state"] in ("submitted","printing","released","demo"):break
                    if local["local_state"] in ("failed","review","cancelled","expired","attention"):break
                    time.sleep(2)
                    data=request(args.local+"/api/jobs/"+local["local_id"],None,{"x-xerox-ticket":local["local_token"]})
                    local["local_state"]=data["state"]
                status="sent_to_printer" if local["local_state"] in ("submitted","printing","released") else "review"
                request(args.cloud.rstrip("/")+"/api/agent/live-report/"+job["id"],{"state":status},h)
        except Exception as e:
            print("Connection or print requires review:",type(e).__name__,flush=True)
            if job:
                try:request(args.cloud.rstrip("/")+"/api/agent/live-report/"+job["id"],{"state":"review"},h)
                except Exception:pass
        time.sleep(4)

if __name__=="__main__":main()
