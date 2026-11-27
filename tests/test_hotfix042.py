import sys, types, wave, threading
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pro_engine as p

def wav(path,frames=80):
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0\0'*frames)

def test_long_thai_retry_and_join(tmp_path,monkeypatch):
    calls=[];accepted=[];models=[]
    class Model:
        def __init__(self,**kw):models.append(kw)
        def tts(self,text,filename):
            calls.append(text)
            if len(text)>50:raise ValueError('Text produces 600 phonemes; max 510. Split the input into shorter chunks.')
            accepted.append(text);wav(filename)
    monkeypatch.setitem(sys.modules,'pythaitts',types.SimpleNamespace(TTS=Model))
    text='พระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. ๒๕๖๒ '+('ขอให้ตรวจสอบเอกสารและดำเนินการตามกำหนดเวลา '*40)
    out=tmp_path/'voice.wav';p.synthesize(text,out)
    assert ''.join(accepted)==text
    assert len(models)==1 and len(accepted)>10 and any(len(x)>50 for x in calls)
    with wave.open(str(out),'rb') as w:assert w.getnframes()==80*len(accepted)

def test_chunks_preserve_thai_marks():
    text='ก'*119+'ก้'+'เอกสารทดสอบ'*30
    parts=list(p.speech_chunks(text));assert ''.join(parts)==text
    assert all(not p.unicodedata.category(x[0]).startswith('M') for x in parts)

def test_cancel_after_first(tmp_path,monkeypatch):
    class Model:
        def __init__(self,**kw):pass
        def tts(self,text,filename):wav(filename)
    monkeypatch.setitem(sys.modules,'pythaitts',types.SimpleNamespace(TTS=Model))
    cancel=threading.Event();gen=p.speech_parts('ทดสอบ '*300,tmp_path,cancel=cancel)
    assert Path(next(gen)).is_file();cancel.set();assert list(gen)==[]

def test_printer_default_and_refresh():
    info={'names':['OneNote (Desktop)','Brother HL-L2370DN series'],'default':'Brother HL-L2370DN series'}
    assert p.preferred_printer(info)=='Brother HL-L2370DN series'
    assert p.preferred_printer(info,'OneNote (Desktop)')=='OneNote (Desktop)'
    assert p.preferred_printer({'names':['OneNote (Desktop)'],'default':''})==''

def test_printer_info_decode(monkeypatch):
    monkeypatch.setattr(p.sys,'platform','win32')
    monkeypatch.setattr(p,'powershell',lambda *a,**k:'{"names":["OneNote (Desktop)","Printer 1"],"default":"Printer 1"}')
    assert p.printer_list()==['OneNote (Desktop)','Printer 1']
    assert p.printer_info()['default']=='Printer 1'
