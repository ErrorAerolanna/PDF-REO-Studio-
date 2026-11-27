import os,tempfile,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from tkinter import messagebox as mb
from app import Studio
import studio_upgrade as u
import fitz
with tempfile.TemporaryDirectory() as t:
 os.environ['LOCALAPPDATA']=t
 pref=Path(t)/'PDF REO Studio';pref.mkdir();(pref/'settings.json').write_text(json.dumps({'model':'old-model','language':'th'}))
 a=Studio();a.update();assert a.model==u.DEFAULT_MODEL and not a.ai_enabled
 def walk(w):
  for c in w.winfo_children():yield c;yield from walk(c)
 def btn(w,text):return next(c for c in walk(w) if isinstance(c,tk.Button) and c.cget('text')==text)
 a.ai_setup();a.update();w=next(x for x in a.winfo_children() if isinstance(x,tk.Toplevel));entry=next(x for x in walk(w) if isinstance(x,tk.Entry));entry.insert(0,'fake-secret');check=next(x for x in walk(w) if isinstance(x,tk.Checkbutton) and 'Cloud AI' in x.cget('text'));check.invoke();btn(w,'บันทึก / Apply').invoke();a.update();assert a.ai_enabled and a.ai_key=='fake-secret';assert 'fake-secret' not in (pref/'settings.json').read_text()
 d=fitz.open();d.new_page().insert_text((50,60),'Public test document');p=Path(t)/'public.pdf';d.save(p);d.close();a.open(str(p));a.update();a.ai_office();a.update();w=next(x for x in a.winfo_children() if isinstance(x,tk.Toplevel));mb.askyesno=lambda *args,**kwargs:False
 called=[];a.job=lambda *args:called.append(args);btn(w,'สรุป').invoke();assert not called
 mb.askyesno=lambda *args,**kwargs:True
 btn(w,'สรุป').invoke();assert len(called)==1
 w.destroy();a.dirty=False;a.quit_app()
 print('GUI PASS: migration, session key, consent denied/accepted; no live network')
