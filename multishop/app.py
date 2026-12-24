import base64, hashlib, hmac, io, json, os, re, secrets, sqlite3, time, threading
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, Response, JSONResponse, HTMLResponse, RedirectResponse
from html import escape
from urllib.parse import quote
from fastapi.staticfiles import StaticFiles
from layout import render
from office_converter import local_office_available, OFFICE_EXTS
ROOT=Path(__file__).parent
DB=os.environ.get("XEROX_DEMO_DB", str(ROOT/"data/demo.sqlite"))
Path(DB).parent.mkdir(parents=True,exist_ok=True)
app=FastAPI(title="Xerox Go demo",docs_url=None,redoc_url=None)
DEMO_ACCESS=os.environ.get("XEROX_DEMO_ACCESS","")
LIVE_PRINT=os.environ.get("XEROX_LIVE_PRINT")=="1" and bool(DEMO_ACCESS)
if os.environ.get("RENDER") and not DEMO_ACCESS:
    raise RuntimeError("Protected demo requires an access password.")
_rate_lock=threading.Lock()
_rate={}
_render_slots=threading.BoundedSemaphore(2)
def throttle(key,limit,window):
    t=time.monotonic()
    with _rate_lock:
        if len(_rate)>2000:
            for k,(_,expires) in list(_rate.items()):
                if expires<=t: _rate.pop(k,None)
        if key not in _rate and len(_rate)>=2500:
            err("Demo is busy. Try again later.",429)
        count,expires=_rate.get(key,(0,t+window))
        if expires<=t: count,expires=0,t+window
        if count>=limit: err("Too many requests. Try again later.",429)
        _rate[key]=(count+1,expires)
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
# Existing demo databases are upgraded without dropping or replacing records.
with db() as c:
    for table,columns in (("shop",(("agent_kind","TEXT DEFAULT 'demo'"),("printer_options","TEXT DEFAULT '[]'"),("selected_printer","TEXT"))),("job",(("print_mode","TEXT DEFAULT 'demo'"),("printer_name","TEXT")))):
        present={row["name"] for row in c.execute("PRAGMA table_info("+table+")")}
        for column,definition in columns:
            if column not in present:c.execute("ALTER TABLE "+table+" ADD COLUMN "+column+" "+definition)
# Keep the fictional test shop's link stable across free-hosting restarts.
# Credentials are supplied as Render secrets, never committed.
if os.environ.get("XEROX_SAMPLE_SHOP_EMAIL") and os.environ.get("XEROX_SAMPLE_SHOP_PASSWORD") and os.environ.get("XEROX_SAMPLE_SHOP_SLUG"):
    with db() as c:
        if not c.execute("SELECT id FROM shop WHERE email=? OR slug=?",(os.environ["XEROX_SAMPLE_SHOP_EMAIL"],os.environ["XEROX_SAMPLE_SHOP_SLUG"])).fetchone():
            c.execute("INSERT INTO shop(id,slug,name,email,password) VALUES(?,?,?,?,?)",(secrets.token_hex(12),os.environ["XEROX_SAMPLE_SHOP_SLUG"],"Sample Print Shop",os.environ["XEROX_SAMPLE_SHOP_EMAIL"],pw_hash(os.environ["XEROX_SAMPLE_SHOP_PASSWORD"])))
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
    return {**{k:row[k] for k in ("id","state","pages","created","updated","print_mode","printer_name")},"settings":json.loads(row["settings"]),"preview_available":bool(row["thumbnails"])}
def set_cookie(response,c,sid):
    t=secret();c.execute("INSERT INTO session VALUES(?,?,?)",(digest(t),sid,now()+86400))
    response.set_cookie("xg_session",t,httponly=True,samesite="strict",secure=os.environ.get("XEROX_HTTPS")=="1",max_age=86400)
def customer_entry(slug):
    return hmac.new(DEMO_ACCESS.encode(),("customer-entry:"+slug).encode(),hashlib.sha256).hexdigest()[:32]

