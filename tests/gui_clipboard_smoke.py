"""GUI regression for clipboard and theme; synthetic keys only, no network."""
import os, tempfile, sys, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from app import Studio

def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)

with tempfile.TemporaryDirectory() as temp:
    os.environ['LOCALAPPDATA']=temp
    a=Studio();a.update()
    for dark in (True,False):
        if a.dark!=dark:a.theme();a.update()
        a.ai_setup();a.update()
        w=next(c for c in a.winfo_children() if isinstance(c,tk.Toplevel))
        ent=next(c for c in walk(w) if isinstance(c,tk.Entry))
        def btn(text):return next(c for c in walk(w) if isinstance(c,tk.Button) and c.cget('text')==text)
        assert ent.cget('background')==a.panel and ent.cget('foreground')==a.fg
        assert ent.cget('show')=='•'
        a.clipboard_clear();a.clipboard_append('  synthetic-key-123  \n');a.update()
        btn('วาง API Key').invoke();a.update();assert ent.get()=='synthetic-key-123'
        a.clipboard_clear();a.clipboard_append('synthetic-key-456');a.update()
        ent.focus_force();a.update();ent.event_generate('<Control-v>');a.update();assert ent.get()=='synthetic-key-456'
        a.clipboard_clear();a.clipboard_append('synthetic-key-789');a.update();ent.event_generate('<Shift-Insert>');a.update();assert ent.get()=='synthetic-key-789'
        a.clipboard_clear();a.clipboard_append('bad input');a.update();btn('วาง API Key').invoke();a.update();assert ent.get()=='synthetic-key-789'
        check=next(c for c in walk(w) if isinstance(c,tk.Checkbutton) and 'Cloud AI' in c.cget('text'))
        if not a.ai_enabled:check.invoke()
        btn('บันทึก / Apply').invoke();a.update();assert a.ai_key=='synthetic-key-789'
        assert 'synthetic-key' not in (a.pref/'settings.json').read_text()
    a.quit_app()
print('GUI PASS: paste button, Ctrl+V, Shift+Insert, invalid clipboard, both themes, session-only key')
