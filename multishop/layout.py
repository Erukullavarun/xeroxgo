"""Render approved customer layouts into the same PDF used for printing."""
import io, math, textwrap
from html import escape
from pathlib import Path
from office_converter import OFFICE_EXTS, convert_local_office
import fitz
from PIL import Image, ImageOps

PAPERS = {"A4": (210, 297), "A5": (148, 210), "A6": (105,148), "B5": (176,250), "Letter": (215.9, 279.4), "Legal": (215.9, 355.6), "4x6": (101.6, 152.4)}
DPI = 200
MAX_PAGES = 40
MAX_PIXELS = 25_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

def finite(value, low, high, default):
    try:
        value = float(value)
        if math.isfinite(value) and low <= value <= high:
            return value
    except (TypeError, ValueError):
        pass
    return default

def geometry(iw, ih, w, h, mode="fit", zoom=1, x=0, y=0):
    ratio = (max if mode == "fill" else min)(w / iw, h / ih) * zoom
    dw, dh = max(1, round(iw * ratio)), max(1, round(ih * ratio))
    return round((w-dw)/2 + x*w), round((h-dh)/2 + y*h), dw, dh

def validate_settings(s):
    if not isinstance(s, dict): raise ValueError("Choose the print settings.")
    paper=s.get("paper","A4")
    if paper not in PAPERS: raise ValueError("Unsupported paper.")
    n=s.get("per_sheet",1)
    if type(n) is not int or n not in (1,2,3,4,6): raise ValueError("Choose 1, 2, 3, 4 or 6 per sheet.")
    copies=s.get("copies",1)
    if type(copies) is not int or not 1 <= copies <= 5: raise ValueError("Choose 1–5 copies.")
    color=s.get("color","mono")
    if color not in ("mono","color"): raise ValueError("Choose a colour mode.")
    orientation=s.get("orientation","portrait")
    if orientation not in ("portrait","landscape"): raise ValueError("Choose orientation.")
    fit=s.get("fit","fit")
    if fit not in ("fit","fill"): raise ValueError("Choose fit or fill.")
    margin=finite(s.get("margin"),3,20,5)
    mode=s.get("mode","documents")
    if mode not in ("documents","photos","collage","passport"):raise ValueError("Choose a print mode.")
    preset=s.get("photo_count",6)
    if type(preset) is not int or not 1<=preset<=24:raise ValueError("Choose 1 to 24 passport photos.")
    photo_width=finite(s.get("photo_width"),15,100,35); photo_height=finite(s.get("photo_height"),15,150,45)
    return dict(paper=paper,per_sheet=n,copies=copies,color=color,orientation=orientation,fit=fit,margin=margin,mode=mode,photo_count=preset,photo_width=photo_width,photo_height=photo_height)

def plain_document_pdf(data):
    """Render bounded UTF-8 plain text to a PDF, without interpreting markup."""
    if not data or len(data)>256*1024: raise ValueError("Choose a UTF-8 text file under 256 KB.")
    text=data.decode("utf-8-sig",errors="strict")
    if any(ord(c)<32 and c not in "\r\n\t" for c in text): raise ValueError("Binary data is not a text document.")
    if not text.strip(): raise ValueError("Empty text document.")
    # Short physical lines prevent clipping in a narrow printed column.
    lines=[]
    for line in text.expandtabs(4).splitlines():
        lines.extend(textwrap.wrap(line,width=84,expand_tabs=False,replace_whitespace=False,drop_whitespace=False) or [""])
    if len(lines)>2400: raise ValueError("Text document exceeds the preview page limit.")
    content='<pre>'+escape("\n".join(lines))+'</pre>'
    story=fitz.Story(content,user_css="pre {font-family:monospace; font-size:10pt; line-height:1.3;}")
    out=io.BytesIO(); writer=fitz.DocumentWriter(out)
    page=fitz.paper_rect("a4")
    try:
        for _ in range(MAX_PAGES):
            device=writer.begin_page(page)
            more,_=story.place(page+(36,36,-36,-36));story.draw(device);writer.end_page()
            if not more: break
        else: raise ValueError("Text document exceeds the preview page limit.")
    finally: writer.close()
    return out.getvalue()

