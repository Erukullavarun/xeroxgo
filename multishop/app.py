import base64, hashlib, hmac, io, json, os, re, secrets, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from layout import render
ROOT=Path(__file__).parent
DB=os.environ.get("XEROX_DEMO_DB", str(ROOT/"data/demo.sqlite"))
Path(DB).parent.mkdir(parents=True,exist_ok=True)
app=FastAPI(title="Xerox Go demo",docs_url=None,redoc_url=None)
DEMO_ACCESS=os.environ.get("XEROX_DEMO_ACCESS","")
if os.environ.get("RENDER") and not DEMO_ACCESS:
    raise RuntimeError("Protected demo requires an access password.")
def now(): return int(time.time())
def secret(): return secrets.token_urlsafe(24)
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def pw_hash(p,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+":"+hashlib.scrypt(p.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
@contextmanager
def db():
    c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row
    try:
        c.execute("BEGIN IMMEDIATE")
        yield c
        c.commit()
    except BaseException:
        c.rollback();raise
    finally: c.close()
with db() as c:
    c.executescript("""
CREATE TABLE IF NOT EXISTS shop(id TEXT PRIMARY KEY, slug TEXT UNIQUE, name TEXT, email TEXT UNIQUE, password TEXT, logo TEXT DEFAULT '', agent TEXT, heartbeat INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS session(token TEXT PRIMARY KEY, shop TEXT, expires INTEGER);
CREATE TABLE IF NOT EXISTS job(id TEXT PRIMARY KEY, shop TEXT, ticket TEXT UNIQUE, state TEXT, pages INTEGER, settings TEXT, pdf BLOB, thumbnails TEXT, created INTEGER, updated INTEGER);
CREATE INDEX IF NOT EXISTS job_shop ON job(shop,state,created);
""")
def err(msg,code=400): raise HTTPException(code,msg)
def cleanup(c):
    t=now()
    c.execute("UPDATE job SET state='expired',pdf=NULL,thumbnails=NULL,updated=? WHERE state='preview' AND created<?",(t,t-1200))
    c.execute("UPDATE job SET state='review',updated=? WHERE state='claimed' AND updated<?",(t,t-600))
    c.execute("UPDATE job SET pdf=NULL,thumbnails=NULL WHERE (state IN ('ready','cancelled','demo_printed','expired') AND updated<?) OR created<?",(t-3600,t-86400))
    c.execute("UPDATE job SET state='expired',updated=? WHERE state IN ('waiting','approved') AND pdf IS NULL",(t,))
    c.execute("DELETE FROM session WHERE expires<?",(t,))
    c.execute("DELETE FROM job WHERE created<?",(t-7*86400,))
def owner(c,r):
    token=r.cookies.get("xg_session","")
    s=c.execute("SELECT shop.* FROM session JOIN shop ON shop.id=session.shop WHERE token=? AND expires>?",(digest(token),now())).fetchone()
    if not s: err("Sign in first.",401)
    return s
def customer(c,slug,ticket):
    row=c.execute("SELECT job.* FROM job JOIN shop ON shop.id=job.shop WHERE shop.slug=? AND ticket=?",(slug,digest(ticket))).fetchone()
    if not row: err("Tracking ID not found.",404)
    return row
def obj(row):
    return {**{k:row[k] for k in ("id","state","pages","created","updated")},"settings":json.loads(row["settings"]),"preview_available":bool(row["thumbnails"])}
def set_cookie(response,c,sid):
    t=secret();c.execute("INSERT INTO session VALUES(?,?,?)",(digest(t),sid,now()+86400))
    response.set_cookie("xg_session",t,httponly=True,samesite="strict",secure=os.environ.get("XEROX_HTTPS")=="1",max_age=86400)
@app.middleware("http")
async def protect(r,call_next):
    if DEMO_ACCESS and r.url.path!="/healthz" and not r.url.path.startswith("/api/agent/"):
        expected="Basic "+base64.b64encode(("demo:"+DEMO_ACCESS).encode()).decode()
        if not hmac.compare_digest(r.headers.get("authorization",""),expected):
            return Response("Protected fictional-data demo.",401,headers={"WWW-Authenticate":'Basic realm="Xerox Go Demo"',"Cache-Control":"no-store"})
    if r.method not in ("GET","HEAD"):
        origin=r.headers.get("origin")
        if origin and origin.rstrip("/") != os.environ.get("XEROX_PUBLIC_URL",str(r.base_url).rstrip("/")).rstrip("/"):
            return JSONResponse({"detail":"Invalid request origin."},403)
    response=await call_next(r)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","X-Frame-Options":"DENY"})
    return response
@app.get("/healthz")
def health(): return {"ok":True,"mode":"fictional-data demo"}
@app.get("/")
@app.get("/owner")
@app.get("/s/{slug}")
def index(slug=None): return FileResponse(ROOT/"public/index.html")
@app.post("/api/register")
def register(data:dict):
    name=str(data.get("name","")).strip(); email=str(data.get("email","")).strip().lower(); p=data.get("password","")
    if not 2<=len(name)<=60 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>150 or not isinstance(p,str) or not 12<=len(p)<=128: err("Enter a shop name, valid email and 12-character password.")
    sid=secrets.token_hex(12); slug=(re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-')[:35] or "shop")+"-"+secrets.token_hex(3)
    with db() as c:
        try: c.execute("INSERT INTO shop(id,slug,name,email,password) VALUES(?,?,?,?,?)",(sid,slug,name,email,pw_hash(p)))
        except sqlite3.IntegrityError: err("Account already exists.",409)
        response=JSONResponse({"name":name,"slug":slug});set_cookie(response,c,sid)
        return response
@app.post("/api/login")
def login(data:dict):
    e=str(data.get("email","")).strip().lower();p=data.get("password","")
    if not isinstance(p,str) or len(p)>128: err("Invalid login.",401)
    with db() as c:
        s=c.execute("SELECT * FROM shop WHERE email=?",(e,)).fetchone()
        if not s or not hmac.compare_digest(s["password"],pw_hash(p,s["password"].split(":")[0])): err("Invalid login.",401)
        response=JSONResponse({"name":s["name"],"slug":s["slug"]});set_cookie(response,c,s["id"]);return response
@app.post("/api/logout")
def logout(r:Request):
    with db() as c: c.execute("DELETE FROM session WHERE token=?",(digest(r.cookies.get("xg_session","")),))
    response=JSONResponse({"ok":True});response.delete_cookie("xg_session");return response
@app.get("/api/owner")
def dashboard(r:Request):
    with db() as c:
        cleanup(c);s=owner(c,r); rows=c.execute("SELECT * FROM job WHERE shop=? AND state!='preview' ORDER BY created DESC LIMIT 50",(s["id"],)).fetchall()
        return {"name":s["name"],"slug":s["slug"],"logo":s["logo"],"agent_online":s["heartbeat"]>now()-20,"jobs":[obj(j) for j in rows]}
@app.post("/api/owner/logo")
def logo(r:Request, data:dict):
    from PIL import Image
    raw=data.get("logo","")
    if not isinstance(raw,str) or len(raw)>400000: err("Logo too large.")
    try:
        b=base64.b64decode(raw,validate=True); im=Image.open(io.BytesIO(b)); im.thumbnail((256,256)); im=im.convert("RGBA");o=io.BytesIO();im.save(o,format="PNG");encoded=base64.b64encode(o.getvalue()).decode()
    except Exception: err("Invalid logo.")
    with db() as c: s=owner(c,r);c.execute("UPDATE shop SET logo=? WHERE id=?",(encoded,s["id"]))
    return {"ok":True}
@app.get("/api/shop/{slug}")
def shop(slug:str):
    with db() as c:
        s=c.execute("SELECT name,logo,slug FROM shop WHERE slug=?",(slug,)).fetchone()
        if not s:err("Shop not found.",404)
        return dict(s)
@app.post("/api/shop/{slug}/preview")
def preview(slug:str, settings:str=Form(...), adjustments:str=Form("[]"), files:list[UploadFile]=File(...)):
    if not 1<=len(files)<=12:err("Choose 1–12 files.")
    with db() as c:
        cleanup(c);s=c.execute("SELECT id FROM shop WHERE slug=?",(slug,)).fetchone()
        if not s:err("Shop not found.",404)
        sid=s["id"]
        if c.execute("SELECT COUNT(*) FROM job WHERE shop=? AND state IN ('preview','waiting','approved','claimed')",(sid,)).fetchone()[0]>=20:err("Shop queue is full.",429)
    parts=[];size=0
    for f in files:
        b=f.file.read(10*1024*1024+1);size+=len(b)
        if not b or len(b)>10*1024*1024 or size>20*1024*1024:err("Upload up to 10 MB per file and 20 MB per order.")
        parts.append((f.filename,b))
    try: pdf,thumbs,opts=render(parts,json.loads(settings),json.loads(adjustments))
    except Exception: err("Could not render these files or settings. Use valid unlocked PDFs or images.",422)
    if len(pdf)>25*1024*1024:err("Prepared file exceeds the demo size limit.")
    ticket=secret();jid=secrets.token_hex(8);t=now(); thumbs=[base64.b64encode(x).decode() for x in thumbs]
    with db() as c:
        c.execute("INSERT INTO job VALUES(?,?,?,?,?,?,?,?,?,?)",(jid,sid,digest(ticket),"preview",len(thumbs),json.dumps(opts),pdf,json.dumps(thumbs),t,t))
    return {"tracking":ticket,"id":jid,"pages":len(thumbs),"thumbnails":thumbs,"settings":opts}
@app.post("/api/shop/{slug}/submit")
def submit(slug:str,data:dict):
    with db() as c:
        cleanup(c);j=customer(c,slug,str(data.get("tracking","")))
        if j["state"]=="preview": c.execute("UPDATE job SET state='waiting',updated=? WHERE id=? AND state='preview'",(now(),j["id"]))
        return obj(c.execute("SELECT * FROM job WHERE id=?",(j["id"],)).fetchone())
@app.post("/api/shop/{slug}/track")
def track(slug:str,data:dict):
    with db() as c:cleanup(c);return obj(customer(c,slug,str(data.get("tracking",""))))
@app.get("/api/owner/job/{jid}/preview")
def owner_preview(jid:str,r:Request):
    with db() as c:
        s=owner(c,r);j=c.execute("SELECT thumbnails FROM job WHERE id=? AND shop=? AND state!='preview'",(jid,s["id"])).fetchone()
        if not j or not j["thumbnails"]:err("Preview expired.",404)
        return {"thumbnails":json.loads(j["thumbnails"])}
@app.post("/api/owner/job/{jid}/{action}")
def action(jid:str,action:str,r:Request):
    with db() as c:
        cleanup(c);s=owner(c,r);j=c.execute("SELECT * FROM job WHERE id=? AND shop=?",(jid,s["id"])).fetchone()
        if not j:err("Order not found.",404)
        states={"print":("waiting","approved"),"ready":("demo_printed","ready"),"cancel":("waiting","cancelled")}
        if action not in states:err("Unknown action.",404)
        before,after=states[action]
        if j["state"]==after:return obj(j)
        if j["state"]!=before:err("Order status has changed.",409)
        if action=="print" and s["heartbeat"]<=now()-20:err("Connect the demo printer agent first.",409)
        c.execute("UPDATE job SET state=?,updated=? WHERE id=? AND shop=? AND state=?",(after,now(),jid,s["id"],before))
        return obj(c.execute("SELECT * FROM job WHERE id=?",(jid,)).fetchone())
@app.post("/api/owner/pair")
def pair(r:Request):
    with db() as c:
        s=owner(c,r);key=secret();c.execute("UPDATE shop SET agent=?,heartbeat=0 WHERE id=?",(digest(key),s["id"]));return {"agent_key":key}
def agent(c,r):
    auth=r.headers.get("authorization","")
    if not auth.startswith("Bearer "):err("Agent not paired.",401)
    s=c.execute("SELECT * FROM shop WHERE agent=?",(digest(auth[7:]),)).fetchone()
    if not s:err("Agent not paired.",401)
    c.execute("UPDATE shop SET heartbeat=? WHERE id=?",(now(),s["id"]))
    return s
@app.post("/api/agent/claim")
def claim(r:Request):
    with db() as c:
        cleanup(c);s=agent(c,r)
        j=c.execute("SELECT * FROM job WHERE shop=? AND state='approved' AND pdf IS NOT NULL ORDER BY created LIMIT 1",(s["id"],)).fetchone()
        if not j:return {"job":None}
        c.execute("UPDATE job SET state='claimed',updated=? WHERE id=? AND state='approved'",(now(),j["id"]))
        return {"job":{**obj(j),"pdf":base64.b64encode(j["pdf"]).decode()}}
@app.post("/api/agent/report/{jid}")
def report(jid:str,r:Request,data:dict):
    if data.get("state") not in ("demo_printed","review"):err("Invalid demo result.")
    with db() as c:
        s=agent(c,r);j=c.execute("SELECT * FROM job WHERE id=? AND shop=?",(jid,s["id"])).fetchone()
        if not j:err("Job not found.",404)
        state=data["state"]
        if j["state"]==state:return obj(j)
        if j["state"]!="claimed":err("Job not claimed.",409)
        c.execute("UPDATE job SET state=?,updated=? WHERE id=?",(state,now(),jid))
        return obj(c.execute("SELECT * FROM job WHERE id=?",(jid,)).fetchone())
app.mount("/static",StaticFiles(directory=ROOT/"public"),name="static")

@app.get("/api/owner/qr")
def qr(r:Request):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from PIL import Image, ImageDraw
    with db() as c:
        s=owner(c,r);slug=s["slug"]
    # Set the explicit public URL before generating counter signs.
    url=os.environ.get("XEROX_PUBLIC_URL",str(r.base_url).rstrip("/"))+"/s/"+slug
    widget=QrCodeWidget(url); widget.draw(); matrix=widget.qr.modules
    scale=8; image=Image.new("RGB",((len(matrix)+8)*scale,)*2,"white"); draw=ImageDraw.Draw(image)
    for y,row in enumerate(matrix):
        for x,black in enumerate(row):
            if black: draw.rectangle(((x+4)*scale,(y+4)*scale,(x+5)*scale-1,(y+5)*scale-1),fill="black")
    out=io.BytesIO();image.save(out,format="PNG")
    return Response(out.getvalue(),media_type="image/png")
