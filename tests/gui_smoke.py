import os,sys,tempfile,types,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import Studio
import fitz, engine as e

import tkinter as tk
from tkinter import messagebox as mb
with tempfile.TemporaryDirectory() as t:
 os.environ['LOCALAPPDATA']=str(Path(t)/'profile')
 p=Path(t)/'demo.pdf'
 with fitz.open() as d:
  for i in range(1,7):
   page=d.new_page();page.insert_text((45,55),f'Document page {i}',fontsize=24);e.text_box(page,fitz.Rect(45,80,540,230),'บันทึกข้อความ\nเรื่อง การพัฒนาระบบจัดการเอกสาร\nโปรดพิจารณารายละเอียดและมอบหมายผู้รับผิดชอบ',size=17);page.insert_text((45,275),'Review the document before signing.',fontsize=15)
  d.save(p)
 app=Studio();app.geometry('1450x900+0+0');app.update();app.toggle_favorite('merge');app.toggle_favorite('ocr');app.update();assert 'merge' in app.favorites
 app.open(str(p));app.update();app.ribbon_switch('pages');app.update();app.ribbon_switch('read');app.update();app.ribbon_switch('annotate');app.update();app.goto(0);app.update()
 # Simulate selection in viewer and floating toolbar.
 _,x,y,w,h=app._layout[0];a=(int(x+42*app.zoom-app.canvas.canvasx(0)),int(y+29*app.zoom-app.canvas.canvasy(0)));b=(int(x+290*app.zoom-app.canvas.canvasx(0)),int(y+65*app.zoom-app.canvas.canvasy(0)))
 app.canvas.event_generate('<ButtonPress-1>',x=a[0],y=a[1]);app.canvas.event_generate('<B1-Motion>',x=b[0],y=b[1]);app.canvas.event_generate('<ButtonRelease-1>',x=b[0],y=b[1]);app.update();assert app._floating is not None
 app._floating.winfo_children()[0].invoke();app.update();assert list(app.doc[0].annots())
 app.organize();app.update();w=app.grab_current();assert w is not None
 def walk(node):
  for child in node.winfo_children():yield child;yield from walk(child)
 # Locate thumbnails by labels which carry an image and click-bound events.
 labs=[c for c in walk(w) if isinstance(c,tk.Label) and c.cget('image') and c.bind('<ButtonPress-1>')];assert len(labs)==6,len(labs)
 a,b=labs[0],labs[2];a.event_generate('<ButtonPress-1>',x=5,y=5,rootx=a.winfo_rootx()+5,rooty=a.winfo_rooty()+5);a.event_generate('<ButtonRelease-1>',x=5,y=5,rootx=b.winfo_rootx()+5,rooty=b.winfo_rooty()+5);app.update();assert 'Document page 1' in app.doc[2].get_text();w.destroy();app.update()
 app.recovery_enabled=True;app.recovery_tick();assert app.recovery_path().exists();app.dirty=False;app.recover();app.update();assert 'Document page 1' in app.doc[2].get_text();app.dirty=False;app.quit_app()
 print('GUI PASS: favorites, ribbon, floating annotation, thumbnail drag, recovery')
