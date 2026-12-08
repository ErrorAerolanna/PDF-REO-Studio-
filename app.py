"""PDF REO Studio — desktop beta, optional Gemini Cloud AI."""
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb, simpledialog as sd, colorchooser
from pathlib import Path
import os, sys, threading, tempfile, traceback
import fitz
from PIL import Image, ImageTk, ImageOps
import engine as e
APP='PDF REO Studio'; VERSION='0.5.0'; PDF=[('PDF','*.pdf')]; IMG=[('Images','*.png *.jpg *.jpeg *.webp *.bmp')]
PALETTE=['#FDE047','#FB923C','#F472B6','#C084FC','#60A5FA','#4ADE80','#22D3EE','#F87171','#A78BFA','#FFFFFF','#111111','#2563EB','#16A34A','#DC2626','#F59E0B','#64748B']
TOOLS=[('select','เลือก'),('highlight','ไฮไลต์'),('pen','ปากกา'),('note','โน้ต'),('underline','ขีดใต้'),('strike','ขีดฆ่า'),('text','ข้อความ'),('rect','สี่เหลี่ยม'),('ellipse','วงกลม'),('arrow','ลูกศร'),('redact','ปกปิด'),('erase','ลบ Annotation')]
class BaseStudio(tk.Tk):
    def __init__(self):
        super().__init__(); self.title(f'{APP}  |  Government Edition  ·  BETA'); self.geometry('1440x900'); self.minsize(1030,650)
        self.pref=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'PDF REO Studio'; self.pref.mkdir(parents=True,exist_ok=True)
        self.dark=True
        try: self.dark=(self.pref/'theme.txt').read_text().strip()!='light'
        except OSError: pass
        self.doc=None; self.source=None; self.page=0; self.zoom=1.; self.tool='select'; self.ink='#FDE047'; self.opacity=tk.DoubleVar(value=.45); self.width=tk.DoubleVar(value=2); self.undo=[]; self.redo=[]; self.dirty=False; self.view='home'; self.busy=False; self.audio_path=None
        self.protocol('WM_DELETE_WINDOW',self.quit_app); self.bind('<Control-o>',lambda x:self.open()); self.bind('<Control-s>',lambda x:self.save_as()); self.bind('<Control-z>',lambda x:self.restore(False)); self.bind('<Control-y>',lambda x:self.restore(True))
        try: self.iconphoto(True,ImageTk.PhotoImage(Image.open(e.ROOT/'assets/desktop.png')))
        except Exception: pass
        self.build()
    def theme(self):
        self.dark=not self.dark; (self.pref/'theme.txt').write_text('dark' if self.dark else 'light'); self.build()
    def build(self):
        for c in self.winfo_children(): c.destroy()
        self.bg,self.panel,self.fg,self.muted,self.edge,self.hover=('#181622','#211D30','#F4F1FC','#B6AEC7','#3A324D','#332A48') if self.dark else ('#F6F4FB','#FFFFFF','#262039','#635B73','#E3DDEF','#EDE6FC')
        self.accent='#7C3AED'; self.configure(bg=self.bg); self.option_add('*Font',f'{{{getattr(self,"family","Segoe UI")}}} 11'); self.option_add('*tearOff',False)
        style=ttk.Style(self); style.theme_use('clam'); style.configure('TCombobox',fieldbackground=self.panel,background=self.panel,foreground=self.fg); style.configure('TProgressbar',background=self.accent,troughcolor=self.edge)
        side=self.frame(self,self.panel); side.pack(side='left',fill='y'); side.configure(width=224); side.pack_propagate(False)
        icon=Image.open(e.ROOT/'assets'/('app_dark.png' if self.dark else 'app.png')); icon.thumbnail((53,53)); self.brand=ImageTk.PhotoImage(icon)
        head=self.frame(side); head.pack(fill='x',padx=15,pady=(22,12)); tk.Label(head,image=self.brand,bg=self.panel).pack(side='left'); self.label(head,'PDF REO\nStudio',size=17,bold=True).pack(side='left',padx=8)
        self.label(side,'GOVERNMENT EDITION',size=9,fg=self.muted).pack(anchor='w',padx=18,pady=(0,20))
        for title,cmd in [('⌂   หน้าหลัก',self.home),('▤   เปิด / แก้ไข PDF',self.open),('＋   รวม PDF',self.merge),('✂   แยก PDF',self.split),('▧   จัดเรียงหน้า',self.organize),('⇄   แปลงไฟล์',self.convert),('✎   ตราประทับ / ลายเซ็น',self.stamps),('▣   ความปลอดภัย',self.security),('◎   OCR ภาษาไทย',self.ocr),('♫   อ่านออกเสียง',self.reader)]: self.button(side,title,cmd,anchor='w').pack(fill='x',padx=12,pady=3)
        self.button(side,'◐   สลับ Dark / Light',self.theme,anchor='w').pack(side='bottom',fill='x',padx=12,pady=12)
        self.label(side,'PDF OFFLINE • AI OPTIONAL  /  v'+VERSION,size=9,fg=self.muted).pack(side='bottom',pady=8)
        self.main=self.frame(self,self.bg); self.main.pack(side='left',fill='both',expand=True)
        self.status=tk.StringVar(value='พร้อมใช้งาน • PDF ในเครื่อง / AI ออนไลน์เมื่อยืนยัน'); self.label(self.main,textvariable=self.status,fg=self.muted,size=10).pack(side='bottom',fill='x',padx=20,pady=7)
        self.body=self.frame(self.main,self.bg); self.body.pack(fill='both',expand=True)
        if self.doc and self.view=='editor': self.editor()
        else: self.home()
    def frame(self,p,bg=None): return tk.Frame(p,bg=bg or self.panel,bd=0)
    def label(self,p,text='',size=11,bold=False,fg=None,**kw): return tk.Label(p,text=text,bg=p.cget('bg'),fg=fg or self.fg,font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)
    def button(self,p,text,cmd,primary=False,**kw):
        return tk.Button(p,text=text,command=cmd,bg=self.accent if primary else self.panel,fg='white' if primary else self.fg,activebackground=self.hover,activeforeground=self.fg,relief='flat',bd=0,highlightthickness=0,padx=10,pady=7,cursor='hand2',**kw)
    def clear(self):
        for c in self.body.winfo_children(): c.destroy()
    def home(self):
        self.view='home'; self.clear(); b=self.body
        self.label(b,'พื้นที่ทำงานเอกสารของคุณ',size=25,bold=True).pack(anchor='w',padx=30,pady=(30,4)); self.label(b,'จัดการ แก้ไข และอ่าน PDF — ในเครื่องเดียว',fg=self.muted,size=13).pack(anchor='w',padx=32)
        hero=self.frame(b,self.hover); hero.pack(fill='x',padx=30,pady=22); self.label(hero,'เริ่มต้นด้วยเอกสาร PDF',size=20,bold=True).pack(anchor='w',padx=25,pady=(22,4)); self.label(hero,'เปิดไฟล์เพื่อไฮไลต์ เขียนโน้ต หรือจัดการหน้ากระดาษ',fg=self.muted).pack(anchor='w',padx=25); self.button(hero,'เปิด PDF',self.open,True).pack(anchor='w',padx=25,pady=18)
        if self.doc: self.button(hero,'กลับไปยังเอกสารที่เปิดอยู่',self.editor).pack(anchor='w',padx=25,pady=(0,15))
        self.label(b,'เครื่องมือทั้งหมด',size=17,bold=True).pack(anchor='w',padx=30,pady=(0,9)); grid=self.frame(b,self.bg); grid.pack(fill='both',expand=True,padx=30,pady=(0,15))
        cards=[('＋','รวม PDF','รวมเอกสารตามลำดับ',self.merge),('✂','แยก PDF','ทุกหน้า หรือเลือกช่วง',self.split),('▧','จัดเรียงหน้า','หมุน / ลบ / ดึงหน้า',self.organize),('⇄','แปลงไฟล์','รูปภาพ ↔ PDF',self.convert),('✎','PDF Editor','ไฮไลต์ ปากกา โน้ต',self.open),('▣','ป้องกันเอกสาร','เข้ารหัส AES-256',self.security),('◎','Thai OCR','สร้าง PDF ค้นหาได้',self.ocr),('♫','Smart Reader','ภาษาไทย / WAV',self.reader),('✓','ตราประทับ','เลขหน้า / ลายเซ็น',self.stamps)]
        for i,(sym,title,desc,cmd) in enumerate(cards):
            f=self.frame(grid); f.grid(row=i//3,column=i%3,sticky='nsew',padx=5,pady=5); grid.columnconfigure(i%3,weight=1); grid.rowconfigure(i//3,weight=1)
            self.label(f,sym,size=20,fg='#A78BFA' if self.dark else self.accent).pack(anchor='w',padx=15,pady=(10,0)); self.button(f,title,cmd,anchor='w').pack(fill='x',padx=5); self.label(f,desc,fg=self.muted,size=10).pack(anchor='w',padx=15,pady=(0,10))
    def safe(self,fn):
        try: return fn()
        except Exception as ex: mb.showerror(APP,str(ex),parent=self)
    def choose(self): return fd.askopenfilename(filetypes=PDF,parent=self)
    def dest(self,suffix='.pdf',initial='REO_output'):
        return fd.asksaveasfilename(defaultextension=suffix,initialfile=initial+suffix,filetypes=[(suffix,suffix.replace('.','*.'))],parent=self)
    def job(self,fn,on_done=None):
        if self.busy: mb.showinfo(APP,'มีงานกำลังประมวลผล'); return
        self.busy=True; self.status.set('กำลังประมวลผล…'); q=__import__('queue').Queue()
        wait=tk.Toplevel(self);wait.title(APP);wait.configure(bg=self.bg);wait.transient(self);wait.protocol('WM_DELETE_WINDOW',lambda:None);self.label(wait,'กำลังประมวลผลเอกสารในเครื่อง…',14,True).pack(padx=32,pady=20);progress=ttk.Progressbar(wait,mode='indeterminate',length=280);progress.pack(padx=25,pady=(0,20));progress.start();wait.grab_set()
        def work():
            try: q.put((True,fn()))
            except Exception as ex: q.put((False,str(ex)))
        threading.Thread(target=work,daemon=True).start()
        def poll():
            if q.empty(): self.after(100,poll); return
            ok,data=q.get(); progress.stop();wait.destroy();self.busy=False; self.status.set('เสร็จเรียบร้อย' if ok else 'เกิดข้อผิดพลาด')
            if not ok: mb.showerror(APP,data); return
            if on_done: self.safe(lambda:on_done(data))
            else: mb.showinfo(APP,'บันทึกเรียบร้อย\n'+str(data))
        self.after(100,poll)
    def ordered_files(self,types):
        p=list(fd.askopenfilenames(filetypes=types,parent=self));
        if not p:return []
        w=tk.Toplevel(self); w.title('จัดลำดับไฟล์'); w.geometry('670x420'); w.configure(bg=self.bg); w.transient(self); w.grab_set(); result=[]
        l=tk.Listbox(w,bg=self.panel,fg=self.fg,selectbackground=self.accent); l.pack(fill='both',expand=True,padx=12,pady=12)
        def refresh(i=0):
            l.delete(0,'end'); [l.insert('end',x) for x in p]; l.selection_set(max(0,i))
        def move(d):
            if not l.curselection(): return
            i=l.curselection()[0]; j=i+d
            if 0<=j<len(p): p[i],p[j]=p[j],p[i]; refresh(j)
        refresh(); bar=self.frame(w,self.bg); bar.pack(fill='x'); self.button(bar,'ขึ้น',lambda:move(-1)).pack(side='left'); self.button(bar,'ลง',lambda:move(1)).pack(side='left'); self.button(bar,'ยืนยัน',lambda:(result.extend(p),w.destroy()),True).pack(side='right'); self.wait_window(w); return result
    def merge(self):
        p=self.ordered_files(PDF)
        if len(p)<2:return
        out=self.dest(initial='REO_merged');
        if out:self.job(lambda:e.merge(p,out))
    def split(self):
        p=self.choose();
        if not p:return
        s=sd.askstring(APP,'ช่วงหน้า เช่น 1-3,4,5-7\nเว้นว่าง = แยกทุกหน้า',parent=self)
        if s is None:return
        folder=fd.askdirectory(parent=self)
        if folder:self.job(lambda:e.split(p,s,folder))
    def convert(self):
        self.menu_dialog('แปลงไฟล์ / ลดขนาด',[('รูปภาพ → PDF',self.image_pdf),('PDF → PNG (150 dpi)',self.pdf_image),('Optimize PDF (ไม่ลดความละเอียดภาพ)',self.optimize)])
    def image_pdf(self):
        p=self.ordered_files(IMG)
        if p:
            out=self.dest(initial='REO_images');
            if out:self.job(lambda:e.images_to_pdf(p,out))
    def pdf_image(self):
        p=self.choose(); folder=fd.askdirectory(parent=self) if p else ''
        if folder:self.job(lambda:e.to_images(p,folder))
    def optimize(self):
        p=self.choose(); out=self.dest(initial='REO_optimized') if p else ''
        if out:self.job(lambda:e.optimize(p,out))
    def menu_dialog(self,title,choices):
        w=tk.Toplevel(self); w.title(title); w.configure(bg=self.bg); w.transient(self); self.label(w,title,18,True).pack(padx=30,pady=15)
        for text,fn in choices:self.button(w,text,lambda f=fn:(w.destroy(),f())).pack(fill='x',padx=20,pady=5)
    def security(self):self.menu_dialog('ความปลอดภัย',[('ตั้งรหัสผ่าน PDF',lambda:self.password_action(False)),('ปลดรหัสผ่าน (ทราบรหัสเดิม)',lambda:self.password_action(True)),('ลบ Metadata (ไม่ใช่การ sanitize ทั้งหมด)',self.metadata)])
    def password_action(self,unlock):
        p=self.choose(); pw=sd.askstring(APP,'รหัสผ่าน PDF',show='*',parent=self) if p else None
        if not pw:return
        out=self.dest(initial='REO_unlocked' if unlock else 'REO_protected');
        if out:self.job(lambda:(e.unlock if unlock else e.protect)(p,out,pw))
    def metadata(self):
        p=self.choose(); out=self.dest(initial='REO_metadata_removed') if p else ''
        if out:
            def run():
                with e.open_pdf(p) as d:d.set_metadata({}); d.del_xml_metadata(); return e.save(d,out)
            self.job(run)
    def allow_close(self):return not self.dirty or mb.askyesno(APP,'มีการแก้ไขที่ยังไม่ได้บันทึก ต้องการทิ้งการแก้ไขหรือไม่?',parent=self)
    def open(self,path=None):
        if self.busy:return
        if not self.allow_close():return
        p=path or self.choose()
        if not p:return
        def load():
            try:d=e.open_pdf(p)
            except ValueError as ex:
                if 'รหัสผ่าน' not in str(ex):raise
                pw=sd.askstring(APP,'รหัสผ่าน PDF',show='*',parent=self)
                if pw is None:return
                d=e.open_pdf(p,pw)
                if not mb.askyesno(APP,'ไฟล์มีรหัสผ่าน สำเนาที่บันทึกจาก Editor จะไม่เข้ารหัส ต้องการดำเนินการหรือไม่? (สามารถตั้งรหัสใหม่ได้ภายหลัง)'):d.close();return
            if self.doc:self.doc.close()
            self.doc=d;self.source=Path(p);self.page=0;self.zoom=1.;self.undo=[];self.redo=[];self.dirty=False;self.editor()
        self.safe(load)
    def editor(self):
        if not self.doc:return self.open()
        self.view='editor';self.clear(); b=self.body
        top=self.frame(b,self.bg);top.pack(fill='x',padx=12,pady=8);self.label(top,self.source.name if self.source else 'Document',14,True).pack(side='left'); self.button(top,'บันทึกสำเนา',self.save_as,True).pack(side='right'); self.button(top,'↶',lambda:self.restore(False)).pack(side='right');self.button(top,'↷',lambda:self.restore(True)).pack(side='right')
        bar=self.frame(b);bar.pack(fill='x',padx=12,pady=3);self.toolbuttons={}
        for name,title in TOOLS:
            btn=self.button(bar,title,lambda n=name:self.select_tool(n));btn.configure(padx=6,pady=5,font=('Segoe UI',9));btn.pack(side='left');self.toolbuttons[name]=btn
        self.select_tool(self.tool)
        colors=self.frame(b);colors.pack(fill='x',padx=12,pady=3)
        for c in PALETTE:tk.Button(colors,bg=c,activebackground=c,width=1,highlightthickness=0,bd=0,relief='flat',command=lambda x=c:self.set_color(x)).pack(side='left',padx=1,pady=4)
        self.button(colors,'+ สี',self.custom_color).pack(side='left');self.swatch=tk.Label(colors,bg=self.ink,width=2);self.swatch.pack(side='left');self.label(colors,'  ความทึบ',size=9).pack(side='left');tk.Scale(colors,from_=.1,to=1,resolution=.1,orient='horizontal',variable=self.opacity,length=85,bg=self.panel,fg=self.fg,highlightthickness=0).pack(side='left');self.label(colors,'  เส้น',size=9).pack(side='left');tk.Scale(colors,from_=1,to=12,orient='horizontal',variable=self.width,length=75,bg=self.panel,fg=self.fg,highlightthickness=0).pack(side='left')
        nav=self.frame(b,self.bg);nav.pack(fill='x',padx=12,pady=4)
        for text,fn in [('◀',lambda:self.goto(self.page-1)),('▶',lambda:self.goto(self.page+1)),('−',lambda:self.change_zoom(-.2)),('+',lambda:self.change_zoom(.2)),('ค้นหา',self.search),('ดึงข้อความ',self.extract),('จัดหน้า',self.organize),('อ่านเสียง',self.reader)]:self.button(nav,text,fn).pack(side='left',padx=2)
        self.pagelabel=self.label(nav,'',fg=self.muted);self.pagelabel.pack(side='right')
        content=self.frame(b,self.bg);content.pack(fill='both',expand=True,padx=12,pady=6)
        left=self.frame(content);left.pack(side='left',fill='y');self.label(left,'หน้า',bold=True).pack(pady=5);self.pages=tk.Listbox(left,width=9,bg=self.panel,fg=self.fg,selectbackground=self.accent,bd=0,exportselection=False);self.pages.pack(fill='both',expand=True,padx=6);self.pages.bind('<<ListboxSelect>>',lambda x:self.goto(self.pages.curselection()[0]) if self.pages.curselection() and self.pages.curselection()[0]!=self.page else None)
        right=self.frame(content);right.pack(side='right',fill='y');self.label(right,'Annotations',bold=True).pack(pady=5);self.notes=tk.Listbox(right,width=21,bg=self.panel,fg=self.fg,selectbackground=self.accent,bd=0,exportselection=False);self.notes.pack(fill='both',expand=True,padx=5);self.notes.bind('<Double-Button-1>',lambda x:self.show_note());self.button(right,'ลบรายการที่เลือก',self.delete_note).pack(fill='x')
        center=self.frame(content,self.bg);center.pack(side='left',fill='both',expand=True,padx=5);self.canvas=tk.Canvas(center,bg='#3B3548' if self.dark else '#DAD6E4',highlightthickness=0); ys=ttk.Scrollbar(center,command=self.canvas.yview); xs=ttk.Scrollbar(center,orient='horizontal',command=self.canvas.xview); self.canvas.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);ys.pack(side='right',fill='y');xs.pack(side='bottom',fill='x');self.canvas.pack(fill='both',expand=True);self.canvas.bind('<ButtonPress-1>',self.start);self.canvas.bind('<B1-Motion>',self.drag);self.canvas.bind('<ButtonRelease-1>',self.end);self.canvas.bind('<MouseWheel>',lambda ev:self.canvas.yview_scroll(-int(ev.delta/120)*3,'units'));self.render()
    def select_tool(self,t):
        self.tool=t
        for k,b in getattr(self,'toolbuttons',{}).items(): b.configure(bg=self.accent if k==t else self.panel,fg='white' if k==t else self.fg)
    def set_color(self,c):self.ink=c;self.swatch.configure(bg=c)
    def custom_color(self):
        _,c=colorchooser.askcolor(self.ink,parent=self)
        if c:self.set_color(c)
    def render(self):
        if not self.doc or self.view!='editor':return
        p=self.doc[self.page];pix=p.get_pixmap(matrix=fitz.Matrix(self.zoom,self.zoom),alpha=False);self.preview=ImageTk.PhotoImage(Image.frombytes('RGB',(pix.width,pix.height),pix.samples));self.canvas.delete('all');self.canvas.create_image(15,15,image=self.preview,anchor='nw');self.canvas.configure(scrollregion=(0,0,pix.width+30,pix.height+30)); self.pagelabel.configure(text=f'{self.page+1} / {len(self.doc)}  •  {self.zoom:.0%}'+('  *' if self.dirty else ''))
        if self.pages.size()!=len(self.doc):self.pages.delete(0,'end');[self.pages.insert('end',f'  {i+1}') for i in range(len(self.doc))]
        self.pages.selection_clear(0,'end');self.pages.selection_set(self.page);self.pages.see(self.page);self.notes.delete(0,'end');self.annots=[]
        for a in p.annots() or []:self.annots.append(a.xref);self.notes.insert('end',f'{a.type[1]}  {a.info.get("content","")[:20]}')
    def goto(self,i):
        if self.doc and 0<=i<len(self.doc) and i!=self.page:self.page=i;self.render();self.canvas.yview_moveto(0);self.canvas.xview_moveto(0)
    def change_zoom(self,d):self.zoom=max(.4,min(3,self.zoom+d));self.render()
    def pos(self,ev):return self.canvas.canvasx(ev.x),self.canvas.canvasy(ev.y)
    def pdfpoint(self,xy):
        p=self.doc[self.page];x=max(0,min(p.rect.width,(xy[0]-15)/self.zoom));y=max(0,min(p.rect.height,(xy[1]-15)/self.zoom));return fitz.Point(x,y)*p.derotation_matrix
    def start(self,ev):
        self.trace=[self.pos(ev)];self.canvas.delete('gesture')
    def drag(self,ev):
        if not getattr(self,'trace',None) or self.tool=='select':return
        self.trace.append(self.pos(ev)); self.canvas.delete('gesture');x,y=self.trace[0];xx,yy=self.trace[-1]
        if self.tool=='pen':self.canvas.create_line(*[v for xy in self.trace for v in xy],fill=self.ink,width=self.width.get()*self.zoom,tags='gesture')
        else:self.canvas.create_rectangle(x,y,xx,yy,outline=self.ink,width=2,dash=(4,2),tags='gesture')
    def checkpoint(self):
        # Bound history by snapshot count and total memory.
        snap=(self.doc.tobytes(garbage=0,deflate=True),self.page);self.undo.append(snap);self.redo=[]
        while len(self.undo)>12 or (len(self.undo)>1 and sum(len(s[0]) for s in self.undo)>100*1024*1024):self.undo.pop(0)
    def restore(self,redo):
        if not self.doc or self.busy or self.view!='editor':return
        src,dst=(self.redo,self.undo) if redo else (self.undo,self.redo)
        if not src:return
        dst.append((self.doc.tobytes(garbage=0,deflate=True),self.page));data,i=src.pop();self.doc.close();self.doc=fitz.open(stream=data,filetype='pdf');self.page=min(i,len(self.doc)-1);self.dirty=True;self.render()
    def edit(self,fn):
        previous_undo=list(self.undo);previous_redo=list(self.redo);was_dirty=self.dirty
        self.checkpoint()
        try:fn();self.dirty=True;self.render()
        except Exception as ex:
            data,i=self.undo[-1];self.undo=previous_undo;self.redo=previous_redo;self.doc.close();self.doc=fitz.open(stream=data,filetype='pdf');self.page=i;self.dirty=was_dirty;self.render();mb.showerror(APP,str(ex))
    def end(self,ev):
        if not getattr(self,'trace',None):return
        coords=self.trace+[self.pos(ev)];self.trace=[];self.canvas.delete('gesture');t=self.tool
        if t=='select':return
        pts=[self.pdfpoint(x) for x in coords];r=fitz.Rect(pts[0],pts[-1]);r.normalize()
        if t=='erase':
            p=self.doc[self.page]; a=next((a for a in p.annots() or [] if pts[-1] in a.rect),None)
            if a:self.edit(lambda:p.delete_annot(a))
            return
        if t not in ('note','pen','arrow') and (r.width<2 or r.height<2):return
        if t in ('pen','arrow') and abs(pts[0]-pts[-1])<1 and len(coords)<4:return
        txt=''
        if t in ('text','note'):
            txt=sd.askstring(APP,'ข้อความภาษาไทย / English',parent=self)
            if not txt:return
        if t=='redact' and not mb.askyesno(APP,'ลบข้อมูลในพื้นที่นี้อย่างถาวรจากสำเนา? โปรดตรวจสอบไฟล์ผลลัพธ์ก่อนเผยแพร่'):return
        self.edit(lambda:e.annotate(self.doc[self.page],t,r,self.ink,self.opacity.get(),self.width.get(),txt,pts))
    def show_note(self):
        if not self.notes.curselection():return
        a=self.doc[self.page].load_annot(self.annots[self.notes.curselection()[0]]);mb.showinfo(APP,a.info.get('content') or a.type[1])
    def delete_note(self):
        if not self.notes.curselection():return
        xref=self.annots[self.notes.curselection()[0]]
        def run():
            p=self.doc[self.page];p.delete_annot(p.load_annot(xref))
        self.edit(run)
    def save_as(self):
        if not self.doc or self.busy:return
        out=self.dest(initial=self.source.stem+'_edited')
        if out:
            def run():e.save(self.doc,out);self.dirty=False;self.status.set('บันทึกสำเนาแล้ว: '+out);mb.showinfo(APP,'บันทึกสำเนาเรียบร้อย');self.render()
            self.safe(run)
    def organize(self):
        if not self.doc:
            self.open()
            if not self.doc:return
        if self.view!='editor':self.editor()
        self.menu_dialog('จัดหน้ากระดาษ',[('หมุนหน้าปัจจุบัน 90°',lambda:self.edit(lambda:self.doc[self.page].set_rotation((self.doc[self.page].rotation+90)%360))),('ลบหน้าปัจจุบัน',self.delete_page),('จัดลำดับ / ดึงหน้า เช่น 3,1-2',self.reorder),('เพิ่มหน้าว่าง A4',lambda:self.edit(lambda:self.doc.new_page(pno=self.page+1))),('เลื่อนหน้าปัจจุบันขึ้น',lambda:self.move_page(-1)),('เลื่อนหน้าปัจจุบันลง',lambda:self.move_page(1))])
    def delete_page(self):
        if len(self.doc)<=1:return mb.showwarning(APP,'ต้องมีอย่างน้อยหนึ่งหน้า')
        def run():self.doc.delete_page(self.page);self.page=min(self.page,len(self.doc)-1)
        if mb.askyesno(APP,'ลบหน้าปัจจุบัน?'):self.edit(run)
    def move_page(self,delta):
        n=self.page+delta
        if 0<=n<len(self.doc):
            def run():
                order=list(range(len(self.doc)));order[self.page],order[n]=order[n],order[self.page];self.doc.select(order);self.page=n
            self.edit(run)
    def reorder(self):
        s=sd.askstring(APP,'ระบุหน้าตามลำดับใหม่ เช่น 3,1-2 (หน้าที่ไม่ระบุจะถูกลบจากสำเนา)',parent=self)
        if not s:return
        def run():
            pages=[i for g in e.ranges(s,len(self.doc)) for i in g];self.doc.select(pages);self.page=0
        self.edit(run)
    def stamps(self):
        if not self.doc:self.open()
        if not self.doc:return
        if self.view!='editor':self.editor()
        self.menu_dialog('เครื่องมือสำนักงาน',[('ตราประทับ / ลายน้ำข้อความ',self.stamp_text),('เลขหน้าทุกหน้า',self.number_pages),('แทรกภาพลายเซ็นหน้าปัจจุบัน',self.signature)])
    def stamp_text(self):
        txt=sd.askstring(APP,'ข้อความตราประทับ เช่น สำเนาถูกต้อง / ด่วนที่สุด',initialvalue='สำเนาถูกต้อง',parent=self)
        if not txt:return
        allpages=mb.askyesno(APP,'ใช้กับทุกหน้า? (ไม่ = หน้าปัจจุบัน)')
        def run():
            for i in range(len(self.doc)) if allpages else [self.page]:
                p=self.doc[i];r=p.rect; e.text_box(p,fitz.Rect(30,24,max(60,r.width-30),90)*p.derotation_matrix,txt,'#B91C1C',18)
        self.edit(run)
    def number_pages(self):
        def run():
            for i,p in enumerate(self.doc):
                r=p.rect; e.text_box(p,fitz.Rect(r.width-100,r.height-40,r.width-15,r.height-12)*p.derotation_matrix,str(i+1),'#475569',12)
        self.edit(run)
    def signature(self):
        path=fd.askopenfilename(filetypes=IMG,parent=self)
        if not path:return
        def run():
            p=self.doc[self.page];r=p.rect;p.insert_image(fitz.Rect(r.width*.57,r.height*.78,r.width*.91,r.height*.92)*p.derotation_matrix,filename=path,keep_proportion=True)
        self.edit(run)
    def search(self):
        s=sd.askstring(APP,'คำค้นหา (ค้นจากข้อความใน PDF)',parent=self)
        if not s:return
        hits=[i for i,p in enumerate(self.doc) if p.search_for(s)]
        if hits:self.goto(hits[0]);mb.showinfo(APP,'พบในหน้า '+', '.join(str(i+1) for i in hits))
        else:mb.showinfo(APP,'ไม่พบข้อความ ลอง OCR ก่อนหากเป็นเอกสารสแกน')
    def extract(self):
        if not self.doc:return
        out=self.dest('.txt','REO_text')
        if out:self.safe(lambda:(e.fresh(out).write_text('\n\n'.join(p.get_text(sort=True) for p in self.doc),encoding='utf-8'),mb.showinfo(APP,'บันทึกข้อความแล้ว')))
    def ocr(self):
        p=self.choose()
        if not p:return
        out=self.dest(initial='REO_searchable')
        if not out:return
        if not mb.askyesno(APP,'OCR จะสร้าง PDF จากภาพทุกหน้า (300 DPI) อาจสูญเสียลิงก์ ฟอร์ม และข้อมูลเดิม ต้องการดำเนินการ?'):return
        self.job(lambda:e.ocr(p,out),lambda txt:mb.showinfo(APP,'OCR เสร็จแล้ว: '+out+'\nตัวอย่างข้อความ:\n'+txt[:350]))
    def reader(self):
        if not self.doc:self.open()
        if not self.doc:return
        w=tk.Toplevel(self);w.title('REO Smart Reader');w.geometry('670x480');w.configure(bg=self.bg);self.label(w,'REO Smart Reader  /  TH',20,True).pack(anchor='w',padx=18,pady=12);self.label(w,'ตรวจแก้ข้อความก่อนอ่านได้ • หากไม่มีข้อความ ให้ OCR ก่อน',fg=self.muted).pack(anchor='w',padx=18)
        text=tk.Text(w,wrap='word',bg=self.panel,fg=self.fg,insertbackground=self.fg);text.pack(fill='both',expand=True,padx=18,pady=10);text.insert('1.0',self.doc[self.page].get_text(sort=True));bar=self.frame(w,self.bg);bar.pack(fill='x',padx=18,pady=12)
        def alltext():text.delete('1.0','end');text.insert('1.0','\n'.join(p.get_text(sort=True) for p in self.doc))
        def synth(play):
            val=text.get('1.0','end').strip()
            if not val:return mb.showwarning(APP,'ไม่พบข้อความ กรุณา OCR ก่อน')
            if len(val)>12000:return mb.showwarning(APP,'เลือกข้อความไม่เกิน 12,000 ตัวอักษรต่อครั้ง')
            if play:
                f=tempfile.NamedTemporaryFile(suffix='.wav',delete=False);f.close();out=f.name;os.unlink(out)
            else:out=self.dest('.wav','REO_voice')
            if not out:return
            def run():
                e.fresh(out)
                # Local model bundled with PyThaiTTS; never use a cloud TTS API.
                os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
                from pythaitts import TTS
                tts=TTS(pretrained='makham_paradee');tts.tts(val,filename=out)
                return out
            def done(path):
                if play:
                    self.stop_audio();self.audio_path=path
                    if sys.platform=='win32':
                        import winsound;winsound.PlaySound(path,winsound.SND_FILENAME|winsound.SND_ASYNC)
                    else:mb.showinfo(APP,'สร้างเสียงแล้ว: '+path)
                else:mb.showinfo(APP,'บันทึกเสียงแล้ว: '+path)
            self.job(run,done)
        self.button(bar,'ทั้งเอกสาร',alltext).pack(side='left');self.button(bar,'▶ อ่าน',lambda:synth(True),True).pack(side='left',padx=5);self.button(bar,'บันทึก WAV',lambda:synth(False)).pack(side='left');self.button(bar,'■ หยุด',self.stop_audio).pack(side='left')
    def stop_audio(self):
        if sys.platform=='win32':
            import winsound;winsound.PlaySound(None,0)
        if self.audio_path:
            try:Path(self.audio_path).unlink()
            except OSError:pass
            self.audio_path=None
    def quit_app(self):
        if self.busy:return mb.showwarning(APP,'กรุณารอให้งานเสร็จก่อนปิดโปรแกรม')
        if self.allow_close():
            self.stop_audio()
            if self.doc is not None:
                if not self.doc.is_closed:
                    self.doc.close()
                self.doc = None
            self.destroy()
