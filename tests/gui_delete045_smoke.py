"""Regression: delete actual list item, undo, redo, save; no cloud or private documents."""
import os,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz,engine as e
from app import Studio
from tkinter import messagebox as mb
mb.showerror=lambda *a,**k: (_ for _ in ()).throw(RuntimeError(str(a)))
with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td;path=Path(td)/'sample.pdf'
    with fitz.open() as d:
        p=d.new_page();p.insert_text((40,50),'Original');d.new_page();d.save(path)
    a=Studio();a.geometry('1280x800');a.update();a.open(str(path));a.update();a.goto(0)
    a.edit(lambda:e.annotate(a.doc[0],'arrow',fitz.Rect(30,90,300,130),'#334455',.5,2,points=[fitz.Point(30,90),fitz.Point(300,130)]));a.edit(lambda:e.overlay(a.doc[0],fitz.Rect(50,150,300,220),'ร่างข้อความเกษียน','text'));a.update()
    x=next(v.xref for v in a.doc[0].annots() if v.info.get('subject')=='REO:text')
    a.notes.selection_clear(0,'end');a.notes.selection_set(a.annots.index(x));a.select_note_from_list();a.delete_note();a.update()
    assert len(list(a.doc[0].annots()))==1 and 'Original' in a.doc[0].get_text();assert not a.notes.curselection()
    a.restore(False);a.update();assert len(list(a.doc[0].annots()))==2
    a.restore(True);a.update();assert len(list(a.doc[0].annots()))==1
    e.save_verified(a.doc,Path(td)/'saved.pdf');a.dirty=False;a.quit_app()
print('GUI PASS: list deletion, undo, redo and verified save')
