"""Conservative editable export: text paragraphs / detected tables, not layout reconstruction."""
import fitz
import engine as e
import re, os, tempfile

def atomic_export(out,save):
    p=e.fresh(out);fd,tmp=tempfile.mkstemp(suffix=p.suffix,dir=p.parent);os.close(fd)
    try:
        save(tmp);e.fresh(p);os.replace(tmp,p);return p
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def clean(s):return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',str(s or ''))
def export_word(data, out, indices=None):
    from docx import Document
    d = Document()
    found = False
    with fitz.open(stream=data, filetype='pdf') as src:
        pages = list(range(len(src))) if indices is None else [i for i in indices if 0 <= i < len(src)]
        for k, i in enumerate(pages):
            p = src[i]
            if k:
                d.add_page_break()
            d.add_heading(f'Page {i+1}', level=2)
            text = p.get_text(sort=True).strip()
            found = found or bool(text)
            for line in text.splitlines():
                if line.strip():
                    d.add_paragraph(clean(line))
    if not found:
        raise ValueError('No extractable text. OCR to searchable PDF first.')
    return atomic_export(out, d.save)


def export_tables(data, out, indices=None):
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    w = Workbook()
    w.remove(w.active)
    n = 0
    with fitz.open(stream=data, filetype='pdf') as src:
        pages = list(range(len(src))) if indices is None else [i for i in indices if 0 <= i < len(src)]
        for i in pages:
            p = src[i]
            for j, t in enumerate(p.find_tables().tables):
                rows = t.extract()
                ws = w.create_sheet(f'P{i+1}_T{j+1}')
                n += 1
                for ri, row in enumerate(rows, 1):
                    for ci, value in enumerate(row, 1):
                        c = ws.cell(ri, ci, clean(value))
                        c.data_type = 's'
                ws.freeze_panes = 'A2'
                for ci in range(1, ws.max_column + 1):
                    ws.column_dimensions[get_column_letter(ci)].width = min(
                        50, max(14, max(len(str(ws.cell(ri, ci).value or '')) for ri in range(1, ws.max_row + 1)) + 2)
                    )
    if not n:
        raise ValueError('No tables detected. This tool exports detected tables only.')
    return atomic_export(out, w.save)
