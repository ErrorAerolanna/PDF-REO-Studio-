import fitz
import pytest
from PIL import Image, ImageChops
import engine as e

@pytest.mark.parametrize('rotation',[0,90,180,270])
def test_note_revision_move_and_save(tmp_path,rotation):
    with fitz.open() as d:
        p=d.new_page();p.set_rotation(rotation)
        x=e.overlay(p,fitz.Rect(70,100,260,180),'โน้ตเดิม','note')
        p=d[0];old=p.get_pixmap().samples
        e.revise_annotation(p,x,fitz.Rect(90,110,380,240),'ข้อความใหม่\nตรวจสอบเอกสาร')
        p=d[0];assert p.get_pixmap().samples!=old
        assert len(list(p.annots()))==1
        e.move_annotation(p,x,10,15);p=d[0];a=p.load_annot(x)
        assert list(a.rect)==pytest.approx([100,125,390,255]);assert 'ข้อความใหม่' in a.info['content']
        expected=e.fingerprint(d);e.save_verified(d,tmp_path/'note.pdf')
    with fitz.open(tmp_path/'note.pdf') as d:
        assert e.fingerprint(d)==expected
        p=d[0];a=p.load_annot(x);assert a.info['content']=='ข้อความใหม่\nตรวจสอบเอกสาร'

@pytest.mark.parametrize('tool',['arrow','pen','rect','ellipse','highlight','underline','strike'])
def test_annotation_move_geometry_and_appearance(tool):
    with fitz.open() as d:
        p=d.new_page(width=400,height=400)
        e.annotate(p,tool,fitz.Rect(50,50,150,80),'#7C3AED',.5,2,points=[fitz.Point(50,50),fitz.Point(100,70),fitz.Point(150,80)])
        p=d[0];a=next(p.annots());x=a.xref;old=fitz.Rect(a.rect)
        def bbox():
            pm=d[0].get_pixmap();im=Image.frombytes('RGB',(pm.width,pm.height),pm.samples)
            return ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox()
        before=bbox();assert before
        e.move_annotation(p,x,40,50);p=d[0];a=p.load_annot(x)
        assert list(a.rect)==pytest.approx(list(old+(40,50,40,50)),abs=.002)
        assert bbox()==pytest.approx([before[0]+40,before[1]+50,before[2]+40,before[3]+50],abs=2)
