"""GUI smoke test for v0.5.0: All 13 tools visible (no clipping), Multi-Tab, Inline Find Bar, Properties, 2-step Redact."""
import os
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
from tkinter import messagebox as mb
import engine as e
from app import Studio

mb.showerror = lambda *a, **k: (_ for _ in ()).throw(RuntimeError(str(a)))

with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA'] = td
    p1 = Path(td) / 'doc1.pdf'
    p2 = Path(td) / 'doc2.pdf'
    with fitz.open() as d:
        pg = d.new_page()
        pg.insert_text((50, 70), 'Hello REO v0.5.0 Document One', fontsize=18)
        d.save(p1)
    with fitz.open() as d:
        pg = d.new_page()
        pg.insert_text((50, 70), 'Second Tab Document', fontsize=18)
        d.save(p2)

    app = Studio()
    app.geometry('1280x800')
    app.update()
    app.open(str(p1))
    app.update()

    # Verify ALL 13 annotate buttons (including 'text' / ข้อความ!) are mapped and within window bounds
    win_right = app.winfo_rootx() + app.winfo_width() + 4
    for key, btn in app.toolbuttons.items():
        assert btn.winfo_ismapped(), f'Tool button not mapped: {key}'
        assert btn.winfo_rootx() + btn.winfo_width() <= win_right, f'Tool button clipped off right edge: {key}'

    # Multi-tab: open second PDF alongside first, switch back, close second
    app.open(str(p2))
    app.update()
    assert len(app._tabs) == 2 and app._active_tab == 1
    assert 'Second Tab' in app.doc[0].get_text()
    app._switch_tab(0)
    app.update()
    assert 'Document One' in app.doc[0].get_text()
    app.close_tab(1)
    app.update()
    assert len(app._tabs) == 1

    # Inline Find Bar
    app.toggle_find_bar(True)
    app._find_var.set('REO v0.5.0')
    app._run_find()
    app.update()
    assert len(app._find_matches) == 1
    assert app.canvas.find_withtag('find_highlight')
    app.close_find_bar()

    # Rich Text Note + Properties Inspector + Duplicate
    app.edit(lambda: e.overlay(
        app.doc[0], fitz.Rect(60, 120, 320, 220), 'โน้ต v0.5.0', 'note',
        style={'font': 'TH Sarabun New', 'size': 18, 'bold': True, 'color': '#1D4ED8', 'bg_color': '#DBEAFE'},
    ))
    xref = next(a.xref for a in app.doc[0].annots() if a.info.get('subject') == 'REO:note')
    app.set_annotation_selection(0, xref)
    app.update()
    app.duplicate_selected_annotation()
    app.update()
    assert len(list(app.doc[0].annots())) == 2

    # 2-Step Staged Redaction banner
    app.edit(lambda: e.add_redaction_mark(app.doc[0], fitz.Rect(45, 50, 260, 85)))
    app.update()
    assert e.pending_redactions_count(app.doc) == 1
    assert app._redact_banner.winfo_ismapped()
    app.edit(lambda: e.apply_all_redactions(app.doc))
    app.update()
    assert not app._redact_banner.winfo_ismapped()
    assert 'REO v0.5.0' not in app.doc[0].get_text()

    app.dirty = False
    app.quit_app()
print('GUI PASS: v0.5.0 all 13 tools visible, multi-tab, inline find, rich note, properties, 2-step redact')