def customer_path(slug):
    return "/s/"+slug+("?entry="+customer_entry(slug) if DEMO_ACCESS else "")

def guest_cookie(slug):
    stamp=str(now())
    value=slug+"."+stamp
    return value+"."+hmac.new(DEMO_ACCESS.encode(),("customer-session:"+value).encode(),hashlib.sha256).hexdigest()

def guest_shop(value):
    try:
        slug,stamp,mac=value.split(".",2)
        if not re.fullmatch(r"[a-z0-9-]+",slug) or not 0<=now()-int(stamp)<43200:return None
        expected=hmac.new(DEMO_ACCESS.encode(),("customer-session:"+slug+"."+stamp).encode(),hashlib.sha256).hexdigest()
        return slug if hmac.compare_digest(mac.encode(),expected.encode()) else None
    except (ValueError,TypeError):return None

def safe_next(value):
    return value if isinstance(value,str) and re.fullmatch(r"/(?:owner|s/[a-z0-9-]+)?",value) else "/owner"

def demo_cookie():
    stamp=str(now())
    return stamp+"."+hmac.new(DEMO_ACCESS.encode(),stamp.encode(),hashlib.sha256).hexdigest()

def valid_demo_cookie(value):
    try:
        stamp,mac=value.split(".",1)
        return 0<=now()-int(stamp)<43200 and hmac.compare_digest(mac,hmac.new(DEMO_ACCESS.encode(),stamp.encode(),hashlib.sha256).hexdigest())
    except (ValueError,TypeError):
        return False

def access_html(next_path,error=""):
    body="""<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Xerox Go demo access</title><style>body{margin:0;background:#f5f7f9;color:#142638;font:16px system-ui;display:grid;min-height:100dvh;place-items:center}main{box-sizing:border-box;width:min(92vw,440px);background:white;border:1px solid #d9e2e9;border-radius:18px;padding:24px}h1{font-size:30px;letter-spacing:-1px}p{color:#506477;line-height:1.5}input,button{box-sizing:border-box;width:100%;padding:14px;border-radius:9px;font:inherit;margin-top:9px}input{border:1px solid #b9c9d4}button{border:0;color:white;background:#146b68;font-weight:700}small{color:#a32926}</style><main><h1>Xerox Go</h1><p>Enter your private demo access code. Use fictional print files only.</p><form method="post" action="/access"><input type="hidden" name="next_path" value="__NEXT__"><label>Demo access code<input name="code" placeholder="Paste your access code" type="password" autocomplete="off" required autofocus></label><small>__ERROR__</small><button>Continue</button></form><p>Then register or sign in to your shop account.</p></main></html>"""
    return HTMLResponse(body.replace("__NEXT__",escape(safe_next(next_path),quote=True)).replace("__ERROR__",escape(error)),headers={"Cache-Control":"no-store","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer"})

@app.get("/access")
def access_page(next_path:str="/owner"):
    return access_html(next_path)

@app.post("/access")
def enter_access(r:Request,code:str=Form(...),next_path:str=Form("/owner")):
    throttle(("access",r.client.host if r.client else "unknown"),12,60)
    if not DEMO_ACCESS or not hmac.compare_digest(code.strip().encode(),DEMO_ACCESS.encode()):
        return access_html(next_path,"Code not accepted. Check and paste again.")
    response=RedirectResponse(safe_next(next_path),status_code=303)
    response.set_cookie("xg_demo_access",demo_cookie(),httponly=True,samesite="strict",secure=os.environ.get("XEROX_HTTPS")=="1",max_age=43200)
    return response

