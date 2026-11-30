"""Responsive, canvas-only gesture previews; PDF mutations happen on release."""
import math
from types import SimpleNamespace
import tkinter as tk
import fitz
from PIL import Image, ImageTk
import engine as e

CURSORS={'select':('arrow',),'pen':('pencil','crosshair'),'highlight':('dotbox','crosshair'),'underline':('xterm','crosshair'),'strike':('xterm','crosshair'),'note':('crosshair',),'text':('xterm',),'rect':('crosshair',),'ellipse':('crosshair',),'arrow':('crosshair',),'redact':('crosshair',),'erase':('dotbox','crosshair'),'signature':('crosshair',)}
TOOLS_HINT={'select':('คลิกเลือก • ลากย้าย • ดับเบิลคลิกแก้โน้ต','Click to select • drag to move • double-click to edit note'),'pen':('ลากเขียนอิสระ • Esc ยกเลิก','Freehand drag • Esc cancels'),'highlight':('ลากครอบข้อความ • ดูพรีวิวก่อนปล่อย','Drag across text • live preview'),'rect':('ลากวางกรอบ • Shift = จัตุรัส','Drag a rectangle • Shift = square'),'ellipse':('ลากวาดวงรี • Shift = วงกลม','Drag an ellipse • Shift = circle'),'arrow':('ลากจากต้นไปปลาย • Shift = มุม 45°','Drag tail to tip • Shift snaps to 45°')}

def endpoint(tool, start, end, shift=False, bounds=None):
    """Screen-space constraints, before derotation to PDF coordinates."""
    x,y=start; X,Y=end
    if bounds:
        l,t,r,b=bounds; X=max(l,min(r,X));Y=max(t,min(b,Y))
    dx,dy=X-x,Y-y
    if shift and tool in ('rect','ellipse'):
        size=max(abs(dx),abs(dy));sx=1 if dx>=0 else -1;sy=1 if dy>=0 else -1
        if bounds:size=min(size,(r-x if sx>0 else x-l),(b-y if sy>0 else y-t))
        X,Y=x+sx*size,y+sy*size
    elif shift and tool=='arrow' and (dx or dy):
        ang=round(math.atan2(dy,dx)/(math.pi/4))*math.pi/4;dx,dy=math.cos(ang)*math.hypot(dx,dy),math.sin(ang)*math.hypot(dx,dy);f=1
        if bounds:
            if abs(dx)>1e-9:f=min(f,(r-x)/dx if dx>0 else (l-x)/dx)
            if abs(dy)>1e-9:f=min(f,(b-y)/dy if dy>0 else (t-y)/dy)
        X,Y=x+dx*max(0,f),y+dy*max(0,f)
    return X,Y

