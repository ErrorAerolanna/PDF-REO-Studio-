"""v0.5.0 All-Menu Upgrades: Home, Merge/Split, Organize, Convert, Compress, OCR/Reader, Stamps, Security, AI, Register, Batch, Compare, Print, More Tools, Settings, Diagnostics."""
from __future__ import annotations

import csv
from contextlib import closing
import datetime
import json
import os
from pathlib import Path
import queue
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import traceback
import uuid
import wave
import webbrowser
import tkinter as tk
from tkinter import colorchooser, filedialog as fd, messagebox as mb, ttk

import fitz
from PIL import Image, ImageDraw, ImageTk

import engine as e
import pro_engine as p
from studio_upgrade import APP, IMG, PDF, MODELS, gemini_ai, list_gemini_models
import win_native as wn

GOV_TEMPLATES = {
    'ทราบ': 'ทราบ',
    'อนุมัติ': 'อนุมัติ',
    'เห็นชอบ': 'เห็นชอบตามเสนอ',
    'มอบกลุ่มงานดำเนินการ': 'เรียน ผู้อำนวยการ\nเพื่อโปรดพิจารณามอบหมายกลุ่มงานที่เกี่ยวข้องดำเนินการต่อไป',
    'เสนอเพื่อโปรดพิจารณา': 'เรียน ผู้อำนวยการ\nเพื่อโปรดพิจารณาให้ความเห็นชอบและลงนามในหนังสือที่แนบมาพร้อมนี้',
    'สำเนาแจ้งเวียน': 'ทราบ / แจ้งเวียนผู้เกี่ยวข้องถือปฏิบัติต่อไป',
}

STAMP_PRESETS = ('สำเนาถูกต้อง', 'ด่วนที่สุด', 'ด่วนมาก', 'ด่วน', 'ลับ', 'ร่าง / DRAFT', 'ตรวจแล้ว')


