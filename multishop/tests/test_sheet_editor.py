import io, unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
import fitz
from layout import render

class SharedSheetRender(unittest.TestCase):
    def setUp(self):
        self.files=[]
        for i,color in enumerate(['red','green','blue','orange','purple','brown']):
            buf=io.BytesIO()
            Image.new('RGB',(200+i*15,280-i*15),color).save(buf,format='PNG')
            self.files.append((str(i)+'.png',buf.getvalue()))
        self.settings={'mode':'collage','paper':'A4','per_sheet':6,'color':'color'}

    def test_six_photos_single_a4(self):
        pdf,thumbs,_=render(self.files,self.settings)
        with fitz.open(stream=pdf,filetype='pdf') as doc:
            self.assertEqual(len(doc),1)
            self.assertAlmostEqual(doc[0].rect.width,210*72/25.4,places=1)
        self.assertEqual(len(thumbs),1)
        thumb=Image.open(io.BytesIO(thumbs[0])).convert('RGB')
        for i in range(6):
            x=round(thumb.width*(.26 if i%2==0 else .74))
            y=round(thumb.height*((i//2+.5)/3))
            self.assertLess(min(thumb.getpixel((x,y))),225)

    def test_individual_edit_stays_on_sheet(self):
        _,before,_=render(self.files,self.settings)
        _,after,_=render(self.files,self.settings,[{'zoom':.5,'x':.14,'y':.06,'rotate':90}]+[{}]*5)
        self.assertEqual(len(after),1)
        self.assertNotEqual(before[0],after[0])

    def test_six_inputs_two_per_sheet(self):
        self.assertEqual(len(render(self.files,{**self.settings,'per_sheet':2})[1]),3)

    def test_six_inputs_one_per_sheet(self):
        self.assertEqual(len(render(self.files,{**self.settings,'per_sheet':1})[1]),6)
