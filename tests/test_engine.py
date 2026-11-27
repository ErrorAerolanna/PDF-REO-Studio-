import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz, engine as e, pytest, unicodedata
from PIL import Image

def sample(tmp):
    f=tmp/'sample.pdf'
    with fitz.open() as d:
        for i in range(3):
            p=d.new_page();p.insert_text((70,70),f'Confidential example page {i+1}',fontsize=18)
        d.save(f)
    return f

def test_files(tmp_path):
    p=sample(tmp_path); q=tmp_path/'merge.pdf';e.merge([p,p],q)
    with fitz.open(q) as d:assert len(d)==6
    folder=tmp_path/'parts';folder.mkdir();out=e.split(p,'1-2,3',folder)
    with fitz.open(out[0]) as d:assert len(d)==2
    with pytest.raises(ValueError):e.ranges('0,8',3)
    with pytest.raises(FileExistsError):e.merge([p,p],p)
    e.optimize(p,tmp_path/'opt.pdf')
    e.protect(p,tmp_path/'locked.pdf','abc123');e.unlock(tmp_path/'locked.pdf',tmp_path/'open.pdf','abc123')
    with fitz.open(tmp_path/'locked.pdf') as d:assert d.needs_pass and d.authenticate('abc123')
    with fitz.open(tmp_path/'open.pdf') as d:assert not d.needs_pass
    with fitz.open(p) as d:assert len(d)==3

def test_annotations(tmp_path):
    p=sample(tmp_path)
    with fitz.open(p) as d:
        page=d[0];r=fitz.Rect(65,48,350,75)
        e.annotate(page,'highlight',r,'#FDE047');page=d[0];e.annotate(page,'note',fitz.Rect(75,110,76,111),text='ตรวจสอบเอกสาร');page=d[0];e.annotate(page,'pen',r,points=[fitz.Point(90,110),fitz.Point(130,130),fitz.Point(160,115)])
        page=d[0];e.annotate(page,'rect',fitz.Rect(100,160,220,230)); page=d[0];e.annotate(page,'arrow',r,points=[fitz.Point(100,250),fitz.Point(150,270)])
        page=d[0];e.text_box(page,fitz.Rect(75,300,400,370),'สำเนาถูกต้อง','#B91C1C',18)
        e.annotate(page,'redact',r)
        e.save(d,tmp_path/'edited.pdf')
    with fitz.open(tmp_path/'edited.pdf') as d:
        assert 'Confidential' not in d[0].get_text(); assert unicodedata.normalize('NFKD','สำเนาถูกต้อง') in unicodedata.normalize('NFKD',d[0].get_text());assert any(a.info.get('content')=='ตรวจสอบเอกสาร' for a in d[0].annots());d[0].get_pixmap().save(tmp_path/'render.png')

def test_images(tmp_path):
    p=tmp_path/'image.png';Image.new('RGBA',(150,250),'red').save(p);out=tmp_path/'image.pdf';e.images_to_pdf([p],out);folder=tmp_path/'png';folder.mkdir(); assert e.to_images(out,folder)[0].exists()

def test_ocr(tmp_path):
    if not e.ocr_exe():pytest.skip('Tesseract unavailable')
    p=sample(tmp_path);out=tmp_path/'ocr.pdf';txt=e.ocr(p,out,dpi=150);assert 'Confidential' in txt
    with fitz.open(out) as d:assert len(d)==3 and 'Confidential' in d[0].get_text()