@app.middleware("http")
async def protect(r,call_next):
    if DEMO_ACCESS and r.url.path not in ("/healthz","/access") and not r.url.path.startswith("/api/agent/"):
        page_match=re.fullmatch(r"/s/([a-z0-9-]+)",r.url.path)
        if r.method=="GET" and page_match and r.query_params.get("entry"):
            slug=page_match.group(1)
            if hmac.compare_digest(r.query_params["entry"].encode(),customer_entry(slug).encode()):
                response=RedirectResponse("/s/"+slug,status_code=303)
                response.set_cookie("xg_customer",guest_cookie(slug),httponly=True,samesite="lax",secure=os.environ.get("XEROX_HTTPS")=="1",max_age=43200)
                response.headers["Referrer-Policy"]="no-referrer"
                return response
        scope=guest_shop(r.cookies.get("xg_customer",""))
        api_match=re.fullmatch(r"/api/shop/([a-z0-9-]+)(?:/(?:preview|submit|track))?",r.url.path)
        guest_ok=bool(scope and ((page_match and page_match.group(1)==scope) or (api_match and api_match.group(1)==scope) or r.url.path.startswith("/static/")))
        # Existing shop owners sign in directly. Every private owner API
        # still calls owner() and requires a valid shop-scoped session.
        direct_owner_route=(
            (r.method in ("GET","HEAD") and r.url.path in ("/","/owner","/static/app.js","/static/style.css"))
            or (r.method=="POST" and r.url.path in ("/api/login","/api/logout"))
            or r.url.path=="/api/owner" or r.url.path.startswith("/api/owner/")
        )
        expected="Basic "+base64.b64encode(("demo:"+DEMO_ACCESS).encode()).decode()
        if not direct_owner_route and not guest_ok and not valid_demo_cookie(r.cookies.get("xg_demo_access","")) and not hmac.compare_digest(r.headers.get("authorization","").encode(),expected.encode()):
            if r.method=="GET" and re.fullmatch(r"/(?:owner|s/[a-z0-9-]+)?",r.url.path):
                return RedirectResponse("/access?next_path="+quote(safe_next(r.url.path),safe=""),status_code=303)
            return JSONResponse({"detail":"Open your shop QR link or sign in first."},401,headers={"Cache-Control":"no-store"})
    if r.method not in ("GET","HEAD"):
        max_body=22*1024*1024 if r.url.path.endswith("/preview") else 500_000
        length=r.headers.get("content-length")
        try:
            if length is not None and (int(length)<0 or int(length)>max_body):
                return JSONResponse({"detail":"Request exceeds the demo upload limit."},413)
            if r.url.path.endswith("/preview") and length is None:
                return JSONResponse({"detail":"Upload length is required."},411)
        except ValueError:
            return JSONResponse({"detail":"Invalid request length."},400)
        origin=r.headers.get("origin")
        if r.url.path != "/access" and origin and origin.rstrip("/") != os.environ.get("XEROX_PUBLIC_URL",str(r.base_url).rstrip("/")).rstrip("/") and r.headers.get("sec-fetch-site") != "same-origin":
            return JSONResponse({"detail":"Invalid request origin."},403)
    response=await call_next(r)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","X-Frame-Options":"DENY","Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"})
    return response
