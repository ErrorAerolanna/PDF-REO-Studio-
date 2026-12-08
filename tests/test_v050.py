"""Unit & regression tests for v0.5.0: Rich Text notes, Thai stamps/numerals, DPAPI, 2-step redact, deskew, merge/split, permissions."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
import pytest
from PIL import Image, ImageDraw

import engine as e
import pro_engine as p
import exports as ex
import win_native as wn


def test_rich_text_note_style_persistence_and_revision(tmp_path):
    style = {
        'font': 'TH Sarabun New',
        'size': 18,
        'bold': True,
        'italic': True,
        'underline': True,
        'align': 'center',
        'color': '#1D4ED8',
        'bg_color': '#DBEAFE',
        'border_color': '#2563EB',
        'border_width': 1.5,
        'rich_html': '<b>ด่วนที่สุด</b> <i>โปรดพิจารณา</i> <u>วันนี้</u>',
    }
    with fitz.open() as d:
        pg = d.new_page()
        xref = e.overlay(pg, fitz.Rect(60, 80, 360, 200), 'ด่วนที่สุด โปรดพิจารณา วันนี้', 'note', style=style)
        pg = d[0]
        loaded = e.get_annotation_style(pg, xref)
        assert loaded['font'] == 'TH Sarabun New'
        assert loaded['size'] == 18.0
        assert loaded['bold'] is True and loaded['italic'] is True and loaded['underline'] is True
        assert loaded['align'] == 'center'
        assert loaded['color'] == '#1D4ED8'
        assert loaded['bg_color'] == '#DBEAFE'
        assert '<b>ด่วนที่สุด</b>' in loaded['rich_html']

        # Revise only size and text, keeping bold/italic/colors intact
        e.revise_annotation(pg, xref, text='แก้ไขข้อความใหม่', style={'size': 22})
        pg = d[0]
        loaded2 = e.get_annotation_style(pg, xref)
        assert loaded2['size'] == 22.0
        assert loaded2['bold'] is True and loaded2['bg_color'] == '#DBEAFE'
        e.save_verified(d, tmp_path / 'rich_note.pdf')

    with fitz.open(tmp_path / 'rich_note.pdf') as d:
        loaded3 = e.get_annotation_style(d[0], xref)
        assert loaded3['size'] == 22.0 and loaded3['color'] == '#1D4ED8'


def test_sanitize_rich_html_strips_unsafe_tags():
    raw = '<script>alert(1)</script><b>หนา</b><i>เอียง</i><u>ขีด</u><img src=x>'
    clean = e.sanitize_rich_html(raw)
    assert '<script>' not in clean and '&lt;script&gt;' in clean
    assert '<b>หนา</b><i>เอียง</i><u>ขีด</u>' in clean
    assert '<img' not in clean


def test_duplicate_annotation_and_shape_style():
    with fitz.open() as d:
        pg = d.new_page()
        e.annotate(pg, 'rect', fitz.Rect(40, 40, 140, 100), '#7C3AED', 0.6, 3, fill_color='#EDE9FE', dashed=True)
        pg = d[0]
        x1 = next(pg.annots()).xref
        x2 = e.duplicate_annotation(pg, x1, 20, 20)
        assert x2 != x1 and len(list(d[0].annots())) == 2
        e.revise_annotation(d[0], x1, style={'color': '#DC2626', 'opacity': 0.8, 'width': 4})
        a = d[0].load_annot(x1)
        assert a.opacity == pytest.approx(0.8, abs=0.05)


def test_two_step_redaction():
    with fitz.open() as d:
        pg = d.new_page()
        pg.insert_text((50, 70), 'SECRET_DATA_12345', fontsize=18)
        e.add_redaction_mark(pg, fitz.Rect(45, 50, 260, 85), '#000000', '[ปกปิด]')
        assert e.pending_redactions_count(d) == 1
        assert 'SECRET_DATA_12345' in d[0].get_text()  # Not removed until applied!
        applied = e.apply_all_redactions(d)
        assert applied == 1
        assert e.pending_redactions_count(d) == 0
        assert 'SECRET_DATA_12345' not in d[0].get_text()


def test_thai_stamps_and_page_numbers(tmp_path):
    with fitz.open() as d:
        for _ in range(3):
            d.new_page()
        e.add_stamp(d, [0, 1], 'สำเนาถูกต้อง', mode='stamp', add_date=True, thai_digits=True)
        e.add_stamp(d, [2], 'ร่าง', mode='watermark', opacity=0.3)
        e.add_page_numbers(d, fmt='หน้า {n} / {total}', position='top-center', thai_digits=True, start_page=2, start_num=1)
        e.save_verified(d, tmp_path / 'stamped.pdf')
    with fitz.open(tmp_path / 'stamped.pdf') as d:
        assert len(list(d[0].annots())) == 1
        assert len(list(d[2].annots())) == 1
        assert '๑' not in d[0].get_text()  # cover skipped!
        assert '๑' in d[1].get_text() and '๒' in d[2].get_text()


def test_remove_white_background():
    im = Image.new('RGB', (40, 20), 'white')
    draw = ImageDraw.Draw(im)
    draw.line((5, 10, 35, 10), fill=(10, 20, 120), width=3)
    out = e.remove_white_background(im)
    assert out.mode == 'RGBA'
    assert out.getpixel((0, 0))[3] == 0
    assert out.getpixel((20, 10))[3] == 255


def test_merge_specs_and_split_advanced(tmp_path):
    a = tmp_path / 'a.pdf'
    b = tmp_path / 'b.pdf'
    with fitz.open() as d:
        for i in range(4):
            d.new_page().insert_text((40, 60), f'A-{i+1}')
        d.set_toc([[1, 'Chapter 1', 1], [1, 'Chapter 2', 3]])
        d.save(a)
    with fitz.open() as d:
        for i in range(2):
            d.new_page().insert_text((40, 60), f'B-{i+1}')
        d.save(b)
    merged = tmp_path / 'merged.pdf'
    e.merge_specs([(a, '1,4'), (b, '2')], merged)
    with fitz.open(merged) as d:
        assert len(d) == 3
        assert 'A-1' in d[0].get_text() and 'A-4' in d[1].get_text() and 'B-2' in d[2].get_text()

    f_every = tmp_path / 'every'
    f_every.mkdir()
    parts = e.split_advanced(a, 'every_n', 2, f_every, prefix='doc')
    assert len(parts) == 2 and parts[0].name == 'doc_part_001.pdf'

    f_bm = tmp_path / 'bm'
    f_bm.mkdir()
    bm_parts = e.split_advanced(a, 'bookmarks', '', f_bm)
    assert len(bm_parts) == 2


def test_images_jpg_and_permissions_and_crop4(tmp_path):
    src = tmp_path / 'src.pdf'
    with fitz.open() as d:
        d.new_page().insert_text((40, 60), 'Page 1')
        d.new_page().insert_text((40, 60), 'Page 2')
        d.save(src)
    jpg_dir = tmp_path / 'jpgs'
    jpg_dir.mkdir()
    files = e.to_images(src, jpg_dir, dpi=150, fmt='jpg', indices=[1])
    assert len(files) == 1 and files[0].suffix == '.jpg' and files[0].exists()

    locked = tmp_path / 'locked.pdf'
    e.protect(src, locked, '', owner_password='owner', permissions=fitz.PDF_PERM_PRINT)
    with fitz.open(locked) as d:
        assert (d.metadata or {}).get('encryption') and not (d.permissions & fitz.PDF_PERM_COPY)

    with fitz.open(src) as d:
        w0, h0 = d[0].rect.width, d[0].rect.height
        p.crop_page_margins(d, [0, 1], 10, 5, 8, 4)
        assert d[0].rect.width < w0 and d[0].rect.height < h0


def test_deskew_and_searchable_from_edited_and_export_range(tmp_path):
    im = Image.new('RGB', (200, 100), 'white')
    draw = ImageDraw.Draw(im)
    draw.line((20, 40, 180, 46), fill='black', width=3)
    out_im = p.deskew_image(im)
    assert out_im.size[0] >= 200

    with fitz.open() as d:
        d.new_page().insert_text((40, 60), 'First Page Text')
        d.new_page().insert_text((40, 60), 'Second Page Text')
        raw = d.tobytes()
    out_pdf = tmp_path / 'searchable_edited.pdf'
    p.create_searchable_pdf_from_text(raw, [(0, 'ข้อความที่ตรวจแก้แล้ว')], out_pdf, dpi=150)
    with fitz.open(out_pdf) as d:
        assert len(d) == 1 and 'ข้อความ' in d[0].get_text()

    out_docx = tmp_path / 'p2.docx'
    ex.export_word(raw, out_docx, indices=[1])
    from docx import Document
    txt = '\n'.join(pr.text for pr in Document(out_docx).paragraphs)
    assert 'Second Page Text' in txt and 'First Page Text' not in txt


def test_win_native_dpapi_and_log_redaction(tmp_path):
    redacted = wn.redact_secrets('Error with AIzaSyDUMMYKEY12345678901234567890 and x-goog-api-key: secret123')
    assert 'AIzaSy' not in redacted and 'secret123' not in redacted
    wn.log_exception(tmp_path, 'test', 'AIzaSyDUMMYKEY12345678901234567890 failed')
    assert 'AIzaSy' not in wn.read_recent_log(tmp_path)
    wn.close_crash_logging()
    assert wn.parse_version('v0.5.0') > wn.parse_version('0.4.5')
    if sys.platform == 'win32':
        assert wn.save_encrypted_key(tmp_path, 'synthetic-dpapi-secret-999')
        assert wn.load_encrypted_key(tmp_path) == 'synthetic-dpapi-secret-999'
        raw_bytes = (tmp_path / 'gemini_key.dpapi').read_bytes()
        assert b'synthetic-dpapi-secret-999' not in raw_bytes
        wn.clear_encrypted_key(tmp_path)
        assert wn.load_encrypted_key(tmp_path) == ''
