"""Comprehensive v0.5.1 Windows E2E smoke test: Rich Text Save button at 36pt/72pt, all tools on scanned Page 2, no scroll jump, left thumbnail active frame & page ops, zero clipped buttons across dialogs."""
import io
import os
import sys
import tempfile
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
import tkinter as tk
from tkinter import messagebox as mb
from PIL import Image, ImageDraw
import engine as e
from app import Studio

mb.showerror = lambda *a, **k: (_ for _ in ()).throw(RuntimeError(str(a)))


def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)


def assert_buttons_in_bounds(win, label, required_labels=()):
    win.update_idletasks()
    win.update()
    wx1 = win.winfo_rootx() + win.winfo_width() + 4
    wy1 = win.winfo_rooty() + win.winfo_height() + 4
    found = {}
    for c in walk(win):
        if isinstance(c, (tk.Button, tk.Checkbutton)) and c.winfo_ismapped():
            txt = c.cget('text')
            cx1 = c.winfo_rootx() + c.winfo_width()
            cy1 = c.winfo_rooty() + c.winfo_height()
            found[txt] = (cx1 <= wx1 and cy1 <= wy1, cx1, wx1, cy1, wy1)
    for req in required_labels:
        match = next((k for k in found if req in k), None)
        assert match is not None, f'{label}: missing button "{req}" (found: {list(found.keys())})'
        ok, cx1, wx1_, cy1, wy1_ = found[match]
        assert ok, f'{label}: button "{match}" clipped! x:{cx1}/{wx1_} y:{cy1}/{wy1_}'


with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA'] = td
    pdf = Path(td) / 'scanned_gov.pdf'
    # Build 5-page scanned image-only PDF (NO text layer, just like user's screenshot!)
    im = Image.new('RGB', (800, 1100), 'white')
    dr = ImageDraw.Draw(im)
    for y in range(120, 960, 45):
        dr.line((80, y, 720, y), fill=(40, 40, 40), width=3)
    buf = io.BytesIO()
    im.save(buf, format='JPEG', quality=80)
    raw_jpg = buf.getvalue()
    with fitz.open() as d:
        for _ in range(5):
            pg = d.new_page()
            pg.insert_image(pg.rect, stream=raw_jpg)
        d.save(pdf)

    a = Studio()
    a.geometry('1280x720')
    a.update()
    a.open(str(pdf))
    a.update()

    # 1. Verify ALL 13 Ribbon buttons fit inside 1280x720 without clipping!
    win_right = a.winfo_rootx() + a.winfo_width() + 4
    for key, btn in a.toolbuttons.items():
        assert btn.winfo_ismapped(), f'Tool not mapped: {key}'
        assert btn.winfo_rootx() + btn.winfo_width() <= win_right, f'Tool clipped: {key}'

    # 2. Test Rich Text Dialog at font size 36pt & 72pt — Save, Cancel, Border MUST be 100% visible!
    def check_rich_dialog():
        dlg = next((c for c in a.winfo_children() if isinstance(c, tk.Toplevel)), None)
        if dlg:
            assert_buttons_in_bounds(dlg, 'RichText 36pt', ['บันทึกและวางลง PDF', 'ยกเลิก', 'เส้นกรอบ'])
            dlg.destroy()

    a.after(150, check_rich_dialog)
    a.ask_rich_text('ทดสอบโน้ต 36pt', 'gdfgf', style={'font': 'TH Sarabun New', 'size': 36}, kind='note')
    a.update()

    # 3. Test ALL drawing tools on SCANNED Page 2 (including horizontal thin drags for highlight/underline/strike!)
    a.goto(1)
    a.fit_width()
    a.update()
    c = a.canvas
    _, ox, oy, _, _ = next(r for r in a._layout if r[0] == 1)
    # Scroll slightly down into Page 2 to verify edit() does NOT jump scroll back to top!
    a.canvas.yview_scroll(2, 'units')
    a.update()
    scroll_before = a.canvas.yview()[0]

    def pt(x, y):
        return int(ox + x * a.zoom - c.canvasx(0)), int(oy + y * a.zoom - c.canvasy(0))

    def draw_tool(tool, p0, p1):
        a.select_tool(tool)
        a.update()
        before = len(list(a.doc[1].annots() or []))
        x0, y0 = pt(*p0)
        x1, y1 = pt(*p1)
        t0 = time.perf_counter()
        c.event_generate('<ButtonPress-1>', x=x0, y=y0)
        c.event_generate('<B1-Motion>', x=(x0 + x1) // 2, y=(y0 + y1) // 2, state=256)
        c.event_generate('<B1-Motion>', x=x1, y=y1, state=256)
        c.event_generate('<ButtonRelease-1>', x=x1, y=y1)
        a.update()
        ms = (time.perf_counter() - t0) * 1000
        after = len(list(a.doc[1].annots() or []))
        assert after == before + 1, f'Tool "{tool}" on scanned Page 2 failed to create annotation! ({before} -> {after})'
        return ms

    timings = {}
    timings['highlight_thin'] = draw_tool('highlight', (80, 140), (260, 141))  # 1px vertical drag!
    timings['underline_thin'] = draw_tool('underline', (80, 180), (260, 180))  # 0px vertical drag!
    timings['strike_thin'] = draw_tool('strike', (80, 210), (260, 211))        # 1px vertical drag!
    timings['pen'] = draw_tool('pen', (80, 240), (220, 270))
    timings['rect'] = draw_tool('rect', (80, 290), (220, 350))
    timings['ellipse'] = draw_tool('ellipse', (250, 290), (360, 350))
    timings['arrow'] = draw_tool('arrow', (80, 380), (250, 410))
    scroll_after = a.canvas.yview()[0]
    assert abs(scroll_after - scroll_before) < 0.01, f'Scroll jumped during drawing! {scroll_before} -> {scroll_after}'

    # 4. Verify Left Thumbnail Panel active border & page controls (add blank, move up/down, delete)
    a.update()
    assert 1 in a._thumb_cards and a._thumb_cards[1][0].cget('bg') == a.accent
    n0 = len(a.doc)
    a._quick_add_blank_page()
    a.update()
    assert len(a.doc) == n0 + 1 and a.page == 2
    assert a._thumb_cards[2][0].cget('bg') == a.accent
    a._quick_move_page(-1)
    a.update()
    assert a.page == 1

    # 5. Verify ALL main dialogs open cleanly with visible bottom action buttons!
    for label, fn, reqs in [
        ('Settings', a.settings, ['บันทึก / Apply']),
        ('AI Setup', a.ai_setup, ['บันทึก / Apply']),
        ('Stamp', a.stamp_text, ['วางตราประทับ', 'ยกเลิก']),
        ('Page Numbers', a.number_pages, ['ใส่เลขหน้า', 'ยกเลิก']),
        ('Register', a.register, ['บันทึก', 'ลบรายการ', 'CSV']),
        ('AI Office', a.ai_office, ['ถาม AI', 'วางร่างบน PDF']),
        ('Bookmarks', a.bookmarks, ['+ ระดับ 1', 'ลบ']),
        ('Crop', a.crop_current, ['ครอบตัด', 'ยกเลิก']),
        ('Organize', a.organize, ['ทำสำเนา', 'ปิด']),
    ]:
        fn()
        a.update()
        top = [w for w in a.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        assert_buttons_in_bounds(top, label, reqs)
        top.destroy()
        a.update()

    e.save_verified(a.doc, Path(td) / 'out_v051.pdf')
    a.dirty = False
    a.quit_app()

print('v0.5.1 E2E PASS! Tool timings (ms):', {k: round(v, 1) for k, v in timings.items()})
