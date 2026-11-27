import io,json,base64,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz,pytest
from PIL import Image
import pro_engine as p

def sample():
    with fitz.open() as d:
        for i in range(5):
            pg=d.new_page();pg.insert_text((40,70),f'PAGE {i+1}',fontsize=36);pg.draw_rect(fitz.Rect(50,100,200,200),fill=(1,0,0))
        return d.tobytes()

def test_selection():
    assert p.page_selection('1-3,5',5)==[0,1,2,4]
    assert p.page_selection('All',5,parity='Even',reverse=True)==[3,1]
    assert p.page_selection('Current',5,2)==[2]
    with pytest.raises(ValueError):p.page_selection('1-6',5)

def test_print_preview_and_export(tmp_path):
    data=sample();settings=dict(paper='A4',landscape=True,nup=2,scale='Fit',margin=8,gray=True,annotations=True)
    with fitz.open(stream=data,filetype='pdf') as d:
        im=p.print_sheet(d,[0,1],**settings,dpi=150);assert im.width>im.height;assert im.getextrema()[0]==im.getextrema()[1]==im.getextrema()[2];assert im.getextrema()[0][0]<200
    out=tmp_path/'print.pdf';p.print_pdf(data,[0,1,2,3,4],settings,out)
    with fitz.open(out) as d:assert len(d)==3;assert d[0].rect.width>d[0].rect.height;assert d[0].get_pixmap().samples!=d[2].get_pixmap().samples

def test_annotations_toggle():
    with fitz.open() as d:
        page=d.new_page();page.insert_text((40,60),'Original');a=page.add_rect_annot(fitz.Rect(50,100,300,250));a.set_colors(fill=(1,0,0));a.update()
        x=p.print_sheet(d,[0],annotations=True);y=p.print_sheet(d,[0],annotations=False);assert x.tobytes()!=y.tobytes()

def test_gemini_image_payload(monkeypatch):
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self):return b'{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"OK"}]}}]}'
    class Opener:
        def open(self,req,timeout):
            assert req.get_header('X-goog-api-key')=='test-key';assert 'test-key' not in req.full_url
            d=json.loads(req.data);raw=base64.b64decode(d['contents'][0]['parts'][1]['inline_data']['data']);assert Image.open(io.BytesIO(raw)).size==(10,20)
            return Response()
    monkeypatch.setattr(p.urllib.request,'build_opener',lambda *x:Opener())
    assert p.gemini_vision('test-key','gemini-test',Image.new('RGB',(10,20)))=='OK'

def test_ocr_quality():
    if not p.e.ocr_exe():pytest.skip('Tesseract unavailable')
    result=p.recognize(sample(),[1],'Offline quality',150,'eng');assert result[0]['page']==2;assert 'PAGE 2' in result[0]['text'];assert len(result[0]['alternatives'])==1

def test_speech_invalid():
    with pytest.raises(ValueError):p.synthesize('','unused.wav')

def test_crop_replace_flatten(tmp_path):
    with fitz.open(stream=sample(),filetype='pdf') as d:
        before=d[0].rect.width;p.crop_page(d,0,5);assert d[0].rect.width<before
        new=tmp_path/'new.pdf'
        with fitz.open() as src:src.new_page().insert_text((50,70),'REPLACEMENT');src.save(new)
        p.replace_page(d,1,new,0);assert len(d)==5;assert 'REPLACEMENT' in d[1].get_text()
        page=d[1];a=page.add_rect_annot(fitz.Rect(50,100,200,200));a.update();d.bake(annots=True,widgets=True);assert not list(d[1].annots() or [])

def test_scan_clean(tmp_path):
    path=tmp_path/'clean.pdf';p.cleaned_pdf(sample(),[2],path,dpi=150)
    with fitz.open(path) as d:assert len(d)==1;assert d[0].get_images()

def test_thai_quality_smoke():
    if not p.e.ocr_exe():pytest.skip('Tesseract unavailable')
    exe,extra=p.tess_args()
    if 'tha' not in p.run_process(exe+extra+['--list-langs']).splitlines():pytest.skip('Thai traineddata unavailable')
    with fitz.open() as d:
        page=d.new_page();p.e.text_box(page,fitz.Rect(40,40,500,130),'ทดสอบภาษาไทย',size=30);data=d.tobytes()
    result=p.recognize(data,[0],'Offline quality',300,'tha+eng');assert 'ทดสอบภาษา' in result[0]['text']