class ToolsV050:
    def __init__(self):
        self.recent_files: list[str] = []
        self.default_save_dir: str = ''
        self.ui_scale: float = 1.0
        self.remember_ai_key: bool = False
        self._saved_print_prefs: dict = {}
        super().__init__()
        wn.setup_crash_logging(self.pref)
        self._load_v050_prefs()

    def _load_v050_prefs(self):
        try:
            ws = json.loads((self.pref / 'workspace.json').read_text(encoding='utf-8'))
            self.recent_files = [x for x in ws.get('recent_files', []) if isinstance(x, str)][:10]
        except (OSError, ValueError):
            pass
        try:
            st = json.loads((self.pref / 'settings.json').read_text(encoding='utf-8'))
            self.default_save_dir = st.get('default_save_dir', '')
            self._default_note_font = st.get('note_font', getattr(self, '_default_note_font', 'TH Sarabun New'))
            self._default_note_size = float(st.get('note_size', getattr(self, '_default_note_size', 16.0)))
            self.ui_scale = float(st.get('ui_scale', 1.0))
            self.remember_ai_key = bool(st.get('remember_ai_key', False))
            self._saved_print_prefs = st.get('print_prefs', {}) if isinstance(st.get('print_prefs'), dict) else {}
        except (OSError, ValueError, TypeError):
            pass
        if self.remember_ai_key and not self.ai_key:
            loaded = wn.load_encrypted_key(self.pref)
            if loaded:
                self.ai_key = loaded
                self.ai_enabled = True

    def save_workspace(self):
        path = self.pref / 'workspace.json'
        path.write_text(
            json.dumps(
                {
                    'favorites': self.favorites,
                    'recovery': self.recovery_enabled,
                    'recent_files': self.recent_files[:10],
                },
                ensure_ascii=False,
            ),
            encoding='utf-8',
        )

    def dialog(self, title, geometry='780x600'):
        """DPI-aware dialog sizing clamped safely inside screen bounds so buttons never clip at 125%/150% scaling."""
        w = tk.Toplevel(self)
        w.title(title)
        w.configure(bg=self.bg)
        w.transient(self)
        w.minsize(400, 260)
        try:
            w.iconphoto(False, self.brand)
        except (tk.TclError, AttributeError):
            pass
        try:
            dpi_scale = max(1.0, min(1.6, self.winfo_fpixels('1i') / 96.0))
        except Exception:
            dpi_scale = 1.0
        ww, hh = (int(v) for v in geometry.split('x'))
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        ww = min(round(ww * dpi_scale), max(440, sw - 48))
        hh = min(round(hh * dpi_scale), max(300, sh - 80))
        x = max(0, min(sw - ww, self.winfo_rootx() + (self.winfo_width() - ww) // 2))
        y = max(0, min(sh - hh, self.winfo_rooty() + (self.winfo_height() - hh) // 2))
        w.geometry(f'{ww}x{hh}+{x}+{y}')
        return w

    def build(self):
        self._load_v050_prefs()
        self.fontsize = max(9, min(16, round(11 * getattr(self, 'ui_scale', 1.0))))
        super().build()
        self.title('PDF REO Studio • Professional Government Edition 0.5.1')

    def quit_app(self):
        wn.close_crash_logging()
        super().quit_app()

    def safe(self, fn):
        try:
            return fn()
        except Exception as ex:
            wn.log_exception(self.pref, getattr(fn, '__name__', 'action'), traceback.format_exc())
            mb.showerror(APP, str(ex), parent=self)

    def dest(self, suffix='.pdf', initial='REO_output'):
        kw = dict(defaultextension=suffix, initialfile=initial + suffix, filetypes=[(suffix, suffix.replace('.', '*.'))], parent=self)
        if self.default_save_dir and Path(self.default_save_dir).is_dir():
            kw['initialdir'] = self.default_save_dir
        return fd.asksaveasfilename(**kw)

    # ---------------- 1. Home Dashboard (Recent Files + Tool Search) ----------------
    def home(self):
        self.view = 'home'
        self.clear()
        b = self.body
        self.label(b, self.tr('พื้นที่ทำงานเอกสาร', 'Your document workspace'), 24, True).pack(anchor='w', padx=24, pady=(16, 0))
        self.label(b, self.tr('จัดการ PDF และงานสารบรรณในเครื่องของคุณ • v0.5.1', 'PDF and document tools, on your device • v0.5.1'), fg=self.muted, size=11).pack(anchor='w', padx=25, pady=(2, 6))

        hero = self.frame(b, self.hover)
        hero.pack(fill='x', padx=24, pady=(4, 8))
        h_left = self.frame(hero, self.hover)
        h_left.pack(side='left', fill='both', expand=True, padx=16, pady=10)
        self.label(h_left, self.tr('เริ่มต้นจาก PDF', 'Start with a PDF'), 17, True).pack(anchor='w')
        self.label(h_left, self.tr('แก้ไข Rich Text • จัดหน้า • OCR ไทย • เกษียนหนังสือ • พิมพ์เอกสาร', 'Rich Text Edit • Organize • Thai OCR • AI Draft • Print'), fg=self.muted, size=10).pack(anchor='w', pady=(2, 6))
        controls = self.frame(h_left, self.hover)
        controls.pack(anchor='w')
        self.button(controls, self.tr('เปิด PDF', 'Open PDF'), self.open, True, icon_key='open', icon_size=24).pack(side='left')
        if self.doc:
            self.button(controls, self.tr('กลับสู่เอกสาร', 'Resume document'), self.editor).pack(side='left', padx=8)

        # Recent Files Strip
        existing_recent = [x for x in self.recent_files if Path(x).exists()][:5]
        if existing_recent:
            rec_bar = self.frame(b, self.bg)
            rec_bar.pack(fill='x', padx=24, pady=(2, 4))
            self.label(rec_bar, self.tr('เปิดล่าสุด:', 'Recent:'), 10, True, fg=self.muted).pack(side='left', padx=(0, 6))
            for fp in existing_recent:
                nm = Path(fp).name
                short = nm if len(nm) <= 24 else nm[:21] + '...'
                self.button(rec_bar, short, lambda path=fp: self.open(path)).pack(side='left', padx=2)

        # Search + Favorites Header
        top_tools = self.frame(b, self.bg)
        top_tools.pack(fill='x', padx=24, pady=(4, 2))
        self.label(top_tools, self.tr('เครื่องมือทั้งหมด', 'All tools'), 15, True).pack(side='left')
        search_var = tk.StringVar()
        self.label(top_tools, self.tr('ค้นหาเครื่องมือ:', 'Search:'), 10, fg=self.muted).pack(side='right', padx=(0, 4))
        s_ent = tk.Entry(top_tools, textvariable=search_var, width=22, bg=self.panel, fg=self.fg, insertbackground=self.fg, relief='flat', font=(self.family, 10))
        s_ent.pack(side='right', ipady=3, padx=(0, 6))

        favorite_host = self.frame(b, self.bg)
        favorite_host.pack(fill='x')
        shell = self.frame(b, self.bg)
        shell.pack(fill='both', expand=True, padx=20, pady=(0, 8))
        canvas = tk.Canvas(shell, bg=self.bg, highlightthickness=0)
        scroll = ttk.Scrollbar(shell, command=canvas.yview)
        scroll.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        grid = self.frame(canvas, self.bg)
        win = canvas.create_window((0, 0), window=grid, anchor='nw')
        grid.bind('<Configure>', lambda ev: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda ev: canvas.itemconfigure(win, width=ev.width))

        def wheel(ev):
            canvas.yview_scroll(-int(ev.delta / 120) if getattr(ev, 'delta', 0) else (-1 if ev.num == 4 else 1), 'units')

        def wheelbind(w):
            w.bind('<MouseWheel>', wheel)
            w.bind('<Button-4>', wheel)
            w.bind('<Button-5>', wheel)

        wheelbind(canvas)
        wheelbind(grid)

        cards = [
            ('01', 'รวม PDF', 'Merge PDF', 'จัดลำดับและเลือกช่วงหน้าต่อไฟล์', 'Preview, reorder & per-file ranges', self.merge),
            ('02', 'แยก PDF', 'Split PDF', 'ช่วงหน้า / ทุก N หน้า / Bookmark', 'Ranges, every N pages, bookmarks', self.split),
            ('03', 'จัดการหน้า', 'Organize pages', 'หมุน ลบ แทรก ทำสำเนา ส่งออก', 'Rotate, delete, insert, duplicate', self.organize),
            ('04', 'แก้ไข PDF', 'PDF editor', 'Rich Text โน้ต/ข้อความ ไฮไลต์ ปากกา', 'Rich Text Note, highlight & draw', self.open),
            ('05', 'แปลงไฟล์', 'Convert files', 'รูปภาพ PNG/JPG, Word, Excel, Office', 'Images, Office, Word & Excel', self.convert),
            ('06', 'บีบอัด PDF', 'Compress PDF', 'Preset ใช้งานเร็ว หรือระบุ MB', 'Presets or target MB size', self.compress),
            ('07', 'OCR', 'OCR', 'อ่านข้อความจากภาพ + ROI + Deskew', 'Thai OCR, ROI crop & deskew', self.ocr),
            ('08', 'อ่านออกเสียง', 'Read aloud', 'ดึงข้อความ PDF / OCR + เสียงไทย', 'Digital text / OCR + Thai voice', self.reader),
            ('09', 'ตราประทับ', 'Stamp & sign', 'ตราราชการ เลขไทย วาด/ตัดพื้นหลังลายเซ็น', 'Stamps, Thai numbers, signatures', self.stamps),
            ('10', 'ความปลอดภัย', 'Security', 'รหัสเปิด/จำกัดสิทธิ์ + ดู/ลบ Metadata', 'Passwords, permissions & metadata', self.security),
            ('11', 'ผู้ช่วย AI', 'AI assistant', 'เกษียน / สรุป / แม่แบบราชการ', 'Draft, summarize & templates', self.ai_office),
            ('12', 'ทะเบียนหนังสือ', 'Document register', 'ค้นหา กรอง แนบไฟล์ ลบ สำรองข้อมูล', 'Search, filter, attach PDF & backup', self.register),
            ('13', 'งานหลายไฟล์', 'Batch tools', 'Optimize / บีบอัด / ลายน้ำ / รหัส / PNG', 'Batch optimize, compress, stamp', self.batch),
            ('14', 'เปรียบเทียบ', 'Compare PDFs', 'เทียบข้อความพร้อมไฮไลต์สี', 'Color-highlighted text diff', self.compare),
            ('15', 'ตั้งค่า', 'Settings', 'ธีม ฟอนต์เริ่มต้น DPAPI Key UI Scale', 'Theme, fonts, DPAPI key, UI scale', self.settings),
            ('16', 'พิมพ์เอกสาร', 'Print', 'พรีวิว จำค่าพิมพ์ + Driver Properties', 'Preview, saved settings & driver', self.print_studio),
            ('17', 'ตรวจสอบระบบ', 'Diagnostics', 'เช็กระบบ Crash Log ตรวจอัปเดต', 'Components, logs & update check', self.diagnostics),
            ('18', 'เครื่องมือเพิ่มเติม', 'More tools', 'ครอป 4 ด้าน ฟอร์ม Checkbox สารบัญ', '4-side crop, forms, bookmarks', self.advanced_tools),
        ]
        keys = ('merge', 'split', 'organize', 'open', 'convert', 'compress', 'ocr', 'reader', 'stamp', 'security', 'ai', 'register', 'batch', 'compare', 'settings', 'print', 'diagnostics', 'more')
        self.favorite_strip(favorite_host, cards, keys)

        def render_cards(*_args):
            for c in grid.winfo_children():
                c.destroy()
            q = search_var.get().strip().lower()
            visible = [(i, item) for i, item in enumerate(cards) if not q or q in ' '.join(item[1:5]).lower() or q in keys[i]]
            for pos, (i, (_num, th, en, td, ed, cmd)) in enumerate(visible):
                f = self.frame(grid)
                f.configure(highlightbackground=self.edge, highlightthickness=1)
                f.grid(row=pos // 3, column=pos % 3, sticky='nsew', padx=5, pady=5)
                grid.columnconfigure(pos % 3, weight=1, uniform='cards')
                icon = self.icon(keys[i], 64)
                art = tk.Label(f, image=icon, bg=self.panel, cursor='hand2')
                art.image = icon
                art.pack(side='left', padx=(10, 3), pady=8)
                star = self.button(f, '★' if keys[i] in self.favorites else '☆', lambda k=keys[i]: self.toggle_favorite(k))
                star.configure(font=(self.family, 15), fg='#C084FC', padx=3, pady=3)
                star.pack(side='right', anchor='n', padx=3, pady=3)
                inner = self.frame(f)
                inner.pack(side='left', fill='both', expand=True, padx=(0, 5), pady=6)
                btn = self.button(inner, self.tr(th, en), cmd, anchor='w')
                btn.configure(font=(self.family, 12, 'bold'), padx=5, pady=4)
                btn.pack(fill='x')
                desc = self.label(inner, self.tr(td, ed), size=9, fg=self.muted, wraplength=190, justify='left', anchor='w')
                desc.pack(fill='x', padx=5)
                for w in (f, art, inner, desc):
                    w.bind('<Button-1>', lambda ev, fn=cmd: self.safe(fn))
                    w.configure(cursor='hand2')
                for w in (f, art, inner, btn, desc, star):
                    wheelbind(w)

                def hover(inside, widgets=(f, art, inner, btn, desc)):
                    for w in widgets:
                        w.configure(bg=self.hover if inside else self.panel)

                for w in (f, art, inner, btn, desc):
                    w.bind('<Enter>', lambda ev, h=hover: h(True))
                    w.bind('<Leave>', lambda ev, h=hover: h(False))

        search_var.trace_add('write', render_cards)
        render_cards()

    # ---------------- 2. Merge (Per-file Page Ranges) ----------------
    def merge(self):
        paths = list(fd.askopenfilenames(parent=self, filetypes=PDF))
        if not paths:
            return
        w = self.dialog('รวม PDF / Merge PDF (ระบุช่วงหน้าต่อไฟล์ได้)', '980x640')
        w.grab_set()
        items = [[p_item, ''] for p_item in paths]
        counts = {}
        self.label(w, 'รวมไฟล์ PDF • เลือกจัดลำดับและกำหนดช่วงหน้าเฉพาะไฟล์ที่ต้องการได้', 15, True).pack(anchor='w', padx=16, pady=(12, 4))
        top = self.frame(w)
        top.pack(fill='x', padx=16, pady=4)
        body = self.frame(w, self.bg)
        body.pack(fill='both', expand=True, padx=16, pady=6)
        tree = ttk.Treeview(body, columns=('idx', 'name', 'pages', 'range'), show='headings', height=12)
        for col, title_c, wd in [('idx', '#', 45), ('name', 'ชื่อไฟล์ PDF', 430), ('pages', 'จำนวนหน้า', 90), ('range', 'ช่วงหน้าที่จะรวม (ว่าง = ทั้งไฟล์)', 240)]:
            tree.heading(col, text=title_c)
            tree.column(col, width=wd, stretch=(col == 'name'))
        tree.pack(side='left', fill='both', expand=True)
        ys = ttk.Scrollbar(body, command=tree.yview)
        ys.pack(side='right', fill='y')
        tree.configure(yscrollcommand=ys.set)
        summary = self.label(w, '', 10, fg=self.muted)
        summary.pack(anchor='w', padx=16, pady=2)
        range_row = self.frame(w)
        range_row.pack(fill='x', padx=16, pady=4)
        self.label(range_row, 'ช่วงหน้าของไฟล์ที่เลือก (เช่น 1-3,5 หรือเว้นว่าง = ทั้งไฟล์):', 10).pack(side='left', padx=6)
        r_var = tk.StringVar()
        tk.Entry(range_row, textvariable=r_var, width=22, bg=self.bg, fg=self.fg, insertbackground=self.fg, font=(self.family, 10)).pack(side='left', padx=4)

        def page_count(fp):
            if fp not in counts:
                try:
                    with e.open_pdf(fp) as d:
                        counts[fp] = len(d)
                except Exception:
                    counts[fp] = 0
            return counts[fp]

        def refresh(sel_i=0):
            tree.delete(*tree.get_children())
            total = 0
            for i, (fp, rng) in enumerate(items):
                pc = page_count(fp)
                if rng.strip():
                    try:
                        used = sum(len(g) for g in e.ranges(rng, pc))
                    except ValueError:
                        used = pc
                else:
                    used = pc
                total += used
                tree.insert('', 'end', iid=str(i), values=(i + 1, Path(fp).name, pc, rng or 'ทั้งไฟล์'))
            if items:
                idx = max(0, min(sel_i, len(items) - 1))
                tree.selection_set(str(idx))
                r_var.set(items[idx][1])
            summary.configure(text=f'ทั้งหมด {len(items)} ไฟล์ • รวมประมาณ {total} หน้า')

        def on_select(_ev=None):
            if tree.selection():
                r_var.set(items[int(tree.selection()[0])][1])

        def set_range():
            if not tree.selection():
                return
            idx = int(tree.selection()[0])
            val = r_var.get().strip()
            if val:
                try:
                    e.ranges(val, page_count(items[idx][0]))
                except ValueError as ex:
                    return mb.showwarning(APP, str(ex), parent=w)
            items[idx][1] = val
            refresh(idx)

        def add_more():
            more = fd.askopenfilenames(parent=w, filetypes=PDF)
            for m in more:
                items.append([m, ''])
            refresh(len(items) - 1)

        def remove_item():
            if tree.selection():
                idx = int(tree.selection()[0])
                items.pop(idx)
                refresh(idx)

        def move(delta):
            if not tree.selection():
                return
            i = int(tree.selection()[0])
            j = i + delta
            if 0 <= j < len(items):
                items[i], items[j] = items[j], items[i]
                refresh(j)

        def preview_sel():
            if tree.selection():
                self.safe(lambda: self.preview_pdf(items[int(tree.selection()[0])][0]))

        self.button(range_row, 'บันทึกช่วงหน้า', set_range, True).pack(side='left', padx=4)
        for lbl, fn in [('+ เพิ่มไฟล์', add_more), ('ลบไฟล์', remove_item), ('↑ เลื่อนขึ้น', lambda: move(-1)), ('↓ เลื่อนลง', lambda: move(1)), ('ดูพรีวิว', preview_sel)]:
            self.button(top, lbl, fn).pack(side='left', padx=2, pady=4)
        tree.bind('<<TreeviewSelect>>', on_select)
        chosen = []

        def confirm():
            if len(items) < 2:
                return mb.showwarning(APP, 'กรุณาเลือกอย่างน้อย 2 ไฟล์', parent=w)
            chosen.extend([(fp, rng) for fp, rng in items])
            w.destroy()

        bot = self.frame(w, self.bg)
        bot.pack(fill='x', padx=16, pady=10)
        self.button(bot, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bot, 'รวมไฟล์และบันทึกเป็น...', confirm, True).pack(side='right')
        refresh()
        self.wait_window(w)
        if chosen:
            out = self.dest(initial='REO_merged')
            if out:
                self.job(lambda: e.merge_specs(chosen, out))

    # ---------------- 3. Split (Ranges / Every N / Bookmarks + Custom Prefix) ----------------
    def split(self):
        p_file = self.choose()
        if not p_file:
            return
        with e.open_pdf(p_file) as d:
            n_pages = len(d)
            has_toc = any(row[0] == 1 for row in d.get_toc())
        w = self.dialog('แยก PDF / Split PDF', '640x430')
        w.grab_set()
        self.label(w, f'แยกไฟล์: {Path(p_file).name} ({n_pages} หน้า)', 15, True).pack(anchor='w', padx=18, pady=(14, 6))
        mode = tk.StringVar(value='ranges')
        val_ranges = tk.StringVar(value='')
        val_every = tk.IntVar(value=1)
        prefix = tk.StringVar(value=Path(p_file).stem)

        f_mode = self.frame(w)
        f_mode.pack(fill='x', padx=18, pady=6)
        tk.Radiobutton(f_mode, text='แยกตามช่วงหน้า (เช่น 1-3,4-6 หรือเว้นว่าง = แยกทุกหน้า)', variable=mode, value='ranges', bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=8, pady=4)
        tk.Entry(f_mode, textvariable=val_ranges, bg=self.bg, fg=self.fg, insertbackground=self.fg, font=(self.family, 11)).pack(fill='x', padx=28, pady=(0, 6), ipady=3)
        tk.Radiobutton(f_mode, text='แยกทุกๆ N หน้า (เช่น ทุกๆ 2 หน้าต่อ 1 ไฟล์)', variable=mode, value='every_n', bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=8, pady=4)
        ttk.Spinbox(f_mode, from_=1, to=max(1, n_pages), textvariable=val_every, width=10).pack(anchor='w', padx=28, pady=(0, 6))
        rb_bm = tk.Radiobutton(f_mode, text='แยกตามสารบัญ (Bookmarks ระดับหลัก)' + ('' if has_toc else ' — ไม่พบ Bookmark ในไฟล์นี้'), variable=mode, value='bookmarks', bg=self.panel, fg=self.fg, selectcolor=self.panel)
        rb_bm.pack(anchor='w', padx=8, pady=4)
        if not has_toc:
            rb_bm.configure(state='disabled')

        p_row = self.frame(w, self.bg)
        p_row.pack(fill='x', padx=18, pady=8)
        self.label(p_row, 'คำนำหน้าชื่อไฟล์ผลลัพธ์:', 10, True).pack(side='left')
        tk.Entry(p_row, textvariable=prefix, width=28, bg=self.panel, fg=self.fg, insertbackground=self.fg, font=(self.family, 10)).pack(side='left', padx=6, ipady=3)

        go = []

        def confirm():
            m = mode.get()
            v = val_every.get() if m == 'every_n' else val_ranges.get()
            if m == 'ranges' and str(v).strip():
                try:
                    e.ranges(str(v), n_pages)
                except ValueError as ex:
                    return mb.showwarning(APP, str(ex), parent=w)
            go.append((m, v, prefix.get()))
            w.destroy()

        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=12)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'เลือกโฟลเดอร์ปลายทาง...', confirm, True).pack(side='right')
        self.wait_window(w)
        if go:
            folder = fd.askdirectory(parent=self)
            if folder:
                m, v, pref_name = go[0]
                self.job(lambda: e.split_advanced(p_file, m, v, folder, pref_name))

    # ---------------- 4. Visual Page Manager (Duplicate, Export Selected, Move To Page #) ----------------
    def organize(self):
        if not self.get_document():
            return
        if self.view != 'editor':
            self.editor()
        w = self.dialog(self.tr('จัดการหน้ากระดาษ', 'Visual page manager'), '1140x780')
        w.grab_set()
        selected = {self.page}
        chunk = [self.page // 20]
        drag = [None]
        thumbs = []
        cards = {}
        self.label(w, self.tr('จัดการหน้า • ลากเพื่อสลับลำดับ • Ctrl+Click เลือกหลายหน้า', 'Organize pages • Drag to reorder • Ctrl+Click multi-select'), 18, True).pack(anchor='w', padx=18, pady=(10, 4))
        bar = self.frame(w)
        bar.pack(fill='x', padx=14, pady=5)
        pager = self.frame(w, self.bg)
        pager.pack(fill='x', padx=14, pady=4)
        body = self.frame(w, self.bg)
        body.pack(fill='both', expand=True, padx=12, pady=4)
        canvas = tk.Canvas(body, bg=self.bg, highlightthickness=0)
        scroll = ttk.Scrollbar(body, command=canvas.yview)
        scroll.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        grid = self.frame(canvas, self.bg)
        win = canvas.create_window((0, 0), window=grid, anchor='nw')
        grid.bind('<Configure>', lambda ev: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda ev: canvas.itemconfigure(win, width=ev.width))
        info = self.label(pager, '', fg=self.muted)
        info.pack(side='left')

        def wheel(ev):
            canvas.yview_scroll(-int(ev.delta / 120) if getattr(ev, 'delta', 0) else (-1 if ev.num == 4 else 1), 'units')

        canvas.bind('<MouseWheel>', wheel)
        canvas.bind('<Button-4>', wheel)
        canvas.bind('<Button-5>', wheel)

        def refresh():
            for child in grid.winfo_children():
                child.destroy()
            thumbs.clear()
            cards.clear()
            chunk[0] = max(0, min(chunk[0], (len(self.doc) - 1) // 20))
            start = chunk[0] * 20
            stop = min(start + 20, len(self.doc))
            info.configure(text=f'{start + 1}–{stop} / {len(self.doc)}  •  เลือก {len(selected)} หน้า  •  Ctrl+click')
            for i in range(start, stop):
                page = self.doc[i]
                s = min(125 / page.rect.width, 155 / page.rect.height)
                pix = page.get_pixmap(matrix=fitz.Matrix(s, s), alpha=False)
                im = ImageTk.PhotoImage(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))
                thumbs.append(im)
                f = self.frame(grid)
                f.configure(highlightthickness=2, highlightbackground=self.accent if i in selected else self.edge)
                f.grid(row=(i - start) // 5, column=(i - start) % 5, sticky='nsew', padx=5, pady=5)
                grid.columnconfigure((i - start) % 5, weight=1, uniform='page')
                cards[i] = f
                lab = tk.Label(f, image=im, bg=self.panel, cursor='hand2')
                lab.pack(padx=8, pady=6)
                n = self.label(f, f'{i + 1}  •  {page.rotation}°', size=10)
                n.pack(pady=(0, 5))
                for child in (f, lab, n):
                    child.bind('<ButtonPress-1>', lambda ev, j=i: press(ev, j))
                    child.bind('<ButtonRelease-1>', lambda ev, j=i: release(ev, j))
                    child.bind('<MouseWheel>', wheel)
                    child.bind('<Button-4>', wheel)
                    child.bind('<Button-5>', wheel)

        def press(ev, i):
            drag[0] = (i, ev.x_root, ev.y_root, bool(ev.state & 4))

        def release(ev, i):
            if not drag[0]:
                return
            src, x, y, ctrl = drag[0]
            drag[0] = None
            if abs(ev.x_root - x) + abs(ev.y_root - y) > 10:
                target = next((j for j, f in cards.items() if f.winfo_rootx() <= ev.x_root < f.winfo_rootx() + f.winfo_width() and f.winfo_rooty() <= ev.y_root < f.winfo_rooty() + f.winfo_height()), None)
                if target is not None and target != src:
                    order = list(range(len(self.doc)))
                    order.insert(target, order.pop(src))
                    self.edit(lambda: self.doc.select(order))
                    selected.clear()
                    selected.add(target)
                    self.page = target
                    self.render()
            elif ctrl:
                if src in selected:
                    selected.remove(src)
                else:
                    selected.add(src)
            else:
                selected.clear()
                selected.add(src)
                self.goto(src)
            refresh()

        def action(fn):
            self.edit(fn)
            selected.intersection_update(range(len(self.doc)))
            if not selected:
                selected.add(min(self.page, len(self.doc) - 1))
            refresh()

        def rotate(delta):
            if not selected:
                return
            action(lambda: [self.doc[i].set_rotation((self.doc[i].rotation + delta) % 360) for i in sorted(selected)])

        def remove():
            if not selected:
                return
            if len(selected) >= len(self.doc):
                return mb.showwarning(APP, 'ต้องเหลืออย่างน้อย 1 หน้า', parent=w)
            if mb.askyesno(APP, f'ลบ {len(selected)} หน้าที่เลือก?', parent=w):
                def go():
                    self.doc.delete_pages(sorted(selected))
                    self.page = min(self.page, len(self.doc) - 1)
                action(go)

        def duplicate_sel():
            if not selected:
                return
            def go():
                for idx in sorted(selected, reverse=True):
                    self.doc.fullcopy_page(idx, idx + 1)
            action(go)

        def move_to_pos():
            if len(selected) != 1:
                return mb.showinfo(APP, 'กรุณาเลือก 1 หน้าเพื่อย้ายตำแหน่ง', parent=w)
            src = next(iter(selected))
            target_str = self.prompt(f'ย้ายหน้า {src + 1} ไปไว้ที่ตำแหน่งหน้าใด (1–{len(self.doc)}):', str(src + 1))
            if not target_str:
                return
            try:
                dst = int(target_str.strip()) - 1
                if not 0 <= dst < len(self.doc):
                    raise ValueError
            except ValueError:
                return mb.showwarning(APP, 'เลขหน้าไม่ถูกต้อง', parent=w)
            order = list(range(len(self.doc)))
            order.insert(dst, order.pop(src))
            selected.clear()
            selected.add(dst)
            action(lambda: self.doc.select(order))
            self.goto(dst)
            chunk[0] = dst // 20
            refresh()

        def export_selected():
            if not selected:
                return
            out = self.dest(initial=(self.source.stem if self.source else 'REO') + '_selected')
            if not out:
                return
            picks = sorted(selected)
            snap = self.snapshot()

            def go():
                with fitz.open(stream=snap, filetype='pdf') as src_d, fitz.open() as dst_d:
                    for idx in picks:
                        dst_d.insert_pdf(src_d, from_page=idx, to_page=idx)
                    return str(e.save_verified(dst_d, out))

            self.job(go)

        def insert():
            path = fd.askopenfilename(parent=w, filetypes=PDF)
            at = max(selected, default=self.page) + 1
            if path:
                def go():
                    with e.open_pdf(path) as d:
                        self.doc.insert_pdf(d, start_at=at)
                action(go)

        def blank():
            action(lambda: self.doc.new_page(pno=max(selected, default=self.page) + 1, width=595, height=842))

        def move(delta):
            if len(selected) != 1:
                return
            i = next(iter(selected))
            j = i + delta
            if 0 <= j < len(self.doc):
                order = list(range(len(self.doc)))
                order.insert(j, order.pop(i))
                selected.clear()
                selected.add(j)
                action(lambda: self.doc.select(order))
                self.goto(j)
                chunk[0] = j // 20
                refresh()

        def step(delta):
            chunk[0] += delta
            refresh()
            canvas.yview_moveto(0)

        for name, fn, key in [
            ('+90°', lambda: rotate(90), 'cw'), ('-90°', lambda: rotate(-90), 'ccw'),
            ('↑', lambda: move(-1), 'prev'), ('↓', lambda: move(1), 'next'),
            ('ย้ายไปหน้า...', move_to_pos, 'organize'), ('ทำสำเนา', duplicate_sel, 'organize'),
            ('ส่งออกหน้าที่เลือก', export_selected, 'save'),
            (self.tr('ลบ', 'Delete'), remove, 'delete'), (self.tr('หน้าว่าง', 'Blank'), blank, 'organize'),
            (self.tr('แทรก PDF', 'Insert PDF'), insert, 'organize'), (self.tr('ปิด', 'Done'), w.destroy, 'save'),
        ]:
            self.button(bar, name, fn, icon_key=key, icon_line=True, icon_size=16).pack(side='left', padx=2)
        self.button(pager, '◀', lambda: step(-1)).pack(side='right')
        self.button(pager, '▶', lambda: step(1)).pack(side='right')
        refresh()

    # ---------------- 5. Convert (Enhanced Image/Office/Word/Excel) ----------------
    def image_pdf(self):
        paths = self.ordered_files(IMG)
        if not paths:
            return
        w = self.dialog('ตั้งค่ารูปภาพ → PDF', '460x260')
        w.grab_set()
        self.label(w, f'แปลงรูปภาพ {len(paths)} รูป เป็น PDF', 15, True).pack(anchor='w', padx=18, pady=(14, 8))
        sz = tk.StringVar(value='A4')
        mg = tk.IntVar(value=24)
        r1 = self.frame(w)
        r1.pack(fill='x', padx=18, pady=5)
        self.label(r1, 'ขนาดหน้ากระดาษ:', 10).pack(side='left', padx=6)
        ttk.Combobox(r1, textvariable=sz, values=('A4', 'Letter', 'Fit'), state='readonly', width=12).pack(side='right', padx=6, pady=4)
        r2 = self.frame(w)
        r2.pack(fill='x', padx=18, pady=5)
        self.label(r2, 'ระยะขอบ (pt):', 10).pack(side='left', padx=6)
        ttk.Spinbox(r2, from_=0, to=80, textvariable=mg, width=10).pack(side='right', padx=6, pady=4)
        ok = []
        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=12)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'บันทึกเป็น PDF...', lambda: (ok.append((sz.get(), mg.get())), w.destroy()), True).pack(side='right')
        self.wait_window(w)
        if ok:
            out = self.dest(initial='REO_images')
            if out:
                self.job(lambda: e.images_to_pdf(paths, out, page_size=ok[0][0], margin=ok[0][1]))

    def pdf_image(self):
        path = self.choose()
        if not path:
            return
        with e.open_pdf(path) as d:
            n = len(d)
        w = self.dialog('ตั้งค่า PDF → รูปภาพ', '480x310')
        w.grab_set()
        self.label(w, f'แปลงเป็นรูปภาพ ({n} หน้า)', 15, True).pack(anchor='w', padx=18, pady=(14, 8))
        fmt = tk.StringVar(value='PNG')
        dpi = tk.StringVar(value='200')
        scope = tk.StringVar(value='All')
        for lbl, widget_fn in [
            ('รูปแบบไฟล์:', lambda host: ttk.Combobox(host, textvariable=fmt, values=('PNG', 'JPG'), state='readonly', width=12)),
            ('ความละเอียด (DPI):', lambda host: ttk.Combobox(host, textvariable=dpi, values=('150', '200', '300'), state='readonly', width=12)),
            ('ช่วงหน้า (All หรือ 1-3,5):', lambda host: tk.Entry(host, textvariable=scope, width=16, bg=self.bg, fg=self.fg, insertbackground=self.fg)),
        ]:
            row = self.frame(w)
            row.pack(fill='x', padx=18, pady=4)
            self.label(row, lbl, 10).pack(side='left', padx=6)
            widget_fn(row).pack(side='right', padx=6, pady=4)
        ok = []

        def go():
            try:
                idx = p.page_selection(scope.get(), n, 0)
            except ValueError as ex:
                return mb.showwarning(APP, str(ex), parent=w)
            ok.append((int(dpi.get()), fmt.get().lower(), idx))
            w.destroy()

        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=12)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'เลือกโฟลเดอร์ปลายทาง...', go, True).pack(side='right')
        self.wait_window(w)
        if ok:
            folder = fd.askdirectory(parent=self)
            if folder:
                d_val, f_val, idx = ok[0]
                self.job(lambda: e.to_images(path, folder, dpi=d_val, fmt=f_val, indices=idx))

    def office_convert(self):
        files = fd.askopenfilenames(parent=self, filetypes=[('Office', '*.docx *.doc *.xlsx *.xls *.pptx *.ppt *.odt *.ods *.odp')])
        if not files:
            return
        if len(files) == 1:
            out = self.dest(initial=Path(files[0]).stem + '_converted')
            if out:
                self.job(lambda: e.office_to_pdf(files[0], out))
            return
        folder = fd.askdirectory(parent=self)
        if not folder:
            return

        def run_batch():
            ok, fail = [], []
            for fp in files:
                try:
                    out = Path(folder) / (Path(fp).stem + '_converted.pdf')
                    ok.append(str(e.office_to_pdf(fp, out)))
                except Exception as ex:
                    fail.append(f'{Path(fp).name}: {ex}')
            return '\n'.join([f'แปลงสำเร็จ {len(ok)} / {len(files)} ไฟล์', '', *ok, '', 'ข้อผิดพลาด:', *fail])

        self.job(run_batch, lambda txt: self.text_window('ผลการแปลง Office → PDF', txt, False))

    def export_office(self, kind):
        if not self.get_document():
            return
        from exports import export_word, export_tables
        n = len(self.doc)
        scope = self.prompt(f'ระบุช่วงหน้าที่จะส่งออกเป็น .{kind} (All / Current / เช่น 1-3,5):', 'All')
        if scope is None:
            return
        try:
            idx = p.page_selection(scope, n, self.page)
        except ValueError as ex:
            return mb.showwarning(APP, str(ex), parent=self)
        out = self.dest('.' + kind, self.source.stem + '_export')
        if not out:
            return
        if not mb.askyesno(APP, self.tr('ส่งออกเฉพาะข้อความหรือตารางที่ตรวจพบ ไม่คงหน้าตาต้นฉบับ เอกสารสแกนควร OCR ก่อน', 'Exports text or detected tables, not original layout. OCR scanned files first.'), parent=self):
            return
        data = self.snapshot()
        self.job(lambda: (export_word if kind == 'docx' else export_tables)(data, out, indices=idx))

    # ---------------- 6. Compress (Original Size + Quick Presets) ----------------
    def compress(self):
        path = self.choose()
        if not path:
            return
        orig_mb = Path(path).stat().st_size / (1024 * 1024)
        w = self.dialog('บีบอัด PDF / Compress PDF', '520x340')
        w.grab_set()
        self.label(w, f'ไฟล์: {Path(path).name}', 14, True).pack(anchor='w', padx=18, pady=(14, 2))
        self.label(w, f'ขนาดต้นฉบับปัจจุบัน: {orig_mb:.2f} MB', 11, fg=self.accent).pack(anchor='w', padx=18, pady=(0, 8))
        target_var = tk.StringVar(value=f'{max(0.5, round(orig_mb * 0.5, 1))}')
        presets = self.frame(w)
        presets.pack(fill='x', padx=18, pady=6)
        self.label(presets, 'เลือก Preset เร็ว:', 10, True).pack(anchor='w', padx=6, pady=(4, 2))
        pr_row = self.frame(presets)
        pr_row.pack(fill='x', padx=6, pady=4)
        for lbl, mb_val in [('คุณภาพสูง (~75%)', max(0.5, round(orig_mb * 0.75, 1))), ('สมดุล (~50%)', max(0.5, round(orig_mb * 0.5, 1))), ('ส่งอีเมล 5 MB', 5.0), ('ไฟล์เล็ก 2 MB', 2.0)]:
            self.button(pr_row, lbl, lambda v=mb_val: target_var.set(str(v))).pack(side='left', padx=2)
        c_row = self.frame(w, self.bg)
        c_row.pack(fill='x', padx=18, pady=8)
        self.label(c_row, 'ขนาดเป้าหมาย (MB):', 10, True).pack(side='left')
        tk.Entry(c_row, textvariable=target_var, width=12, bg=self.panel, fg=self.fg, insertbackground=self.fg, font=(self.family, 11)).pack(side='left', padx=8, ipady=3)
        chosen = []

        def confirm():
            try:
                val = self.validate_target(target_var.get())
            except ValueError as ex:
                return mb.showwarning(APP, str(ex), parent=w)
            chosen.append(val)
            w.destroy()

        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=12)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'บีบอัดและบันทึกเป็น...', confirm, True).pack(side='right')
        self.wait_window(w)
        if chosen:
            out = self.dest(initial=Path(path).stem + '_compressed')
            if out:
                self.job(
                    lambda: e.compress_to_target(path, out, int(chosen[0] * 1024 * 1024)),
                    lambda res: mb.showinfo(APP, f'ต้นฉบับ: {orig_mb:.2f} MB → ผลลัพธ์: {res[0] / 1024 / 1024:.2f} MB\n' + ('ถึงเป้าหมายแล้ว' if res[1] else 'ลดขนาดได้สูงสุดเท่านี้') + '\n' + out),
                )

    # ---------------- 7 & 8. OCR & Smart Reader (Deskew, ROI Crop, Digital Text without forced OCR, Edited Searchable PDF) ----------------
    def ocr_reader(self, read=False):
        if not self.get_document():
            return
        if self._reader_window and self._reader_window.winfo_exists():
            self._reader_window.lift()
            return
        data = self.snapshot()
        current = self.page
        n = len(self.doc)
        source = self.source.stem if self.source else 'document'
        digital_current = self.doc[current].get_text(sort=True).strip()

        w = self.dialog('REO Smart OCR & Reader', '1140x700')
        self._reader_window = w
        w.minsize(960, 540)

        head = self.frame(w, self.bg)
        head.pack(side='top', fill='x', padx=14, pady=5)
        self.label(head, 'Smart OCR & Reader', 18, True).pack(side='left')
        self.label(head, f'{source}  •  {n} หน้า', fg=self.muted).pack(side='right')

        controls = self.frame(w)
        controls.pack(side='top', fill='x', padx=12, pady=3)
        provider, cb = self._combo(controls, ['Offline quality', 'Offline auto', 'Offline block', 'Offline sparse', 'Gemini Vision', 'Hybrid'], 'Offline quality', 16)
        cb.grid(row=0, column=0, padx=3, pady=3)
        dpi, c = self._combo(controls, ['150', '200', '300', '400', '600'], '300', 6)
        c.grid(row=0, column=1, padx=3)
        self.label(controls, 'DPI', 9).grid(row=0, column=2)
        lang, c = self._combo(controls, ['tha+eng', 'tha', 'eng'], 'tha+eng', 8)
        c.grid(row=0, column=3, padx=3)
        rotation, c = self._combo(controls, ['0', '90', '180', '270'], '0', 5)
        c.grid(row=0, column=4, padx=3)
        self.label(controls, 'หมุน°', 9).grid(row=0, column=5)
        clean = tk.BooleanVar(value=False)
        tk.Checkbutton(controls, text='คมชัด', variable=clean, bg=self.panel, fg=self.fg, selectcolor=self.panel).grid(row=0, column=6, padx=3)
        deskew = tk.BooleanVar(value=False)
        tk.Checkbutton(controls, text='แก้เอียง (Deskew)', variable=deskew, bg=self.panel, fg=self.fg, selectcolor=self.panel).grid(row=0, column=7, padx=3)

        scope = tk.StringVar(value='Current')
        self.label(controls, 'หน้า (Current/All/1-3):', 9).grid(row=1, column=0, padx=3)
        tk.Entry(controls, textvariable=scope, width=12).grid(row=1, column=1, columnspan=2, sticky='ew', padx=3)

        status = tk.StringVar(value='เลือก OCR หรือดึงข้อความจาก PDF เพื่อเริ่ม')
        self.label(w, textvariable=status, fg=self.muted, wraplength=1040, justify='left').pack(side='bottom', fill='x', padx=12, pady=3)
        footer = self.frame(w)
        footer.pack(side='bottom', fill='x', padx=12, pady=4)
        audio = self.frame(w)
        audio.pack(side='bottom', fill='x', padx=12, pady=4)

        main = self.frame(w, self.bg)
        main.pack(fill='both', expand=True, padx=12, pady=3)
        main.columnconfigure(0, weight=1, uniform='read')
        main.columnconfigure(1, weight=1, uniform='read')
        main.rowconfigure(1, weight=1)
        self.label(main, 'ต้นฉบับ (ลากกรอบเพื่อเลือกเฉพาะบริเวณ ROI OCR ได้)', 10, True).grid(row=0, column=0, sticky='w')
        self.label(main, 'ข้อความ (แก้ไขได้) / Editable text', 10, True).grid(row=0, column=1, sticky='w')

        preview = self.frame(main)
        preview.grid(row=1, column=0, sticky='nsew', padx=(0, 5))
        p_canvas = tk.Canvas(preview, bg=self.panel, highlightthickness=0, cursor='crosshair')
        p_canvas.pack(fill='both', expand=True)

        textframe = self.frame(main)
        textframe.grid(row=1, column=1, sticky='nsew')
        t = self.text_widget(textframe, height=1)
        ys = ttk.Scrollbar(textframe, command=t.yview)
        ys.pack(side='right', fill='y')
        t.configure(yscrollcommand=ys.set)
        t.pack(fill='both', expand=True)

        pg = tk.IntVar(value=current + 1)
        nav = self.frame(preview)
        nav.pack(fill='x')
        self.label(nav, 'หน้า').pack(side='left')
        ttk.Spinbox(nav, from_=1, to=n, textvariable=pg, width=5).pack(side='left')

        roi_box = [None]  # normalized (x0, y0, x1, y1)
        img_meta = {'ox': 0, 'oy': 0, 'w': 1, 'h': 1, 'tk': None}
        roi_drag = [None]

        def draw_roi():
            p_canvas.delete('roi')
            if roi_box[0]:
                x0, y0, x1, y1 = roi_box[0]
                ox, oy, iw, ih = img_meta['ox'], img_meta['oy'], img_meta['w'], img_meta['h']
                p_canvas.create_rectangle(ox + x0 * iw, oy + y0 * ih, ox + x1 * iw, oy + y1 * ih, outline='#7C3AED', width=2, dash=(4, 2), tags='roi')

        def show_preview():
            try:
                with fitz.open(stream=data, filetype='pdf') as d:
                    im = p.page_image(d[pg.get() - 1], 150, int(rotation.get()), clean.get())
                cw = max(180, p_canvas.winfo_width() - 8)
                ch = max(140, p_canvas.winfo_height() - 8)
                im.thumbnail((cw, ch))
                img_meta['tk'] = ImageTk.PhotoImage(im, master=w)
                img_meta['w'], img_meta['h'] = im.size
                img_meta['ox'] = max(4, (cw - im.width) // 2)
                img_meta['oy'] = max(4, (ch - im.height) // 2)
                p_canvas.delete('all')
                p_canvas.create_image(img_meta['ox'], img_meta['oy'], image=img_meta['tk'], anchor='nw')
                draw_roi()
            except Exception as ex:
                status.set(str(ex))

        def roi_start(ev):
            roi_drag[0] = (ev.x, ev.y)
            p_canvas.delete('roi')

        def roi_move(ev):
            if not roi_drag[0]:
                return
            p_canvas.delete('roi')
            p_canvas.create_rectangle(roi_drag[0][0], roi_drag[0][1], ev.x, ev.y, outline='#7C3AED', width=2, dash=(4, 2), tags='roi')

        def roi_end(ev):
            if not roi_drag[0]:
                return
            x0, y0 = roi_drag[0]
            roi_drag[0] = None
            if abs(ev.x - x0) < 10 or abs(ev.y - y0) < 10:
                roi_box[0] = None
                p_canvas.delete('roi')
                status.set('ยกเลิกกรอบ ROI แล้ว (จะ OCR ทั้งหน้า)')
                return
            ox, oy, iw, ih = img_meta['ox'], img_meta['oy'], max(1, img_meta['w']), max(1, img_meta['h'])
            nx0 = max(0.0, min(1.0, (min(x0, ev.x) - ox) / iw))
            ny0 = max(0.0, min(1.0, (min(y0, ev.y) - oy) / ih))
            nx1 = max(0.0, min(1.0, (max(x0, ev.x) - ox) / iw))
            ny1 = max(0.0, min(1.0, (max(y0, ev.y) - oy) / ih))
            if nx1 - nx0 > 0.02 and ny1 - ny0 > 0.02:
                roi_box[0] = (nx0, ny0, nx1, ny1)
                draw_roi()
                status.set('เลือกพื้นที่ ROI แล้ว • กด "เริ่ม OCR" เพื่ออ่านเฉพาะในกรอบนี้')

        p_canvas.bind('<ButtonPress-1>', roi_start)
        p_canvas.bind('<B1-Motion>', roi_move)
        p_canvas.bind('<ButtonRelease-1>', roi_end)

        self.button(nav, 'ดูหน้า', show_preview).pack(side='left')
        self.button(nav, '←', lambda: (pg.set(max(1, pg.get() - 1)), show_preview())).pack(side='left')
        self.button(nav, '→', lambda: (pg.set(min(n, pg.get() + 1)), show_preview())).pack(side='left')
        self.button(nav, 'ล้างกรอบ ROI', lambda: (roi_box.__setitem__(0, None), draw_roi(), status.set('ล้างกรอบ ROI แล้ว'))).pack(side='right')
        w.after(100, show_preview)

        results = []
        ready = [False]
        voice, voicebox = self._combo(audio, ['Bundled Thai', 'Windows Thai'], 'Bundled Thai', 13)
        voicebox.pack(side='left', padx=3)
        rate, ratebox = self._combo(audio, ['-2', '-1', '0', '1', '2'], '0', 4)
        ratebox.pack(side='left')
        self.label(audio, 'Speed', 9).pack(side='left')
        volume = tk.IntVar(value=80)
        duration = [0.0]
        timeline = tk.StringVar(value='00:00 / 00:00')
        progress = ttk.Progressbar(footer, length=90, maximum=100)
        progress.pack(side='right', padx=4)
        self.label(footer, textvariable=timeline, size=9).pack(side='right')

        def value():
            try:
                return t.get('sel.first', 'sel.last').strip()
            except tk.TclError:
                return t.get('1.0', 'end-1c').strip()

        def load_digital_text():
            try:
                idx = p.page_selection(scope.get(), n, pg.get() - 1)
            except ValueError as ex:
                return mb.showwarning(APP, str(ex), parent=w)
            with fitz.open(stream=data, filetype='pdf') as d:
                rows = [{'page': i + 1, 'text': d[i].get_text(sort=True).strip(), 'confidence': None, 'alternatives': []} for i in idx]
            results[:] = rows
            t.delete('1.0', 'end')
            t.insert('1.0', '\n\n'.join((f'--- หน้า {r["page"]} ---\n' if len(rows) > 1 else '') + r['text'] for r in rows))
            ready[0] = any(r['text'] for r in rows)
            status.set('ดึงข้อความจาก PDF โดยตรงแล้ว (พร้อมอ่านเสียงทันที)' if ready[0] else 'ไม่พบข้อความดิจิทัลในหน้านี้ กรุณากด "เริ่ม OCR"')

        def settext(rows):
            if not w.winfo_exists():
                return
            results[:] = rows
            t.delete('1.0', 'end')
            t.insert('1.0', '\n\n'.join((f'--- หน้า {r["page"]} ---\n' if len(rows) > 1 else '') + r['text'] for r in rows))
            ready[0] = any(r['text'].strip() for r in rows)
            status.set(
                'OCR เสร็จ • ' + ' | '.join(
                    f'หน้า {r["page"]}: ' + (f'confidence {r["confidence"]}' if r['confidence'] is not None else 'Gemini') for r in rows[:6]
                ) + (' • กดเล่นได้หลังตรวจแก้' if ready[0] else 'ไม่พบข้อความ กรุณาลองหมุนภาพ/เปลี่ยนโหมด')
            )

        def start_ocr():
            def execute():
                idx = p.page_selection(scope.get(), n, pg.get() - 1)
                mode = provider.get()
                d_val = int(dpi.get())
                l_val = lang.get()
                r_val = int(rotation.get())
                c_val = clean.get()
                dk_val = deskew.get()
                crop_v = roi_box[0] if len(idx) == 1 else None
                key = self.ai_key
                model = self.model
                if mode in ('Gemini Vision', 'Hybrid'):
                    if not self.ai_enabled or not key:
                        return mb.showwarning('Gemini', 'เปิด Cloud AI และกรอก API Key ใน AI Setup ก่อน', parent=w)
                    if not mb.askyesno('Cloud OCR', f'ส่งภาพต้นฉบับ {len(idx)} หน้าไป Google Gemini?', parent=w, default='no'):
                        return
                self.stop_audio()
                ready[0] = False
                status.set('กำลัง OCR...')
                self.job(lambda: p.recognize(data, idx, mode, d_val, l_val, r_val, c_val, key, model, deskew=dk_val, crop_box=crop_v), settext)
            self.safe(execute)

        self.button(controls, 'เริ่ม OCR', start_ocr, True, icon_key='ocr').grid(row=1, column=3, columnspan=2, sticky='ew', padx=3, pady=3)
        self.button(controls, 'ดึงข้อความ PDF (ไม่ OCR)', load_digital_text).grid(row=1, column=5, columnspan=2, sticky='ew', padx=3, pady=3)
        self.button(controls, 'AI Setup', self.ai_setup).grid(row=1, column=7, padx=3)

        def alternative():
            alt = [f'หน้า {r["page"]}\n' + '\n\n'.join(r['alternatives']) for r in results if r['alternatives']]
            if not alt:
                return mb.showinfo('OCR', 'ไม่มีผลทางเลือกสำหรับโหมดนี้', parent=w)
            q_dlg = self.dialog('ผล OCR ทางเลือก', '700x500')
            a_box = self.text_widget(q_dlg)
            a_box.pack(fill='both', expand=True)
            a_box.insert('1.0', '\n\n'.join(alt))

        self.button(footer, 'คัดลอก', lambda: (self.clipboard_clear(), self.clipboard_append(value()))).pack(side='left', padx=2)

        def export_text():
            path = self.dest('.txt', 'REO_OCR')
            if path:
                self.safe(lambda: e.fresh(path).write_text(t.get('1.0', 'end-1c'), encoding='utf-8-sig'))

        def export_word():
            path = self.dest('.docx', 'REO_OCR')
            val = t.get('1.0', 'end-1c')
            if path:
                def write():
                    from docx import Document
                    dest = e.fresh(path)
                    doc = Document()
                    for line in val.splitlines():
                        doc.add_paragraph(line)
                    doc.save(dest)
                self.safe(write)

        def searchable_from_edited():
            val = t.get('1.0', 'end-1c').strip()
            if not val:
                return mb.showwarning('Searchable PDF', 'ยังไม่มีข้อความในช่องทางขวา กรุณา OCR หรือดึงข้อความก่อน', parent=w)
            path = self.dest(initial=source + '_searchable_edited')
            if not path:
                return
            idx_list = [r['page'] - 1 for r in results] if results else [pg.get() - 1]
            pages_text = [(idx_list[0], val)] if len(idx_list) == 1 else [(r['page'] - 1, r['text']) for r in results]
            self.job(lambda: p.create_searchable_pdf_from_text(data, pages_text, path), lambda _: mb.showinfo('PDF', 'บันทึก Searchable PDF (จากข้อความที่ตรวจแก้) แล้ว\n' + path, parent=w))

        def searchable():
            def execute():
                idx = p.page_selection(scope.get(), n, pg.get() - 1)
                path = self.dest(initial=source + '_searchable')
                d_val = int(dpi.get())
                l_val = lang.get()
                if path and mb.askyesno('Searchable PDF', 'สร้างสำเนาจากภาพด้วย Tesseract? ฟอร์ม ลิงก์ และ Annotation จะถูกแปลงเป็นภาพ', parent=w):
                    self.job(lambda: e.ocr_snapshot(data, idx, dpi=d_val, lang=l_val, out=path), lambda _: mb.showinfo('PDF', 'บันทึกแล้ว ' + path, parent=w))
            self.safe(execute)

        for label, fn in [('TXT', export_text), ('Word', export_word), ('ผลทางเลือก', alternative), ('Searchable PDF', searchable), ('PDF (จากข้อความที่แก้)', searchable_from_edited)]:
            self.button(footer, label, fn).pack(side='left', padx=2)

        def get_audio():
            if self._player is None:
                import pygame
                pygame.mixer.init()
                self._player = pygame.mixer.music
            return self._player

        def play(export=False, test=False):
            val = 'สวัสดีค่ะ นี่คือการทดสอบเสียงภาษาไทย' if test else value()
            if not test and not val.strip():
                return mb.showwarning('Reader', 'ไม่มีข้อความสำหรับอ่าน กรุณาดึงข้อความหรือ OCR ก่อน', parent=w)
            v = voice.get()
            r = int(rate.get())
            if not export and self._audio_state == 'paused' and not test:
                self._player.unpause()
                self._audio_clock = time.monotonic()
                self._audio_state = 'playing'
                status.set('กำลังเล่นเสียงภาษาไทย')
                return
            if not export and self._audio_state in ('playing', 'buffering') and not test:
                return
            if export:
                out = self.dest('.wav', 'REO_voice')
                if not out:
                    return
                self.stop_audio()
                status.set('กำลังสร้าง WAV ทุกช่วง...')
                def export_job():
                    try:
                        return True, p.synthesize(val, out, v, r)
                    except Exception as ex:
                        return False, str(ex)
                def export_done(result):
                    ok, msg = result
                    if not w.winfo_exists():
                        return
                    status.set('บันทึก WAV แล้ว' if ok else 'สร้าง WAV ไม่สำเร็จ: ' + msg)
                    (mb.showinfo if ok else mb.showerror)('WAV', msg, parent=w)
                self.job(export_job, export_done)
                return
            self.stop_audio()
            duration[0] = 0
            progress['value'] = 0
            session = {'queue': queue.Queue(), 'cancel': threading.Event(), 'done': threading.Event(), 'folder': Path(tempfile.mkdtemp(prefix='reo_voice_')), 'pending': [], 'finished': False, 'played': 0, 'received': 0, 'total_seconds': 0., 'current_seconds': 0., 'completed_seconds': 0., 'error': None}
            self._speech_session = session
            self._audio_state = 'buffering'
            status.set('กำลังเตรียมเสียงช่วงแรก • เริ่มเล่นทันทีเมื่อพร้อม')

            def worker():
                try:
                    for path in p.speech_parts(val, session['folder'], v, r, session['cancel']):
                        if session['cancel'].is_set():
                            break
                        session['queue'].put(('part', path))
                except Exception as ex:
                    session['queue'].put(('error', str(ex)))
                finally:
                    session['queue'].put(('done', None))
                    session['done'].set()
                    if session['cancel'].is_set():
                        shutil.rmtree(session['folder'], ignore_errors=True)

            threading.Thread(target=worker, daemon=True).start()

        def pause():
            if self._audio_state == 'playing':
                self._player.pause()
                self._audio_elapsed += time.monotonic() - self._audio_clock
                self._audio_state = 'paused'
                status.set('พักเสียง • กดเล่น / ต่อ เพื่ออ่านต่อ')

        def stop():
            self.stop_audio()
            progress['value'] = 0
            duration[0] = 0
            status.set('หยุดเสียงแล้ว • กดเล่นเพื่อเริ่มใหม่')

        for label, fn in [('▶ เล่น / ต่อ', play), ('Ⅱ พัก', pause), ('■ หยุด', stop), ('WAV', lambda: play(True)), ('ทดสอบเสียง', lambda: play(test=True))]:
            self.button(audio, label, fn, label.startswith('▶')).pack(side='left', padx=2)

        def change_volume(v):
            if self._player:
                self._player.set_volume(float(v) / 100)

        tk.Scale(footer, from_=0, to=100, variable=volume, orient='horizontal', command=change_volume, length=80, bg=self.panel, fg=self.fg, highlightthickness=0).pack(side='right')
        self.label(footer, 'เสียง', 9).pack(side='right')

        def tick():
            if not w.winfo_exists():
                return
            session = self._speech_session
            if session:
                try:
                    while True:
                        kind, payload = session['queue'].get_nowait()
                        if kind == 'part':
                            with wave.open(payload, 'rb') as wav:
                                secs = wav.getnframes() / wav.getframerate()
                            session['pending'].append((payload, secs))
                            session['received'] += 1
                            session['total_seconds'] += secs
                        elif kind == 'error':
                            session['error'] = payload
                        else:
                            session['finished'] = True
                except queue.Empty:
                    pass
                try:
                    if session['error']:
                        msg = session['error']
                        self.stop_audio()
                        status.set('สร้างเสียงไม่สำเร็จ: ' + msg)
                        mb.showerror('Audio', msg + '\nลองเลือก Windows Thai หรืออ่านข้อความสั้นลง', parent=w)
                    else:
                        if self._audio_state == 'playing' and not self._player.get_busy():
                            self._player.unload()
                            session['completed_seconds'] += session['current_seconds']
                            self._audio_elapsed = 0
                            self._audio_state = 'buffering'
                        if self._audio_state == 'buffering':
                            if session['pending']:
                                path, secs = session['pending'].pop(0)
                                player = get_audio()
                                player.load(path)
                                player.set_volume(volume.get() / 100)
                                player.play()
                                session['played'] += 1
                                session['current_seconds'] = secs
                                self._audio_clock = time.monotonic()
                                self._audio_elapsed = 0
                                self._audio_state = 'playing'
                            elif session['finished']:
                                secs = session['completed_seconds']
                                self.stop_audio()
                                duration[0] = secs
                                self._audio_elapsed = secs
                                status.set('เล่นเสียงจบแล้ว')
                            else:
                                status.set('กำลังเตรียมเสียงช่วงถัดไป...')
                        if self._speech_session is session and self._audio_state == 'playing':
                            status.set(f'กำลังเล่นช่วง {session["played"]} • สร้างแล้ว {session["received"]} ช่วง' + (' • ครบแล้ว' if session['finished'] else ' • กำลังสร้างช่วงต่อไป'))
                except Exception as ex:
                    self.stop_audio()
                    status.set('เล่นเสียงไม่ได้: ' + str(ex))
                    mb.showerror('Audio', str(ex), parent=w)
            session = self._speech_session
            elapsed = self._audio_elapsed + (time.monotonic() - self._audio_clock if self._audio_state == 'playing' else 0)
            if session:
                elapsed = session['completed_seconds'] + (min(session['current_seconds'], elapsed) if self._audio_state in ('playing', 'paused') else 0)
                duration[0] = session['total_seconds']

            def fmt(x):
                return f'{int(x) // 60:02}:{int(x) % 60:02}'

            timeline.set(fmt(min(elapsed, duration[0])) + ' / ' + (fmt(duration[0]) if not session or session['finished'] else '...'))
            progress['value'] = min(100, elapsed / max(.01, duration[0]) * 100)
            w.after(150, tick)

        def close():
            if self.busy:
                return mb.showinfo('Reader', 'กำลังประมวลผล กรุณารอให้เสร็จ', parent=w)
            self.stop_audio()
            w.destroy()
            self._reader_window = None

        w.protocol('WM_DELETE_WINDOW', close)
        tick()
        if read:
            if digital_current:
                w.after(150, load_digital_text)
            else:
                w.after(200, start_ocr)

    # ---------------- 9. Stamps, Thai Page Numbers & Draw Signature ----------------
    def stamp_text(self):
        if not self.get_document():
            return
        if self.view != 'editor':
            self.editor()
        w = self.dialog('ตราประทับราชการ / ลายน้ำ (Stamp & Watermark)', '640x520')
        w.grab_set()
        bar = self.frame(w, self.bg)
        bar.pack(side='bottom', fill='x', padx=18, pady=10)
        self.label(w, 'ตราประทับข้อความ / ลายน้ำ', 16, True).pack(anchor='w', padx=18, pady=(12, 6))
        txt_var = tk.StringVar(value='สำเนาถูกต้อง')
        mode_var = tk.StringVar(value='stamp')
        pos_var = tk.StringVar(value='top-right')
        col_var = tk.StringVar(value='#B91C1C')
        size_var = tk.IntVar(value=22)
        op_var = tk.DoubleVar(value=0.35)
        scope_var = tk.StringVar(value='All')
        border_var = tk.BooleanVar(value=True)
        date_var = tk.BooleanVar(value=True)
        thai_d_var = tk.BooleanVar(value=True)

        p_row = self.frame(w)
        p_row.pack(fill='x', padx=18, pady=4)
        self.label(p_row, 'ข้อความสำเร็จรูป:', 9).pack(side='left', padx=6)
        ttk.Combobox(p_row, textvariable=txt_var, values=STAMP_PRESETS, width=26).pack(side='left', padx=4, pady=4)

        m_row = self.frame(w)
        m_row.pack(fill='x', padx=18, pady=4)
        tk.Radiobutton(m_row, text='ตราประทับมีกรอบ (วางตามมุม)', variable=mode_var, value='stamp', bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(side='left', padx=8, pady=4)
        tk.Radiobutton(m_row, text='ลายน้ำเอียง 45° กลางหน้า', variable=mode_var, value='watermark', bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(side='left', padx=8, pady=4)

        g = self.frame(w)
        g.pack(fill='x', padx=18, pady=4)
        self.label(g, 'ตำแหน่ง:', 9).grid(row=0, column=0, sticky='w', padx=6, pady=4)
        ttk.Combobox(g, textvariable=pos_var, values=('top-left', 'top-center', 'top-right', 'center', 'bottom-left', 'bottom-center', 'bottom-right'), state='readonly', width=14).grid(row=0, column=1, padx=4)
        self.label(g, 'ขนาด (pt):', 9).grid(row=0, column=2, sticky='w', padx=6)
        ttk.Spinbox(g, from_=10, to=96, textvariable=size_var, width=6).grid(row=0, column=3, padx=4)
        self.label(g, 'ช่วงหน้า:', 9).grid(row=1, column=0, sticky='w', padx=6, pady=4)
        tk.Entry(g, textvariable=scope_var, width=15, bg=self.bg, fg=self.fg, insertbackground=self.fg).grid(row=1, column=1, padx=4)
        self.label(g, 'ความทึบ (ลายน้ำ):', 9).grid(row=1, column=2, sticky='w', padx=6)
        tk.Scale(g, from_=0.1, to=1.0, resolution=0.05, orient='horizontal', variable=op_var, length=100, bg=self.panel, fg=self.fg, highlightthickness=0).grid(row=1, column=3, padx=4)

        c_row = self.frame(w)
        c_row.pack(fill='x', padx=18, pady=4)
        self.label(c_row, 'สี:', 9).pack(side='left', padx=6)
        sw = tk.Label(c_row, bg=col_var.get(), width=3, relief='solid', bd=1)
        sw.pack(side='left', padx=3)
        for qc in ('#B91C1C', '#1D4ED8', '#15803D', '#334155', '#7C3AED'):
            b_c = tk.Label(c_row, bg=qc, width=2, cursor='hand2')
            b_c.pack(side='left', padx=2, pady=4)
            b_c.bind('<Button-1>', lambda ev, c=qc: (col_var.set(c), sw.configure(bg=c)))
        tk.Checkbutton(c_row, text='ใส่กรอบสี่เหลี่ยม', variable=border_var, bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(side='left', padx=10)
        tk.Checkbutton(c_row, text='ใส่วันที่ไทยอัตโนมัติ', variable=date_var, bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(side='left', padx=6)
        tk.Checkbutton(c_row, text='เลขไทย', variable=thai_d_var, bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(side='left', padx=4)

        prev_lbl = self.label(w, '', 14, True, fg='#B91C1C')
        prev_lbl.pack(pady=14)

        def upd_prev(*_a):
            sample = txt_var.get().strip() or 'ตราประทับ'
            if date_var.get():
                sample += '\nวันที่ ' + e.thai_date_string(thai_digits=thai_d_var.get())
            prev_lbl.configure(text=sample, fg=col_var.get())

        for v in (txt_var, col_var, date_var, thai_d_var):
            v.trace_add('write', upd_prev)
        upd_prev()

        def apply_stamp():
            try:
                idx = p.page_selection(scope_var.get(), len(self.doc), self.page)
            except ValueError as ex:
                return mb.showwarning(APP, str(ex), parent=w)
            self.edit(lambda: e.add_stamp(
                self.doc, idx, txt_var.get(), mode=mode_var.get(), hexcode=col_var.get(),
                size=size_var.get(), opacity=op_var.get(), position=pos_var.get(),
                border=border_var.get(), add_date=date_var.get(), thai_digits=thai_d_var.get(),
                font=self._default_note_font,
            ))
            w.destroy()

        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'วางตราประทับ', apply_stamp, True).pack(side='right')

    def number_pages(self):
        if not self.get_document():
            return
        if self.view != 'editor':
            self.editor()
        w = self.dialog('ใส่เลขหน้า (รองรับเลขไทย / ข้ามหน้าปก)', '560x440')
        w.grab_set()
        bar = self.frame(w, self.bg)
        bar.pack(side='bottom', fill='x', padx=18, pady=12)
        self.label(w, 'ตั้งค่าเลขหน้ากระดาษ', 16, True).pack(anchor='w', padx=18, pady=(14, 6))
        fmt_var = tk.StringVar(value='หน้า {n} / {total}')
        pos_var = tk.StringVar(value='top-center')
        thai_var = tk.BooleanVar(value=True)
        start_pg = tk.IntVar(value=1)
        start_num = tk.IntVar(value=1)
        size_var = tk.IntVar(value=14)

        rows = [
            ('รูปแบบ ({n}=เลขหน้า, {total}=ทั้งหมด):', lambda h: ttk.Combobox(h, textvariable=fmt_var, values=('{n}', '- {n} -', 'หน้า {n}', 'หน้า {n} / {total}'), width=20)),
            ('ตำแหน่ง:', lambda h: ttk.Combobox(h, textvariable=pos_var, values=('top-left', 'top-center', 'top-right', 'bottom-left', 'bottom-center', 'bottom-right'), state='readonly', width=20)),
            ('เริ่มใส่ตั้งแต่หน้าที่ (ใส่ 2 เพื่อข้ามปก):', lambda h: ttk.Spinbox(h, from_=1, to=max(1, len(self.doc)), textvariable=start_pg, width=8)),
            ('เลขเริ่มต้น:', lambda h: ttk.Spinbox(h, from_=1, to=9999, textvariable=start_num, width=8)),
            ('ขนาดอักษร (pt):', lambda h: ttk.Spinbox(h, from_=8, to=36, textvariable=size_var, width=8)),
        ]
        for lbl, fn in rows:
            r = self.frame(w)
            r.pack(fill='x', padx=18, pady=4)
            self.label(r, lbl, 10).pack(side='left', padx=6)
            fn(r).pack(side='right', padx=6, pady=4)
        tk.Checkbutton(w, text='ใช้เลขไทย (๑, ๒, ๓, ...)', variable=thai_var, bg=self.bg, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=22, pady=6)

        def apply_nums():
            self.edit(lambda: e.add_page_numbers(
                self.doc, fmt=fmt_var.get(), position=pos_var.get(), thai_digits=thai_var.get(),
                start_page=start_pg.get(), start_num=start_num.get(), size=size_var.get(),
                font=self._default_note_font,
            ))
            w.destroy()

        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'ใส่เลขหน้า', apply_nums, True).pack(side='right')

    def draw_signature_dialog(self) -> str | None:
        """Draw a transparent-background signature with the mouse and save to Signature Library."""
        root = self.pref / 'signatures'
        root.mkdir(exist_ok=True)
        w = self.dialog('วาดลายเซ็นด้วยเมาส์ (พื้นหลังโปร่งใส)', '620x440')
        w.grab_set()
        bar = self.frame(w, self.bg)
        bar.pack(side='bottom', fill='x', padx=16, pady=10)
        self.label(w, 'เซ็นชื่อในกรอบด้านล่าง (บันทึกเป็น PNG โปร่งใสอัตโนมัติ)', 13, True).pack(anchor='w', padx=16, pady=(12, 4))
        col_var = tk.StringVar(value='#1E3A8A')
        width_var = tk.IntVar(value=3)
        tb = self.frame(w)
        tb.pack(fill='x', padx=16, pady=4)
        self.label(tb, 'สีปากกา:', 9).pack(side='left', padx=6)
        for name_c, hx in [('น้ำเงินราชการ', '#1E3A8A'), ('ดำ', '#111111'), ('น้ำเงินเข้ม', '#1D4ED8')]:
            self.button(tb, name_c, lambda c=hx: col_var.set(c)).pack(side='left', padx=2)
        self.label(tb, 'ขนาดเส้น:', 9).pack(side='left', padx=(12, 2))
        ttk.Spinbox(tb, from_=1, to=10, textvariable=width_var, width=4).pack(side='left')

        c = tk.Canvas(w, bg='white', height=220, highlightthickness=1, highlightbackground=self.edge, cursor='pencil')
        c.pack(fill='both', expand=True, padx=16, pady=8)
        strokes = []
        cur = []

        def down(ev):
            cur.clear()
            cur.append((ev.x, ev.y))

        def move(ev):
            if not cur:
                return
            x0, y0 = cur[-1]
            c.create_line(x0, y0, ev.x, ev.y, fill=col_var.get(), width=width_var.get(), capstyle='round', joinstyle='round')
            cur.append((ev.x, ev.y))

        def up(_ev):
            if len(cur) >= 2:
                strokes.append((list(cur), col_var.get(), width_var.get()))
            cur.clear()

        c.bind('<ButtonPress-1>', down)
        c.bind('<B1-Motion>', move)
        c.bind('<ButtonRelease-1>', up)
        saved_path = [None]

        def save_sig():
            if not strokes:
                return mb.showwarning(APP, 'กรุณาวาดลายเซ็นก่อนบันทึก', parent=w)
            cw, ch = max(400, c.winfo_width()), max(180, c.winfo_height())
            scale = 2
            im = Image.new('RGBA', (cw * scale, ch * scale), (255, 255, 255, 0))
            draw = ImageDraw.Draw(im)
            for pts, hx, wd in strokes:
                rgb = tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
                scaled = [(x * scale, y * scale) for x, y in pts]
                draw.line(scaled, fill=rgb, width=wd * scale, joint='curve')
            bbox = im.getbbox()
            if bbox:
                pad = 12
                im = im.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(im.width, bbox[2] + pad), min(im.height, bbox[3] + pad)))
            out = root / f'sig_{uuid.uuid4().hex[:8]}.png'
            im.save(out, format='PNG')
            saved_path[0] = str(out)
            w.destroy()

        self.button(bar, 'ล้างกระดาน', lambda: (c.delete('all'), strokes.clear())).pack(side='left')
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'บันทึกลายเซ็น', save_sig, True).pack(side='right')
        self.wait_window(w)
        return saved_path[0]

    def signature_library(self):
        root = self.pref / 'signatures'
        root.mkdir(exist_ok=True)
        w = self.dialog('คลังลายเซ็น / Signature library', '700x560')
        self.label(w, 'จัดการลายเซ็น (รองรับวาดลายเซ็นใหม่ และตัดพื้นหลังสีขาวให้โปร่งใสอัตโนมัติ)', fg=self.muted, size=10).pack(padx=12, pady=8)
        remove_bg = tk.BooleanVar(value=True)
        tk.Checkbutton(w, text='ตัดพื้นหลังสีขาวให้โปร่งใสอัตโนมัติเมื่อนำเข้ารูป', variable=remove_bg, bg=self.bg, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=16)
        ls = tk.Listbox(w, bg=self.panel, fg=self.fg, exportselection=False, font=(self.family, 11))
        ls.pack(fill='x', padx=16, pady=8)
        preview = self.label(w, '')
        preview.pack(fill='both', expand=True, padx=12)
        items = []

        def refresh():
            items[:] = sorted(root.glob('*.png'))
            ls.delete(0, 'end')
            for p_item in items:
                ls.insert('end', p_item.stem)
            preview.configure(image='', text='')

        def selected():
            return items[ls.curselection()[0]] if ls.curselection() else None

        def show(_ev=None):
            p_item = selected()
            if p_item:
                with Image.open(p_item) as im:
                    im = im.convert('RGBA')
                    im.thumbnail((480, 200))
                    preview.image = ImageTk.PhotoImage(im)
                    preview.configure(image=preview.image)

        ls.bind('<<ListboxSelect>>', show)

        def add_img():
            p_item = fd.askopenfilename(parent=w, filetypes=IMG)
            if not p_item:
                return
            if not mb.askyesno(APP, 'จัดเก็บสำเนารูปในคลังภายในเครื่อง? ใช้เฉพาะรูปที่ได้รับอนุญาต', parent=w):
                return
            im = e.remove_white_background(p_item) if remove_bg.get() else Image.open(p_item).convert('RGBA')
            im.save(root / (uuid.uuid4().hex[:8] + '_' + Path(p_item).stem[:60] + '.png'))
            refresh()

        def draw_add():
            if self.draw_signature_dialog():
                refresh()

        def place():
            p_item = selected()
            if p_item:
                self.signature_path = str(p_item)
                self.select_tool('signature')
                self.status.set('ลากกล่องเพื่อวางภาพ / Drag to place')
                w.destroy()

        def delete():
            p_item = selected()
            if p_item and mb.askyesno(APP, 'ลบจากคลัง?', parent=w):
                p_item.unlink()
                refresh()

        bar = self.frame(w)
        bar.pack(fill='x', padx=12, pady=10)
        for n_lbl, fn in [('นำเข้ารูป', add_img), ('วาดลายเซ็นใหม่', draw_add), ('ลบ', delete), ('นำไปวางบน PDF', place)]:
            self.button(bar, n_lbl, fn, n_lbl.startswith('นำไปวาง')).pack(side='left', padx=3)
        refresh()

    # ---------------- 10. Security (Separate User/Owner PW + Permissions + Metadata Viewer) ----------------
    def password_action(self, unlock):
        if unlock:
            return super().password_action(True)
        path = self.choose()
        if not path:
            return
        w = self.dialog('ตั้งรหัสผ่านและจำกัดสิทธิ์ PDF (AES-256)', '540x430')
        w.grab_set()
        self.label(w, f'ป้องกันไฟล์: {Path(path).name}', 15, True).pack(anchor='w', padx=18, pady=(14, 6))
        upw = tk.StringVar()
        opw = tk.StringVar()
        p_print = tk.BooleanVar(value=True)
        p_copy = tk.BooleanVar(value=False)
        p_mod = tk.BooleanVar(value=False)
        self.label(w, 'รหัสผ่านสำหรับเปิดอ่านไฟล์ (User Password — เว้นว่างได้ถ้าจำกัดสิทธิ์อย่างเดียว):', 9, True).pack(anchor='w', padx=18, pady=(4, 2))
        tk.Entry(w, textvariable=upw, show='•', bg=self.panel, fg=self.fg, insertbackground=self.fg, font=(self.family, 11)).pack(fill='x', padx=18, ipady=4)
        self.label(w, 'รหัสผ่านเจ้าของเอกสาร (Owner Password — สำหรับปลดล็อกสิทธิ์):', 9, True).pack(anchor='w', padx=18, pady=(8, 2))
        tk.Entry(w, textvariable=opw, show='•', bg=self.panel, fg=self.fg, insertbackground=self.fg, font=(self.family, 11)).pack(fill='x', padx=18, ipady=4)
        pf = self.frame(w)
        pf.pack(fill='x', padx=18, pady=10)
        self.label(pf, 'สิทธิ์ที่อนุญาตให้ผู้เปิดอ่าน:', 10, True).pack(anchor='w', padx=8, pady=(4, 2))
        for txt_c, v in [('อนุญาตให้พิมพ์เอกสาร (Print)', p_print), ('อนุญาตให้คัดลอกข้อความ (Copy)', p_copy), ('อนุญาตให้แก้ไข/ใส่คำอธิบาย (Modify/Annotate)', p_mod)]:
            tk.Checkbutton(pf, text=txt_c, variable=v, bg=self.panel, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=10, pady=2)
        chosen = []

        def confirm():
            u, o = upw.get(), opw.get()
            if not u and not o:
                return mb.showwarning(APP, 'กรุณากรอกอย่างน้อย 1 รหัสผ่าน', parent=w)
            perms = 0
            if p_print.get():
                perms |= fitz.PDF_PERM_PRINT | fitz.PDF_PERM_PRINT_HQ
            if p_copy.get():
                perms |= fitz.PDF_PERM_COPY
            if p_mod.get():
                perms |= fitz.PDF_PERM_MODIFY | fitz.PDF_PERM_ANNOTATE | fitz.PDF_PERM_FORM
            chosen.append((u, o or u, perms))
            w.destroy()

        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=10)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'เข้ารหัสและบันทึกเป็น...', confirm, True).pack(side='right')
        self.wait_window(w)
        if chosen:
            out = self.dest(initial=Path(path).stem + '_protected')
            if out:
                u, o, perms = chosen[0]
                self.job(lambda: e.protect(path, out, u, owner_password=o, permissions=perms))

    def metadata(self):
        path = self.choose()
        if not path:
            return
        with e.open_pdf(path) as d:
            meta = dict(d.metadata or {})
        lines = [f'{k}: {v}' for k, v in meta.items() if v] or ['(ไม่พบข้อมูล Metadata ในเอกสารนี้)']
        w = self.dialog('ตรวจสอบและลบ Metadata', '580x420')
        w.grab_set()
        self.label(w, f'Metadata ปัจจุบัน: {Path(path).name}', 14, True).pack(anchor='w', padx=16, pady=(12, 4))
        box = self.text_widget(w, height=10)
        box.pack(fill='both', expand=True, padx=16, pady=6)
        box.insert('1.0', '\n'.join(lines))
        box.configure(state='disabled')
        go = [False]
        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=16, pady=10)
        self.button(bar, 'ปิด', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'ลบ Metadata และบันทึกเป็น...', lambda: (go.__setitem__(0, True), w.destroy()), True).pack(side='right')
        self.wait_window(w)
        if go[0]:
            out = self.dest(initial=Path(path).stem + '_no_metadata')
            if out:
                def run():
                    with e.open_pdf(path) as d:
                        d.set_metadata({})
                        d.del_xml_metadata()
                        return e.save(d, out)
                self.job(run)

    # ---------------- 11. AI Office (Offline Gov Templates, Copy, Word Export, Char Counter, Refine) ----------------
    def ai_office(self):
        if not self.get_document():
            return
        if self.view != 'editor':
            self.editor()
        w = self.dialog('REO AI Smart Office', '1020x740')
        buttons = self.frame(w)
        buttons.pack(side='bottom', fill='x', padx=16, pady=8)
        hero = self.frame(w, self.bg)
        hero.pack(fill='x', padx=16, pady=6)
        mascot = self.icon('ai', 64)
        art = tk.Label(hero, image=mascot, bg=self.bg)
        art.image = mascot
        art.pack(side='left')
        self.label(hero, 'REO Assistant • Gemini Cloud & แม่แบบสารบรรณออฟไลน์', 17, True).pack(side='left', padx=10)
        self.button(hero, 'AI Setup', self.ai_setup, icon_key='settings').pack(side='right')
        char_var = tk.StringVar(value='')
        info_bar = self.frame(w, self.bg)
        info_bar.pack(fill='x', padx=16)
        self.label(info_bar, 'Cloud AI: ห้ามส่งข้อมูลลับ/ส่วนบุคคล • ตรวจร่างก่อนลงนาม • ' + self.model, fg=self.muted, size=9).pack(side='left')
        self.label(info_bar, textvariable=char_var, fg=self.accent, size=9, bold=True).pack(side='right')

        body = self.frame(w, self.bg)
        body.pack(fill='both', expand=True, padx=12, pady=6)
        left = self.frame(body)
        left.pack(side='left', fill='both', expand=True, padx=4)
        right = self.frame(body)
        right.pack(side='left', fill='both', expand=True, padx=4)
        self.label(left, 'ข้อความต้นฉบับ / Source', bold=True).pack()
        self.label(right, 'ร่าง / Draft (แก้ไขได้ก่อนวางลง PDF)', bold=True).pack()
        src = self.text_widget(left)
        src.configure(width=34)
        src.pack(fill='both', expand=True)
        dst = self.text_widget(right)
        dst.configure(width=34)
        dst.pack(fill='both', expand=True)

        def upd_chars(_ev=None):
            n_ch = len(src.get('1.0', 'end-1c'))
            char_var.set(f'{n_ch:,} / 24,000 ตัวอักษร' + (' (เกินขีดจำกัด!)' if n_ch > 24000 else ''))

        src.bind('<KeyRelease>', upd_chars)

        def source_text(indices):
            return '\n\n'.join(f'[หน้า {i + 1}]\n' + self.doc[i].get_text(sort=True) for i in indices)

        def setsrc(val):
            if w.winfo_exists():
                src.delete('1.0', 'end')
                src.insert('1.0', val)
                upd_chars()

        def setdst(val):
            if w.winfo_exists():
                dst.delete('1.0', 'end')
                dst.insert('1.0', val)

        setsrc(source_text([self.page]))
        bar = self.frame(w)
        bar.pack(fill='x', padx=16, pady=3)
        self.button(bar, 'อ่านข้อความหน้านี้', lambda: setsrc(source_text([self.page]))).pack(side='left', padx=2)
        self.button(bar, 'อ่านข้อความทุกหน้า', lambda: setsrc(source_text(range(len(self.doc))))).pack(side='left', padx=2)
        self.button(bar, 'OCR หน้านี้', lambda: self.do_ocr([self.page], lambda v: setsrc(f'[หน้า {self.page + 1}]\n' + v))).pack(side='left', padx=2)

        # Offline Government Templates
        tpl_var = tk.StringVar(value='เลือกแม่แบบเกษียน (ออฟไลน์)...')
        tpl_cb = ttk.Combobox(bar, textvariable=tpl_var, values=list(GOV_TEMPLATES.keys()), state='readonly', width=26)
        tpl_cb.pack(side='right', padx=4)

        def apply_tpl(_ev=None):
            k = tpl_var.get()
            if k in GOV_TEMPLATES:
                setdst(GOV_TEMPLATES[k])

        tpl_cb.bind('<<ComboboxSelected>>', apply_tpl)

        def run(question_txt, include_draft=False):
            if not self.ai_enabled or not self.ai_key:
                mb.showinfo(APP, 'เปิด Gemini และกรอก API Key ใน AI Setup ก่อน', parent=w)
                self.ai_setup()
                return
            context = src.get('1.0', 'end-1c')
            if include_draft and dst.get('1.0', 'end-1c').strip():
                context = context + '\n\n[ร่างเดิมที่ต้องการปรับแก้]\n' + dst.get('1.0', 'end-1c').strip()
            model, groups, key = self.model, self.groups, self.ai_key
            if not context.strip():
                return mb.showwarning(APP, 'ไม่พบข้อความ กรุณา OCR ก่อน', parent=w)
            if not mb.askyesno(
                APP,
                'จะส่งข้อความในช่องต้นฉบับ คำถาม และชื่อกลุ่มงานที่ตั้งไว้ ไปยัง Google Gemini ผ่านอินเทอร์เน็ต\n\n'
                'ห้ามส่งหนังสือลับ ข้อมูลส่วนบุคคล หรือข้อมูลที่หน่วยงานไม่อนุญาต\n\nยืนยันส่งหรือไม่?',
                parent=w, default='no',
            ):
                return
            self.job(lambda: gemini_ai(key, model, question_txt, context, groups), setdst)

        actions = self.frame(w)
        actions.pack(fill='x', padx=16, pady=3)
        for n_lbl, q_txt in [
            ('สรุป', 'สรุปสาระสำคัญและสิ่งที่ต้องดำเนินการ อ้างหน้า'),
            ('ร่างเกษียน', 'ร่างข้อความเกษียนหนังสือโดยใช้ภาษาราชการ ไม่เดาผู้รับผิดชอบ ระบุสิ่งที่ต้องยืนยัน'),
            ('ดึงข้อมูล', 'ดึงเลขหนังสือ วันที่ เรื่อง จาก เรียน กำหนดส่งและกลุ่มงาน โดยระบุเลขหน้า'),
            ('ร่างตอบกลับ', 'ร่างหนังสือตอบกลับโดยไม่สมมติข้อมูลที่ไม่มี'),
            ('ปรับภาษา', 'ปรับข้อความเป็นภาษาราชการ กระชับ รักษาข้อเท็จจริง'),
        ]:
            self.button(actions, n_lbl, lambda x=q_txt: run(x)).pack(side='left', padx=2)

        question = tk.Entry(w, font=(self.family, 11), bg=self.panel, fg=self.fg, insertbackground=self.fg)
        question.pack(fill='x', padx=16, pady=4, ipady=3)
        self.button(buttons, 'ถาม AI / Ask', lambda: run(question.get()), True).pack(side='left', padx=2)
        self.button(buttons, 'ปรับแก้ร่างต่อ', lambda: run(question.get() or 'ปรับปรุงร่างให้กระชับและเป็นทางการมากขึ้น', include_draft=True)).pack(side='left', padx=2)
        self.button(buttons, 'คัดลอกร่าง', lambda: (self.clipboard_clear(), self.clipboard_append(dst.get('1.0', 'end-1c')))).pack(side='left', padx=2)

        def export_draft_docx():
            val = dst.get('1.0', 'end-1c').strip()
            if not val:
                return mb.showwarning(APP, 'ยังไม่มีร่างข้อความ', parent=w)
            out = self.dest('.docx', 'REO_draft')
            if out:
                def wr():
                    from docx import Document
                    doc = Document()
                    for ln in val.splitlines():
                        doc.add_paragraph(ln)
                    doc.save(e.fresh(out))
                self.safe(wr)

        self.button(buttons, 'ส่งออก Word', export_draft_docx).pack(side='left', padx=2)

        def place():
            value = dst.get('1.0', 'end-1c').strip()
            if value and mb.askyesno(APP, 'ยืนยันว่าได้ตรวจสอบร่างแล้ว?', parent=w):
                self.pending_text = value
                self.ink = '#252139'
                w.destroy()
                self.select_tool('text')
                self.set_color(self.ink)
                self.status.set('ลากกล่องบน PDF เพื่อวางข้อความเกษียน')

        self.button(buttons, 'วางร่างบน PDF', place, True).pack(side='right')

    # ---------------- 12. Document Register (Search, Filter, Delete, Attach/Open PDF, Due Highlight, Backup) ----------------
    def register(self):
        w = self.dialog('ทะเบียนหนังสือรับ–ส่ง / Register', '1080x660')
        bar = self.frame(w)
        bar.pack(side='bottom', fill='x', padx=12, pady=8)
        db = self.pref / 'register.sqlite'
        with closing(sqlite3.connect(db)) as c:
            c.execute('CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,kind TEXT,ref TEXT,date TEXT,subject TEXT,owner TEXT,due TEXT,status TEXT)')
            cols = [r[1] for r in c.execute('PRAGMA table_info(records)')]
            if 'file_path' not in cols:
                c.execute("ALTER TABLE records ADD COLUMN file_path TEXT DEFAULT ''")
            c.commit()

        # Search & Filter Bar
        fbar = self.frame(w)
        fbar.pack(fill='x', padx=12, pady=(8, 4))
        q_var = tk.StringVar()
        fk_var = tk.StringVar(value='ทั้งหมด')
        fs_var = tk.StringVar(value='ทั้งหมด')
        self.label(fbar, 'ค้นหา:', 10, True).pack(side='left', padx=6)
        tk.Entry(fbar, textvariable=q_var, width=26, bg=self.bg, fg=self.fg, insertbackground=self.fg).pack(side='left', padx=4, ipady=2)
        self.label(fbar, 'ประเภท:', 10).pack(side='left', padx=(8, 2))
        ttk.Combobox(fbar, textvariable=fk_var, values=('ทั้งหมด', 'รับ', 'ส่ง'), state='readonly', width=8).pack(side='left', padx=2)
        self.label(fbar, 'สถานะ:', 10).pack(side='left', padx=(8, 2))
        ttk.Combobox(fbar, textvariable=fs_var, values=('ทั้งหมด', 'รอดำเนินการ', 'กำลังดำเนินการ', 'เสร็จสิ้น'), state='readonly', width=14).pack(side='left', padx=2)

        # Form Fields
        fields = ['ประเภท / Type', 'เลขหนังสือ / Ref', 'วันที่ / Date', 'เรื่อง / Subject', 'ผู้รับผิดชอบ / Owner', 'กำหนดส่ง / Due (YYYY-MM-DD)', 'สถานะ / Status', 'ไฟล์ PDF แนบ']
        keys = ['kind', 'ref', 'date', 'subject', 'owner', 'due', 'status', 'file_path']
        form = self.frame(w)
        form.pack(fill='x', padx=12, pady=4)
        entries = []
        for i, n_lbl in enumerate(fields):
            self.label(form, n_lbl, size=9).grid(row=i // 4 * 2, column=i % 4, sticky='w', padx=3)
            ent = tk.Entry(form, font=(self.family, 10), bg=self.bg, fg=self.fg, insertbackground=self.fg)
            ent.grid(row=i // 4 * 2 + 1, column=i % 4, sticky='ew', padx=3, pady=2)
            form.columnconfigure(i % 4, weight=1)
            entries.append(ent)
        entries[0].insert(0, 'รับ')
        entries[2].insert(0, datetime.date.today().isoformat())
        entries[6].insert(0, 'รอดำเนินการ')
        if self.source:
            entries[7].insert(0, str(self.source))

        tree = ttk.Treeview(w, columns=keys, show='headings', height=13)
        tree.pack(fill='both', expand=True, padx=12, pady=6)
        widths = [65, 110, 90, 240, 120, 95, 100, 150]
        for k, n_lbl, wd in zip(keys, fields, widths):
            tree.heading(k, text=n_lbl)
            tree.column(k, width=wd, stretch=(k == 'subject'))
        tree.tag_configure('overdue', background='#7F1D1D', foreground='white')
        tree.tag_configure('soon', background='#78350F', foreground='white')

        def load(*_a):
            tree.delete(*tree.get_children())
            q = q_var.get().strip().lower()
            fk = fk_var.get()
            fs = fs_var.get()
            today = datetime.date.today()
            with closing(sqlite3.connect(db)) as c:
                for row in c.execute('SELECT id,kind,ref,date,subject,owner,due,status,file_path FROM records ORDER BY id DESC'):
                    vals = [x or '' for x in row[1:]]
                    if fk != 'ทั้งหมด' and vals[0] != fk:
                        continue
                    if fs != 'ทั้งหมด' and vals[6] != fs:
                        continue
                    if q and q not in ' '.join(vals).lower():
                        continue
                    tags = ()
                    if vals[5] and vals[6] != 'เสร็จสิ้น':
                        try:
                            due_d = datetime.date.fromisoformat(vals[5].strip()[:10])
                            if due_d < today:
                                tags = ('overdue',)
                            elif (due_d - today).days <= 3:
                                tags = ('soon',)
                        except ValueError:
                            pass
                    tree.insert('', 'end', iid=str(row[0]), values=vals, tags=tags)

        def save():
            vals = [ent.get().strip() for ent in entries]
            if not vals[3]:
                return mb.showwarning(APP, 'กรอกชื่อเรื่อง', parent=w)
            with closing(sqlite3.connect(db)) as c:
                if tree.selection():
                    c.execute('UPDATE records SET kind=?,ref=?,date=?,subject=?,owner=?,due=?,status=?,file_path=? WHERE id=?', vals + [int(tree.selection()[0])])
                else:
                    c.execute('INSERT INTO records(kind,ref,date,subject,owner,due,status,file_path) VALUES(?,?,?,?,?,?,?,?)', vals)
                c.commit()
            load()

        def delete_rec():
            if not tree.selection():
                return mb.showinfo(APP, 'กรุณาเลือกรายการที่จะลบ', parent=w)
            if not mb.askyesno(APP, 'ยืนยันลบรายการที่เลือกออกจากทะเบียน?', parent=w):
                return
            with closing(sqlite3.connect(db)) as c:
                c.execute('DELETE FROM records WHERE id=?', (int(tree.selection()[0]),))
                c.commit()
            load()

        def attach_pdf():
            fp = self.choose()
            if fp:
                entries[7].delete(0, 'end')
                entries[7].insert(0, fp)

        def open_attached():
            if not tree.selection():
                return
            fp = tree.item(tree.selection()[0], 'values')[7]
            if fp and Path(fp).exists():
                w.destroy()
                self.open(fp)
            else:
                mb.showinfo(APP, 'ไม่พบไฟล์ PDF ที่แนบไว้ในรายการนี้', parent=w)

        def backup_db():
            out = self.dest('.sqlite', 'REO_register_backup')
            if out:
                shutil.copy2(db, e.fresh(out))
                mb.showinfo(APP, 'สำรองฐานข้อมูลแล้ว:\n' + out, parent=w)

        def restore_db():
            src_db = fd.askopenfilename(parent=w, filetypes=[('SQLite', '*.sqlite *.db')])
            if src_db and mb.askyesno(APP, 'กู้คืนข้อมูลทะเบียนจากไฟล์นี้ (แทนที่ข้อมูลเดิม)?', parent=w):
                shutil.copy2(src_db, db)
                load()

        def select(_ev):
            if tree.selection():
                for ent, val in zip(entries, tree.item(tree.selection()[0], 'values')):
                    ent.delete(0, 'end')
                    ent.insert(0, val)

        tree.bind('<<TreeviewSelect>>', select)
        q_var.trace_add('write', load)
        fk_var.trace_add('write', load)
        fs_var.trace_add('write', load)

        def export_csv():
            out = self.dest('.csv', 'REO_register')
            if out:
                with e.fresh(out).open('w', encoding='utf-8-sig', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow(fields)
                    writer.writerows(tree.item(i, 'values') for i in tree.get_children())
                mb.showinfo(APP, 'ส่งออก CSV แล้ว:\n' + out, parent=w)

        self.button(bar, 'ใหม่', lambda: (tree.selection_remove(*tree.selection()), entries[3].delete(0, 'end'))).pack(side='left', padx=2)
        self.button(bar, 'บันทึก', save, True).pack(side='left', padx=2)
        self.button(bar, 'ลบรายการ', delete_rec).pack(side='left', padx=2)
        self.button(bar, 'แนบ PDF', attach_pdf).pack(side='left', padx=2)
        self.button(bar, 'เปิด PDF แนบ', open_attached).pack(side='left', padx=2)
        self.button(bar, 'CSV for Excel', export_csv).pack(side='right', padx=2)
        self.button(bar, 'กู้คืน DB', restore_db).pack(side='right', padx=2)
        self.button(bar, 'สำรอง DB', backup_db).pack(side='right', padx=2)
        load()

    # ---------------- 13. Batch Tools (Multi-Operation) ----------------
    def batch(self):
        files = fd.askopenfilenames(parent=self, filetypes=PDF)
        if not files:
            return
        w = self.dialog(f'งานหลายไฟล์ / Batch ({len(files)} ไฟล์)', '520x380')
        w.grab_set()
        self.label(w, f'เลือกคำสั่งที่จะทำกับ {len(files)} ไฟล์พร้อมกัน', 14, True).pack(anchor='w', padx=18, pady=(14, 8))
        op = tk.StringVar(value='optimize')
        param = tk.StringVar(value='2')
        ops = [
            ('optimize', 'Optimize PDF (ลดขนาดโครงสร้าง ไม่ลดความละเอียดภาพ)'),
            ('compress', 'บีบอัด PDF (ระบุขนาดเป้าหมาย MB ด้านล่าง)'),
            ('watermark', 'ใส่ลายน้ำข้อความทุกหน้า (ระบุข้อความด้านล่าง)'),
            ('protect', 'ตั้งรหัสผ่าน AES-256 ทุกไฟล์ (ระบุรหัสผ่านด้านล่าง)'),
            ('png', 'แปลงทุกไฟล์เป็นภาพ PNG (150 DPI)'),
        ]
        for k, lbl in ops:
            tk.Radiobutton(w, text=lbl, variable=op, value=k, bg=self.bg, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=22, pady=3)
        pr = self.frame(w, self.bg)
        pr.pack(fill='x', padx=22, pady=8)
        self.label(pr, 'ค่าพารามิเตอร์ (MB / ข้อความ / รหัสผ่าน):', 9).pack(side='left')
        tk.Entry(pr, textvariable=param, width=22, bg=self.panel, fg=self.fg, insertbackground=self.fg).pack(side='left', padx=6, ipady=2)
        chosen = []
        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=12)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'เลือกโฟลเดอร์ปลายทางและเริ่ม...', lambda: (chosen.append((op.get(), param.get().strip())), w.destroy()), True).pack(side='right')
        self.wait_window(w)
        if not chosen:
            return
        folder = fd.askdirectory(parent=self)
        if not folder:
            return
        mode, val = chosen[0]

        def run():
            ok, fail = [], []
            for n_i, fp in enumerate(files, 1):
                try:
                    stem = f'{n_i:03}_{Path(fp).stem}'
                    if mode == 'optimize':
                        ok.append(str(e.optimize(fp, Path(folder) / (stem + '_optimized.pdf'))))
                    elif mode == 'compress':
                        sz_mb = float(val or '2')
                        out_p = Path(folder) / (stem + '_compressed.pdf')
                        e.compress_to_target(fp, out_p, int(sz_mb * 1024 * 1024))
                        ok.append(str(out_p))
                    elif mode == 'watermark':
                        out_p = Path(folder) / (stem + '_stamped.pdf')
                        with e.open_pdf(fp) as d:
                            e.add_stamp(d, list(range(len(d))), val or 'สำเนาถูกต้อง', mode='watermark')
                            e.save_verified(d, out_p)
                        ok.append(str(out_p))
                    elif mode == 'protect':
                        out_p = Path(folder) / (stem + '_protected.pdf')
                        ok.append(str(e.protect(fp, out_p, val)))
                    elif mode == 'png':
                        sub = Path(folder) / stem
                        sub.mkdir(exist_ok=True)
                        imgs = e.to_images(fp, sub, dpi=150)
                        ok.append(f'{Path(fp).name}: {len(imgs)} images')
                except Exception as ex:
                    fail.append(f'{Path(fp).name}: {ex}')
            return '\n'.join([f'Success: {len(ok)} / {len(files)}', '', *ok, '', 'Errors:', *fail])

        self.job(run, lambda txt: self.text_window('ผลการประมวลผลหลายไฟล์ (Batch)', txt, False))

    # ---------------- 14. Compare (Color-Highlighted Diff + Summary) ----------------
    def compare(self):
        a = self.choose()
        b_file = self.choose() if a else None
        if not (a and b_file):
            return

        def show_diff(diff_text: str):
            w = self.dialog('เปรียบเทียบข้อความ PDF (Color Diff)', '960x680')
            lines = diff_text.splitlines()
            added = sum(1 for ln in lines if ln.startswith('+') and not ln.startswith('+++'))
            removed = sum(1 for ln in lines if ln.startswith('-') and not ln.startswith('---'))
            head = self.frame(w, self.bg)
            head.pack(fill='x', padx=16, pady=(10, 4))
            self.label(head, f'เปรียบเทียบ: {Path(a).name} ↔ {Path(b_file).name}', 14, True).pack(side='left')
            self.label(head, f'เพิ่ม +{added} บรรทัด  •  ลบ -{removed} บรรทัด', 10, True, fg='#4ADE80' if self.dark else '#15803D').pack(side='right')
            t = self.text_widget(w)
            t.pack(fill='both', expand=True, padx=16, pady=6)
            t.tag_configure('add', background='#14532D' if self.dark else '#DCFCE7', foreground='#BBF7D0' if self.dark else '#166534')
            t.tag_configure('del', background='#7F1D1D' if self.dark else '#FEE2E2', foreground='#FECACA' if self.dark else '#991B1B')
            t.tag_configure('hdr', foreground='#93C5FD' if self.dark else '#1D4ED8', font=(self.family, 11, 'bold'))
            for ln in lines:
                tag = 'hdr' if ln.startswith(('---', '+++', '@@', ' [Page')) else ('add' if ln.startswith('+') else ('del' if ln.startswith('-') else ''))
                t.insert('end', ln + '\n', (tag,) if tag else ())
            t.configure(state='disabled')
            bar = self.frame(w)
            bar.pack(fill='x', padx=16, pady=8)
            self.button(bar, 'คัดลอก Diff', lambda: (self.clipboard_clear(), self.clipboard_append(diff_text))).pack(side='left', padx=3)
            self.button(bar, 'ส่งออก TXT', lambda: (lambda out: e.fresh(out).write_text(diff_text, encoding='utf-8') if out else None)(self.dest('.txt', 'REO_compare'))).pack(side='left', padx=3)

        self.job(lambda: e.compare_text(a, b_file), show_diff)

    # ---------------- 15. Print Studio (Remember Settings + Driver Properties) ----------------
    def print_studio(self):
        super().print_studio()
        w = getattr(self, '_print_window', None)
        if not w or not w.winfo_exists():
            return
        # Add Windows Driver Properties button in bottom bar safely
        for child in w.winfo_children():
            if isinstance(child, tk.Frame) and child.pack_info().get('side') == 'bottom':
                if not any(isinstance(b, tk.Button) and 'Driver' in b.cget('text') for b in child.winfo_children()):
                    def open_drv():
                        # Find first combobox (printer selector)
                        combos = []
                        def walk(node):
                            for c in node.winfo_children():
                                if isinstance(c, ttk.Combobox):
                                    combos.append(c)
                                walk(c)
                        walk(w)
                        pr = combos[0].get() if combos else ''
                        self.safe(lambda: wn.open_printer_properties(pr))
                    self.button(child, 'คุณสมบัติเครื่องพิมพ์ (Driver)', open_drv).pack(side='left', padx=4)
                break

    # ---------------- 16. More Tools (Upgraded Form Filler + 4-side Crop + Full Bookmarks + Create PDF) ----------------
    def create_pdf(self):
        w = self.dialog('สร้าง PDF เปล่า / Create PDF', '440x300')
        w.grab_set()
        self.label(w, 'ตั้งค่าเอกสาร PDF ใหม่', 15, True).pack(anchor='w', padx=18, pady=(14, 8))
        paper = tk.StringVar(value='A4')
        orient = tk.StringVar(value='Portrait')
        pages = tk.IntVar(value=1)
        for lbl, fn in [
            ('ขนาดกระดาษ:', lambda h: ttk.Combobox(h, textvariable=paper, values=list(p.PAPERS), state='readonly', width=12)),
            ('แนวกระดาษ:', lambda h: ttk.Combobox(h, textvariable=orient, values=('Portrait', 'Landscape'), state='readonly', width=12)),
            ('จำนวนหน้า:', lambda h: ttk.Spinbox(h, from_=1, to=100, textvariable=pages, width=8)),
        ]:
            r = self.frame(w)
            r.pack(fill='x', padx=18, pady=4)
            self.label(r, lbl, 10).pack(side='left', padx=6)
            fn(r).pack(side='right', padx=6, pady=4)
        ok = []
        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=12)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'สร้างและบันทึกเป็น...', lambda: (ok.append((paper.get(), orient.get(), pages.get())), w.destroy()), True).pack(side='right')
        self.wait_window(w)
        if not ok:
            return
        out = self.dest(initial='REO_new')
        if not out:
            return
        pp, ori, cnt = ok[0]
        mm = p.PAPERS[pp]
        if ori == 'Landscape':
            mm = mm[::-1]
        pw, ph = mm[0] * 72 / 25.4, mm[1] * 72 / 25.4
        with fitz.open() as d:
            for _ in range(max(1, cnt)):
                d.new_page(width=pw, height=ph)
            e.save(d, out)
        self.open(out)

    def crop_current(self):
        if not self.get_document():
            return
        if self.view != 'editor':
            self.editor()
        w = self.dialog('ครอบตัดขอบหน้ากระดาษ (Crop 4 ด้าน)', '460x360')
        w.grab_set()
        self.label(w, 'กำหนดระยะตัดขอบแยก 4 ด้าน (มม.)', 14, True).pack(anchor='w', padx=18, pady=(12, 6))
        t_v, b_v, l_v, r_v = [tk.DoubleVar(value=5.0) for _ in range(4)]
        scope = tk.StringVar(value='Current')
        for lbl, v in [('ขอบบน (mm):', t_v), ('ขอบล่าง (mm):', b_v), ('ขอบซ้าย (mm):', l_v), ('ขอบขวา (mm):', r_v)]:
            row = self.frame(w)
            row.pack(fill='x', padx=18, pady=3)
            self.label(row, lbl, 10).pack(side='left', padx=6)
            ttk.Spinbox(row, from_=0, to=100, textvariable=v, width=8).pack(side='right', padx=6, pady=3)
        sr = self.frame(w)
        sr.pack(fill='x', padx=18, pady=6)
        self.label(sr, 'ช่วงหน้า (Current / All / 1-3):', 10).pack(side='left', padx=6)
        tk.Entry(sr, textvariable=scope, width=14, bg=self.bg, fg=self.fg, insertbackground=self.fg).pack(side='right', padx=6)

        def go():
            try:
                idx = p.page_selection(scope.get(), len(self.doc), self.page)
            except ValueError as ex:
                return mb.showwarning(APP, str(ex), parent=w)
            self.edit(lambda: p.crop_page_margins(self.doc, idx, t_v.get(), b_v.get(), l_v.get(), r_v.get()))
            w.destroy()

        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=18, pady=10)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'ครอบตัด', go, True).pack(side='right')

    def bookmarks(self):
        if not self.get_document():
            return
        if self.view != 'editor':
            self.editor()
        w = self.dialog('จัดการสารบัญ / Bookmarks', '720x520')
        self.label(w, 'สารบัญ / Bookmarks (เพิ่ม ลบ แก้ชื่อ จัดระดับ)', 16, True).pack(anchor='w', padx=12, pady=8)
        bar = self.frame(w)
        bar.pack(side='bottom', fill='x', padx=10, pady=8)
        lst = tk.Listbox(w, bg=self.panel, fg=self.fg, selectbackground=self.accent, font=(self.family, 11))
        lst.pack(fill='both', expand=True, padx=12, pady=5)
        rows = []

        def refresh():
            rows[:] = [list(r) for r in self.doc.get_toc()]
            lst.delete(0, 'end')
            for level, title, pg_n in rows:
                lst.insert('end', '    ' * (level - 1) + f'[L{level}] {title}  →  หน้า {pg_n}')

        def go():
            if lst.curselection():
                pg_n = rows[lst.curselection()[0]][2]
                if pg_n > 0:
                    self.goto(pg_n - 1)
                    w.destroy()

        def add(lvl=1):
            title = self.prompt(f'ชื่อที่คั่นหน้าระดับ {lvl} (หน้า {self.page + 1}):', '')
            if title and title.strip():
                self.edit(lambda: self.doc.set_toc(rows + [[lvl, title.strip(), self.page + 1]]))
                refresh()

        def rename():
            if not lst.curselection():
                return
            i = lst.curselection()[0]
            new_t = self.prompt('แก้ไขชื่อที่คั่นหน้า:', rows[i][1])
            if new_t and new_t.strip():
                updated = [list(r) for r in rows]
                updated[i][1] = new_t.strip()
                self.edit(lambda: self.doc.set_toc(updated))
                refresh()

        def delete_bm():
            if not lst.curselection():
                return
            i = lst.curselection()[0]
            updated = [list(r) for k, r in enumerate(rows) if k != i]
            self.edit(lambda: self.doc.set_toc(updated))
            refresh()

        def move_bm(delta):
            if not lst.curselection():
                return
            i = lst.curselection()[0]
            j = i + delta
            if 0 <= j < len(rows):
                updated = [list(r) for r in rows]
                updated[i], updated[j] = updated[j], updated[i]
                self.edit(lambda: self.doc.set_toc(updated))
                refresh()
                lst.selection_set(j)

        for lbl, fn in [('เปิดหน้า', go), ('+ ระดับ 1', lambda: add(1)), ('+ ย่อย (L2)', lambda: add(2)), ('แก้ชื่อ', rename), ('↑', lambda: move_bm(-1)), ('↓', lambda: move_bm(1)), ('ลบ', delete_bm)]:
            self.button(bar, lbl, fn, lbl.startswith('+ ระดับ 1')).pack(side='left', padx=2)
        lst.bind('<Double-Button-1>', lambda _: go())
        refresh()

    def form_fields(self):
        """Upgraded Form Filler supporting Text, CheckBox, RadioButton, and ComboBox/ListBox."""
        if not self.get_document():
            return
        if self.view != 'editor':
            self.editor()
        idx = self.page
        widgets = [wd for wd in (self.doc[idx].widgets() or []) if not (wd.field_flags & 1)]
        w = self.dialog(f'กรอกแบบฟอร์ม PDF (หน้า {idx + 1}) — รองรับข้อความ / Checkbox / ตัวเลือก', '760x540')
        self.label(w, f'ช่องแบบฟอร์มที่พบในหน้า {idx + 1} ({len(widgets)} ช่อง)', 15, True).pack(anchor='w', padx=16, pady=(12, 6))
        if not widgets:
            self.label(w, 'ไม่พบช่อง AcroForm ที่กรอกได้ในหน้านี้ (หากเป็นเอกสารสแกน ให้ใช้เครื่องมือ "ข้อความ" แทน)', fg=self.muted).pack(padx=16, pady=24)
            return

        shell = self.frame(w, self.bg)
        shell.pack(fill='both', expand=True, padx=16, pady=4)
        cv = tk.Canvas(shell, bg=self.bg, highlightthickness=0)
        ys = ttk.Scrollbar(shell, command=cv.yview)
        ys.pack(side='right', fill='y')
        cv.pack(side='left', fill='both', expand=True)
        cv.configure(yscrollcommand=ys.set)
        inner = self.frame(cv, self.bg)
        win = cv.create_window((0, 0), window=inner, anchor='nw')
        inner.bind('<Configure>', lambda ev: cv.configure(scrollregion=cv.bbox('all')))
        cv.bind('<Configure>', lambda ev: cv.itemconfigure(win, width=ev.width))

        editors = []
        for wd in widgets:
            row = self.frame(inner)
            row.pack(fill='x', pady=3, padx=2)
            name = wd.field_label or wd.field_name or f'Field {wd.xref}'
            ft = wd.field_type
            if ft in (fitz.PDF_WIDGET_TYPE_CHECKBOX, fitz.PDF_WIDGET_TYPE_RADIOBUTTON):
                is_on = str(wd.field_value or '').lower() not in ('', 'off', 'false', '0', 'no')
                var = tk.BooleanVar(value=is_on)
                tk.Checkbutton(row, text=f'☑ {name}', variable=var, bg=self.panel, fg=self.fg, selectcolor=self.panel, font=(self.family, 10)).pack(anchor='w', padx=10, pady=4)
                editors.append((wd.xref, 'bool', var, wd.on_state()))
            elif ft in (fitz.PDF_WIDGET_TYPE_COMBOBOX, fitz.PDF_WIDGET_TYPE_LISTBOX):
                self.label(row, name, 10, True).pack(side='left', padx=8, pady=4)
                choices = [c[0] if isinstance(c, (tuple, list)) else str(c) for c in (wd.choice_values or [])]
                var = tk.StringVar(value=str(wd.field_value or ''))
                ttk.Combobox(row, textvariable=var, values=choices, width=32).pack(side='right', padx=8, pady=4)
                editors.append((wd.xref, 'text', var, None))
            else:
                self.label(row, name, 10, True).pack(side='left', padx=8, pady=4)
                var = tk.StringVar(value=str(wd.field_value or ''))
                tk.Entry(row, textvariable=var, width=36, bg=self.bg, fg=self.fg, insertbackground=self.fg, font=(self.family, 10)).pack(side='right', padx=8, pady=4, ipady=2)
                editors.append((wd.xref, 'text', var, None))

        def apply_all():
            def run():
                pg = self.doc[idx]
                for xref, kind, var, on_val in editors:
                    wd = pg.load_widget(xref)
                    if kind == 'bool':
                        wd.field_value = (on_val or 'Yes') if var.get() else 'Off'
                    else:
                        wd.field_value = var.get()
                    wd.update()
            self.edit(run)
            w.destroy()

        bar = self.frame(w, self.bg)
        bar.pack(fill='x', padx=16, pady=10)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=4)
        self.button(bar, 'บันทึกค่าแบบฟอร์มทั้งหมด', apply_all, True).pack(side='right')

    # ---------------- 17. Settings & AI Setup (DPAPI Opt-In + Default Font + UI Scale + Save Dir) ----------------
    def ai_setup(self):
        w = self.dialog('Gemini AI Setup', '760x680')
        bar = self.frame(w, self.bg)
        bar.pack(side='bottom', pady=10)
        art = self.icon('ai', 64)
        a = tk.Label(w, image=art, bg=self.bg)
        a.image = art
        a.pack(pady=4)
        self.label(w, 'REO Assistant • Google Gemini', 18, True).pack()
        self.label(w, 'ประมวลผลออนไลน์ ไม่ต้องลงโมเดล AI ในเครื่อง\nFree Tier มีโควตา ห้ามส่งข้อมูลลับหรือข้อมูลส่วนบุคคล', fg=self.muted, wraplength=600, justify='center').pack(pady=4)
        self.label(w, 'API Key', bold=True).pack(anchor='w', padx=24)
        key = tk.StringVar(value=self.ai_key)
        fieldrow = self.frame(w, self.bg)
        fieldrow.pack(fill='x', padx=24, pady=4)
        ent = tk.Entry(fieldrow, textvariable=key, show='•', font=(self.family, 12), bg=self.panel, fg=self.fg, insertbackground=self.fg, selectbackground=self.accent, selectforeground='white', relief='flat', highlightthickness=1, highlightbackground=self.edge, highlightcolor=self.accent, exportselection=False)
        ent.pack(side='left', fill='x', expand=True, ipady=6)
        hint = tk.StringVar(value='')

        def count_key(*_args):
            n = len(key.get())
            hint.set(f'กรอกแล้ว {n} ตัวอักษร' if n else 'คัดลอก Key จาก AI Studio แล้วกด วาง API Key')

        def paste_key(event=None):
            try:
                value = w.clipboard_get().strip()
            except tk.TclError:
                hint.set('คลิปบอร์ดไม่มีข้อความ กรุณาคัดลอก API Key ใหม่')
                return 'break'
            if not value or any(c.isspace() for c in value):
                hint.set('ข้อความที่คัดลอกว่างหรือมีช่องว่างภายใน กรุณาคัดลอกเฉพาะ API Key')
                return 'break'
            key.set(value)
            ent.focus_set()
            ent.icursor('end')
            return 'break'

        def select_key(event=None):
            ent.selection_range(0, 'end')
            ent.icursor('end')
            return 'break'

        def control_key(event):
            if event.keysym.lower() == 'v' or (os.name == 'nt' and event.keycode == 86):
                return paste_key(event)
            if event.keysym.lower() == 'a' or (os.name == 'nt' and event.keycode == 65):
                return select_key(event)

        ent.bind('<Control-KeyPress>', control_key)
        ent.bind('<Control-v>', paste_key)
        ent.bind('<Control-V>', paste_key)
        ent.bind('<Shift-Insert>', paste_key)
        ent.bind('<<Paste>>', paste_key)
        self.button(fieldrow, 'วาง API Key', paste_key, True).pack(side='left', padx=(6, 0))
        show = tk.BooleanVar()
        tk.Checkbutton(w, text='แสดง API Key', variable=show, command=lambda: ent.configure(show='' if show.get() else '•'), bg=self.bg, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=24)
        key.trace_add('write', count_key)
        count_key()
        self.label(w, textvariable=hint, fg=self.muted, size=10, wraplength=610, justify='left').pack(anchor='w', padx=24)
        w.after_idle(ent.focus_set)

        self.label(w, 'Gemini model ID', bold=True).pack(anchor='w', padx=24, pady=(6, 2))
        model = tk.StringVar(value=self.model)
        modelrow = self.frame(w, self.bg)
        modelrow.pack(fill='x', padx=24)
        combo = ttk.Combobox(modelrow, textvariable=model, values=tuple(dict.fromkeys((self.model, *MODELS))))
        combo.pack(side='left', fill='x', expand=True)
        model_status = tk.StringVar(value='พิมพ์ Model ID เองได้ หรือโหลดรายการจาก Google')

        def fetch_models():
            k = key.get().strip()
            if not k:
                return mb.showwarning('Gemini', 'กรุณากรอก API Key ก่อน', parent=w)
            if not mb.askyesno('Gemini', 'ตรวจสอบรายชื่อโมเดลจาก Google โดยส่งเฉพาะ API Key (ไม่ส่งเอกสาร) หรือไม่?', parent=w, default='no'):
                return
            def done(items):
                if not w.winfo_exists():
                    return
                combo.configure(values=items)
                model_status.set(f'พบ {len(items)} โมเดลสำหรับ generateContent' if items else 'ไม่พบโมเดลที่ตรงตัวกรอง')
            self.job(lambda: list_gemini_models(k), done)

        self.button(modelrow, 'โหลดรายชื่อโมเดล', fetch_models).pack(side='left', padx=(6, 0))
        self.label(w, textvariable=model_status, fg=self.muted, size=9, wraplength=690, justify='left').pack(anchor='w', padx=24, pady=2)

        enable = tk.BooleanVar(value=self.ai_enabled)
        tk.Checkbutton(w, text='เปิด Cloud AI สำหรับเซสชันนี้', variable=enable, bg=self.bg, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=24, pady=4)
        remember = tk.BooleanVar(value=self.remember_ai_key)
        if sys.platform == 'win32':
            tk.Checkbutton(w, text='จำ API Key บนเครื่องนี้แบบเข้ารหัส (Windows DPAPI — เฉพาะบัญชี Windows นี้)', variable=remember, bg=self.bg, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=24, pady=2)

        def test():
            if not mb.askyesno('Gemini', 'ส่งข้อความทดสอบทั่วไปไป Google (ไม่ส่งเอกสาร) หรือไม่?', parent=w, default='no'):
                return
            k, m = key.get().strip(), model.get().strip()
            self.job(lambda: gemini_ai(k, m, 'ตอบคำว่า OK เท่านั้น', 'Connection test, no document'), lambda _: mb.showinfo('Gemini', 'เชื่อมต่อสำเร็จ', parent=w) if w.winfo_exists() else None)

        def apply():
            k, m = key.get().strip(), model.get().strip()
            if enable.get() and not k:
                return mb.showwarning('Gemini', 'กรุณากรอก API Key', parent=w)
            if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]{1,100}', m):
                return mb.showwarning('Gemini', 'กรุณาระบุ Gemini model ID', parent=w)
            if k and not enable.get():
                if not mb.askyesno('Gemini', 'ยังไม่ได้เปิด Cloud AI ต้องการเปิดใช้งานสำหรับเซสชันนี้หรือไม่?', parent=w, default='no'):
                    k = ''
                else:
                    enable.set(True)
            self.ai_enabled = bool(enable.get())
            self.ai_key = k if self.ai_enabled else ''
            self.model = m
            self.remember_ai_key = bool(remember.get()) and sys.platform == 'win32'
            if self.remember_ai_key and self.ai_key:
                wn.save_encrypted_key(self.pref, self.ai_key)
            else:
                wn.clear_encrypted_key(self.pref)
            path = self.pref / 'settings.json'
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                data = {}
            data['model'] = m
            data['remember_ai_key'] = self.remember_ai_key
            path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            w.destroy()

        self.button(bar, 'สร้าง API Key', lambda: webbrowser.open('https://aistudio.google.com/apikey')).pack(side='left', padx=3)
        self.button(bar, 'ทดสอบการเชื่อมต่อ', test).pack(side='left', padx=3)
        self.button(bar, 'ล้าง Key ที่บันทึกไว้', lambda: (wn.clear_encrypted_key(self.pref), key.set(''), remember.set(False), mb.showinfo('Gemini', 'ล้าง Key ที่บันทึกไว้แล้ว', parent=w))).pack(side='left', padx=3)
        self.button(bar, 'บันทึก / Apply', apply, True).pack(side='left', padx=3)

    def settings(self):
        w = self.dialog(self.tr('ตั้งค่า', 'Settings'), '660x660')
        bar = self.frame(w, self.bg)
        bar.pack(side='bottom', fill='x', padx=20, pady=10)
        lng = tk.StringVar(value=self.lang)
        theme = tk.StringVar(value='dark' if self.dark else 'light')
        model = tk.StringVar(value=self.model)
        cont = tk.BooleanVar(value=self.continuous)
        n_font = tk.StringVar(value=getattr(self, '_default_note_font', 'TH Sarabun New'))
        n_size = tk.StringVar(value=str(int(getattr(self, '_default_note_size', 16))))
        scale_var = tk.StringVar(value=f'{round(self.ui_scale * 100)}%')
        save_dir = tk.StringVar(value=self.default_save_dir)

        shell = self.frame(w, self.bg)
        shell.pack(fill='both', expand=True)
        cv = tk.Canvas(shell, bg=self.bg, highlightthickness=0)
        ys = ttk.Scrollbar(shell, command=cv.yview)
        ys.pack(side='right', fill='y')
        cv.pack(side='left', fill='both', expand=True)
        cv.configure(yscrollcommand=ys.set)
        body = self.frame(cv, self.bg)
        win_id = cv.create_window((0, 0), window=body, anchor='nw')
        body.bind('<Configure>', lambda ev: cv.configure(scrollregion=cv.bbox('all')))
        cv.bind('<Configure>', lambda ev: cv.itemconfigure(win_id, width=ev.width))

        for title_s, var, opts in [
            ('Language / ภาษา', lng, ('th', 'en')),
            ('Theme / ธีม', theme, ('dark', 'light')),
            ('ฟอนต์เริ่มต้นสำหรับโน้ตและข้อความ', n_font, tuple(e.available_pdf_fonts())),
            ('ขนาดอักษรเริ่มต้นโน้ต/ข้อความ (pt)', n_size, ('12', '14', '16', '18', '20', '24')),
            ('ขนาดตัวอักษรเมนู (UI Scale)', scale_var, ('100%', '115%', '125%', '140%')),
            ('Gemini model', model, MODELS),
        ]:
            self.label(body, title_s, bold=True, size=10).pack(anchor='w', padx=20, pady=(7, 2))
            ttk.Combobox(body, textvariable=var, values=opts, state='normal' if var in (model, n_size) else 'readonly').pack(fill='x', padx=20)

        self.label(body, 'โฟลเดอร์บันทึกเริ่มต้น (เว้นว่าง = ใช้โฟลเดอร์ล่าสุด)', bold=True, size=10).pack(anchor='w', padx=20, pady=(7, 2))
        dr = self.frame(body, self.bg)
        dr.pack(fill='x', padx=20)
        tk.Entry(dr, textvariable=save_dir, bg=self.panel, fg=self.fg, insertbackground=self.fg, font=(self.family, 10)).pack(side='left', fill='x', expand=True, ipady=2)
        self.button(dr, 'เลือก...', lambda: (lambda d_p: save_dir.set(d_p) if d_p else None)(fd.askdirectory(parent=w))).pack(side='left', padx=4)

        tk.Checkbutton(body, text='Continuous scrolling / เลื่อนหน้าต่อเนื่อง', variable=cont, bg=self.bg, fg=self.fg, selectcolor=self.panel).pack(anchor='w', padx=20, pady=8)
        self.label(body, 'กลุ่มงาน / Department names', bold=True, size=10).pack(anchor='w', padx=20)
        g = tk.Entry(body, font=(self.family, 10), bg=self.panel, fg=self.fg, insertbackground=self.fg)
        g.insert(0, self.groups)
        g.pack(fill='x', padx=20, pady=4, ipady=2)

        def apply():
            if self.busy:
                return
            if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]{1,100}', model.get()):
                return mb.showwarning(APP, 'Invalid Gemini model ID', parent=w)
            try:
                ns = max(8.0, min(72.0, float(n_size.get())))
            except ValueError:
                ns = 16.0
            sc = max(0.9, min(1.5, int(scale_var.get().replace('%', '')) / 100.0))
            d = {
                'language': lng.get(), 'model': model.get(), 'groups': g.get(), 'continuous': cont.get(),
                'note_font': n_font.get(), 'note_size': ns, 'ui_scale': sc,
                'default_save_dir': save_dir.get().strip(), 'remember_ai_key': self.remember_ai_key,
                'print_prefs': self._saved_print_prefs,
            }
            (self.pref / 'settings.json').write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
            self.dark = theme.get() == 'dark'
            (self.pref / 'theme.txt').write_text(theme.get())
            w.destroy()
            self.build()

        self.button(bar, 'บันทึก / Apply', apply, True).pack(side='right', padx=3)
        self.button(bar, 'Gemini AI Setup', self.ai_setup, icon_key='ai').pack(side='left', padx=3)
        self.button(bar, self.tr('กู้คืนงาน', 'Recovery'), lambda: (w.destroy(), self.workspace_options()), icon_key='settings').pack(side='left', padx=3)

    # ---------------- 18. Diagnostics (Open App Data Folder, Crash Log Viewer, Update Check) ----------------
    def diagnostics(self):
        w = self.dialog('REO System Diagnostics • v0.5.1', '780x560')
        self.label(w, 'System Diagnostics & Maintenance (v0.5.1)', 18, True).pack(anchor='w', padx=15, pady=8)
        bottom = self.frame(w)
        bottom.pack(side='bottom', fill='x', padx=12, pady=8)
        t = self.text_widget(w, height=1)
        t.pack(fill='both', expand=True, padx=12, pady=5)

        def check():
            def worker():
                lines = [
                    'Version: 0.5.1',
                    f'PDF engine: {fitz.VersionBind}',
                    f'Platform: {sys.platform}',
                    f'App data dir: {self.pref}',
                    f'Tesseract: {bool(e.ocr_exe())}',
                    f'PyThaiTTS installed: {bool(__import__("importlib.util").util.find_spec("pythaitts"))}',
                    f'Audio library installed: {bool(__import__("importlib.util").util.find_spec("pygame"))}',
                    f'LibreOffice: {bool(shutil.which("soffice") or (Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "LibreOffice/program/soffice.exe").exists())}',
                    f'DPAPI encrypted key saved: {(self.pref / "gemini_key.dpapi").exists()}',
                ]
                if e.ocr_exe():
                    try:
                        exe, extra = p.tess_args()
                        langs = p.run_process(exe + extra + ['--list-langs'])
                        lines.append('Thai model: ' + str('tha' in langs.splitlines()))
                    except Exception:
                        lines.append('OCR language check failed')
                if sys.platform == 'win32':
                    try:
                        lines.append('Printers detected: ' + str(len(p.printer_list())))
                    except Exception:
                        lines.append('Printer check failed')
                return '\n'.join(lines) + '\nNo document content or API key included.'

            def done(s):
                if w.winfo_exists():
                    t.delete('1.0', 'end')
                    t.insert('1.0', s + '\nFont: ' + self.family + '\nDefault Note Font: ' + self._default_note_font + '\nCloud AI enabled: ' + str(self.ai_enabled))
            self.job(worker, done)

        def view_log():
            log_w = self.dialog('Crash & Error Log (ตัดข้อมูลลับแล้ว)', '740x480')
            box = self.text_widget(log_w)
            box.pack(fill='both', expand=True, padx=14, pady=14)
            box.insert('1.0', wn.read_recent_log(self.pref))
            box.configure(state='disabled')

        def check_updates():
            if not mb.askyesno('ตรวจสอบอัปเดต', 'เชื่อมต่อ GitHub เพื่อตรวจหาเวอร์ชันล่าสุดของ PDF REO Studio หรือไม่? (ไม่ส่งข้อมูลเอกสาร)', parent=w):
                return
            def done_upd(info):
                if info['has_update']:
                    if mb.askyesno('พบเวอร์ชันใหม่', f'เวอร์ชันปัจจุบัน: {info["current"]}\nเวอร์ชันล่าสุด: {info["latest"]}\n\nเปิดหน้าดาวน์โหลดบน GitHub หรือไม่?', parent=w):
                        webbrowser.open(info['url'])
                else:
                    mb.showinfo('ตรวจสอบอัปเดต', f'{info["note"]}\nเวอร์ชันปัจจุบัน: {info["current"]}', parent=w)
            self.job(lambda: wn.check_github_updates(current_version='0.5.1'), done_upd)

        def export_diag():
            path = self.dest('.txt', 'REO_diagnostics')
            if path:
                self.safe(lambda: e.fresh(path).write_text(t.get('1.0', 'end-1c'), encoding='utf-8'))

        self.button(bottom, 'ตรวจสอบระบบ', check, True).pack(side='left', padx=2)
        self.button(bottom, 'ดู Crash Log', view_log).pack(side='left', padx=2)
        self.button(bottom, 'เปิดโฟลเดอร์ข้อมูล', lambda: self.safe(lambda: wn.open_folder_in_explorer(self.pref))).pack(side='left', padx=2)
        self.button(bottom, 'ตรวจหาอัปเดต', check_updates).pack(side='left', padx=2)
        self.button(bottom, 'ส่งออกรายงาน', export_diag).pack(side='right', padx=2)
        check()
