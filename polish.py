"""Desktop UX, recovery and visual page workspace. No external network calls."""
import json, os, queue, threading, tempfile, time, shutil, subprocess, webbrowser
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
from pathlib import Path
import fitz
from PIL import Image, ImageTk
import engine as e

class Polish:
    def __init__(self):
        self._floating=None; self._selected_rect=None; self._ribbon_tab='annotate'; self.favorites=[]; self.recovery_enabled=False; self._recovery_timer=None
        super().__init__()
        self.after(30000,self.recovery_tick)
    def build(self):
        try:
            prefs=json.loads((self.pref/'workspace.json').read_text(encoding='utf-8'))
            self.favorites=prefs.get('favorites',[]);self.recovery_enabled=bool(prefs.get('recovery',False))
        except (OSError,ValueError):pass
        super().build()
        self.title('PDF REO Studio • Government Edition 0.4.5 Beta')
    def save_workspace(self):
        p=self.pref/'workspace.json';p.write_text(json.dumps({'favorites':self.favorites,'recovery':self.recovery_enabled}),encoding='utf-8')
    def toggle_favorite(self,key):
        if key in self.favorites:self.favorites.remove(key)
        else:self.favorites.append(key)
        self.save_workspace();self.home()
    def favorite_strip(self,parent,cards,keys):
        bar=self.frame(parent,self.bg);bar.pack(fill='x',padx=24,pady=(4,6));self.label(bar,self.tr('เครื่องมือโปรด','Favorites'),14,True).pack(side='left')
        if not self.favorites:self.label(bar,self.tr('กดดาวบนการ์ดเพื่อปักหมุด','Star a card to pin it'),fg=self.muted,size=10).pack(side='left',padx=12)
        for key in self.favorites[:4]:
            if key in keys:
                _,th,en,_,_,fn=cards[keys.index(key)];self.button(bar,self.tr(th,en),fn,icon_key=key,icon_size=20).pack(side='left',padx=2)
    def workspace_options(self):
        w=self.dialog(self.tr('พื้นที่ทำงานและ AI','Workspace & AI'),'640x470')
        self.label(w,self.tr('การกู้คืนงาน','Recovery'),19,True).pack(anchor='w',padx=20,pady=12)
        val=tk.BooleanVar(value=self.recovery_enabled)
        tk.Checkbutton(w,text=self.tr('เก็บสำเนากู้คืนในเครื่องทุก 30 วินาที','Keep local recovery copy every 30 seconds'),variable=val,bg=self.bg,fg=self.fg,selectcolor=self.panel,activebackground=self.bg,activeforeground=self.fg).pack(anchor='w',padx=20)
        self.label(w,self.tr('ปิดไว้เป็นค่าเริ่มต้น สำเนากู้คืนไม่ได้เข้ารหัส ไม่ควรเปิดสำหรับเอกสารลับ','Off by default. Recovery copies are unencrypted; avoid for confidential documents.'),wraplength=580,justify='left',fg=self.muted).pack(anchor='w',padx=20,pady=6)
        def apply():
            self.recovery_enabled=val.get();self.save_workspace()
            if not self.recovery_enabled:self.clear_recovery()
            w.destroy()
        self.button(w,self.tr('บันทึกการตั้งค่า','Apply'),apply,True).pack(anchor='w',padx=20,pady=8)
        self.button(w,self.tr('เปิดสำเนากู้คืน','Open recovery copy'),lambda:(w.destroy(),self.recover()),icon_key='open').pack(anchor='w',padx=20,pady=4)
        self.label(w,self.tr('ผู้ช่วย Gemini (ออนไลน์)','Gemini Cloud AI'),17,True).pack(anchor='w',padx=20,pady=(15,6))
        self.button(w,'Gemini / '+self.model,self.ai_setup,icon_key='ai').pack(anchor='w',padx=20)
    def recovery_path(self):return self.pref/'recovery.pdf'
    def clear_recovery(self):
        try:self.recovery_path().unlink(missing_ok=True)
        except OSError:pass
    def recovery_tick(self):
        try:
            if self.recovery_enabled and self.doc and self.dirty and not self.busy:
                # Recovery lives only under the user's private local app directory.
                p=self.recovery_path();tmp=p.with_suffix('.tmp');tmp.write_bytes(self.snapshot());os.replace(tmp,p)
        except Exception as ex:self.status.set('Recovery: '+str(ex))
        finally:self.after(30000,self.recovery_tick)
    def recover(self):
        p=self.recovery_path()
        if not p.exists():return mb.showinfo('PDF REO Studio',self.tr('ไม่พบสำเนากู้คืน','No recovery copy found'),parent=self)
        # Open in memory so the recovery file can be replaced later on Windows.
        if not self.allow_close():return
        data=p.read_bytes();new=fitz.open(stream=data,filetype='pdf')
        if self.doc:self.doc.close()
        self.doc=new;self.source=Path('Recovered_document.pdf');self.page=0;self.zoom=1;self.undo=[];self.redo=[];self.dirty=True;self.editor()
    def open(self,path=None):
        previous=self.doc;super().open(path)
        if previous is not None and self.doc is not previous and self.doc is not None:self.clear_recovery()
    def save_as(self):
        super().save_as()
        if not self.dirty:self.clear_recovery()
    def quit_app(self):
        # Preserve a recovery copy when user explicitly enabled it; clean on successful save.
        if not self.dirty:self.clear_recovery()
        super().quit_app()
    def dialog(self,title,geometry='780x600'):
        w=super().dialog(title,geometry);w.minsize(400,230)
        try:w.iconphoto(False,self.brand)
        except (tk.TclError,AttributeError):pass
        # Position within application, not off-screen on small monitors.
        w.update_idletasks();ww,hh=(int(v) for v in geometry.split('x'));ww=min(ww,max(410,self.winfo_screenwidth()-70));hh=min(hh,max(250,self.winfo_screenheight()-100));w.geometry(f'{ww}x{hh}+{max(0,self.winfo_rootx()+(self.winfo_width()-ww)//2)}+{max(0,self.winfo_rooty()+(self.winfo_height()-hh)//2)}')
        return w
    def menu_dialog(self,title,choices):
        w=self.dialog(title,'570x480');w.grab_set();self.label(w,title,18,True).pack(anchor='w',padx=22,pady=(20,6));self.label(w,self.tr('เลือกเครื่องมือที่ต้องการ','Choose a tool'),fg=self.muted).pack(anchor='w',padx=22,pady=(0,12))
        for name,cmd in choices:
            self.button(w,name,lambda f=cmd:(w.destroy(),self.safe(f)),anchor='w').pack(fill='x',padx=22,pady=4)
        self.button(w,self.tr('ปิด','Close'),w.destroy).pack(pady=12)
    def prompt(self,title,initial='',secret=False,validator=None):
        w=self.dialog(title,'570x270');w.grab_set();self.label(w,title,16,True,wraplength=510,justify='left').pack(anchor='w',padx=22,pady=18)
        field=tk.Entry(w,bg=self.panel,fg=self.fg,insertbackground=self.fg,relief='flat',font=(self.family,13),show='*' if secret else '');field.insert(0,initial);field.pack(fill='x',ipady=9,padx=22);field.focus_set();result=[];err=self.label(w,'',fg='#E36B7A');err.pack(anchor='w',padx=22,pady=4)
        def submit(ev=None):
            try:result.append(validator(field.get()) if validator else field.get());w.destroy()
            except (ValueError,TypeError) as ex:err.configure(text=str(ex))
        row=self.frame(w,self.bg);row.pack(fill='x',padx=22,pady=12);self.button(row,self.tr('ยกเลิก','Cancel'),w.destroy).pack(side='right');self.button(row,self.tr('ยืนยัน','Apply'),submit,True).pack(side='right',padx=6);field.bind('<Return>',submit);w.bind('<Escape>',lambda ev:w.destroy());self.wait_window(w);return result[0] if result else None
    def job(self,fn,on_done=None):
        if self.busy:return mb.showinfo('PDF REO Studio',self.tr('มีงานกำลังประมวลผล','A task is already running'))
        self.busy=True;self.status.set(self.tr('กำลังประมวลผล…','Processing…'));q=queue.Queue();w=self.dialog(self.tr('กำลังประมวลผล','Processing'),'510x285');w.protocol('WM_DELETE_WINDOW',lambda:None);previous=w.grab_current();w.grab_set()
        art=self.icon('ai',78);label=tk.Label(w,image=art,bg=self.bg);label.image=art;label.pack(pady=(15,4));caption=self.label(w,self.tr('กำลังประมวลผล','Processing'),14,True);caption.pack(pady=5);p=ttk.Progressbar(w,mode='indeterminate',length=390);p.pack(pady=12);p.start(12);elapsed=self.label(w,'00:00',fg=self.muted);elapsed.pack();start=time.monotonic()
        def worker():
            try:q.put((True,fn()))
            except Exception as ex:q.put((False,str(ex)))
        threading.Thread(target=worker,daemon=True).start()
        def poll():
            if q.empty():
                secs=int(time.monotonic()-start);elapsed.configure(text=f'{secs//60:02}:{secs%60:02}');self.after(100,poll);return
            ok,result=q.get();p.stop();w.destroy();self.busy=False;
            if previous and previous.winfo_exists():previous.grab_set()
            self.status.set(self.tr('เสร็จเรียบร้อย','Completed') if ok else self.tr('เกิดข้อผิดพลาด','Error'))
            if not ok:mb.showerror('PDF REO Studio',result,parent=self)
            elif on_done:self.safe(lambda:on_done(result))
            else:mb.showinfo('PDF REO Studio',self.tr('บันทึกเรียบร้อย','Saved')+'\n'+str(result),parent=self)
        self.after(100,poll)
    def ribbon_switch(self,key):
        self._ribbon_tab=key
        for k,frame in self.ribbon_panels.items():
            frame.pack_forget();self.ribbon_tabs[k].configure(bg=self.accent if k==key else self.panel,fg='white' if k==key else self.fg)
        self.ribbon_panels[key].pack(fill='x')
    def ribbon_group(self,parent,label,items):
        box=self.frame(parent);box.pack(side='left',padx=5,pady=4,fill='y');row=self.frame(box);row.pack(fill='x')
        for text,fn,key in items:self.button(row,text,fn,icon_key=key,icon_line=True,icon_size=23).pack(side='left',padx=1)
        self.label(box,label,size=9,fg=self.muted).pack(pady=(2,1))
    def dismiss_float(self):
        if getattr(self,'_floating',None) is not None:
            try:self._floating.destroy()
            except tk.TclError:pass
        self._floating=None
        if getattr(self,'canvas',None) and self.canvas.winfo_exists():self.canvas.delete('floating')
    def start(self,ev):
        self.dismiss_float();super().start(ev)
    def drag(self,ev):
        if self.tool=='select' and getattr(self,'trace',None) and not self.drag_xref:
            self.trace.append(self.pos(ev));self.canvas.delete('gesture');x,y=self.trace[0];xx,yy=self.trace[-1];self.canvas.create_rectangle(x,y,xx,yy,outline='#8B5CF6',fill='',width=2,dash=(3,2),tags='gesture')
        else:super().drag(ev)
    def end(self,ev):
        if self.tool=='select' and getattr(self,'trace',None) and not self.drag_xref:
            a,b=self.trace[0],self.pos(ev);self.trace=[];self.canvas.delete('gesture')
            if abs(a[0]-b[0])<5 or abs(a[1]-b[1])<5:return
            r=fitz.Rect(self.pdfpoint(a),self.pdfpoint(b));r.normalize();idx=self.page
            if r.is_empty:return
            text=self.doc[idx].get_textbox(r).strip();self.canvas.create_rectangle(*a,*b,outline='#8B5CF6',width=2,tags='floating')
            f=self.frame(self.canvas,self.panel);self._floating=f
            def mark(tool):
                self.dismiss_float();self.page=idx;self.edit(lambda:e.annotate(self.doc[idx],tool,r,self.ink,self.opacity.get(),self.width.get()))
            def copy():self.clipboard_clear();self.clipboard_append(text);self.dismiss_float()
            for name,cmd,key in [(self.tr('ไฮไลต์','Highlight'),lambda:mark('highlight'),'highlight'),(self.tr('ขีดใต้','Underline'),lambda:mark('underline'),'underline'),(self.tr('คัดลอก','Copy'),copy,'extract')]:
                btn=self.button(f,name,cmd,icon_key=key,icon_line=True,icon_size=17);btn.pack(side='left');
                if key=='extract' and not text:btn.configure(state='disabled')
            x=max(self.canvas.canvasx(4),min(a[0],b[0]));y=max(self.canvas.canvasy(4),min(a[1],b[1])-40);self.canvas.create_window(x,y,window=f,anchor='nw',tags='floating');return
        super().end(ev)
    def render(self):
        self.dismiss_float();super().render()
    def presentation(self):
        if not self.get_document():return
        w=tk.Toplevel(self);w.attributes('-fullscreen',True);w.configure(bg='#17151D');idx=[self.page];lab=tk.Label(w,bg='#17151D');lab.pack(fill='both',expand=True);bar=tk.Label(w,bg='#17151D',fg='white');bar.pack()
        def show(delta=0):
            idx[0]=max(0,min(len(self.doc)-1,idx[0]+delta));page=self.doc[idx[0]];s=min((w.winfo_screenwidth()-60)/page.rect.width,(w.winfo_screenheight()-80)/page.rect.height);pix=page.get_pixmap(matrix=fitz.Matrix(s,s),alpha=False);lab.image=ImageTk.PhotoImage(Image.frombytes('RGB',(pix.width,pix.height),pix.samples));lab.configure(image=lab.image);bar.configure(text=f'{idx[0]+1} / {len(self.doc)}  •  ← →  •  Esc')
        w.bind('<Right>',lambda ev:show(1));w.bind('<Left>',lambda ev:show(-1));w.bind('<Escape>',lambda ev:w.destroy());w.grab_set();w.focus_set();show()
    def organize(self):
        if not self.get_document():return
        if self.view!='editor':self.editor()
        w=self.dialog(self.tr('จัดการหน้ากระดาษ','Visual page manager'),'1120x780');w.grab_set();selected={self.page};chunk=[self.page//20];drag=[None];thumbs=[];cards={};self.label(w,self.tr('จัดการหน้า • ลากเพื่อสลับลำดับ','Organize pages • Drag to reorder'),20,True).pack(anchor='w',padx=18,pady=(12,4));bar=self.frame(w);bar.pack(fill='x',padx=14,pady=5);pager=self.frame(w,self.bg);pager.pack(fill='x',padx=14,pady=4);body=self.frame(w,self.bg);body.pack(fill='both',expand=True,padx=12,pady=4);canvas=tk.Canvas(body,bg=self.bg,highlightthickness=0);scroll=ttk.Scrollbar(body,command=canvas.yview);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=scroll.set);grid=self.frame(canvas,self.bg);win=canvas.create_window(0,0,window=grid,anchor='nw');grid.bind('<Configure>',lambda ev:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda ev:canvas.itemconfigure(win,width=ev.width));info=self.label(pager,'',fg=self.muted);info.pack(side='left');
        def wheel(ev):canvas.yview_scroll(-int(ev.delta/120) if getattr(ev,'delta',0) else (-1 if ev.num==4 else 1),'units')
        canvas.bind('<MouseWheel>',wheel);canvas.bind('<Button-4>',wheel);canvas.bind('<Button-5>',wheel)
        def refresh():
            for child in grid.winfo_children():child.destroy()
            thumbs.clear();cards.clear();chunk[0]=max(0,min(chunk[0],(len(self.doc)-1)//20));start=chunk[0]*20;stop=min(start+20,len(self.doc));info.configure(text=f'{start+1}–{stop} / {len(self.doc)}  •  {len(selected)} selected  •  Ctrl+click')
            for i in range(start,stop):
                page=self.doc[i];s=min(125/page.rect.width,155/page.rect.height);pix=page.get_pixmap(matrix=fitz.Matrix(s,s),alpha=False);im=ImageTk.PhotoImage(Image.frombytes('RGB',(pix.width,pix.height),pix.samples));thumbs.append(im);f=self.frame(grid);f.configure(highlightthickness=2,highlightbackground=self.accent if i in selected else self.edge);f.grid(row=(i-start)//5,column=(i-start)%5,sticky='nsew',padx=5,pady=5);grid.columnconfigure((i-start)%5,weight=1,uniform='page');cards[i]=f;lab=tk.Label(f,image=im,bg=self.panel,cursor='hand2');lab.pack(padx=8,pady=6);n=self.label(f,f'{i+1}  •  {page.rotation}°',size=10);n.pack(pady=(0,5))
                for child in (f,lab,n):
                    child.bind('<ButtonPress-1>',lambda ev,j=i:press(ev,j));child.bind('<ButtonRelease-1>',lambda ev,j=i:release(ev,j));child.bind('<MouseWheel>',wheel);child.bind('<Button-4>',wheel);child.bind('<Button-5>',wheel)
        def press(ev,i):drag[0]=(i,ev.x_root,ev.y_root,bool(ev.state&4))
        def release(ev,i):
            if not drag[0]:return
            src,x,y,ctrl=drag[0];drag[0]=None
            if abs(ev.x_root-x)+abs(ev.y_root-y)>10:
                target=next((j for j,f in cards.items() if f.winfo_rootx()<=ev.x_root<f.winfo_rootx()+f.winfo_width() and f.winfo_rooty()<=ev.y_root<f.winfo_rooty()+f.winfo_height()),None)
                if target is not None and target!=src:
                    order=list(range(len(self.doc)));order.insert(target,order.pop(src));self.edit(lambda:self.doc.select(order));selected.clear();selected.add(target);self.page=target;self.render()
            elif ctrl:
                if src in selected:selected.remove(src)
                else:selected.add(src)
            else:selected.clear();selected.add(src);self.goto(src)
            refresh()
        def action(fn):
            self.edit(fn);selected.intersection_update(range(len(self.doc)))
            if not selected:selected.add(min(self.page,len(self.doc)-1))
            refresh()
        def rotate(delta):
            if not selected:return
            def go():
                for i in sorted(selected):self.doc[i].set_rotation((self.doc[i].rotation+delta)%360)
            action(go)
        def remove():
            if not selected:return
            if len(selected)>=len(self.doc):return mb.showwarning('PDF REO Studio','At least one page must remain',parent=w)
            if mb.askyesno('PDF REO Studio',f'Delete {len(selected)} selected pages?',parent=w):
                def go():self.doc.delete_pages(sorted(selected));self.page=min(self.page,len(self.doc)-1)
                action(go)
        def insert():
            path=fd.askopenfilename(parent=w,filetypes=[('PDF','*.pdf')]);at=max(selected,default=self.page)+1
            if path:
                def go():
                    with e.open_pdf(path) as d:self.doc.insert_pdf(d,start_at=at)
                action(go)
        def blank():action(lambda:self.doc.new_page(pno=max(selected,default=self.page)+1,width=595,height=842))
        def move(delta):
            if len(selected)!=1:return
            i=next(iter(selected));j=i+delta
            if 0<=j<len(self.doc):
                order=list(range(len(self.doc)));order.insert(j,order.pop(i));selected.clear();selected.add(j);action(lambda:self.doc.select(order));self.goto(j);chunk[0]=j//20;refresh()
        def step(delta):chunk[0]+=delta;refresh();canvas.yview_moveto(0)
        for name,fn,key in [('90°',lambda:rotate(90),'cw'),('−90°',lambda:rotate(-90),'ccw'),('↑',lambda:move(-1),'prev'),('↓',lambda:move(1),'next'),(self.tr('ลบ','Delete'),remove,'delete'),(self.tr('หน้าว่าง','Blank'),blank,'organize'),(self.tr('แทรก PDF','Insert PDF'),insert,'organize'),(self.tr('ปิด','Done'),w.destroy,'save')]:self.button(bar,name,fn,icon_key=key,icon_line=True).pack(side='left',padx=2)
        self.button(pager,'◀',lambda:step(-1)).pack(side='right');self.button(pager,'▶',lambda:step(1)).pack(side='right');refresh()
    def ai_setup(self):
        from studio_upgrade import gemini_ai, list_gemini_models, MODELS
        w=self.dialog('Gemini AI Setup','760x680');art=self.icon('ai',80);a=tk.Label(w,image=art,bg=self.bg);a.image=art;a.pack(pady=8)
        self.label(w,'REO Assistant • Google Gemini',19,True).pack()
        self.label(w,'ประมวลผลออนไลน์ ไม่ต้องลงโมเดล AI ในเครื่อง\nFree Tier มีโควตา ห้ามส่งข้อมูลลับหรือข้อมูลส่วนบุคคล',fg=self.muted,wraplength=600,justify='center').pack(pady=8)
        self.label(w,'API Key (เก็บในหน่วยความจำเท่านั้น)',bold=True).pack(anchor='w',padx=24)
        key=tk.StringVar(value=self.ai_key)
        fieldrow=self.frame(w,self.bg);fieldrow.pack(fill='x',padx=24,pady=4)
        ent=tk.Entry(fieldrow,textvariable=key,show='•',font=(self.family,12),bg=self.panel,fg=self.fg,insertbackground=self.fg,selectbackground=self.accent,selectforeground='white',relief='flat',highlightthickness=1,highlightbackground=self.edge,highlightcolor=self.accent,exportselection=False)
        ent.pack(side='left',fill='x',expand=True,ipady=6)
        hint=tk.StringVar(value='')
        def count_key(*args):
            n=len(key.get());hint.set(f'กรอกแล้ว {n} ตัวอักษร' if n else 'คัดลอก Key จาก AI Studio แล้วกด วาง API Key')
        def paste_key(event=None):
            try: value=w.clipboard_get().strip()
            except tk.TclError:
                hint.set('คลิปบอร์ดไม่มีข้อความ กรุณาคัดลอก API Key ใหม่');return 'break'
            if not value or any(c.isspace() for c in value):
                hint.set('ข้อความที่คัดลอกว่างหรือมีช่องว่างภายใน กรุณาคัดลอกเฉพาะ API Key');return 'break'
            key.set(value);ent.focus_set();ent.icursor('end');return 'break'
        def select_key(event=None):
            ent.selection_range(0,'end');ent.icursor('end');return 'break'
        def control_key(event):
            # Windows virtual-key codes are layout independent for V and A.
            if event.keysym.lower()=='v' or (os.name=='nt' and event.keycode==86):return paste_key(event)
            if event.keysym.lower()=='a' or (os.name=='nt' and event.keycode==65):return select_key(event)
        ent.bind('<Control-KeyPress>',control_key);ent.bind('<Shift-Insert>',paste_key);ent.bind('<<Paste>>',paste_key)
        menu=tk.Menu(w,tearoff=False);menu.add_command(label='วาง API Key / Paste',command=paste_key);menu.add_command(label='เลือกทั้งหมด / Select all',command=select_key);menu.add_command(label='ล้าง / Clear',command=lambda:key.set(''))
        def popup(event):
            try:menu.tk_popup(event.x_root,event.y_root)
            finally:menu.grab_release()
        ent.bind('<Button-3>',popup)
        self.button(fieldrow,'วาง API Key',paste_key,True).pack(side='left',padx=(6,0))
        show=tk.BooleanVar();tk.Checkbutton(w,text='แสดง API Key',variable=show,command=lambda:ent.configure(show='' if show.get() else '•'),bg=self.bg,fg=self.fg,selectcolor=self.panel,activebackground=self.bg,activeforeground=self.fg).pack(anchor='w',padx=24)
        key.trace_add('write',count_key);count_key();self.label(w,textvariable=hint,fg=self.muted,size=10,wraplength=610,justify='left').pack(anchor='w',padx=24)
        w.after_idle(ent.focus_set)
        self.label(w,'Gemini model ID',bold=True).pack(anchor='w',padx=24,pady=(8,2));model=tk.StringVar(value=self.model)
        modelrow=self.frame(w,self.bg);modelrow.pack(fill='x',padx=24)
        combo=ttk.Combobox(modelrow,textvariable=model,values=tuple(dict.fromkeys((self.model,*MODELS))));combo.pack(side='left',fill='x',expand=True)
        model_status=tk.StringVar(value='พิมพ์ Model ID เองได้ หรือโหลดรายการจาก Google • รายการไม่ได้ยืนยันโควตาฟรี')
        def fetch_models():
            k=key.get().strip()
            if not k:return mb.showwarning('Gemini','กรุณากรอก API Key ก่อน',parent=w)
            if not mb.askyesno('Gemini','ตรวจสอบรายชื่อโมเดลจาก Google โดยส่งเฉพาะ API Key (ไม่ส่งเอกสาร) หรือไม่?',parent=w,default='no'):return
            def done(items):
                if not w.winfo_exists():return
                combo.configure(values=items)
                model_status.set(f'พบ {len(items)} โมเดลสำหรับ generateContent • โปรดเลือกและทดสอบก่อนใช้' if items else 'ไม่พบโมเดลที่ตรงตัวกรอง • พิมพ์ ID เองได้')
                if model.get() not in items and items:model_status.set(model_status.get()+' • รุ่นเดิมไม่อยู่ในรายการ')
            self.job(lambda:list_gemini_models(k),done)
        self.button(modelrow,'โหลดรายชื่อโมเดล',fetch_models).pack(side='left',padx=(6,0))
        self.label(w,textvariable=model_status,fg=self.muted,size=10,wraplength=690,justify='left').pack(anchor='w',padx=24,pady=3)
        enable=tk.BooleanVar(value=self.ai_enabled);tk.Checkbutton(w,text='เปิด Cloud AI สำหรับเซสชันนี้',variable=enable,bg=self.bg,fg=self.fg,selectcolor=self.panel).pack(anchor='w',padx=24,pady=8)
        def test():
            if not mb.askyesno('Gemini','ส่งข้อความทดสอบทั่วไปไป Google (ไม่ส่งเอกสาร) หรือไม่?',parent=w,default='no'):return
            k,m=key.get().strip(),model.get().strip()
            def tested(v):
                if w.winfo_exists():
                    model_status.set('ทดสอบข้อความสำเร็จ: '+m+' • ยังต้องทดสอบ OCR ภาพ')
                    mb.showinfo('Gemini','เชื่อมต่อสำเร็จ กรุณาติ๊กเปิด Cloud AI แล้วกด Apply',parent=w)
            self.job(lambda:gemini_ai(k,m,'ตอบคำว่า OK เท่านั้น','Connection test, no document'),tested)
        def apply():
            k,m=key.get().strip(),model.get().strip()
            import re
            if enable.get() and not k:return mb.showwarning('Gemini','กรุณากรอก API Key',parent=w)
            if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]{1,100}',m):return mb.showwarning('Gemini','กรุณาระบุ Gemini model ID',parent=w)
            if k and not enable.get():
                if not mb.askyesno('Gemini','ยังไม่ได้เปิด Cloud AI ต้องการเปิดใช้งานสำหรับเซสชันนี้หรือไม่? เลือก No เพื่อปิด AI',parent=w,default='no'):k=''
                else:enable.set(True)
            self.ai_enabled=bool(enable.get());self.ai_key=k if self.ai_enabled else '';self.model=m
            path=self.pref/'settings.json'
            try:data=json.loads(path.read_text(encoding='utf-8'))
            except (OSError,ValueError):data={}
            data['model']=m;path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');w.destroy()
        bar=self.frame(w,self.bg);bar.pack(pady=10)
        self.button(bar,'สร้าง API Key',lambda:webbrowser.open('https://aistudio.google.com/apikey')).pack(side='left',padx=3)
        self.button(bar,'ทดสอบการเชื่อมต่อ',test).pack(side='left',padx=3)
        self.button(bar,'บันทึก / Apply',apply,True).pack(side='left',padx=3)
        self.label(w,'ไม่บันทึก Key ลงไฟล์ ต้องกรอกใหม่เมื่อเปิดโปรแกรมอีกครั้ง',fg=self.muted).pack(pady=4)
    def splash(self):
        w=tk.Toplevel(self);w.overrideredirect(True);w.configure(bg='#211A34');ww,hh=520,340;w.geometry(f'{ww}x{hh}+{(self.winfo_screenwidth()-ww)//2}+{(self.winfo_screenheight()-hh)//2}');im=Image.open(e.ROOT/'assets/app_dark.png').convert('RGBA');im.thumbnail((120,120));w.art=ImageTk.PhotoImage(im);tk.Label(w,image=w.art,bg='#211A34').pack(pady=(28,5));tk.Label(w,text='PDF REO Studio',fg='white',bg='#211A34',font=(self.family,26,'bold')).pack();tk.Label(w,text='GOVERNMENT EDITION  •  0.4.5',fg='#C4B5FD',bg='#211A34',font=(self.family,11)).pack(pady=6);p=ttk.Progressbar(w,mode='indeterminate',length=360);p.pack(pady=15);p.start(14);self.withdraw()
        def done():p.stop();w.destroy();self.deiconify()
        self.after(650,done)
    @staticmethod
    def validate_target(value):
        n=float(value)
        if not .1<=n<=10000:raise ValueError('0.1–10000 MB')
        return n
    def file_preview(self,label,paths,multi=False):
        # Split uses the same visual grid as merge, with a selectable page range.
        w=self.dialog(label,'1120x760');w.grab_set();files=list(paths);result=[];chosen=[0];chunk=[0];drag=[None];picks=set();rangevar=tk.StringVar(value='');thumbs=[];cards={};count=[0]
        self.label(w,label,20,True).pack(anchor='w',padx=18,pady=(12,4));top=self.frame(w);top.pack(fill='x',padx=14,pady=6);bottom=self.frame(w);bottom.pack(side='bottom',fill='x',padx=14,pady=8);area=self.frame(w,self.bg);area.pack(fill='both',expand=True,padx=14,pady=4);canvas=tk.Canvas(area,bg=self.bg,highlightthickness=0);ys=ttk.Scrollbar(area,command=canvas.yview);ys.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=ys.set);grid=self.frame(canvas,self.bg);win=canvas.create_window(0,0,window=grid,anchor='nw');grid.bind('<Configure>',lambda ev:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda ev:canvas.itemconfigure(win,width=ev.width));info=self.label(bottom,'',fg=self.muted);info.pack(side='left');
        def wheel(ev):canvas.yview_scroll(-int(ev.delta/120) if getattr(ev,'delta',0) else (-1 if ev.num==4 else 1),'units')
        canvas.bind('<MouseWheel>',wheel);canvas.bind('<Button-4>',wheel);canvas.bind('<Button-5>',wheel)
        if not multi:
            with e.open_pdf(files[0]) as d:count[0]=len(d)
        def refresh():
            for c in grid.winfo_children():c.destroy()
            thumbs.clear();cards.clear();n=len(files) if multi else count[0];chunk[0]=max(0,min(chunk[0],max(0,(n-1)//16)));start=chunk[0]*16;stop=min(start+16,n);info.configure(text=f'{start+1 if n else 0}–{stop} / {n}'+(f'  •  {len(picks)} selected' if not multi else ''));selected=chosen[0] if multi else None
            for i in range(start,stop):
                path=files[i] if multi else files[0];f=self.frame(grid);f.configure(highlightthickness=2,highlightbackground=self.accent if (i==selected or i in picks) else self.edge);f.grid(row=(i-start)//4,column=(i-start)%4,sticky='nsew',padx=5,pady=5);grid.columnconfigure((i-start)%4,weight=1,uniform='preview');cards[i]=f
                try:
                    with e.open_pdf(path) as d:
                        p=d[0 if multi else i];scale=min(132/p.rect.width,166/p.rect.height);pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False);im=ImageTk.PhotoImage(Image.frombytes('RGB',(pix.width,pix.height),pix.samples));thumbs.append(im);lab=tk.Label(f,image=im,bg=self.panel,cursor='hand2');label=f'{i+1} • {Path(path).name[:25]}\n{len(d)} pages' if multi else f'{i+1}'
                except Exception as ex:lab=self.label(f,str(ex),wraplength=160);label=Path(path).name[:25]
                lab.pack(padx=8,pady=5);caption=self.label(f,label,wraplength=190,justify='center',size=10);caption.pack(pady=(0,6))
                for c in (f,lab,caption):c.bind('<ButtonPress-1>',lambda ev,j=i:press(ev,j));c.bind('<ButtonRelease-1>',lambda ev,j=i:release(ev,j));c.bind('<MouseWheel>',wheel);c.bind('<Button-4>',wheel);c.bind('<Button-5>',wheel)
                if multi:lab.bind('<Double-Button-1>',lambda ev,p=path:self.safe(lambda:self.preview_pdf(p)))
        def press(ev,i):drag[0]=(i,ev.x_root,ev.y_root)
        def release(ev,i):
            if not drag[0]:return
            src,x,y=drag[0];drag[0]=None
            if multi:
                target=next((j for j,f in cards.items() if f.winfo_rootx()<=ev.x_root<f.winfo_rootx()+f.winfo_width() and f.winfo_rooty()<=ev.y_root<f.winfo_rooty()+f.winfo_height()),src)
                if abs(ev.x_root-x)+abs(ev.y_root-y)>10:files.insert(target,files.pop(src));chosen[0]=target
                else:chosen[0]=src
            else:
                if src in picks:picks.remove(src)
                else:picks.add(src)
                rangevar.set(','.join(str(j+1) for j in sorted(picks)))
            refresh()
        def add():files.extend(fd.askopenfilenames(parent=w,filetypes=[('PDF','*.pdf')]));refresh()
        def remove():
            if files:files.pop(chosen[0]);chosen[0]=max(0,min(chosen[0],len(files)-1));refresh()
        def move(delta):
            i=chosen[0];j=i+delta
            if 0<=j<len(files):files.insert(j,files.pop(i));chosen[0]=j;chunk[0]=j//16;refresh()
        def step(delta):chunk[0]+=delta;refresh();canvas.yview_moveto(0)
        def confirm():
            if multi and len(files)<2:return mb.showwarning('PDF REO Studio','Choose at least two PDFs',parent=w)
            if not multi and rangevar.get().strip():
                try:e.ranges(rangevar.get(),count[0])
                except ValueError as ex:return mb.showwarning('PDF REO Studio',str(ex),parent=w)
            result.extend([files.copy(),rangevar.get()]);w.destroy()
        if multi:
            for name,fn,key in [('เพิ่ม / Add',add,'open'),('ลบ / Remove',remove,'delete'),('↑',lambda:move(-1),'prev'),('↓',lambda:move(1),'next'),('ดูทั้งไฟล์ / Preview',lambda:self.safe(lambda:self.preview_pdf(files[chosen[0]])) if files else None,'fit')]:self.button(top,name,fn,icon_key=key,icon_line=True).pack(side='left',padx=2)
        else:
            self.label(top,'ช่วงหน้า / Ranges (1-3,5-7; blank = every page)').pack(side='left');tk.Entry(top,textvariable=rangevar,bg=self.panel,fg=self.fg,insertbackground=self.fg,font=(self.family,12),width=24).pack(side='left',padx=4,ipady=5)
            self.button(top,'ล้าง / Clear',lambda:(picks.clear(),rangevar.set(''),refresh())).pack(side='left')
        self.button(bottom,'◀',lambda:step(-1)).pack(side='left');self.button(bottom,'▶',lambda:step(1)).pack(side='left');self.button(bottom,'ยืนยัน / Continue',confirm,True).pack(side='right');self.button(bottom,'ยกเลิก / Cancel',w.destroy).pack(side='right',padx=5);refresh();self.wait_window(w);return result
    def preview_pdf(self,path):
        # Independent read-only viewer, no file left open after each render.
        w=self.dialog(Path(path).name,'780x760');previous=w.grab_current();w.grab_set();idx=[0];lab=self.label(w,'');lab.pack(fill='both',expand=True);bar=self.frame(w);bar.pack(fill='x');info=self.label(bar,'');info.pack(side='left')
        def show(delta=0):
            with e.open_pdf(path) as d:
                idx[0]=max(0,min(len(d)-1,idx[0]+delta));p=d[idx[0]];scale=min(610/p.rect.width,570/p.rect.height);pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False);lab.image=ImageTk.PhotoImage(Image.frombytes('RGB',(pix.width,pix.height),pix.samples));lab.configure(image=lab.image);info.configure(text=f'{idx[0]+1}/{len(d)}')
        self.button(bar,'◀',lambda:show(-1)).pack(side='left');self.button(bar,'▶',lambda:show(1)).pack(side='left');self.button(bar,'Close',w.destroy).pack(side='right');show();self.wait_window(w)
        if previous and previous.winfo_exists():previous.grab_set()
    def convert(self):
        self.menu_dialog(self.tr('แปลงไฟล์','Convert files'),[(self.tr('รูปภาพ → PDF','Images → PDF'),self.image_pdf),('PDF → PNG',self.pdf_image),('Office → PDF (LibreOffice)',self.office_convert),('PDF → Word (ข้อความ / editable text)',lambda:self.export_office('docx')),('PDF → Excel (ตาราง / tables)',lambda:self.export_office('xlsx')),(self.tr('ตั้งค่าส่วนเสริม Office','Office add-on setup'),self.office_setup)])
    def export_office(self,kind):
        if not self.get_document():return
        from exports import export_word,export_tables
        out=self.dest('.'+kind,self.source.stem+'_export')
        if not out:return
        if not mb.askyesno('PDF REO Studio',self.tr('ส่งออกเฉพาะข้อความหรือตารางที่ตรวจพบ ไม่คงหน้าตาต้นฉบับ เอกสารสแกนควร OCR ก่อน','Exports text or detected tables, not original layout. OCR scanned files first.')):return
        data=self.snapshot();self.job(lambda:(export_word if kind=='docx' else export_tables)(data,out))
    def install_addon(self,package,label):
        if os.name!='nt' or not shutil.which('winget'):return mb.showinfo('PDF REO Studio',self.tr('ไม่พบ Windows Package Manager (winget) โปรดใช้เว็บไซต์ทางการ','Windows Package Manager unavailable. Use the official website.'))
        if not mb.askyesno('PDF REO Studio',f'Install {label} via Microsoft WinGet? Internet and disk space required. The installer may request permission.'):return
        def install():
            p=subprocess.run(['winget','install','--id',package,'--exact','--source','winget','--accept-source-agreements','--accept-package-agreements'],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=1800)
            if p.returncode:raise RuntimeError((p.stdout+'\n'+p.stderr)[-2500:])
            return label
        self.job(install,lambda name:mb.showinfo('PDF REO Studio','Installed: '+name+'\nRestart PDF REO Studio if required.'))
    def office_setup(self):
        w=self.dialog('Office add-on','540x300');self.label(w,'LibreOffice',20,True).pack(pady=20);self.label(w,self.tr('ส่วนเสริมสำหรับแปลงไฟล์ Office เป็น PDF','Optional Office-to-PDF engine'),fg=self.muted).pack();self.button(w,'Install via WinGet',lambda:self.install_addon('TheDocumentFoundation.LibreOffice','LibreOffice'),True).pack(pady=10);self.button(w,'Official website',lambda:webbrowser.open('https://www.libreoffice.org/download/download-libreoffice/')).pack()
