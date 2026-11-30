import os,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
from app import Studio
import engine as e
from tkinter import messagebox as mb
mb.showerror=lambda *a,**k: (_ for _ in ()).throw(RuntimeError(str(a)))
with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td;f=Path(td)/'sample.pdf'
    with fitz.open() as d:
        p=d.new_page(width=500,height=600);p.insert_text((55,75),'Sample text for highlight',fontsize=16);d.save(f)
    a=Studio();a.geometry('1400x900');a.update();a.open(str(f));a.update();a.fit_width();a.update();c=a.canvas
    def coords(x,y):
        _,ox,oy,_,_=a._layout[0];return int(ox+x*a.zoom-c.canvasx(0)),int(oy+y*a.zoom-c.canvasy(0))
    def gesture(tool,start,end,expected,state=0,commit=True):
        a.select_tool(tool);a.update();x,y=coords(*start);X,Y=coords(*end);before=len(list(a.doc[0].annots() or []));c.event_generate('<ButtonPress-1>',x=x,y=y,state=state);c.event_generate('<B1-Motion>',x=X,y=Y,state=state|256);a.update();items=c.find_withtag('gesture');assert items,(tool,'no preview');assert c.type(items[-1])==expected,(tool,c.type(items[-1]));assert len(list(a.doc[0].annots() or []))==before
        if commit:c.event_generate('<ButtonRelease-1>',x=X,y=Y,state=state);a.update();assert len(list(a.doc[0].annots() or []))==before+1
        else:a._cancel_gesture();c.event_generate('<ButtonRelease-1>',x=X,y=Y,state=state);a.update();assert len(list(a.doc[0].annots() or []))==before
        assert not c.find_withtag('gesture')
    gesture('arrow',(80,110),(145,140),'line');gesture('ellipse',(80,170),(125,200),'oval',1);gesture('rect',(150,110),(190,145),'rectangle');gesture('pen',(80,230),(160,250),'line');gesture('highlight',(50,57),(250,83),'polygon');gesture('underline',(50,57),(250,83),'line');gesture('rect',(80,270),(180,300),'rectangle',commit=False)
    expected=e.fingerprint(a.doc);e.save_verified(a.doc,Path(td)/'saved.pdf');a.dirty=False;a.quit_app()
    with fitz.open(Path(td)/'saved.pdf') as d:assert e.fingerprint(d)==expected
print('GUI PASS: live arrow/ellipse/rect/pen/highlight/underline, Shift, cancellation, save')
