from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz, engine as e, pytest
from PIL import Image
from studio_upgrade import gemini_ai

def test_verified_rotated_annotations(tmp_path):
    p=tmp_path/'in.pdf';out=tmp_path/'out.pdf';img=tmp_path/'sig.png';Image.new('RGB',(150,40),'purple').save(img)
    with fitz.open() as d:
        for rotation in (0,90,180,270):
            page=d.new_page();page.insert_text((30,40),'Original content');page.set_rotation(rotation)
        for i in range(4):
            p1=d[i];r=fitz.Rect(70,100,260,180);x=e.overlay(p1,r,'ตรวจสอบเอกสาร\nร่างข้อความ','note');p1=d[i];e.move_overlay(p1,x,15,20);p1=d[i];e.overlay(p1,fitz.Rect(70,250,270,315),kind='image',image_path=img);p1=d[i];e.annotate(p1,'pen',r,points=[fitz.Point(50,400),fitz.Point(130,440),fitz.Point(160,400)],hexcode='#7C3AED');p1=d[i];e.annotate(p1,'highlight',fitz.Rect(25,25,150,45))
        expected=e.fingerprint(d);e.save_verified(d,out)
    with fitz.open(out) as check:
        assert e.fingerprint(check)==expected
        assert len(check)==4
        for i,p1 in enumerate(check):
            assert 'Original content' in p1.get_text()
            assert len(list(p1.annots()))==4
            a=next(a for a in p1.annots() if a.info.get('subject')=='REO:note');assert a.rect.x0==pytest.approx(85);assert 'ตรวจสอบเอกสาร' in a.info['content']
        check[1].get_pixmap().save(tmp_path/'rotated.png')

def test_verified_no_overwrite(tmp_path):
    f=tmp_path/'out.pdf';f.write_bytes(b'original')
    with fitz.open() as d:
        d.new_page();
        with pytest.raises(FileExistsError):e.save_verified(d,f)
    assert f.read_bytes()==b'original'

def test_ocr_current_page(tmp_path):
    if not e.ocr_exe():pytest.skip('OCR unavailable')
    with fitz.open() as d:
        d.new_page().insert_text((40,60),'First page',fontsize=24);d.new_page().insert_text((40,60),'Second selected page',fontsize=24);data=d.tobytes()
    result=e.ocr_snapshot(data,[1],dpi=150,lang='eng');assert 'Second' in result and 'First' not in result

def test_gemini_validation():
    with pytest.raises(ValueError):gemini_ai('','gemini-3.1-flash-lite','question','document')
    with pytest.raises(ValueError):gemini_ai('test','other-model','question','document')
    with pytest.raises(ValueError):gemini_ai('test','gemini-3.1-flash-lite','question','')

def test_target_and_compare(tmp_path):
    a=tmp_path/'a.pdf';b=tmp_path/'b.pdf';c=tmp_path/'c.pdf'
    for p,text in [(a,'Original first'),(b,'Revised first')]:
        with fitz.open() as d:d.new_page().insert_text((30,50),text);d.save(p)
    result=e.compare_text(a,b);assert '-Original first' in result and '+Revised first' in result
    size,met=e.compress_to_target(a,c,1024*1024);assert met and size==c.stat().st_size
    with fitz.open(c) as d:assert 'Original first' in d[0].get_text()

def test_thai_ocr_current(tmp_path):
    if not e.ocr_exe():pytest.skip('Tesseract unavailable')
    import subprocess
    args=[e.ocr_exe(),'--list-langs'];folder=e.ROOT/'vendor'/'tesseract'/'tessdata'
    if folder.exists():args+=['--tessdata-dir',str(folder)]
    langs=subprocess.check_output(args,stderr=subprocess.STDOUT).decode('utf-8','replace').splitlines()
    if 'tha' not in [v.strip() for v in langs]:pytest.skip('Thai traineddata unavailable')
    with fitz.open() as d:
        p=d.new_page();e.text_box(p,fitz.Rect(40,40,500,130),'ทดสอบภาษาไทย',size=30);data=d.tobytes()
    try:result=e.ocr_snapshot(data,[0],dpi=300,lang='tha+eng')
    except RuntimeError as ex:
        if 'traineddata' in str(ex):pytest.skip('Thai traineddata unavailable')
        raise
    assert 'ทดสอบภาษา' in result  # recognition smoke test, not an accuracy guarantee

def test_gemini_request_contract(monkeypatch):
    import json, studio_upgrade as u
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self):return b'{"candidates":[{"content":{"parts":[{"text":"draft"}]}}]}'
    class Opener:
        def open(self,req,timeout):
            assert req.full_url=='https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent';data=json.loads(req.data);assert req.get_header('X-goog-api-key')=='test-secret';assert 'test-secret' not in req.full_url;assert 'page data' in data['contents'][0]['parts'][0]['text'];return Response()
    monkeypatch.setattr(u.urllib.request,'build_opener',lambda *x:Opener());assert u.gemini_ai('test-secret','gemini-3.1-flash-lite','summarize','page data')=='draft'

@pytest.mark.parametrize('code,expected',[(429,'โควตา'),(403,'สิทธิ์'),(404,'โมเดล')])
def test_gemini_safe_http_errors(monkeypatch,code,expected):
    import studio_upgrade as u
    class Opener:
        def open(self,req,timeout):
            raise u.urllib.error.HTTPError(req.full_url,code,'secret key should not appear',{},None)
    monkeypatch.setattr(u.urllib.request,'build_opener',lambda *a:Opener())
    with pytest.raises(RuntimeError,match=expected) as err:u.gemini_ai('secret','gemini-3.1-flash-lite','question','public sample')
    assert 'secret' not in str(err.value)
