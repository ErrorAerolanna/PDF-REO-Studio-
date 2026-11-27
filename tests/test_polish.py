from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz, pytest
from exports import export_word, export_tables
from polish import Polish

def test_word_export(tmp_path):
    from docx import Document
    with fitz.open() as d:
        d.new_page().insert_text((40,50),'Official document');d.new_page().insert_text((40,50),'Second page');data=d.tobytes()
    out=tmp_path/'export.docx';export_word(data,out);text='\n'.join(p.text for p in Document(out).paragraphs);assert 'Official document' in text and 'Second page' in text
    with pytest.raises(FileExistsError):export_word(data,out)

def test_table_export(tmp_path):
    from openpyxl import load_workbook
    with fitz.open() as d:
        p=d.new_page()
        for x in [40,140,240]:p.draw_line((x,40),(x,130))
        for y in [40,70,100,130]:p.draw_line((40,y),(240,y))
        for i,row in enumerate([['Item','Value'],['Paper','10'],['Pen','=1+1']]):
            for j,value in enumerate(row):p.insert_text((45+j*100,60+i*30),value)
        data=d.tobytes()
    out=tmp_path/'export.xlsx';export_tables(data,out);w=load_workbook(out);s=w.active;assert s['A2'].value=='Paper';assert s['B3'].value=='=1+1';assert s['B3'].data_type=='s';w.close()

def test_empty_exports(tmp_path):
    with fitz.open() as d:d.new_page();data=d.tobytes()
    for fn,ext in [(export_word,'docx'),(export_tables,'xlsx')]:
        out=tmp_path/('empty.'+ext)
        with pytest.raises(ValueError):fn(data,out)
        assert not out.exists()

def test_target_validation():
    assert Polish.validate_target('2.5')==2.5
    for v in ('nan','-1','10001','bad'):
        with pytest.raises(ValueError):Polish.validate_target(v)