class PrecisionTools:
    def editor(self):
        super().editor()
        if not getattr(self,'canvas',None) or not self.canvas.winfo_exists():return
        c=self.canvas;c.bind('<Motion>',self._tool_motion,add='+');c.bind('<Leave>',lambda ev:c.delete('tool_tip'),add='+');c.bind('<Escape>',self._cancel_gesture);c.bind('<FocusOut>',lambda ev:self._cancel_gesture() if getattr(self,'trace',None) else None,add='+')
        c.bind('<KeyPress>',self._tool_key,add='+')
        self._set_tool_cursor()
    def annotation_double_click(self,ev):
        if self.tool!='select':self.start(ev);return 'break'
        return super().annotation_double_click(ev)
    def _tool_key(self,ev):
        if ev.state & (4|8|0x20000):return
        key=ev.keysym.lower();tool={'v':'select','p':'pen','h':'highlight','r':'rect','e':'ellipse','a':'arrow','t':'text','n':'note','u':'underline','s':'strike','d':'erase'}.get(key)
        if tool:self.ribbon_switch('annotate');self.select_tool(tool);return 'break'
    def select_tool(self,t):
        self._cancel_gesture();super().select_tool(t);self._set_tool_cursor()
        if t in TOOLS_HINT:self.status.set(self.tr(*TOOLS_HINT[t]))
    def _cursor(self,*names):
        if not getattr(self,'canvas',None) or not self.canvas.winfo_exists():return
        for name in (*names,'arrow'):
            try:self.canvas.configure(cursor=name);return
            except tk.TclError:pass
    def _set_tool_cursor(self):self._cursor(*CURSORS.get(self.tool,('crosshair',)))
    def _cancel_gesture(self,ev=None):
        self.trace=[];self.drag_xref=None;self._resize_handle=None;self._drag_preview=None;self._gesture_preview=None
        if getattr(self,'canvas',None) and self.canvas.winfo_exists():
            self.canvas.delete('gesture');self.canvas.delete('tool_tip')
        if ev is not None:self.clear_annotation_selection();return 'break'
    def _tool_motion(self,ev):
        c=self.canvas;c.delete('tool_tip');xy=self.pos(ev)
        if not any(x<=xy[0]<=x+w and y<=xy[1]<=y+h for _,x,y,w,h in self._layout):self._cursor('arrow');return
        self._set_tool_cursor()
        if self.tool=='pen':
            r=max(2,self.width.get()*self.zoom/2);x,y=xy;c.create_oval(x-r,y-r,x+r,y+r,outline=self.ink,width=1,tags='tool_tip')
        if self.tool=='select':
            sel=self.selected_annotation()
            if sel and any(t[0]==sel[0] for t in self._layout):
                p=self.doc[sel[0]];a=p.load_annot(sel[1]);
                for name,(x,y) in self.annotation_handles(sel[0],a).items():
                    if abs(xy[0]-x)<=9 and abs(xy[1]-y)<=9:self._cursor('size_nw_se' if name in ('nw','se') else 'size_ne_sw', 'sizing','crosshair');return
                x,y,X,Y=self.annotation_canvas_rect(sel[0],a.rect)
                if x<=xy[0]<=X and y<=xy[1]<=Y:self._cursor('fleur','hand2')
    def start(self,ev):
        self.canvas.focus_set();self.canvas.delete('tool_tip');self._drag_preview=None;self._gesture_preview=None;super().start(ev)
        if self.tool=='select' and getattr(self,'drag_xref',None):
            try:
                p=self.doc[self.page];a=p.load_annot(self.drag_xref);pix=a.get_pixmap(matrix=fitz.Matrix(self.zoom,self.zoom),alpha=True)
                if pix.width*pix.height<4_000_000:self._drag_preview=Image.frombytes('RGBA',(pix.width,pix.height),pix.samples)
            except (ValueError,RuntimeError):pass
    def _adjust(self,ev):
        if not getattr(self,'trace',None):return ev
        _,x,y,w,h=next(t for t in self._layout if t[0]==self.page)
        X,Y=endpoint(self.tool,self.trace[0],self.pos(ev),bool(ev.state&1),(x,y,x+w,y+h))
        if self.tool=='select':return ev # existing move/resize handles their own clipping
        return SimpleNamespace(x=X-self.canvas.canvasx(0),y=Y-self.canvas.canvasy(0),state=ev.state)
    def drag(self,ev):
        if not getattr(self,'trace',None):return
        c=self.canvas;c.delete('tool_tip');ev=self._adjust(ev);t=self.tool
        if t=='select':
            super().drag(ev)
            if self._drag_preview is not None and self.drag_xref:
                a,b=map(self.pdfpoint,(self.trace[0],self.trace[-1]));r=self.target_annotation_rect(a,b);x,y,X,Y=self.annotation_canvas_rect(self.page,r);w,h=max(1,round(X-x)),max(1,round(Y-y))
                if w*h<4_000_000:
                    self._gesture_preview=ImageTk.PhotoImage(self._drag_preview.resize((w,h),Image.Resampling.BILINEAR));c.create_image(x,y,image=self._gesture_preview,anchor='nw',tags='gesture');c.create_rectangle(x,y,X,Y,outline='#7C3AED',width=2,dash=(4,2),tags='gesture')
            return
        self.trace.append(self.pos(ev));c.delete('gesture');x,y=self.trace[0];X,Y=self.trace[-1];width=max(1,self.width.get()*self.zoom);ink=self.ink
        if t=='pen':c.create_line(*[v for pt in self.trace for v in pt],fill=ink,width=width,capstyle='round',joinstyle='round',tags='gesture')
        elif t=='arrow':c.create_line(x,y,X,Y,fill=ink,width=width,arrow='last',arrowshape=(max(7,width*4),max(9,width*5),max(4,width*2)),tags='gesture')
        elif t in ('rect','ellipse'):(c.create_rectangle if t=='rect' else c.create_oval)(x,y,X,Y,outline=ink,width=width,tags='gesture')
        elif t in ('highlight','underline','strike'):
            p=self.doc[self.page];r=fitz.Rect(self.pdfpoint((x,y)),self.pdfpoint((X,Y)));r.normalize()
            if r.is_empty:return
            for q in e.markup_quads(p,r):
                # Quad coordinates are in unrotated PDF space; preserve visible rotation.
                _,ox,oy,_,_=next(z for z in self._layout if z[0]==self.page)
                def pos(pt):
                    v=pt*p.rotation_matrix;return (ox+v.x*self.zoom,oy+v.y*self.zoom)
                tl,tr,bl,br=map(pos,(q.ul,q.ur,q.ll,q.lr))
                if t=='highlight':
                    opacity=self.opacity.get();pattern='gray12' if opacity<.25 else 'gray25' if opacity<.5 else 'gray50' if opacity<.8 else 'gray75'
                    c.create_polygon(*tl,*tr,*br,*bl,fill=ink,stipple=pattern,outline='',tags='gesture')
                else:
                    a,b=(bl,br) if t=='underline' else (((tl[0]+bl[0])/2,(tl[1]+bl[1])/2),((tr[0]+br[0])/2,(tr[1]+br[1])/2))
                    c.create_line(*a,*b,fill=ink,width=max(1,self.zoom),tags='gesture')
        elif t=='redact':c.create_rectangle(x,y,X,Y,fill='black',outline='#EF4444',stipple='gray75',tags='gesture')
        else:c.create_rectangle(x,y,X,Y,outline='#7C3AED',width=2,dash=(4,2),tags='gesture')
        c.tag_raise('gesture')
    def end(self,ev):
        if not getattr(self,'trace',None):return
        ev=self._adjust(ev)
        try:super().end(ev)
        finally:self._drag_preview=None;self._gesture_preview=None;self.canvas.delete('tool_tip')
