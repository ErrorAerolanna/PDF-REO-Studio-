"""Desktop UI smoke; no live API, no physical printer, no actual audio device needed."""
import os,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from app import Studio
import fitz,pro_engine as p

def walk(w):
    for c in w.winfo_children():yield c;yield from walk(c)
def button(w,text):return next(c for c in walk(w) if isinstance(c,tk.Button) and c.cget('text')==text)
def flush(a,seconds=.3):
    until=time.monotonic()+seconds
    while time.monotonic()<until:a.update();time.sleep(.01)
with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td
    f=Path(td)/'sample.pdf'
    with fitz.open() as d:
        for i in range(4):
            pg=d.new_page();pg.insert_text((50,70),f'REO DOCUMENT  /  {i+1}',fontsize=22);pg.insert_text((50,110),'Official document sample',fontsize=14)
            for j in range(12):pg.insert_text((50,150+j*22),'Sample text for print layout and OCR verification.',fontsize=11)
        d.save(f)
    a=Studio();a.geometry('1200x650');a.update();a.open(str(f));a.update()
    a.ocr();flush(a);w=a._reader_window
    # verify controls survive a small window and don't depend on the text widget.
    for label in ['▶ เล่น / ต่อ','Ⅱ พัก','■ หยุด','ทดสอบเสียง','เริ่ม OCR']:
        b=button(w,label);assert b.winfo_ismapped(),label;assert b.winfo_rootx()+b.winfo_width()<=w.winfo_rootx()+w.winfo_width()+2,label;assert b.winfo_rooty()+b.winfo_height()<=w.winfo_rooty()+w.winfo_height()+2,label
    # Exercise real OCR worker with a small document (skip if core-only).
    if p.e.ocr_exe():
        button(w,'เริ่ม OCR').invoke();until=time.monotonic()+30
        while a.busy and time.monotonic()<until:flush(a,.1)
        assert not a.busy
        assert any('REO DOCUMENT' in c.get('1.0','end') for c in walk(w) if isinstance(c,tk.Text))
    if os.getenv('REO_SCREENSHOTS'):
        from PIL import ImageGrab;ImageGrab.grab().save(Path(os.environ['REO_SCREENSHOTS'])/'REO_v042_ocr.png')
    # Mock the audio device and speech engine, not button behavior.
    import wave
    class Player:
        busy=False
        def load(self,path):assert Path(path).exists()
        def set_volume(self,v):pass
        def play(self):self.busy=True
        def pause(self):self.busy=False
        def unpause(self):self.busy=True
        def stop(self):self.busy=False
        def unload(self):pass
        def get_busy(self):return self.busy
    def fake_synth(text,out,*args):
        with wave.open(out,'wb') as wav:wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(8000);wav.writeframes(b'\0\0'*8000)
        return out
    def fake_parts(text,folder,*args):
        yield fake_synth(text,str(Path(folder)/'part.wav'))
    a._player=Player();p.speech_parts=fake_parts;button(w,'ทดสอบเสียง').invoke()
    until=time.monotonic()+10
    while a._audio_state=='buffering' and time.monotonic()<until:flush(a,.1)
    assert a._audio_state=='playing';button(w,'Ⅱ พัก').invoke();assert a._audio_state=='paused'
    # resume uses OCR-ready text; test when actual OCR ran
    if p.e.ocr_exe():button(w,'▶ เล่น / ต่อ').invoke();assert a._audio_state=='playing'
    button(w,'■ หยุด').invoke();assert a._audio_state=='stopped' and a._audio_dir is None
    w.destroy();a._reader_window=None
    a.focus_force();a.canvas.focus_set();a.update();a.canvas.event_generate('<Control-KeyPress-p>');flush(a);w=a._print_window;assert w and w.winfo_exists(), 'Ctrl+P failed';button(w,'อัปเดตพรีวิว').invoke();a.update()
    assert button(w,'พิมพ์ / Print').winfo_ismapped();assert button(w,'บันทึก PDF ตามพรีวิว').winfo_ismapped();assert any(getattr(c,'image',None) for c in walk(w) if isinstance(c,tk.Label))
    pane=next(c for c in walk(w) if isinstance(c,tk.PanedWindow));before=pane.sash_coord(0)[0];pane.sash_place(0,before+70,0);flush(a);assert pane.sash_coord(0)[0]>before
    if os.getenv('REO_SCREENSHOTS'):
        from PIL import ImageGrab;ImageGrab.grab().save(Path(os.environ['REO_SCREENSHOTS'])/'REO_v042_print.png')
    w.destroy();a.dirty=False;a.quit_app()
print('GUI PASS: OCR workspace, visible playback controls, print preview')