def source_pages(name, data, selection="all"):
    if Path(name).suffix.lower() in (".txt",".csv"):
        data=plain_document_pdf(data)
    elif Path(name).suffix.lower() in OFFICE_EXTS:
        data=convert_local_office(name,data)
    if data[:5] == b"%PDF-":
        with fitz.open(stream=data,filetype="pdf") as pdf:
            if pdf.needs_pass or not 1<=pdf.page_count<=MAX_PAGES: raise ValueError("Use an unlocked PDF of up to 40 pages.")
            indexes=list(range(pdf.page_count))
            if selection and selection != "all":
                indexes=[]
                for bit in selection.split(","):
                    parts=bit.strip().split("-")
                    if len(parts)>2 or not all(p.isdigit() for p in parts): raise ValueError("Use page ranges like 1-3,5.")
                    start=int(parts[0]); end=int(parts[-1])
                    if not 1<=start<=end<=pdf.page_count: raise ValueError("Page range is outside the PDF.")
                    indexes.extend(range(start-1,end))
                indexes=list(dict.fromkeys(indexes))
            for idx in indexes:
                page=pdf[idx]
                scale=min(DPI/72,2400/max(page.rect.width,page.rect.height))
                pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False,annots=True)
                yield Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    else:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("JPEG","PNG","WEBP"): raise ValueError("Choose PDF, JPEG, PNG or WebP.")
            if im.width*im.height>MAX_PIXELS: raise ValueError("Image resolution is too large.")
            im=ImageOps.exif_transpose(im).convert("RGBA")
            bg=Image.new("RGB",im.size,"white");bg.paste(im,mask=im.getchannel("A"));yield bg

