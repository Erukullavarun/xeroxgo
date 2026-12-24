"""Opt-in, local/offline Office conversion. Never enabled on the public Render demo.

A separately isolated converter with no network/secrets is required before accepting
untrusted Office uploads on a shared service. Only macro-free OOXML is supported.
"""
import io
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

OFFICE_EXTS = (".docx", ".xlsx", ".pptx")
REQUIRED = {".docx":"word/document.xml",".xlsx":"xl/workbook.xml",".pptx":"ppt/presentation.xml"}

def local_office_available():
    return (not os.environ.get("RENDER") and
            os.environ.get("XEROX_LOCAL_OFFICE") == "1" and
            bool(shutil.which("soffice") or shutil.which("libreoffice")))

def validate_package(ext, data):
    if ext not in OFFICE_EXTS or len(data)>10*1024*1024:
        raise ValueError("Choose a macro-free modern Office file under 10 MB.")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos=z.infolist()
        if not 1<=len(infos)<=4096 or sum(i.file_size for i in infos)>64*1024*1024:
            raise ValueError("Office package exceeds safe expansion limit.")
        names={i.filename for i in infos}
        if len(names)!=len(infos) or REQUIRED[ext] not in names or "[Content_Types].xml" not in names:
            raise ValueError("Invalid Office package for the selected extension.")
        for i in infos:
            name=i.filename.lower(); path=PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name or i.flag_bits&1:
                raise ValueError("Unexpected Office archive entry.")
            if any(part in name for part in ("vbaproject","/embeddings/","/externallinks/","oleobject","activex/","customui/")):
                raise ValueError("Embedded objects, macros and external references are not supported.")
            if name.endswith(".rels") or name=="[content_types].xml":
                if i.file_size>1024*1024: raise ValueError("Unsupported Office metadata.")
                xml=z.read(i)
                if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper(): raise ValueError("Unsupported XML document.")
                root=ET.fromstring(xml)
                for item in root.iter():
                    attrs={k.lower():str(v).lower() for k,v in item.attrib.items()}
                    if attrs.get("targetmode")=="external" or "macroenabled" in attrs.get("contenttype",""):
                        raise ValueError("External links and macro-enabled Office files are not supported.")

def convert_local_office(name, data):
    if not local_office_available():
        raise ValueError("Office conversion is not enabled on this service. Export to PDF first.")
    ext=Path(name).suffix.lower(); validate_package(ext,data)
    converter=shutil.which("soffice") or shutil.which("libreoffice")
    with tempfile.TemporaryDirectory(prefix="xerox-office-") as tmp:
        base=Path(tmp); incoming=base/("document"+ext);incoming.write_bytes(data)
        profile=base/"profile"; out=base/"output"; out.mkdir()
        # Explicit high macro security and no link update for the private local profile.
        profile_user=profile/"user";profile_user.mkdir(parents=True)
        (profile_user/"registrymodifications.xcu").write_text('<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>',encoding="utf-8")
        env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL","FONTCONFIG_PATH","LD_LIBRARY_PATH") if k in os.environ}
        env.update(HOME=tmp,XDG_CACHE_HOME=str(base/"cache"),TMPDIR=tmp)
        subprocess.run([converter,"--headless","--invisible","--nologo","--nodefault","--nofirststartwizard","-env:UserInstallation="+profile.as_uri(),"--convert-to","pdf","--outdir",str(out),str(incoming)],env=env,cwd=tmp,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=45,check=True)
        pdf=out/"document.pdf"
        if not pdf.is_file() or pdf.stat().st_size>25*1024*1024: raise ValueError("Office PDF conversion failed or output exceeds 25 MB.")
        data=pdf.read_bytes()
        if not data.startswith(b"%PDF-"):raise ValueError("Converter did not return a PDF.")
        return data
