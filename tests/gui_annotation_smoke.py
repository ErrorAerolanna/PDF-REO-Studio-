import os,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz,engine as e
from app import Studio
from tkinter import messagebox as mb
def fail(*args,**kwargs):raise RuntimeError(str(args))
mb.showerror=fail

def flush(a):
    a.update();time.sleep(.08);a.update()

def point(a,xy):
    return round(xy[0]-a.canvas.canvasx(0)),round(xy[1]-a.canvas.canvasy(0))

def drag(a,src,dst):
    a.canvas.event_generate('<ButtonPress-1>',x=src[0],y=src[1]);a.canvas.event_generate('<B1-Motion>',x=dst[0],y=dst[1]);a.canvas.event_generate('<ButtonRelease-1>',x=dst[0],y=dst[1]);flush(a)

def click(a,xy):
    a.canvas.event_generate('<ButtonPress-1>',x=xy[0],y=xy[1]);a.canvas.event_generate('<ButtonRelease-1>',x=xy[0],y=xy[1]);flush(a)

with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td;f=Path(td)/'input.pdf'
    with fitz.open() as d:
        p=d.new_page(width=500,height=600);p.insert_text((45,40),'Test notes and shapes');p.set_rotation(90)
        x=e.overlay(p,fitz.Rect(70,80,230,180),'โน้ตเดิม','note');p=d[0]
        e.annotate(p,'arrow',fitz.Rect(70,320,140,400),points=[fitz.Point(70,320),fitz.Point(140,400)],hexcode='#FF0000');d.save(f)
    a=Studio();a.geometry('1400x900');flush(a);a.open(str(f));flush(a);a.select_tool('select');a.fit_width();flush(a)
    p=a.doc[0];arrow=next(k for k in p.annots() if k.type[1]=='Line');ax=arrow.xref;old=fitz.Rect(arrow.rect);del arrow,p
    def center(xref):
        p=a.doc[0];r=a.annotation_canvas_rect(0,p.load_annot(xref).rect);return point(a,((r[0]+r[2])/2,(r[1]+r[3])/2))
    src=center(ax);drag(a,src,(src[0]+25,src[1]+20));p=a.doc[0];assert p.load_annot(ax).rect!=old;assert a.selected_annotation()==(0,ax);del p
    time.sleep(.55);click(a,center(x));assert a.selected_annotation()==(0,x);assert len(a.canvas.find_withtag('annotation_selection'))==5
    p=a.doc[0];old=fitz.Rect(p.load_annot(x).rect);corner=point(a,a.annotation_handles(0,p.load_annot(x))['se']);del p;time.sleep(.55);drag(a,corner,(corner[0]+45,corner[1]+35));p=a.doc[0];new=p.load_annot(x).rect;assert new.get_area()>old.get_area();del p
    a.ask_text=lambda title,initial='':'แก้ไขใหม่\nทดสอบ';a.edit_selected_note();flush(a);p=a.doc[0];assert p.load_annot(x).info['content']=='แก้ไขใหม่\nทดสอบ';del p
    a.restore(False);flush(a);p=a.doc[0];assert p.load_annot(x).info['content']=='โน้ตเดิม';del p;a.restore(True);flush(a);p=a.doc[0];assert p.load_annot(x).info['content']=='แก้ไขใหม่\nทดสอบ';a.set_annotation_selection(0,x);del p;flush(a)
    if os.getenv('REO_SCREENSHOTS'):
        from PIL import ImageGrab
        ImageGrab.grab().save(Path(os.environ['REO_SCREENSHOTS'])/'REO_v041_annotation.png')
    e.save_verified(a.doc,Path(td)/'edited.pdf');a.dirty=False;a.quit_app()
    with fitz.open(Path(td)/'edited.pdf') as d:
        p=d[0];assert p.load_annot(x).info['content']=='แก้ไขใหม่\nทดสอบ';assert p.load_annot(ax).rect!=old
print('GUI PASS: select, drag arrow, resize rotated note, edit, undo/redo, save')