def render(files, settings, adjustments=None):
    s=validate_settings(settings)
    adjustments=adjustments or []
    width,height=PAPERS[s["paper"]]
    if s["orientation"]=="landscape": width,height=height,width
    W,H=round(width*DPI/25.4),round(height*DPI/25.4)
    margin=round(s["margin"]*DPI/25.4); gap=round(2*DPI/25.4)
    n=s["per_sheet"]; cols=1 if n==1 else 2; rows=math.ceil(n/cols)
    cw=(W-2*margin-(cols-1)*gap)//cols; ch=(H-2*margin-(rows-1)*gap)//rows
    if cw<1 or ch<1: raise ValueError("Margins are too large.")
    if s["mode"]!="documents" and any(Path(name).suffix.lower() in (".txt",".csv")+OFFICE_EXTS for name,_ in files):
        raise ValueError("Choose Print documents for text files.")
    if s["mode"]=="passport": return render_passport(files,s,adjustments,width,height,W,H,margin,gap)
    pdf=fitz.open(); thumbs=[]; sheet=None; i=0
    try:
        for fileidx,(name,data) in enumerate(files):
            opts=adjustments[fileidx] if fileidx<len(adjustments) and isinstance(adjustments[fileidx],dict) else {}
            for img in source_pages(name,data,opts.get("pages","all")):
                if i>=MAX_PAGES: raise ValueError("Too many pages or photos.")
                if i%n==0: sheet=Image.new("RGB",(W,H),"white")
                rotation=opts.get("rotate",0)
                if rotation in (90,180,270): img=img.rotate(-rotation,expand=True)
                mode=opts.get("fit",s["fit"]); mode=mode if mode in ("fit","fill") else s["fit"]
                zoom=finite(opts.get("zoom"),.2,3,1)
                x=finite(opts.get("x"),-1,1,0); y=finite(opts.get("y"),-1,1,0)
                left,top,dw,dh=geometry(img.width,img.height,cw,ch,mode,zoom,x,y)
                # Optional exact printed dimensions, bounded to the selected cell.
                mmw=finite(opts.get("width_mm"),1,cw*25.4/DPI,0)
                mmh=finite(opts.get("height_mm"),1,ch*25.4/DPI,0)
                if mmw or mmh:
                    dw=round(mmw*DPI/25.4) if mmw else round(mmh*DPI/25.4*img.width/img.height)
                    dh=round(mmh*DPI/25.4) if mmh else round(mmw*DPI/25.4*img.height/img.width)
                    if dw>cw or dh>ch: raise ValueError("Custom photo dimensions exceed the selected cell.")
                    left=round((cw-dw)/2+x*cw);top=round((ch-dh)/2+y*ch)
                # Crop into the physical frame before compositing.
                cell=Image.new("RGB",(cw,ch),"white")
                x0,y0=max(0,left),max(0,top)
                x1,y1=min(cw,left+dw),min(ch,top+dh)
                if x1>x0 and y1>y0:
                    # Resample only the visible part, avoiding huge intermediate images.
                    box=((x0-left)*img.width/dw,(y0-top)*img.height/dh,(x1-left)*img.width/dw,(y1-top)*img.height/dh)
                    img=img.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS,box=box)
                    if s["color"]=="mono": img=ImageOps.grayscale(img).convert("RGB")
                    cell.paste(img,(x0,y0))
                slot=i%n; sheet.paste(cell,(margin+(slot%cols)*(cw+gap),margin+(slot//cols)*(ch+gap)))
                i+=1
                if i%n==0: add_sheet(pdf,thumbs,sheet,width,height);sheet=None
        if sheet is not None: add_sheet(pdf,thumbs,sheet,width,height)
        if not i: raise ValueError("Choose files first.")
        if len(thumbs)*s["copies"]>100: raise ValueError("Limit each job to 100 printed sheets.")
        return pdf.tobytes(garbage=4,deflate=True),thumbs,s
    finally: pdf.close()

def add_sheet(pdf, thumbs, sheet, width, height):
    raw=io.BytesIO();sheet.save(raw,format="JPEG",quality=92)
    p=pdf.new_page(width=width*72/25.4,height=height*72/25.4)
    p.insert_image(p.rect,stream=raw.getvalue())
    thumb=sheet.copy();thumb.thumbnail((680,940))
    raw=io.BytesIO();thumb.save(raw,format="JPEG",quality=84)
    thumbs.append(raw.getvalue())

def render_passport(files,s,adjustments,width,height,W,H,margin,gap):
    if len(files)!=1 or files[0][1][:5]==b"%PDF-":raise ValueError("Choose one photo for passport mode.")
    img=next(source_pages(*files[0]))
    opts=adjustments[0] if adjustments and isinstance(adjustments[0],dict) else {}
    if opts.get("rotate") in (90,180,270):img=img.rotate(-opts["rotate"],expand=True)
    cw=round(s["photo_width"]*DPI/25.4);ch=round(s["photo_height"]*DPI/25.4)
    cols=(W-2*margin+gap)//(cw+gap);rows=(H-2*margin+gap)//(ch+gap)
    if not cols or not rows: raise ValueError("Photo size does not fit paper.")
    per=cols*rows;pdf=fitz.open();thumbs=[]
    try:
        zoom=finite(opts.get("zoom"),.2,3,1)
        x=finite(opts.get("x"),-1,1,0);y=finite(opts.get("y"),-1,1,0)
        dx,dy,dw,dh=geometry(img.width,img.height,cw,ch,"fill",zoom,x,y)
        cell=Image.new("RGB",(cw,ch),"white"); x0,y0=max(dx,0),max(dy,0);x1,y1=min(cw,dx+dw),min(ch,dy+dh)
        if x1>x0 and y1>y0:
            box=((x0-dx)*img.width/dw,(y0-dy)*img.height/dh,(x1-dx)*img.width/dw,(y1-dy)*img.height/dh)
            part=img.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS,box=box)
            if s["color"]=="mono":part=ImageOps.grayscale(part).convert("RGB")
            cell.paste(part,(x0,y0))
        for k in range(s["photo_count"]):
            slot=k%per
            if slot==0:sheet=Image.new("RGB",(W,H),"white")
            sheet.paste(cell,(margin+(slot%cols)*(cw+gap),margin+(slot//cols)*(ch+gap)))
            if slot==per-1 or k==s["photo_count"]-1:add_sheet(pdf,thumbs,sheet,width,height)
        if len(thumbs)*s["copies"]>100:raise ValueError("Too many sheets.")
        return pdf.tobytes(garbage=4,deflate=True),thumbs,s
    finally:pdf.close()