@app.get("/healthz")
def health(): return {"ok":True,"mode":"fictional-data demo"}
@app.get("/")
@app.get("/owner")
@app.get("/s/{slug}")
def index(slug=None): return FileResponse(ROOT/"public/index.html")
@app.post("/api/register")
def register(r:Request,data:dict):
    throttle(("register",r.client.host if r.client else "unknown"),8,300)
    name=str(data.get("name","")).strip(); email=str(data.get("email","")).strip().lower(); p=data.get("password","")
    if not 2<=len(name)<=60 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>150 or not isinstance(p,str) or not 12<=len(p)<=128: err("Enter a shop name, valid email and 12-character password.")
    sid=secrets.token_hex(12); slug=(re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-')[:35] or "shop")+"-"+secrets.token_hex(3)
    with db() as c:
        if c.execute("SELECT COUNT(*) FROM shop").fetchone()[0]>=20:err("This demo supports up to 20 sample shops.",429)
        try: c.execute("INSERT INTO shop(id,slug,name,email,password) VALUES(?,?,?,?,?)",(sid,slug,name,email,pw_hash(p)))
        except sqlite3.IntegrityError: err("Account already exists.",409)
        response=JSONResponse({"name":name,"slug":slug});set_cookie(response,c,sid)
        return response
@app.post("/api/login")
def login(r:Request,data:dict):
    throttle(("login",r.client.host if r.client else "unknown"),12,300)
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
def print_summary(c,shop_id):
    # Local business day in India; only owner-confirmed completion counts.
    ist=timezone(timedelta(hours=5,minutes=30))
    start=int(datetime.now(ist).replace(hour=0,minute=0,second=0,microsecond=0).timestamp())
    totals={"color":0,"mono":0,"demo_color":0,"demo_mono":0}
    for j in c.execute("SELECT pages,settings,print_mode FROM job WHERE shop=? AND state='ready' AND updated>=?",(shop_id,start)):
        opts=json.loads(j["settings"]);key=opts.get("color")
        if key not in ("color","mono"):continue
        if j["print_mode"]!="live":key="demo_"+key
        totals[key]+=int(j["pages"])*int(opts["copies"])
    return totals
@app.get("/api/owner")
def dashboard(r:Request):
    with db() as c:
        cleanup(c);s=owner(c,r); rows=c.execute("SELECT * FROM job WHERE shop=? AND state!='preview' ORDER BY created DESC LIMIT 50",(s["id"],)).fetchall()
        return {"name":s["name"],"slug":s["slug"],"customer_path":customer_path(s["slug"]),"logo":s["logo"],"agent_online":s["heartbeat"]>now()-20,"agent_kind":s["agent_kind"],"live_print_enabled":LIVE_PRINT,"printers":json.loads(s["printer_options"] or "[]"),"selected_printer":s["selected_printer"],"print_summary":print_summary(c,s["id"]),"jobs":[obj(j) for j in rows]}
@app.post("/api/owner/profile")
def update_profile(r:Request,data:dict):
    name=data.get("name")
    if not isinstance(name,str) or not 2<=len(name.strip())<=60 or any(ord(ch)<32 for ch in name):err("Enter a shop name of 2 to 60 characters.")
    with db() as c:
        owner_row=owner(c,r)
        c.execute("UPDATE shop SET name=? WHERE id=?",(name.strip(),owner_row["id"]))
        return {"name":name.strip(),"customer_path":customer_path(owner_row["slug"])}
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
def shop(r:Request,slug:str):
    with db() as c:
        s=c.execute("SELECT name,logo,slug FROM shop WHERE slug=?",(slug,)).fetchone()
        if not s:err("Shop not found.",404)
        return {**dict(s),"office_enabled":local_office_available() and bool(r.client and r.client.host in ("127.0.0.1","::1"))}
@app.post("/api/shop/{slug}/preview")
def preview(r:Request,slug:str, settings:str=Form(...), adjustments:str=Form("[]"), files:list[UploadFile]=File(...)):
    throttle(("preview",r.client.host if r.client else "unknown",slug),12,300)
    if len(settings)>5000 or len(adjustments)>20000:err("Print settings too large.")
    if not 1<=len(files)<=12:err("Choose 1–12 files.")
    with db() as c:
        cleanup(c);s=c.execute("SELECT id FROM shop WHERE slug=?",(slug,)).fetchone()
        if not s:err("Shop not found.",404)
        sid=s["id"]
        if c.execute("SELECT COUNT(*) FROM job WHERE shop=? AND state IN ('preview','waiting','approved','claimed')",(sid,)).fetchone()[0]>=20:err("Shop queue is full.",429)
    parts=[];size=0
    for f in files:
        if Path(f.filename or "").suffix.lower() in OFFICE_EXTS and not (local_office_available() and r.client and r.client.host in ("127.0.0.1","::1")):
            err("Office conversion is only enabled for local offline testing. Export to PDF first.",422)
        b=f.file.read(10*1024*1024+1);size+=len(b)
        if not b or len(b)>10*1024*1024 or size>20*1024*1024:err("Upload up to 10 MB per file and 20 MB per order.")
        parts.append((f.filename,b))
    if not _render_slots.acquire(blocking=False):err("Preview station busy. Try again shortly.",429)
    try:
        try: pdf,thumbs,opts=render(parts,json.loads(settings),json.loads(adjustments))
        except Exception: err("Could not render these files or settings. Use valid unlocked PDFs or images.",422)
    finally: _render_slots.release()
    if len(pdf)>25*1024*1024:err("Prepared file exceeds the demo size limit.")
    ticket=secret();jid=secrets.token_hex(8);t=now(); thumbs=[base64.b64encode(x).decode() for x in thumbs]
    with db() as c:
        c.execute("INSERT INTO job(id,shop,ticket,state,pages,settings,pdf,thumbnails,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?)",(jid,sid,digest(ticket),"preview",len(thumbs),json.dumps(opts),pdf,json.dumps(thumbs),t,t))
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
        states={"print":("waiting","approved"),"ready":(("sent_to_printer" if j["print_mode"]=="live" else "demo_printed"),"ready"),"cancel":("waiting","cancelled")}
        if action not in states:err("Unknown action.",404)
        before,after=states[action]
        if j["state"]==after:return obj(j)
        if j["state"]!=before:err("Order status has changed.",409)
        if action=="print":
            if s["heartbeat"]<=now()-20:err("Connect the printer agent first.",409)
            kind=s["agent_kind"]
            selected=None
            if kind=="live":
                if not LIVE_PRINT:err("Real printer connection is not enabled.",409)
                selected=s["selected_printer"]
                if not selected or selected not in json.loads(s["printer_options"] or "[]"):err("Choose an available printer first.",409)
            c.execute("UPDATE job SET state=?,updated=?,print_mode=?,printer_name=? WHERE id=? AND shop=? AND state=?",(after,now(),kind,selected,jid,s["id"],before))
        else:c.execute("UPDATE job SET state=?,updated=? WHERE id=? AND shop=? AND state=?",(after,now(),jid,s["id"],before))
        return obj(c.execute("SELECT * FROM job WHERE id=?",(jid,)).fetchone())
@app.post("/api/owner/pair")
def pair(r:Request):
    with db() as c:
        s=owner(c,r);key=secret();c.execute("UPDATE shop SET agent=?,heartbeat=0,agent_kind='demo',printer_options='[]',selected_printer=NULL WHERE id=?",(digest(key),s["id"]));return {"agent_key":key}
def agent(c,r,kind="demo"):
    auth=r.headers.get("authorization","")
    if not auth.startswith("Bearer "):err("Agent not paired.",401)
    s=c.execute("SELECT * FROM shop WHERE agent=?",(digest(auth[7:]),)).fetchone()
    if not s or s["agent_kind"]!=kind:err("Agent not paired.",401)
    c.execute("UPDATE shop SET heartbeat=? WHERE id=?",(now(),s["id"]))
    return s
@app.post("/api/agent/claim")
def claim(r:Request):
    with db() as c:
        cleanup(c);s=agent(c,r)
        j=c.execute("SELECT * FROM job WHERE shop=? AND state='approved' AND print_mode='demo' AND pdf IS NOT NULL ORDER BY created LIMIT 1",(s["id"],)).fetchone()
        if not j:return {"job":None}
        c.execute("UPDATE job SET state='claimed',updated=? WHERE id=? AND state='approved'",(now(),j["id"]))
        return {"job":{**obj(j),"pdf":base64.b64encode(j["pdf"]).decode()}}
@app.post("/api/agent/report/{jid}")
def report(jid:str,r:Request,data:dict):
    if data.get("state") not in ("demo_printed","review"):err("Invalid demo result.")
    with db() as c:
        s=agent(c,r);j=c.execute("SELECT * FROM job WHERE id=? AND shop=? AND print_mode='demo'",(jid,s["id"])).fetchone()
        if not j:err("Job not found.",404)
        state=data["state"]
        if j["state"]==state:return obj(j)
        if j["state"]!="claimed":err("Job not claimed.",409)
        c.execute("UPDATE job SET state=?,updated=? WHERE id=?",(state,now(),jid))
        return obj(c.execute("SELECT * FROM job WHERE id=?",(jid,)).fetchone())
@app.post("/api/owner/pair-live")
def pair_live(r:Request):
    if not LIVE_PRINT:err("Real printer pairing is disabled in this demo.",409)
    with db() as c:
        s=owner(c,r)
        key=secret()
        c.execute("UPDATE shop SET agent=?,heartbeat=0,agent_kind='live',printer_options='[]',selected_printer=NULL WHERE id=?",(digest(key),s["id"]))
        return {"agent_key":key}
@app.post("/api/agent/live-heartbeat")
def live_heartbeat(r:Request,data:dict):
    if not LIVE_PRINT:err("Real printer connection disabled.",409)
    names=data.get("printers")
    if not isinstance(names,list) or len(names)>50 or any(not isinstance(n,str) or not 1<=len(n)<=200 or any(ord(ch)<32 for ch in n) for n in names):
        err("Invalid printer inventory.")
    names=list(dict.fromkeys(names))
    with db() as c:
        s=agent(c,r,"live")
        selected=s["selected_printer"] if s["selected_printer"] in names else None
        c.execute("UPDATE shop SET printer_options=?,selected_printer=? WHERE id=?",(json.dumps(names),selected,s["id"]))
        return {"selected_printer":selected}
@app.post("/api/owner/select-printer")
def select_printer(r:Request,data:dict):
    if not LIVE_PRINT:err("Real printer connection disabled.",409)
    with db() as c:
        s=owner(c,r);name=data.get("printer")
        if s["agent_kind"]!="live" or s["heartbeat"]<=now()-20 or name not in json.loads(s["printer_options"] or "[]"):
            err("Choose a connected printer.",409)
        c.execute("UPDATE shop SET selected_printer=? WHERE id=?",(name,s["id"]))
        return {"selected_printer":name}
@app.post("/api/agent/live-claim")
def live_claim(r:Request):
    if not LIVE_PRINT:err("Real printer connection disabled.",409)
    with db() as c:
        cleanup(c);s=agent(c,r,"live")
        j=c.execute("SELECT * FROM job WHERE shop=? AND state='approved' AND print_mode='live' AND pdf IS NOT NULL ORDER BY created LIMIT 1",(s["id"],)).fetchone()
        if not j:return {"job":None}
        if not j["printer_name"] or j["printer_name"] not in json.loads(s["printer_options"] or "[]"):
            c.execute("UPDATE job SET state='review',updated=? WHERE id=?",(now(),j["id"]));return {"job":None}
        c.execute("UPDATE job SET state='claimed',updated=? WHERE id=? AND state='approved'",(now(),j["id"]))
        return {"job":{**obj(j),"pdf":base64.b64encode(j["pdf"]).decode()}}
@app.post("/api/agent/live-report/{jid}")
def live_report(jid:str,r:Request,data:dict):
    if not LIVE_PRINT:err("Real printer connection disabled.",409)
    state=data.get("state")
    if state not in ("sent_to_printer","review"):err("Invalid printer status.")
    with db() as c:
        s=agent(c,r,"live");j=c.execute("SELECT * FROM job WHERE id=? AND shop=? AND print_mode='live'",(jid,s["id"])).fetchone()
        if not j:err("Job not found.",404)
        if j["state"]==state:return obj(j)
        if j["state"]!="claimed":err("Job not claimed. Check the local spooler before retrying.",409)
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
    url=os.environ.get("XEROX_PUBLIC_URL",str(r.base_url).rstrip("/"))+customer_path(slug)
    widget=QrCodeWidget(url); widget.draw(); matrix=widget.qr.modules
    scale=8; image=Image.new("RGB",((len(matrix)+8)*scale,)*2,"white"); draw=ImageDraw.Draw(image)
    for y,row in enumerate(matrix):
        for x,black in enumerate(row):
            if black: draw.rectangle(((x+4)*scale,(y+4)*scale,(x+5)*scale-1,(y+5)*scale-1),fill="black")
    out=io.BytesIO();image.save(out,format="PNG")
    return Response(out.getvalue(),media_type="image/png")