from studio_upgrade import Upgrade
from polish import Polish
from pro_ui import Professional
from precision_tools import PrecisionTools
from editor_v050 import EditorV050
from tools_v050 import ToolsV050
import win_native as wn

class Studio(ToolsV050, EditorV050, PrecisionTools, Professional, Polish, Upgrade, BaseStudio):
    pass

def self_test(mode,log):
    try:
        with tempfile.TemporaryDirectory() as temp:
            tmp=Path(temp); p=tmp/'input.pdf'
            with fitz.open() as d:
                page=d.new_page();page.insert_text((50,70),'REO smoke test',fontsize=20);e.text_box(page,fitz.Rect(40,120,450,190),'ทดสอบภาษาไทย','#111111',22);d.save(p)
            e.merge([p,p],tmp/'merged.pdf')
            if mode=='full':
                text=e.ocr(p,tmp/'ocr.pdf',dpi=200);assert 'REO' in text,text
                os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
                from pro_engine import synthesize
                wav=tmp/'voice.wav';synthesize('สวัสดีค่ะ นี่คือการทดสอบระบบอ่านเอกสารภาษาไทย '+('กรุณาตรวจสอบรายละเอียดในเอกสารก่อนดำเนินการ ' * 4),wav);assert wav.stat().st_size>44
            from pro_engine import print_pdf
            print_pdf(p.read_bytes(),[0],dict(paper='A4',landscape=False,nup=1,scale='Fit',margin=8,gray=True,annotations=True),tmp/'print.pdf')
            with fitz.open(tmp/'print.pdf') as printed:assert len(printed)==1 and printed[0].get_images()
            if getattr(sys,'frozen',False):
                import pygame
                assert (e.ROOT/'assets'/'windows_print.ps1').exists() and (e.ROOT/'assets'/'windows_voice.ps1').exists()
            app = Studio()
            try:
                app.open(str(p))
                assert app.doc is not None and not app.doc.is_closed, 'PDF open failed'
                app.update()
                app.theme()
                app.update()
                app.theme()
                for ribbon in ('home','pages','read','annotate'):
                    app.ribbon_switch(ribbon);app.update()
                app.rotate(90);app.rotate(90);assert app.doc[0].rotation==180
                app.rotate(-90);app.rotate(-90);assert app.doc[0].rotation==0
                app.edit(lambda:e.overlay(app.doc[0],fitz.Rect(45,240,300,330),'ตรวจสอบเอกสาร','note',style={'font':'IBM Plex Sans Thai','size':16,'bold':True,'italic':True,'underline':True,'align':'center','color':'#1D4ED8','bg_color':'#DBEAFE','border_color':'#2563EB','border_width':1.2}))
                page=app.doc[0];note=next(a.xref for a in page.annots() if a.info.get('subject')=='REO:note');del page
                app.edit(lambda:e.revise_annotation(app.doc[0],note,fitz.Rect(65,255,340,365),'แก้ไขโน้ตภาษาไทย',style={'size':18,'bold':True}))
                app.edit(lambda:e.move_annotation(app.doc[0],note,10,10))
                app.edit(lambda:e.add_page_numbers(app.doc,fmt='หน้า {n}/{total}',thai_digits=True))
                e.save_verified(app.doc,tmp/'verified.pdf')
                with fitz.open(tmp/'verified.pdf') as checked:
                    page=checked[0];annot=page.load_annot(note);assert annot.info.get('content')=='แก้ไขโน้ตภาษาไทย' and abs(annot.rect.x0-75)<.1;del annot,page
                from exports import export_word, export_tables
                export_word(app.snapshot(),tmp/'editable.docx')
                with fitz.open() as table_doc:
                    table_page=table_doc.new_page()
                    for x in (40,140,240):table_page.draw_line((x,40),(x,100))
                    for y in (40,70,100):table_page.draw_line((40,y),(240,y))
                    table_page.insert_text((45,60),'Item');table_page.insert_text((145,60),'Count');table_page.insert_text((45,90),'Paper');table_page.insert_text((145,90),'5')
                    export_tables(table_doc.tobytes(),tmp/'table.xlsx')
                assert (tmp/'editable.docx').stat().st_size>0 and (tmp/'table.xlsx').stat().st_size>0
                app.dirty=False
            finally:
                app.dirty=False
                app.quit_app()
            assert app.doc is None, 'PDF document was not released'
        Path(log).write_text('PASS',encoding='utf-8');return 0
    except Exception:
        Path(log).write_text(traceback.format_exc(),encoding='utf-8');return 1
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--self-test':sys.exit(self_test(sys.argv[2],sys.argv[3]))
    wn.enable_high_dpi()
    app=Studio()
    initial_pdf=next((arg for arg in sys.argv[1:] if arg.lower().endswith('.pdf') and Path(arg).is_file()),None)
    app.splash()
    if initial_pdf:
        app.after(700,lambda:app.open(initial_pdf))
    app.mainloop()
