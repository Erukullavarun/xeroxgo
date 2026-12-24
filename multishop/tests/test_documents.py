import io, os, sys, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
from layout import plain_document_pdf,render
from office_converter import local_office_available,validate_package

class Documents(unittest.TestCase):
    def test_plain_text_and_csv(self):
        data=b'Fictional invoice\nItem,Quantity\nExample,10\n'
        pdf=plain_document_pdf(data)
        with fitz.open(stream=pdf,filetype="pdf") as doc:
            self.assertIn("Fictional invoice",doc[0].get_text())
        for ext in ("txt","csv"):
            self.assertEqual(len(render([("sample."+ext,data)],{"mode":"documents"})[1]),1)
    def test_plain_text_reject_binary(self):
        for data in (b"\x00binary",b"\xff",b" ",b"x"*(256*1024+1)):
            with self.assertRaises((ValueError,UnicodeDecodeError)):plain_document_pdf(data)
    def test_text_reject_photo_mode(self):
        with self.assertRaises(ValueError):render([("file.txt",b"Sample")],{"mode":"photos"})
    def test_office_not_enabled_in_render(self):
        with patch.dict(os.environ,{"RENDER":"true","XEROX_LOCAL_OFFICE":"1"}):
            self.assertFalse(local_office_available())
            with self.assertRaisesRegex(ValueError,"not enabled"):render([("sample.docx",b"x")],{"mode":"documents"})
    def test_office_default_disabled(self):
        with patch.dict(os.environ,{"XEROX_LOCAL_OFFICE":"0"}):
            self.assertFalse(local_office_available())
    def test_validate_modern_office(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("[Content_Types].xml","<Types/>")
            z.writestr("word/document.xml","<document/>")
        validate_package(".docx",buf.getvalue())
        with self.assertRaises(ValueError):validate_package(".xlsx",buf.getvalue())
    def test_reject_macro_or_external_relationship(self):
        for path,content in (("word/vbaProject.bin","dummy"),("word/_rels/document.xml.rels",'<Relationships><Relationship TargetMode="External"/></Relationships>')):
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w") as z:
                z.writestr("[Content_Types].xml","<Types/>")
                z.writestr("word/document.xml","<document/>")
                z.writestr(path,content)
            with self.assertRaises(ValueError):validate_package(".docx",buf.getvalue())
