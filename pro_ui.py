"""Professional workspaces, fixed controls, preview and local diagnostics."""
import tkinter as tk
from tkinter import ttk, messagebox as mb
from pathlib import Path
import json, os, sys, tempfile, time, shutil, wave, importlib.util, threading, queue
import fitz
from PIL import ImageTk
import engine as e
import pro_engine as p

class Professional:
    def __init__(self):
        self._player=None;self._audio_dir=None;self._audio_clock=0;self._audio_elapsed=0;self._audio_state='stopped';self._reader_window=None;self._print_window=None;self._speech_session=None
        super().__init__()
        self.bind_all('<Control-KeyPress>',self._print_shortcut,add='+')
    def _print_shortcut(self,ev):
        if ev.keysym.lower()!='p' and not (sys.platform=='win32' and ev.keycode==80):return
        if self.busy:return
        if self._print_window and self._print_window.winfo_exists():self._print_window.lift();return 'break'
        if self.grab_current() or ev.widget.winfo_toplevel()!=self:return
        self.safe(self.print_studio);return 'break'
    def open(self,path=None):
        super().open(path)
        if self.doc and getattr(self,'canvas',None) and self.canvas.winfo_exists():self.canvas.focus_set()
    def build(self):
        if self._speech_session:self.stop_audio()
        super().build();style=ttk.Style(self);style.map('TCombobox',fieldbackground=[('readonly',self.panel)],foreground=[('readonly',self.fg)],selectbackground=[('readonly',self.panel)],selectforeground=[('readonly',self.fg)]);side=self.winfo_children()[0]
        self.button(side,self.tr('พิมพ์เอกสาร','Print'),self.print_studio,anchor='w',icon_key='print',icon_size=23).pack(fill='x',padx=12,pady=1)
        self.button(side,self.tr('ตรวจสอบระบบ','Diagnostics'),self.diagnostics,anchor='w',icon_key='settings',icon_size=23).pack(fill='x',padx=12,pady=1)
        self.button(side,self.tr('เครื่องมือเพิ่มเติม','More tools'),self.advanced_tools,anchor='w',icon_key='organize',icon_size=20).pack(fill='x',padx=12,pady=0)
        # Keep all tools reachable in dashboard even on low-height screens.
        for child in side.winfo_children():
            if isinstance(child,tk.Button) and child.pack_info().get('side')!='bottom':child.configure(pady=1);child.pack_configure(pady=0)
        self.title('PDF REO Studio • Professional Government Edition 0.4.2 Beta')
    def _combo(self,host,values,initial,width=17):
        v=tk.StringVar(value=initial);w=ttk.Combobox(host,textvariable=v,values=values,state='readonly',width=width);return v,w
    def do_ocr(self,indices,done,out=None):
        if out:return super().do_ocr(indices,done,out)
        data=self.snapshot();self.job(lambda:'\n\n'.join(r['text'] for r in p.recognize(data,indices)),done)
    def ocr(self):self.ocr_reader(False)
    def reader(self):self.ocr_reader(True)
    def ocr_reader(self,read=False):
        if not self.get_document():return
        if self._reader_window and self._reader_window.winfo_exists():self._reader_window.lift();return
        data=self.snapshot();current=self.page;n=len(self.doc);source=self.source.stem if self.source else 'document'
        w=self.dialog('REO Smart OCR & Reader','1100x690');self._reader_window=w;w.minsize(950,530)
        # Reserve top and bottom before the expanding text area.
        head=self.frame(w,self.bg);head.pack(side='top',fill='x',padx=14,pady=7);self.label(head,'Smart OCR & Reader',19,True).pack(side='left');self.label(head,f'{source}  •  {n} หน้า',fg=self.muted).pack(side='right')
        controls=self.frame(w);controls.pack(side='top',fill='x',padx=12,pady=3)
        provider,cb=self._combo(controls,['Offline quality','Offline auto','Offline block','Offline sparse','Gemini Vision','Hybrid'],'Offline quality',18);cb.grid(row=0,column=0,padx=4,pady=4)
        dpi,c=self._combo(controls,['150','200','300','400','600'],'300',7);c.grid(row=0,column=1,padx=4);self.label(controls,'DPI',9).grid(row=0,column=2)
        lang,c=self._combo(controls,['tha+eng','tha','eng'],'tha+eng',9);c.grid(row=0,column=3,padx=4)
        rotation,c=self._combo(controls,['0','90','180','270'],'0',6);c.grid(row=0,column=4,padx=4);self.label(controls,'หมุน °',9).grid(row=0,column=5)
        clean=tk.BooleanVar(value=False);tk.Checkbutton(controls,text='เพิ่มความคมชัด',variable=clean,bg=self.panel,fg=self.fg,selectcolor=self.panel,activebackground=self.panel,activeforeground=self.fg).grid(row=0,column=6,padx=4)
        scope=tk.StringVar(value='Current');self.label(controls,'หน้า (Current / All / 1-3,5)',9).grid(row=1,column=0,padx=4);tk.Entry(controls,textvariable=scope,width=14).grid(row=1,column=1,columnspan=2,sticky='ew',padx=4)
        status=tk.StringVar(value='เลือก OCR เพื่อเริ่ม');self.label(w,textvariable=status,fg=self.muted,wraplength=1000,justify='left').pack(side='bottom',fill='x',padx=12,pady=3)
        footer=self.frame(w);footer.pack(side='bottom',fill='x',padx=12,pady=5)
        audio=self.frame(w);audio.pack(side='bottom',fill='x',padx=12,pady=5)
        main=self.frame(w,self.bg);main.pack(fill='both',expand=True,padx=12,pady=4);main.columnconfigure(0,weight=1,uniform='read');main.columnconfigure(1,weight=1,uniform='read');main.rowconfigure(1,weight=1)
        self.label(main,'ต้นฉบับ / Original',12,True).grid(row=0,column=0,sticky='w');self.label(main,'ข้อความ OCR (แก้ไขได้) / Editable text',12,True).grid(row=0,column=1,sticky='w')
        preview=self.frame(main);preview.grid(row=1,column=0,sticky='nsew',padx=(0,5));image=tk.Label(preview,bg=self.panel);image.pack(fill='both',expand=True)
        textframe=self.frame(main);textframe.grid(row=1,column=1,sticky='nsew');t=self.text_widget(textframe,height=1);ys=ttk.Scrollbar(textframe,command=t.yview);ys.pack(side='right',fill='y');t.configure(yscrollcommand=ys.set);t.pack(fill='both',expand=True)
        pg=tk.IntVar(value=current+1);nav=self.frame(preview);nav.pack(fill='x');self.label(nav,'หน้า').pack(side='left');spin=ttk.Spinbox(nav,from_=1,to=n,textvariable=pg,width=6);spin.pack(side='left')
        def show_preview():
            try:
                with fitz.open(stream=data,filetype='pdf') as d:im=p.page_image(d[pg.get()-1],150,int(rotation.get()),clean.get())
                im.thumbnail((max(150,preview.winfo_width()-12),max(120,preview.winfo_height()-45)));image.image=ImageTk.PhotoImage(im,master=w);image.configure(image=image.image)
            except Exception as ex:status.set(str(ex))
        self.button(nav,'ดูหน้า',show_preview).pack(side='left');self.button(nav,'←',lambda:(pg.set(max(1,pg.get()-1)),show_preview())).pack(side='left');self.button(nav,'→',lambda:(pg.set(min(n,pg.get()+1)),show_preview())).pack(side='left');w.after(100,show_preview)
        results=[];ready=[False];voice,voicebox=self._combo(audio,['Bundled Thai','Windows Thai'],'Bundled Thai',14);voicebox.pack(side='left',padx=3)
        rate,ratebox=self._combo(audio,['-2','-1','0','1','2'],'0',4);ratebox.pack(side='left');self.label(audio,'Speed',9).pack(side='left')
        volume=tk.IntVar(value=80);duration=[0.0];timeline=tk.StringVar(value='00:00 / 00:00');progress=ttk.Progressbar(footer,length=100,maximum=100);progress.pack(side='right',padx=4);self.label(footer,textvariable=timeline,size=9).pack(side='right')
        def value():
            try:return t.get('sel.first','sel.last').strip()
            except tk.TclError:return t.get('1.0','end-1c').strip()
        def settext(rows):
            if not w.winfo_exists():return
            results[:]=rows;t.delete('1.0','end');t.insert('1.0','\n\n'.join((f'--- หน้า {r["page"]} ---\n' if len(rows)>1 else '')+r['text'] for r in rows));ready[0]=any(r['text'].strip() for r in rows)
            status.set('OCR เสร็จ • '+ ' | '.join(f'หน้า {r["page"]}: '+(f'confidence {r["confidence"]} (ไม่ใช่ความแม่นยำ)' if r['confidence'] is not None else 'Gemini — ตรวจสอบต้นฉบับ') for r in rows[:8])+ (' • ...' if len(rows)>8 else '')+' • กดเล่นได้หลังตรวจแก้' if ready[0] else 'ไม่พบข้อความ กรุณาลองหมุนภาพ/เปลี่ยนโหมด')
        def start_ocr():
            def execute():
                idx=p.page_selection(scope.get(),n,pg.get()-1);mode=provider.get();d=int(dpi.get());l=lang.get();r=int(rotation.get());c=clean.get();key=self.ai_key;model=self.model
                if mode in ('Gemini Vision','Hybrid'):
                    if not self.ai_enabled or not key:return mb.showwarning('Gemini','เปิด Cloud AI และกรอก API Key ใน AI Setup ก่อน',parent=w)
                    if not mb.askyesno('Cloud OCR',f'ส่งภาพต้นฉบับ {len(idx)} หน้าไป Google Gemini? ห้ามส่งเอกสารลับหรือข้อมูลส่วนบุคคลที่ไม่ได้รับอนุญาต Free Tier อาจใช้ข้อมูลปรับปรุงบริการ',parent=w,default='no'):return
                self.stop_audio();ready[0]=False;status.set('กำลัง OCR...');self.job(lambda:p.recognize(data,idx,mode,d,l,r,c,key,model),settext)
            self.safe(execute)
        self.button(controls,'เริ่ม OCR',start_ocr,True,icon_key='ocr').grid(row=1,column=3,columnspan=2,sticky='ew',padx=4,pady=4)
        self.button(controls,'AI Setup',self.ai_setup).grid(row=1,column=5,columnspan=2,padx=4)
        def alternative():
            alt=[f'หน้า {r["page"]}\n'+ '\n\n'.join(r['alternatives']) for r in results if r['alternatives']]
            if not alt:return mb.showinfo('OCR','ไม่มีผลทางเลือกสำหรับโหมดนี้',parent=w)
            q=self.dialog('ผล OCR ทางเลือก','700x500');a=self.text_widget(q);a.pack(fill='both',expand=True);a.insert('1.0','\n\n'.join(alt))
        self.button(footer,'คัดลอก',lambda:(self.clipboard_clear(),self.clipboard_append(value()))).pack(side='left',padx=2)
        def export_text():
            path=self.dest('.txt','REO_OCR');
            if path:self.safe(lambda:e.fresh(path).write_text(t.get('1.0','end-1c'),encoding='utf-8-sig'))
        def export_word():
            path=self.dest('.docx','REO_OCR');val=t.get('1.0','end-1c')
            if path:
                def write():
                    from docx import Document
                    dest=e.fresh(path);doc=Document()
                    for line in val.splitlines():doc.add_paragraph(line)
                    doc.save(dest)
                self.safe(write)
        def searchable():
            def execute():
                idx=p.page_selection(scope.get(),n,pg.get()-1);path=self.dest(initial=source+'_searchable');d=int(dpi.get());l=lang.get()
                if path and mb.askyesno('Searchable PDF','สร้างสำเนาจากภาพด้วย Tesseract (ไม่ใช่ข้อความที่แก้หรือ Gemini) ฟอร์ม ลิงก์ และ Annotation จะถูกแปลงเป็นภาพ',parent=w):self.job(lambda:e.ocr_snapshot(data,idx,dpi=d,lang=l,out=path),lambda _:mb.showinfo('PDF','บันทึกแล้ว '+path,parent=w))
            self.safe(execute)
        for label,fn in [('TXT',export_text),('Word',export_word),('ผลทางเลือก',alternative),('Searchable PDF',searchable)]:self.button(footer,label,fn).pack(side='left',padx=2)
        def get_audio():
            if self._player is None:
                import pygame
                pygame.mixer.init();self._player=pygame.mixer.music
            return self._player
        def play(export=False,test=False):
            if not test and not ready[0]:return mb.showwarning('Reader','กรุณา OCR ให้เสร็จก่อนเล่นเสียง',parent=w)
            val='สวัสดีค่ะ นี่คือการทดสอบเสียงภาษาไทย' if test else value();v=voice.get();r=int(rate.get());vol=volume.get()/100
            if not val.strip():return mb.showwarning('Reader','ไม่มีข้อความสำหรับอ่าน',parent=w)
            if not export and self._audio_state=='paused' and not test:
                self._player.unpause();self._audio_clock=time.monotonic();self._audio_state='playing';status.set('กำลังเล่นเสียงภาษาไทย');return
            if not export and self._audio_state in ('playing','buffering') and not test:return
            if export:
                out=self.dest('.wav','REO_voice')
                if not out:return
                self.stop_audio();status.set('กำลังสร้าง WAV ทุกช่วง...')
                def export_job():
                    try:return True,p.synthesize(val,out,v,r)
                    except Exception as ex:return False,str(ex)
                def export_done(result):
                    ok,msg=result
                    if not w.winfo_exists():return
                    status.set('บันทึก WAV แล้ว' if ok else 'สร้าง WAV ไม่สำเร็จ: '+msg)
                    (mb.showinfo if ok else mb.showerror)('WAV',msg,parent=w)
                self.job(export_job,export_done);return
            self.stop_audio();duration[0]=0;progress['value']=0
            session={'queue':queue.Queue(),'cancel':threading.Event(),'done':threading.Event(),'folder':Path(tempfile.mkdtemp(prefix='reo_voice_')),'pending':[],'finished':False,'played':0,'received':0,'total_seconds':0.,'current_seconds':0.,'completed_seconds':0.,'error':None}
            self._speech_session=session;self._audio_state='buffering';status.set('กำลังเตรียมเสียงช่วงแรก • เริ่มเล่นทันทีเมื่อพร้อม')
            def worker():
                try:
                    for path in p.speech_parts(val,session['folder'],v,r,session['cancel']):
                        if session['cancel'].is_set():break
                        session['queue'].put(('part',path))
                except Exception as ex:session['queue'].put(('error',str(ex)))
                finally:
                    session['queue'].put(('done',None));session['done'].set()
                    if session['cancel'].is_set():shutil.rmtree(session['folder'],ignore_errors=True)
            threading.Thread(target=worker,daemon=True).start()
        def pause():
            if self._audio_state=='playing':self._player.pause();self._audio_elapsed+=time.monotonic()-self._audio_clock;self._audio_state='paused';status.set('พักเสียง • กดเล่น / ต่อ เพื่ออ่านต่อ')
        def stop():self.stop_audio();progress['value']=0;duration[0]=0;status.set('หยุดเสียงแล้ว • กดเล่นเพื่อเริ่มใหม่')
        for label,fn in [('▶ เล่น / ต่อ',play),('Ⅱ พัก',pause),('■ หยุด',stop),('WAV',lambda:play(True)),('ทดสอบเสียง',lambda:play(test=True))]:self.button(audio,label,fn,label.startswith('▶')).pack(side='left',padx=2)
        def change_volume(v):
            if self._player:self._player.set_volume(float(v)/100)
        tk.Scale(footer,from_=0,to=100,variable=volume,orient='horizontal',command=change_volume,length=90,bg=self.panel,fg=self.fg,highlightthickness=0).pack(side='right');self.label(footer,'เสียง / Volume',9).pack(side='right')
        def tick():
            if not w.winfo_exists():return
            session=self._speech_session
            if session:
                try:
                    while True:
                        kind,payload=session['queue'].get_nowait()
                        if kind=='part':
                            with wave.open(payload,'rb') as wav:secs=wav.getnframes()/wav.getframerate()
                            session['pending'].append((payload,secs));session['received']+=1;session['total_seconds']+=secs
                        elif kind=='error':session['error']=payload
                        else:session['finished']=True
                except queue.Empty:pass
                try:
                    if session['error']:
                        msg=session['error'];self.stop_audio();status.set('สร้างเสียงไม่สำเร็จ: '+msg);mb.showerror('Audio',msg+'\nลองเลือก Windows Thai หรืออ่านข้อความสั้นลง',parent=w)
                    else:
                        if self._audio_state=='playing' and not self._player.get_busy():
                            self._player.unload();session['completed_seconds']+=session['current_seconds'];self._audio_elapsed=0;self._audio_state='buffering'
                        if self._audio_state=='buffering':
                            if session['pending']:
                                path,secs=session['pending'].pop(0);player=get_audio();player.load(path);player.set_volume(volume.get()/100);player.play();session['played']+=1;session['current_seconds']=secs;self._audio_clock=time.monotonic();self._audio_elapsed=0;self._audio_state='playing'
                            elif session['finished']:
                                secs=session['completed_seconds'];self.stop_audio();duration[0]=secs;self._audio_elapsed=secs;status.set('เล่นเสียงจบแล้ว')
                            else:status.set('กำลังเตรียมเสียงช่วงถัดไป...')
                        if self._speech_session is session and self._audio_state=='playing':status.set(f'กำลังเล่นช่วง {session["played"]} • สร้างแล้ว {session["received"]} ช่วง'+(' • ครบแล้ว' if session['finished'] else ' • กำลังสร้างช่วงต่อไป'))
                except Exception as ex:self.stop_audio();status.set('เล่นเสียงไม่ได้: '+str(ex));mb.showerror('Audio',str(ex),parent=w)
            session=self._speech_session
            elapsed=self._audio_elapsed+(time.monotonic()-self._audio_clock if self._audio_state=='playing' else 0)
            if session:
                elapsed=session['completed_seconds']+(min(session['current_seconds'],elapsed) if self._audio_state in ('playing','paused') else 0);duration[0]=session['total_seconds']
            def fmt(x):return f'{int(x)//60:02}:{int(x)%60:02}'
            timeline.set(fmt(min(elapsed,duration[0]))+' / '+(fmt(duration[0]) if not session or session['finished'] else '...'));progress['value']=min(100,elapsed/max(.01,duration[0])*100);w.after(150,tick)
        def close():
            if self.busy:return mb.showinfo('Reader','กำลังประมวลผล กรุณารอให้เสร็จ',parent=w)
            self.stop_audio();w.destroy();self._reader_window=None
        w.protocol('WM_DELETE_WINDOW',close);tick()
        if read:w.after(200,start_ocr)
    def stop_audio(self):
        if self._player:
            try:self._player.stop();self._player.unload()
            except Exception:pass
        self._audio_state='stopped';self._audio_elapsed=0
        if self._audio_dir:
            try:self._audio_dir.cleanup()
            except OSError:pass
            self._audio_dir=None
        session=self._speech_session;self._speech_session=None
        if session:
            session['cancel'].set()
            if session['done'].is_set():shutil.rmtree(session['folder'],ignore_errors=True)
        super().stop_audio()
    def print_studio(self):
        if self._print_window and self._print_window.winfo_exists():self._print_window.lift();self._print_window.focus_set();return
        if not self.get_document():return
        data=self.snapshot();n=len(self.doc);current=self.page;w=self.dialog('REO Print Studio','1160x740');self._print_window=w;w.minsize(780,590)
        w.bind('<Escape>',lambda ev:w.destroy())
        self.label(w,'Print Studio • ตั้งค่าการพิมพ์',20,True).pack(anchor='w',padx=16,pady=8)
        bottom=self.frame(w);bottom.pack(side='bottom',fill='x',padx=12,pady=8)
        printerbar=self.frame(w);printerbar.pack(fill='x',padx=12,pady=4);self.label(printerbar,'เครื่องพิมพ์ / Printer',10,True).pack(anchor='w',padx=8,pady=(4,0))
        printer,pc=self._combo(printerbar,[],'',50);pc.pack(fill='x',padx=8,pady=4)
        printer_status=tk.StringVar(value='กำลังค้นหาเครื่องพิมพ์ Windows...');printer_label=self.label(printerbar,textvariable=printer_status,fg=self.muted,size=9,justify='left',wraplength=1000);printer_label.pack(anchor='w',padx=8,pady=(0,4));printerbar.bind('<Configure>',lambda ev:printer_label.configure(wraplength=max(200,ev.width-20)))
        layout=tk.PanedWindow(w,orient='horizontal',bg=self.edge,sashwidth=9,sashrelief='raised',showhandle=True,opaqueresize=True);layout.pack(fill='both',expand=True,padx=12,pady=4)
        left_host=self.frame(layout);right=self.frame(layout);layout.add(left_host,minsize=245,width=335);layout.add(right,minsize=230,stretch='always')
        lc=tk.Canvas(left_host,bg=self.panel,highlightthickness=0);ls=ttk.Scrollbar(left_host,command=lc.yview);ls.pack(side='right',fill='y');lc.pack(fill='both',expand=True);lc.configure(yscrollcommand=ls.set);left=self.frame(lc);lid=lc.create_window(0,0,window=left,anchor='nw');left.bind('<Configure>',lambda ev:lc.configure(scrollregion=lc.bbox('all')));lc.bind('<Configure>',lambda ev:lc.itemconfigure(lid,width=ev.width))
        self.label(left,'ลากเส้นแบ่งด้านข้างเพื่อปรับความกว้าง',9,fg=self.muted,wraplength=210).pack(anchor='w',padx=8,pady=3)
        fields={}
        def combo(label,values,initial):
            r=self.frame(left);r.pack(fill='x',padx=8,pady=4);self.label(r,label,10,True).pack(side='left');v,c=self._combo(r,values,initial,11);c.pack(side='right',fill='x',expand=True,padx=(6,0));fields[label]=v;return v,c
        paper,_=combo('กระดาษ / Paper',list(p.PAPERS),'A4');orientation,_=combo('แนว / Orientation',['Portrait','Landscape'],'Portrait');nup,_=combo('หน้าต่อแผ่น / N-up',['1','2','4','6','9','16'],'1');scale,_=combo('ขนาด / Scale',['Fit','Actual','Shrink'],'Fit');parity,_=combo('หน้าคู่คี่ / Parity',['All','Odd','Even'],'All');duplex,_=combo('สองด้าน / Duplex',['Simplex','Vertical','Horizontal'],'Simplex')
        scope=tk.StringVar(value='All');copies=tk.IntVar(value=1);margin=tk.IntVar(value=8);gray=tk.BooleanVar(value=True);notes=tk.BooleanVar(value=True);reverse=tk.BooleanVar(value=False)
        row=self.frame(left);row.pack(fill='x',padx=8,pady=5);self.label(row,'หน้า').grid(row=0,column=0);tk.Entry(row,textvariable=scope,width=15).grid(row=0,column=1);self.label(row,'ชุด').grid(row=1,column=0);ttk.Spinbox(row,from_=1,to=99,textvariable=copies,width=6).grid(row=1,column=1,sticky='w');self.label(row,'ขอบ mm').grid(row=2,column=0);ttk.Spinbox(row,from_=0,to=40,textvariable=margin,width=6).grid(row=2,column=1,sticky='w')
        for label,var in [('ขาวดำ / Grayscale',gray),('พิมพ์โน้ตและไฮไลต์',notes),('ย้อนลำดับ / Reverse',reverse)]:tk.Checkbutton(left,text=label,variable=var,bg=self.panel,fg=self.fg,selectcolor=self.panel,activebackground=self.panel,activeforeground=self.fg).pack(anchor='w',padx=8)
        preview=tk.Label(right,bg=self.panel);preview.pack(fill='both',expand=True);nav=self.frame(right);nav.pack(fill='x');info=tk.StringVar(value='');self.label(nav,textvariable=info).pack(side='left');page=[0]
        def settings():return dict(paper=paper.get(),landscape=orientation.get()=='Landscape',nup=int(nup.get()),scale=scale.get(),margin=margin.get(),gray=gray.get(),annotations=notes.get())
        def selection():return p.page_selection(scope.get(),n,current,parity.get(),reverse.get())
        def render(delta=0):
            try:
                s=settings();idx=selection();num=(len(idx)+s['nup']-1)//s['nup'];page[0]=max(0,min(num-1,page[0]+delta));start=page[0]*s['nup']
                with fitz.open(stream=data,filetype='pdf') as d:im=p.print_sheet(d,idx[start:start+s['nup']],**s,dpi=150)
                im.thumbnail((max(200,right.winfo_width()-20),max(200,right.winfo_height()-50)));preview.image=ImageTk.PhotoImage(im,master=w);preview.configure(image=preview.image);info.set(f'แผ่น {page[0]+1}/{num} • {len(idx)} หน้า • {s["paper"]}')
            except Exception as ex:info.set(str(ex))
        for label,delta in [('←',-1),('→',1),('อัปเดตพรีวิว',0)]:self.button(nav,label,lambda d=delta:render(d)).pack(side='right',padx=2)
        pending_render=[None]
        def schedule_render(*args):
            if pending_render[0]:w.after_cancel(pending_render[0])
            pending_render[0]=w.after(180,lambda:(pending_render.__setitem__(0,None),render()))
        for v in list(fields.values())+[scope,margin,gray,notes,reverse]:v.trace_add('write',schedule_render)
        # Update on sash release or window resize, not continuously while dragging.
        layout.bind('<ButtonRelease-1>',schedule_render);w.bind('<Configure>',lambda ev:schedule_render() if ev.widget==w else None)
        def pdf():
            def run():
                idx=selection();s=settings();out=self.dest(initial='REO_print_layout')
                if out:self.job(lambda:p.print_pdf(data,idx,s,out))
            self.safe(run)
        def send():
            def run():
                idx=selection();s=settings();name=printer.get();c=copies.get();d=duplex.get()
                if not name:raise ValueError('กรุณาเลือกเครื่องพิมพ์')
                if any(x in name.lower() for x in ('onenote','xps','print to pdf','fax')):return mb.showinfo('Print','เครื่องพิมพ์ที่เลือกเป็นเครื่องพิมพ์เสมือน กรุณาเลือกเครื่องพิมพ์จริง หรือใช้บันทึก PDF ตามพรีวิว',parent=w)
                if not mb.askyesno('Print',f'ส่ง {len(idx)} หน้า จำนวน {c} ชุด ไปยัง {name}?',parent=w):return
                self.job(lambda:p.print_windows(data,idx,s,name,c,d),lambda msg:mb.showinfo('Print',msg,parent=w))
            self.safe(run)
        default_name=['']
        def selected_printer(*args):
            name=printer.get()
            virtual=any(x in name.lower() for x in ('onenote','xps','print to pdf','fax'))
            printer_status.set(('เลือก: '+name+(' • เครื่องพิมพ์เริ่มต้นของ Windows' if name==default_name[0] else '')+(' • เครื่องพิมพ์เสมือน' if virtual else '')) if name else 'กรุณาเลือกเครื่องพิมพ์ • หากไม่พบ ให้เพิ่มใน Windows Settings')
        printer.trace_add('write',selected_printer)
        def refresh_printers():
            def done(info):
                if not w.winfo_exists():return
                values=info['names'];default_name[0]=info['default'];pc.configure(values=values);printer.set(p.preferred_printer(info,printer.get()))
                if not values:printer_status.set('ไม่พบเครื่องพิมพ์ Windows — ยังบันทึก PDF ได้')
            self.job(p.printer_info,done)
        self.button(bottom,'ค้นหาเครื่องพิมพ์',refresh_printers).pack(side='left');self.button(bottom,'บันทึก PDF ตามพรีวิว',pdf).pack(side='right',padx=5);self.button(bottom,'พิมพ์ / Print',send,True,icon_key='print').pack(side='right');self.label(bottom,'ขอบจริงขึ้นอยู่กับ Driver • Actual อาจตัดขอบ',fg=self.muted,size=9).pack(side='left',padx=6)
        w.after(150,render)
        if sys.platform=='win32':w.after(300,refresh_printers)
        else:printer_status.set('ตรวจสอบเครื่องพิมพ์ได้บน Windows เท่านั้น')
        w.focus_set()
    def diagnostics(self):
        w=self.dialog('REO System Diagnostics','720x520');self.label(w,'System Diagnostics',20,True).pack(anchor='w',padx=15,pady=8);bottom=self.frame(w);bottom.pack(side='bottom',fill='x',padx=12,pady=8);t=self.text_widget(w,height=1);t.pack(fill='both',expand=True,padx=12,pady=5)
        def check():
            def worker():
                lines=[f'PDF engine: {fitz.VersionBind}',f'Platform: {sys.platform}',f'Tesseract: {bool(e.ocr_exe())}',f'PyThaiTTS installed: {bool(importlib.util.find_spec("pythaitts"))}',f'Audio library installed: {bool(importlib.util.find_spec("pygame"))}',f'LibreOffice: {bool(shutil.which("soffice") or (Path(os.environ.get("ProgramFiles","C:/Program Files"))/"LibreOffice/program/soffice.exe").exists())}']
                if e.ocr_exe():
                    try:exe,extra=p.tess_args();langs=p.run_process(exe+extra+['--list-langs']);lines.append('Thai model: '+str('tha' in langs.splitlines()))
                    except Exception:lines.append('OCR language check failed')
                if sys.platform=='win32':
                    try:lines.append('Printers detected: '+str(len(p.printer_list())))
                    except Exception:lines.append('Printer check failed')
                    try:lines.append('Thai SAPI voices: '+str(bool(json.loads(p.powershell('windows_voice.ps1','-List',timeout=30)))))
                    except Exception:lines.append('Windows Thai voice check failed')
                return '\n'.join(lines)+'\nNo document content or API key included.'
            def done(s):
                if w.winfo_exists():t.delete('1.0','end');t.insert('1.0',s+'\nFont: '+self.family+'\nCloud AI enabled: '+str(self.ai_enabled))
            self.job(worker,done)
        def export():
            path=self.dest('.txt','REO_diagnostics')
            if path:self.safe(lambda:e.fresh(path).write_text(t.get('1.0','end-1c'),encoding='utf-8'))
        self.button(bottom,'ตรวจสอบระบบ',check,True).pack(side='left');self.button(bottom,'ส่งออกรายงาน',export).pack(side='left',padx=5);self.button(bottom,'ตั้งค่า AI',self.ai_setup).pack(side='right');check()
    def advanced_tools(self):
        self.menu_dialog('เครื่องมือ PDF เพิ่มเติม / More tools',[
            ('สร้าง PDF เปล่า / Create PDF',self.create_pdf),('ครอบตัดหน้าปัจจุบัน / Crop',self.crop_current),('แทนที่หน้า / Replace page',self.replace_current),('ดึงรูปภาพ / Extract images',self.export_images),('รวม Annotation ลงหน้า / Flatten',self.flatten_pdf),('ปรับภาพสแกน / Scan cleaner',self.clean_scan),('ที่คั่นหน้า / Bookmarks',self.bookmarks),('กรอกแบบฟอร์มข้อความ / Fill text fields',self.form_fields)])
    def create_pdf(self):
        out=self.dest(initial='REO_new');
        if not out:return
        with fitz.open() as d:d.new_page(width=595.28,height=841.89);e.save(d,out)
        self.open(out)
    def crop_current(self):
        if not self.get_document():return
        if self.view!='editor':self.editor()
        from tkinter import simpledialog
        mm=simpledialog.askfloat('Crop','ตัดขอบทั้งสี่ด้าน (มม.) — ไม่ใช่การปกปิดข้อมูลถาวร',initialvalue=5,minvalue=0,maxvalue=100,parent=self)
        if mm is not None:self.edit(lambda:p.crop_page(self.doc,self.page,mm))
    def replace_current(self):
        if not self.get_document():return
        if self.view!='editor':self.editor()
        from tkinter import simpledialog
        path=self.choose();
        if not path:return
        with e.open_pdf(path) as d:n=len(d)
        page=simpledialog.askinteger('Replace','เลขหน้าจากไฟล์ใหม่',initialvalue=1,minvalue=1,maxvalue=n,parent=self)
        if page is not None and mb.askyesno('Replace','แทนที่หน้าปัจจุบันพร้อมเนื้อหาเดิมทั้งหมด?',parent=self):self.edit(lambda:p.replace_page(self.doc,self.page,path,page-1))
    def export_images(self):
        if not self.get_document():return
        from tkinter import filedialog
        folder=filedialog.askdirectory(parent=self);data=self.snapshot()
        if folder:self.job(lambda:p.extract_images(data,folder))
    def flatten_pdf(self):
        if not self.get_document():return
        if self.view!='editor':self.editor()
        if mb.askyesno('Flatten','รวม Annotation และช่องแบบฟอร์มลงในเนื้อหาหน้า ทุกหน้า? สำเนาที่ได้จะไม่สามารถแก้ Annotation แยกได้อีก',parent=self):self.edit(lambda:self.doc.bake(annots=True,widgets=True))
    def clean_scan(self):
        if not self.get_document():return
        out=self.dest(initial='REO_clean_scan');data=self.snapshot();indices=list(range(len(self.doc)))
        if out and mb.askyesno('Scan cleaner','สร้าง PDF ภาพขาวดำเพิ่มความคมชัดทุกหน้า (ไม่รักษาชั้นข้อความ ลิงก์ ฟอร์ม หรือ Annotation) ใช่หรือไม่?',parent=self):self.job(lambda:p.cleaned_pdf(data,indices,out))
    def bookmarks(self):
        if not self.get_document():return
        if self.view!='editor':self.editor()
        w=self.dialog('Bookmarks / ที่คั่นหน้า','680x500');self.label(w,'สารบัญ / Bookmarks',18,True).pack(anchor='w',padx=12,pady=8);bar=self.frame(w);bar.pack(side='bottom',fill='x',padx=10,pady=8);lst=tk.Listbox(w,bg=self.panel,fg=self.fg,selectbackground=self.accent,font=(self.family,11));lst.pack(fill='both',expand=True,padx=12,pady=5);rows=[]
        def refresh():
            rows[:]=self.doc.get_toc();lst.delete(0,'end')
            for level,title,page in rows:lst.insert('end','  '*(level-1)+f'{title}  →  {page}')
        def go():
            if lst.curselection():
                pg=rows[lst.curselection()[0]][2]
                if pg>0:self.goto(pg-1);w.destroy()
        def add():
            title=self.ask_text('ชื่อที่คั่นหน้า','')
            if title and title.strip():self.edit(lambda:self.doc.set_toc(rows+[[1,title.strip(),self.page+1]]));refresh()
        self.button(bar,'เปิดหน้า',go).pack(side='left');self.button(bar,'เพิ่มที่คั่นหน้าปัจจุบัน',add,True).pack(side='left',padx=5);lst.bind('<Double-Button-1>',lambda _:go());refresh()
    def form_fields(self):
        if not self.get_document():return
        if self.view!='editor':self.editor()
        w=self.dialog('PDF Form Filler','740x500');self.label(w,'ช่องข้อความแบบฟอร์ม • หน้าปัจจุบัน',18,True).pack(anchor='w',padx=12,pady=8);bar=self.frame(w);bar.pack(side='bottom',fill='x',padx=12,pady=8);fields=[];lst=tk.Listbox(w,bg=self.panel,fg=self.fg,font=(self.family,11));lst.pack(fill='both',expand=True,padx=12,pady=6)
        idx=self.page
        for widget in self.doc[idx].widgets() or []:
            if widget.field_type==fitz.PDF_WIDGET_TYPE_TEXT and not widget.field_flags&1:fields.append(widget.xref);lst.insert('end',f'{widget.field_name}: {widget.field_value or ""}')
        if not fields:self.label(bar,'ไม่พบช่องกรอกข้อความ AcroForm ที่แก้ได้',fg=self.muted).pack(side='left')
        def change():
            if not lst.curselection():return
            xref=fields[lst.curselection()[0]];pg=self.doc[idx];widget=pg.load_widget(xref);value=self.ask_text(widget.field_name,widget.field_value or '')
            if value is not None:
                def edit():
                    pg=self.doc[idx];wd=pg.load_widget(xref);wd.field_value=value;wd.update()
                self.edit(edit);w.destroy()
        self.button(bar,'แก้ไขช่องที่เลือก',change,True).pack(side='right');lst.bind('<Double-Button-1>',lambda _:change())
