"""v0.5.1 Editor upgrades: Fast incremental redraw, Rich Text Note/Text with guaranteed Save button, Zero-clip Ribbon, Interactive Left Thumbnails, Multi-Tab, Properties, Find Bar, 2-step Redact."""
from __future__ import annotations

import html
import os
from pathlib import Path
import re
import tempfile
import time
import tkinter as tk
from tkinter import colorchooser, filedialog as fd, font as tkfont, messagebox as mb, ttk

import fitz
from PIL import Image, ImageTk

import engine as e
from studio_upgrade import APP, IMG, PALETTE, PDF

COMPACT_TOOLS = [
    ('select', 'เลือก', 'Select'),
    ('highlight', 'ไฮไลต์', 'Highlight'),
    ('pen', 'ปากกา', 'Pen'),
    ('note', 'โน้ต', 'Note'),
    ('text', 'ข้อความ', 'Text'),
    ('underline', 'ขีดใต้', 'Underline'),
    ('strike', 'ขีดฆ่า', 'Strike'),
    ('rect', 'สี่เหลี่ยม', 'Rect'),
    ('ellipse', 'วงกลม', 'Ellipse'),
    ('arrow', 'ลูกศร', 'Arrow'),
    ('redact', 'ปกปิด', 'Redact'),
    ('erase', 'ลบ', 'Delete'),
    ('signature', 'ลายเซ็น', 'Sign'),
]

ANNOT_LABELS_TH = {
    'REO:note': '📝 โน้ต',
    'REO:text': '🔤 ข้อความ',
    'REO:image': '🖼 รูป/ลายเซ็น',
    'REO:freehand_highlight': '🖍 ไฮไลต์อิสระ',
    'REO:redact_mark': '⬛ มาร์กปกปิด',
    'Highlight': '🖍 ไฮไลต์',
    'Underline': 'U̲ ขีดใต้',
    'StrikeOut': 'S̶ ขีดฆ่า',
    'Ink': '✒ ปากกา',
    'Line': '➡ ลูกศร',
    'Square': '▢ สี่เหลี่ยม',
    'Circle': '◯ วงกลม',
    'Text': '💬 โน้ต PDF',
    'FreeText': '🔤 ข้อความ PDF',
    'Stamp': '🔖 ตราประทับ',
    'Redact': '⬛ มาร์กปกปิด',
}

NOTE_BG_PRESETS = [
    ('เหลือง', '#FFF5B3', '#B8942B'),
    ('ชมพู', '#FCE7F3', '#DB2777'),
    ('ฟ้า', '#DBEAFE', '#2563EB'),
    ('เขียว', '#DCFCE7', '#16A34A'),
    ('ขาว', '#FFFFFF', '#64748B'),
    ('โปร่งใส', '', ''),
]


def _friendly_annot_label(annot) -> str:
    subj = annot.info.get('subject', '')
    key = subj if subj in ANNOT_LABELS_TH else annot.type[1]
    prefix = ANNOT_LABELS_TH.get(key, subj or annot.type[1])
    content = (annot.info.get('content') or '').replace('\n', ' ').strip()
    if content and content != 'Signature / image':
        return f'{prefix}  {content[:30]}'
    return prefix


class EditorV050:
    def __init__(self):
        self._tabs = []
        self._active_tab = -1
        self._fill_enabled = None
        self._fill_hex = '#EDE9FE'
        self._dashed_var = None
        self._smooth_var = None
        self._freehand_hl_var = None
        self._staged_redact_var = None
        self._redact_fill_hex = '#000000'
        self._redact_overlay_text = ''
        self._panning = False
        self._space_held = False
        self._find_bar = None
        self._find_matches = []
        self._find_idx = 0
        self._find_query = ''
        self._show_thumbs = True
        self._page_thumb_cache = {}
        self._thumb_cards = {}
        self._thumb_job = None
        self._thumb_canvas = None
        self._props_frame = None
        self._props_sig = None
        self._tab_sig = None
        self._redact_banner = None
        self._sidebar_hidden = False
        self._default_note_font = 'TH Sarabun New'
        self._default_note_size = 16.0
        self._last_quad_ts = 0.0
        self._last_quads = []
        super().__init__()
        self._fill_enabled = tk.BooleanVar(value=False)
        self._dashed_var = tk.BooleanVar(value=False)
        self._smooth_var = tk.BooleanVar(value=True)
        self._freehand_hl_var = tk.BooleanVar(value=False)
        self._staged_redact_var = tk.BooleanVar(value=True)
        self.bind_all('<Control-f>', self._open_find_shortcut, add='+')
        self.bind_all('<Control-F>', self._open_find_shortcut, add='+')

    # ---------------- Performance: Fast Checkpoint & Incremental Redraw ----------------
    def checkpoint(self):
        """Fast undo snapshot without slow zlib re-compression on every stroke."""
        snap = (self.doc.tobytes(garbage=0, deflate=False), self.page)
        self.undo.append(snap)
        self.redo = []
        while len(self.undo) > 12 or (len(self.undo) > 1 and sum(len(s[0]) for s in self.undo) > 120 * 1024 * 1024):
            self.undo.pop(0)

    def _rerender_single_page(self, page_idx: int):
        """Fast incremental redraw of ONLY one page on canvas without jumping scroll or re-rendering other pages."""
        if not self.doc or self.view != 'editor' or not getattr(self, 'canvas', None) or not self.canvas.winfo_exists():
            return
        slot = next((r for r in getattr(self, '_layout', []) if r[0] == page_idx), None)
        if not slot:
            return self.render()
        _i, x, y, w, h = slot
        p = self.doc[page_idx]
        expected_w, expected_h = p.rect.width * self.zoom, p.rect.height * self.zoom
        if abs(expected_w - w) > 1.5 or abs(expected_h - h) > 1.5:
            return self.render()
        if page_idx in self._visible:
            old_obj, _ = self._visible.pop(page_idx)
            self.canvas.delete(old_obj)
        pix = p.get_pixmap(matrix=fitz.Matrix(self.zoom, self.zoom), alpha=False, annots=True)
        im = ImageTk.PhotoImage(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))
        obj = self.canvas.create_image(x, y, image=im, anchor='nw', tags='pageimage')
        if self.canvas.find_withtag('gesture'):
            self.canvas.tag_lower(obj, 'gesture')
        self._visible[page_idx] = (obj, im)
        self.draw_annotation_selection()
        self._draw_find_highlights()
        self.refresh_notes()
        self._refresh_single_thumb(page_idx)

    def edit(self, fn):
        """Fast edit: preserves scroll & avoids full-document re-render when only annotations on current page changed."""
        if not self.doc:
            return
        old_len = len(self.doc)
        old_rot = self.doc[self.page].rotation if 0 <= self.page < old_len else 0
        old_rect = tuple(self.doc[self.page].rect) if 0 <= self.page < old_len else ()
        target_page = self.page
        previous_undo = list(self.undo)
        previous_redo = list(self.redo)
        was_dirty = self.dirty
        self.checkpoint()
        try:
            fn()
            self.dirty = True
            self._sync_active_tab_doc()
            new_len = len(self.doc)
            same_geom = (
                self.view == 'editor'
                and new_len == old_len
                and 0 <= target_page < new_len
                and self.doc[target_page].rotation == old_rot
                and tuple(self.doc[target_page].rect) == old_rect
                and getattr(self, '_layout', None)
            )
            if same_geom:
                self._rerender_single_page(target_page)
            else:
                self.page = min(self.page, max(0, new_len - 1))
                self.render()
                self._schedule_left_thumbs()
            self._refresh_tab_bar()
            if (self._redact_banner and self._redact_banner.winfo_exists() and self._redact_banner.winfo_ismapped()) or any(a.type[1] == 'Redact' for a in self.doc[self.page].annots() or ()):
                self._update_redact_banner()
        except Exception as ex:
            data, i = self.undo[-1]
            self.undo = previous_undo
            self.redo = previous_redo
            self.doc.close()
            self.doc = fitz.open(stream=data, filetype='pdf')
            self.page = min(i, max(0, len(self.doc) - 1))
            self.dirty = was_dirty
            self._sync_active_tab_doc()
            self.render()
            mb.showerror(APP, str(ex), parent=self)

    def select_tool(self, t):
        """Consistent icon_size=15 so switching tools never causes Ribbon jitter or resizing."""
        self._cancel_gesture()
        self.tool = t
        if t != 'select':
            self._annotation_selection = None
            self.draw_annotation_selection()
        for key, btn in getattr(self, 'toolbuttons', {}).items():
            if btn.winfo_exists():
                active = (key == t)
                btn.configure(bg=self.accent if active else self.panel, fg='white' if active else self.fg)
                self.decorate(btn, key, 15, line=True, active=active)
        self._set_tool_cursor()
        from precision_tools import TOOLS_HINT
        if t in TOOLS_HINT:
            self.status.set(self.tr(*TOOLS_HINT[t]))

    # ---------------- Multi-Tab State Management ----------------
    def _tab_state(self) -> dict:
        return {
            'doc': self.doc, 'source': self.source, 'page': self.page, 'zoom': self.zoom,
            'undo': self.undo, 'redo': self.redo, 'dirty': self.dirty,
        }

    def _save_active_tab(self):
        if 0 <= self._active_tab < len(self._tabs):
            self._tabs[self._active_tab].update(self._tab_state())

    def _load_tab(self, idx: int):
        if not 0 <= idx < len(self._tabs):
            return
        self._active_tab = idx
        st = self._tabs[idx]
        self.doc = st['doc']
        self.source = st['source']
        self.page = st['page']
        self.zoom = st['zoom']
        self.undo = st['undo']
        self.redo = st['redo']
        self.dirty = st['dirty']
        self._annotation_selection = None
        self._find_matches = []
        self._page_thumb_cache = {}
        self._tab_sig = None
        self._props_sig = None
        self.editor()

    def _sync_active_tab_doc(self):
        if 0 <= self._active_tab < len(self._tabs):
            self._tabs[self._active_tab].update(self._tab_state())

    def open_in_new_tab(self, path=None):
        if self.busy:
            return
        p = path or self.choose()
        if not p:
            return
        self._save_active_tab()

        def load():
            try:
                d = e.open_pdf(p)
            except ValueError as ex:
                if 'รหัสผ่าน' not in str(ex):
                    raise
                pw = self.prompt(self.tr('รหัสผ่าน PDF', 'PDF Password'), secret=True)
                if pw is None:
                    return
                d = e.open_pdf(p, pw)
                if not mb.askyesno(
                    APP,
                    'ไฟล์มีรหัสผ่าน สำเนาที่บันทึกจาก Editor จะไม่เข้ารหัส ต้องการดำเนินการหรือไม่? (สามารถตั้งรหัสใหม่ได้ภายหลัง)',
                    parent=self,
                ):
                    d.close()
                    return
            entry = {
                'doc': d, 'source': Path(p), 'page': 0, 'zoom': 1.0,
                'undo': [], 'redo': [], 'dirty': False,
            }
            self._tabs.append(entry)
            self._add_recent_file(str(p))
            self._load_tab(len(self._tabs) - 1)

        self.safe(load)

    def open(self, path=None):
        if self.busy:
            return
        p = path or self.choose()
        if not p:
            return
        for idx, tab in enumerate(self._tabs):
            if tab.get('source') and str(tab['source']) == str(Path(p)):
                self._save_active_tab()
                self._load_tab(idx)
                return
        if not self._tabs:
            super().open(p)
            if self.doc:
                self._tabs = [self._tab_state()]
                self._active_tab = 0
                self._add_recent_file(str(p))
                self._tab_sig = None
                self._refresh_tab_bar()
            return
        self.open_in_new_tab(p)

    def close_tab(self, idx: int):
        if self.busy or not 0 <= idx < len(self._tabs):
            return
        self._save_active_tab()
        tab = self._tabs[idx]
        if tab.get('dirty'):
            name = tab['source'].name if tab.get('source') else 'Document'
            if not mb.askyesno(APP, f'"{name}" มีการแก้ไขที่ยังไม่ได้บันทึก ต้องการปิดแท็บนี้หรือไม่?', parent=self):
                return
        doc = tab.get('doc')
        if doc is not None and not doc.is_closed:
            doc.close()
        self._tabs.pop(idx)
        if not self._tabs:
            self._active_tab = -1
            self.doc = None
            self.source = None
            self.dirty = False
            self.undo = []
            self.redo = []
            self.home()
        else:
            self._load_tab(min(idx, len(self._tabs) - 1))

    def allow_close(self):
        self._save_active_tab()
        dirty_tabs = [t for t in self._tabs if t.get('dirty')]
        if not dirty_tabs and not self.dirty:
            return True
        return mb.askyesno(APP, 'มีการแก้ไขที่ยังไม่ได้บันทึก ต้องการทิ้งการแก้ไขหรือไม่?', parent=self)

    def quit_app(self):
        if self.busy:
            return mb.showwarning(APP, 'กรุณารอให้งานเสร็จก่อนปิดโปรแกรม')
        if not self.allow_close():
            return
        self._cancel_thumb_job()
        self._save_active_tab()
        for tab in self._tabs:
            d = tab.get('doc')
            if d is not None and d is not self.doc and not d.is_closed:
                try:
                    d.close()
                except Exception:
                    pass
        self._tabs = []
        self._active_tab = -1
        self.dirty = False
        super().quit_app()

    def _add_recent_file(self, path: str):
        try:
            recent = list(getattr(self, 'recent_files', []))
            p = str(Path(path))
            if p in recent:
                recent.remove(p)
            recent.insert(0, p)
            self.recent_files = recent[:10]
            self.save_workspace()
        except Exception:
            pass

    def _refresh_tab_bar(self, force: bool = False):
        bar = getattr(self, '_tab_bar', None)
        if not bar or not bar.winfo_exists():
            return
        self._save_active_tab()
        sig = (
            self._active_tab,
            tuple((str(t.get('source', '')), bool(t.get('dirty'))) for t in self._tabs),
        )
        if not force and sig == self._tab_sig:
            return
        self._tab_sig = sig
        for c in bar.winfo_children():
            c.destroy()
        for i, tab in enumerate(self._tabs):
            active = (i == self._active_tab)
            name = (tab['source'].name if tab.get('source') else 'Document')[:24]
            if tab.get('dirty'):
                name += ' *'
            holder = self.frame(bar, self.accent if active else self.panel)
            holder.pack(side='left', padx=(0, 3), pady=2)
            tk.Button(
                holder, text=name, command=lambda idx=i: self._switch_tab(idx),
                bg=self.accent if active else self.panel,
                fg='white' if active else self.fg,
                activebackground=self.hover, activeforeground=self.fg,
                relief='flat', bd=0, padx=7, pady=2, cursor='hand2',
                font=(self.family, 9, 'bold' if active else 'normal'),
            ).pack(side='left')
            tk.Button(
                holder, text='×', command=lambda idx=i: self.close_tab(idx),
                bg=self.accent if active else self.panel,
                fg='white' if active else self.muted,
                activebackground='#DC2626', activeforeground='white',
                relief='flat', bd=0, padx=4, pady=2, cursor='hand2',
                font=(self.family, 9, 'bold'),
            ).pack(side='left')
        self.button(bar, '+ เปิดแท็บใหม่', self.open_in_new_tab).pack(side='left', padx=4, pady=2)

    def _switch_tab(self, idx: int):
        if idx == self._active_tab or self.busy:
            return
        self._save_active_tab()
        self._load_tab(idx)

    # ---------------- Rich Text Note / Text Dialog (FIXED: Guaranteed Save/Cancel Bar!) ----------------
    def ask_rich_text(self, title: str, initial: str = '', style: dict | None = None, kind: str = 'note'):
        """Rich Text dialog: bottom Save/Cancel bar packed FIRST so it NEVER disappears at any font size or DPI."""
        st = e.normalize_style(style, kind)
        if not style:
            st['font'] = getattr(self, '_default_note_font', st['font'])
            st['size'] = float(getattr(self, '_default_note_size', st['size']))
        w = self.dialog(title, '780x540')
        w.minsize(640, 440)
        w.grab_set()

        # 1) PACK BOTTOM BAR & HINT FIRST so they are ALWAYS visible even at 72pt font!
        bar = self.frame(w, self.bg)
        bar.pack(side='bottom', fill='x', padx=16, pady=(6, 12))
        hint = self.label(
            w,
            'ทิป: ลากคลุมเฉพาะคำแล้วกด B / I / U เพื่อจัดรูปแบบเฉพาะคำได้ • กด Ctrl+Enter เพื่อบันทึก',
            9, fg=self.muted,
        )
        hint.pack(side='bottom', anchor='w', padx=16, pady=(2, 0))

        # 2) PACK TOP HEADER & TOOLBARS
        self.label(w, title, 14, True).pack(side='top', anchor='w', padx=16, pady=(10, 4))

        tb1 = self.frame(w)
        tb1.pack(side='top', fill='x', padx=16, pady=(2, 3))
        fonts = e.available_pdf_fonts()
        font_var = tk.StringVar(value=st['font'] if st['font'] in fonts else fonts[0])
        size_var = tk.StringVar(value=str(int(st['size']) if float(st['size']).is_integer() else st['size']))
        bold_var = tk.BooleanVar(value=st['bold'])
        italic_var = tk.BooleanVar(value=st['italic'])
        under_var = tk.BooleanVar(value=st['underline'])
        align_var = tk.StringVar(value=st['align'])
        color_var = tk.StringVar(value=st['color'])
        bg_var = tk.StringVar(value=st['bg_color'])
        border_var = tk.BooleanVar(value=st['border_width'] > 0)
        border_col_var = tk.StringVar(value=st['border_color'] or ('#B8942B' if kind == 'note' else '#7C3AED'))

        self.label(tb1, 'ฟอนต์', 9).pack(side='left', padx=(6, 2))
        ttk.Combobox(tb1, textvariable=font_var, values=fonts, state='readonly', width=17).pack(side='left', padx=2, pady=4)
        self.label(tb1, 'ขนาด', 9).pack(side='left', padx=(6, 2))
        ttk.Combobox(
            tb1, textvariable=size_var,
            values=('8', '9', '10', '11', '12', '14', '16', '18', '20', '22', '24', '28', '32', '36', '48', '60', '72'),
            state='normal', width=5,
        ).pack(side='left', padx=2, pady=4)

        b_btn = tk.Button(tb1, text='B', width=3, relief='flat', bd=0, cursor='hand2', font=(self.family, 10, 'bold'))
        i_btn = tk.Button(tb1, text='I', width=3, relief='flat', bd=0, cursor='hand2', font=(self.family, 10, 'italic'))
        u_btn = tk.Button(tb1, text='U', width=3, relief='flat', bd=0, cursor='hand2', font=(self.family, 10, 'underline'))
        b_btn.pack(side='left', padx=(8, 1), pady=4)
        i_btn.pack(side='left', padx=1, pady=4)
        u_btn.pack(side='left', padx=1, pady=4)

        align_btns = {}
        for key, lbl in [('left', 'ซ้าย'), ('center', 'กลาง'), ('right', 'ขวา')]:
            ab = tk.Button(tb1, text=lbl, relief='flat', bd=0, padx=6, pady=3, cursor='hand2', font=(self.family, 9))
            ab.pack(side='left', padx=1, pady=4)
            align_btns[key] = ab

        tk.Checkbutton(
            tb1, text='เส้นกรอบ', variable=border_var, bg=self.panel, fg=self.fg,
            selectcolor=self.panel, activebackground=self.panel, activeforeground=self.fg,
            command=lambda: refresh_preview(), font=(self.family, 9),
        ).pack(side='right', padx=6)

        # Toolbar Row 2: Text Color + Background Presets (compact, fits easily!)
        tb2 = self.frame(w)
        tb2.pack(side='top', fill='x', padx=16, pady=(0, 6))
        self.label(tb2, 'สีอักษร:', 9).pack(side='left', padx=(6, 2))
        fg_swatch = tk.Label(tb2, bg=color_var.get(), width=2, relief='solid', bd=1, cursor='hand2')
        fg_swatch.pack(side='left', padx=2, pady=4)

        for quick_col in ('#111111', '#DC2626', '#2563EB', '#16A34A', '#7C3AED'):
            sw = tk.Label(tb2, bg=quick_col, width=2, relief='flat', cursor='hand2')
            sw.pack(side='left', padx=1, pady=5)
            sw.bind('<Button-1>', lambda ev, c=quick_col: set_text_color(c))

        def pick_fg(_ev=None):
            _, c = colorchooser.askcolor(color_var.get(), parent=w)
            if c:
                set_text_color(c)

        fg_swatch.bind('<Button-1>', pick_fg)
        self.button(tb2, '+สี', pick_fg).pack(side='left', padx=(2, 8))

        self.label(tb2, 'พื้นหลัง:', 9).pack(side='left', padx=(2, 2))
        bg_buttons = {}
        for label_th, bgc, bdc in NOTE_BG_PRESETS:
            bb = tk.Button(
                tb2, text=label_th, relief='flat', bd=1, padx=5, pady=2, cursor='hand2',
                bg=bgc or self.panel, fg='#111111' if bgc else self.fg, font=(self.family, 8),
            )
            bb.pack(side='left', padx=1, pady=4)
            bg_buttons[bgc] = (bb, bdc)

        # 3) PACK TEXT AREA LAST with small height=5 so it NEVER pushes bottom bar away!
        text_host = self.frame(w, self.bg)
        text_host.pack(side='top', fill='both', expand=True, padx=16, pady=4)
        txt = tk.Text(
            text_host, wrap='word', height=5, width=40, undo=True, relief='flat', padx=12, pady=10,
            highlightthickness=2, insertbackground='#111111',
        )
        ys = ttk.Scrollbar(text_host, command=txt.yview)
        ys.pack(side='right', fill='y')
        txt.configure(yscrollcommand=ys.set)
        txt.pack(side='left', fill='both', expand=True)

        def load_initial():
            rh = st.get('rich_html') or ''
            if rh and any(tag in rh.lower() for tag in ('<b>', '<i>', '<u>')):
                active_tags = set()
                token_re = re.compile(r'(<br\s*/?>|</?[biu]>)', re.IGNORECASE)
                for part in token_re.split(rh):
                    low = part.lower()
                    if low in ('<br>', '<br/>', '<br />'):
                        txt.insert('end', '\n', tuple(active_tags))
                    elif low == '<b>':
                        active_tags.add('sel_bold')
                    elif low == '</b>':
                        active_tags.discard('sel_bold')
                    elif low == '<i>':
                        active_tags.add('sel_italic')
                    elif low == '</i>':
                        active_tags.discard('sel_italic')
                    elif low == '<u>':
                        active_tags.add('sel_under')
                    elif low == '</u>':
                        active_tags.discard('sel_under')
                    elif part:
                        txt.insert('end', html.unescape(part), tuple(active_tags))
            else:
                txt.insert('1.0', initial)

        def safe_size() -> float:
            try:
                return max(6.0, min(144.0, float(size_var.get())))
            except ValueError:
                return 14.0

        installed_fonts = set(tkfont.families(w))

        def preview_family() -> str:
            chosen = font_var.get()
            return chosen if chosen in installed_fonts else self.family

        def refresh_preview(*_args):
            fam = preview_family()
            sz = max(9, min(30, round(safe_size())))
            weight = 'bold' if bold_var.get() else 'normal'
            slant = 'italic' if italic_var.get() else 'roman'
            bgc = bg_var.get() or ('#FFFFFF' if not self.dark else '#262138')
            fgc = color_var.get()
            txt.configure(
                font=(fam, sz, weight, slant),
                fg=fgc, bg=bgc, insertbackground=fgc,
                highlightbackground=border_col_var.get() if border_var.get() else self.edge,
                highlightcolor=self.accent,
            )
            txt.tag_configure('all_under', underline=under_var.get())
            txt.tag_add('all_under', '1.0', 'end')
            txt.tag_configure('all_align', justify=align_var.get())
            txt.tag_add('all_align', '1.0', 'end')
            txt.tag_configure('sel_bold', font=(fam, sz, 'bold', slant))
            txt.tag_configure('sel_italic', font=(fam, sz, weight, 'italic'))
            txt.tag_configure('sel_bi', font=(fam, sz, 'bold', 'italic'))
            txt.tag_configure('sel_under', underline=True)

            b_btn.configure(bg=self.accent if bold_var.get() else self.bg, fg='white' if bold_var.get() else self.fg)
            i_btn.configure(bg=self.accent if italic_var.get() else self.bg, fg='white' if italic_var.get() else self.fg)
            u_btn.configure(bg=self.accent if under_var.get() else self.bg, fg='white' if under_var.get() else self.fg)
            for k, ab in align_btns.items():
                ab.configure(bg=self.accent if align_var.get() == k else self.bg, fg='white' if align_var.get() == k else self.fg)
            fg_swatch.configure(bg=fgc)
            for bgk, (bb, _bdc) in bg_buttons.items():
                bb.configure(relief='solid' if bg_var.get() == bgk else 'flat', bd=2 if bg_var.get() == bgk else 1)

        def set_text_color(c: str):
            color_var.set(c)
            refresh_preview()

        def set_bg(bgc: str, bdc: str):
            bg_var.set(bgc)
            if bdc:
                border_col_var.set(bdc)
                border_var.set(True)
            else:
                border_var.set(False)
            refresh_preview()

        def toggle_inline_or_box(tag_name: str, box_var: tk.BooleanVar):
            try:
                s0, s1 = txt.index('sel.first'), txt.index('sel.last')
            except tk.TclError:
                box_var.set(not box_var.get())
                refresh_preview()
                return
            if tag_name in txt.tag_names(s0):
                txt.tag_remove(tag_name, s0, s1)
            else:
                txt.tag_add(tag_name, s0, s1)
            txt.tag_remove('sel_bi', '1.0', 'end')
            for idx_i in range(len(txt.get('1.0', 'end-1c'))):
                pos = f'1.0+{idx_i}c'
                tags = set(txt.tag_names(pos))
                if 'sel_bold' in tags and 'sel_italic' in tags:
                    txt.tag_add('sel_bi', pos, f'1.0+{idx_i + 1}c')
            refresh_preview()

        b_btn.configure(command=lambda: toggle_inline_or_box('sel_bold', bold_var))
        i_btn.configure(command=lambda: toggle_inline_or_box('sel_italic', italic_var))
        u_btn.configure(command=lambda: toggle_inline_or_box('sel_under', under_var))
        for k, ab in align_btns.items():
            ab.configure(command=lambda a=k: (align_var.set(a), refresh_preview()))
        for bgk, (bb, bdc) in bg_buttons.items():
            bb.configure(command=lambda x=bgk, y=bdc: set_bg(x, y))
        font_var.trace_add('write', refresh_preview)
        size_var.trace_add('write', refresh_preview)

        def export_rich_html() -> str:
            plain = txt.get('1.0', 'end-1c')
            has_inline = any(txt.tag_ranges(t) for t in ('sel_bold', 'sel_italic', 'sel_under'))
            if not has_inline:
                return ''
            chunks = []
            for idx_i, ch in enumerate(plain):
                if ch == '\n':
                    chunks.append('<br/>')
                    continue
                pos = f'1.0+{idx_i}c'
                tags = set(txt.tag_names(pos))
                seg = html.escape(ch)
                if 'sel_bold' in tags:
                    seg = f'<b>{seg}</b>'
                if 'sel_italic' in tags:
                    seg = f'<i>{seg}</i>'
                if 'sel_under' in tags:
                    seg = f'<u>{seg}</u>'
                chunks.append(seg)
            return ''.join(chunks)

        result = []

        def confirm(_ev=None):
            plain = txt.get('1.0', 'end-1c')
            if not plain.strip():
                mb.showwarning(APP, 'กรุณากรอกข้อความ', parent=w)
                return 'break'
            out_style = {
                'font': font_var.get(), 'size': safe_size(),
                'bold': bool(bold_var.get()), 'italic': bool(italic_var.get()), 'underline': bool(under_var.get()),
                'align': align_var.get(), 'color': color_var.get(), 'bg_color': bg_var.get(),
                'border_color': border_col_var.get() if border_var.get() else '',
                'border_width': 1.2 if border_var.get() else 0.0,
                'line_height': 1.35, 'rich_html': export_rich_html(),
            }
            self._default_note_font = out_style['font']
            self._default_note_size = out_style['size']
            result.append({'text': plain, 'style': out_style})
            w.destroy()
            return 'break'

        self.button(bar, self.tr('ยกเลิก', 'Cancel'), w.destroy).pack(side='right', padx=(6, 0))
        save_btn = self.button(bar, self.tr('✓ บันทึกและวางลง PDF', '✓ Save & Place'), confirm, True)
        save_btn.configure(font=(self.family, 10, 'bold'), padx=16, pady=7)
        save_btn.pack(side='right')

        load_initial()
        refresh_preview()
        txt.focus_set()
        w.bind('<Control-Return>', confirm)
        w.bind('<Escape>', lambda ev: w.destroy())
        self.wait_window(w)
        return result[0] if result else None

    def edit_selected_note(self):
        if self.busy:
            return
        sel = self.selected_annotation()
        if not sel:
            target = self._note_target()
            sel = (target[0], target[2]) if target else None
        if not sel:
            return
        i, xref = sel
        p = self.doc[i]
        a = p.load_annot(xref)
        if not e.editable_annotation(a):
            return self.show_content(a.info.get('content') or a.type[1])
        old = a.info.get('content', '')
        subj = a.info.get('subject', '')
        kind = 'note' if subj == 'REO:note' else 'text'
        old_style = e.get_annotation_style(p, xref)
        del a, p
        if 'ask_text' in self.__dict__:
            value = self.ask_text(self.tr('แก้ไขโน้ต / ข้อความ', 'Edit note / text'), old)
            if value is not None and value.strip() and value != old:
                self.apply_annotation_edit(i, xref, lambda: e.revise_annotation(self.doc[i], xref, text=value))
            return
        res = self.ask_rich_text(self.tr('แก้ไขโน้ต / ข้อความ', 'Edit note / text'), old, style=old_style, kind=kind)
        if res:
            self.apply_annotation_edit(
                i, xref,
                lambda: e.revise_annotation(self.doc[i], xref, text=res['text'], style=res['style']),
            )

    def _toggle_main_sidebar(self):
        side = self.winfo_children()[0]
        if self._sidebar_hidden:
            side.pack(side='left', fill='y', before=self.main)
            self._sidebar_hidden = False
        else:
            side.pack_forget()
            self._sidebar_hidden = True

    # ---------------- Upgraded Editor Layout ----------------
    def editor(self):
        if not self.doc:
            return self.open()
        if not self._tabs:
            self._tabs = [self._tab_state()]
            self._active_tab = 0
        self._cancel_thumb_job()
        self.view = 'editor'
        self._tab_sig = None
        self._props_sig = None
        self.clear()
        b = self.body

        # Multi-Tab Document Bar
        self._tab_bar = self.frame(b, self.bg)
        self._tab_bar.pack(fill='x', padx=8, pady=(3, 0))
        self._refresh_tab_bar(force=True)

        # Top Action Bar (with Sidebar Toggle)
        top = self.frame(b, self.bg)
        top.pack(fill='x', padx=8, pady=(2, 2))
        self.button(top, '☰ เมนู', self._toggle_main_sidebar).pack(side='left', padx=(0, 6))
        self.label(top, self.source.name if self.source else 'Document', 12, True).pack(side='left')
        self.button(top, self.tr('บันทึกเป็น PDF ใหม่', 'Save as PDF'), self.save_as, True, icon_key='save', icon_line=True, icon_size=16).pack(side='right')
        self.button(top, self.tr('ทำซ้ำ', 'Redo'), lambda: self.restore(True), icon_key='redo', icon_line=True, icon_size=16).pack(side='right', padx=2)
        self.button(top, self.tr('ย้อนกลับ', 'Undo'), lambda: self.restore(False), icon_key='undo', icon_line=True, icon_size=16).pack(side='right', padx=2)

        # Compact Ribbon (ALL 13 tools ALWAYS fit inside 1024px+ at 125% DPI!)
        ribbon = self.frame(b)
        ribbon.pack(fill='x', padx=8, pady=2)
        tabs = self.frame(ribbon)
        tabs.pack(fill='x')
        self.ribbon_tabs = {}
        self.ribbon_panels = {}
        for key, th, en in [('home', 'ไฟล์', 'File'), ('annotate', 'คำอธิบาย', 'Annotate'), ('pages', 'จัดการหน้า', 'Pages'), ('read', 'อ่านและ AI', 'Read & AI')]:
            btn = self.button(tabs, self.tr(th, en), lambda k=key: self.ribbon_switch(k))
            btn.configure(padx=8, pady=4, font=(self.family, 9, 'bold'))
            btn.pack(side='left', padx=2)
            self.ribbon_tabs[key] = btn
            self.ribbon_panels[key] = self.frame(ribbon)

        annotate_panel = self.ribbon_panels['annotate']
        row1 = self.frame(annotate_panel)
        row1.pack(fill='x')
        row2 = self.frame(annotate_panel)
        row2.pack(fill='x')
        self.toolbuttons = {}
        for i, (name, th, en) in enumerate(COMPACT_TOOLS):
            host = row1 if i < 7 else row2
            col = i if i < 7 else i - 7
            btn = self.button(host, self.tr(th, en), lambda n=name: self.select_tool(n), icon_key=name, icon_line=True, icon_size=15)
            btn.configure(padx=3, pady=3, font=(self.family, 9))
            btn.grid(row=0, column=col, sticky='ew', padx=1, pady=1)
            host.columnconfigure(col, weight=1)
            self.toolbuttons[name] = btn
        self.select_tool(self.tool)

        # Compact Colors + Modifiers Strip
        colors = self.frame(annotate_panel)
        colors.pack(fill='x', pady=1)
        for c in PALETTE[:12]:
            sw = tk.Canvas(colors, width=16, height=18, bg=c, highlightthickness=1, highlightbackground=self.edge, cursor='hand2')
            sw.pack(side='left', padx=1, pady=2)
            sw.bind('<Button-1>', lambda ev, x=c: self.set_color(x))
        self.button(colors, '+สี', self.custom_color).pack(side='left', padx=2)
        self.swatch = tk.Label(colors, bg=self.ink, width=2, relief='solid', bd=1)
        self.swatch.pack(side='left', padx=2)
        self.label(colors, 'ทึบ', size=8).pack(side='left', padx=(4, 0))
        tk.Scale(colors, from_=.1, to=1, resolution=.1, orient='horizontal', variable=self.opacity, length=58, bg=self.panel, fg=self.fg, highlightthickness=0).pack(side='left')
        self.label(colors, 'เส้น', size=8).pack(side='left', padx=(3, 0))
        tk.Scale(colors, from_=1, to=12, orient='horizontal', variable=self.width, length=48, bg=self.panel, fg=self.fg, highlightthickness=0).pack(side='left')
        tk.Checkbutton(colors, text='เติมสี', variable=self._fill_enabled, bg=self.panel, fg=self.fg, selectcolor=self.panel, font=(self.family, 8)).pack(side='left', padx=(4, 1))
        self._fill_swatch = tk.Label(colors, bg=self._fill_hex, width=2, relief='solid', bd=1, cursor='hand2')
        self._fill_swatch.pack(side='left', padx=1)
        self._fill_swatch.bind('<Button-1>', lambda ev: self._pick_fill_color())
        tk.Checkbutton(colors, text='เส้นประ', variable=self._dashed_var, bg=self.panel, fg=self.fg, selectcolor=self.panel, font=(self.family, 8)).pack(side='left', padx=1)
        tk.Checkbutton(colors, text='ไฮไลต์อิสระ', variable=self._freehand_hl_var, bg=self.panel, fg=self.fg, selectcolor=self.panel, font=(self.family, 8)).pack(side='left', padx=1)

        self.ribbon_group(self.ribbon_panels['home'], self.tr('เอกสาร', 'Document'), [(self.tr('เปิด', 'Open'), self.open, 'home'), (self.tr('บันทึกสำเนา', 'Save as'), self.save_as, 'save'), (self.tr('ค้นหา (Ctrl+F)', 'Find'), self.toggle_find_bar, 'search'), (self.tr('พิมพ์', 'Print'), self.print_studio, 'print')])
        self.ribbon_group(self.ribbon_panels['pages'], self.tr('หน้าเอกสาร', 'Page tools'), [(self.tr('จัดหน้าแบบภาพ', 'Visual manager'), self.organize, 'organize'), ('↻ +90°', lambda: self.rotate(90), 'cw'), ('↺ -90°', lambda: self.rotate(-90), 'ccw'), (self.tr('ลบหน้า', 'Delete'), self.delete_page, 'delete')])
        self.ribbon_group(self.ribbon_panels['read'], self.tr('อ่านเอกสาร', 'Reading'), [('OCR', self.ocr, 'ocr'), (self.tr('อ่านเสียง', 'Read aloud'), self.reader, 'reader'), (self.tr('ข้อความ', 'Extract'), self.extract, 'extract'), (self.tr('เต็มจอ', 'Present'), self.presentation, 'fit')])
        self.ribbon_group(self.ribbon_panels['read'], self.tr('ผู้ช่วย', 'Assistant'), [('AI สารบรรณ', self.ai_office, 'ai')])
        self.ribbon_switch(self._ribbon_tab)

        # Compact Navigation Bar
        nav = self.frame(b, self.bg)
        nav.pack(fill='x', padx=8, pady=1)
        self.button(nav, '◀', lambda: self.goto(self.page - 1)).pack(side='left', padx=1)
        self._page_entry_var = tk.StringVar(value=str(self.page + 1))
        pe = tk.Entry(nav, textvariable=self._page_entry_var, width=4, justify='center', bg=self.panel, fg=self.fg, insertbackground=self.fg, relief='flat', font=(self.family, 9))
        pe.pack(side='left', padx=2, ipady=2)
        pe.bind('<Return>', lambda ev: self._jump_from_entry())
        self.button(nav, '▶', lambda: self.goto(self.page + 1)).pack(side='left', padx=1)
        self.button(nav, '−', lambda: self.change_zoom(-.15)).pack(side='left', padx=(6, 1))
        self.button(nav, '+', lambda: self.change_zoom(.15)).pack(side='left', padx=1)
        self.button(nav, self.tr('พอดีกว้าง', 'Fit'), self.fit_width).pack(side='left', padx=2)
        self.button(nav, '↺ -90°', lambda: self.rotate(-90)).pack(side='left', padx=1)
        self.button(nav, '↻ +90°', lambda: self.rotate(90)).pack(side='left', padx=1)
        self.button(nav, self.tr('ค้นหา', 'Find'), self.toggle_find_bar).pack(side='left', padx=1)
        self.button(nav, self.tr('พิมพ์', 'Print'), self.print_studio).pack(side='left', padx=1)
        self.pagelabel = self.label(nav, '', fg=self.muted, size=9)
        self.pagelabel.pack(side='right', padx=4)

        # Inline Find Bar & Redact Banner
        self._find_bar = self.frame(b)
        self._build_find_bar(self._find_bar)

        self._redact_banner = self.frame(b, '#7F1D1D')
        self._redact_banner_lbl = tk.Label(self._redact_banner, text='', bg='#7F1D1D', fg='white', font=(self.family, 9, 'bold'))
        self._redact_banner_lbl.pack(side='left', padx=10, pady=3)
        tk.Button(self._redact_banner, text='ยืนยันปกปิดถาวรทั้งหมด', bg='#DC2626', fg='white', relief='flat', padx=10, pady=2, cursor='hand2', command=self._apply_staged_redactions).pack(side='right', padx=6, pady=2)
        tk.Button(self._redact_banner, text='ล้างมาร์กทั้งหมด', bg='#450A0A', fg='white', relief='flat', padx=8, pady=2, cursor='hand2', command=self._clear_staged_redactions).pack(side='right', padx=2, pady=2)

        # Resizable 3-Pane Workspace
        paned = tk.PanedWindow(b, orient='horizontal', bg=self.edge, sashwidth=6, opaqueresize=True, bd=0)
        paned.pack(fill='both', expand=True, padx=8, pady=3)

        # LEFT PANEL: Interactive Thumbnails + Quick Page Controls (สลับหน้า เพิ่ม ลบ หมุน แทรก!)
        left = self.frame(paned)
        left_head = self.frame(left)
        left_head.pack(fill='x', padx=3, pady=(3, 2))
        self.label(left_head, self.tr('หน้าเอกสาร', 'Pages'), 9, True).pack(side='left', padx=2)
        self._thumb_toggle_btn = self.button(left_head, 'รายการ' if self._show_thumbs else 'ภาพย่อ', self._toggle_page_thumbs)
        self._thumb_toggle_btn.configure(padx=4, pady=1, font=(self.family, 8))
        self._thumb_toggle_btn.pack(side='right')

        # Quick Page Action Toolbar (↑ ↓ + แทรก ↻ ลบ)
        pg_bar = self.frame(left)
        pg_bar.pack(fill='x', padx=3, pady=(0, 3))
        for txt_b, fn_b in [
            ('↑', lambda: self._quick_move_page(-1)),
            ('↓', lambda: self._quick_move_page(1)),
            ('+', self._quick_add_blank_page),
            ('แทรก', self._quick_insert_pdf),
            ('↻', lambda: self.rotate(90)),
            ('ลบ', self.delete_page),
        ]:
            bt = self.button(pg_bar, txt_b, fn_b)
            bt.configure(padx=3, pady=2, font=(self.family, 8))
            bt.pack(side='left', fill='x', expand=True, padx=1)

        self.pages = tk.Listbox(left, width=12, bg=self.panel, fg=self.fg, selectbackground=self.accent, bd=0, exportselection=False, font=(self.family, 10))
        self.pages.bind('<<ListboxSelect>>', lambda x: self.goto(self.pages.curselection()[0]) if self.pages.curselection() and not self._scrolling else None)
        self._thumb_shell = self.frame(left, self.panel)
        if self._show_thumbs:
            self._thumb_shell.pack(fill='both', expand=True, padx=2, pady=(0, 3))
        else:
            self.pages.pack(fill='both', expand=True, padx=4, pady=(0, 3))

        # CENTER PANEL: PDF Canvas
        center = self.frame(paned, self.bg)
        self.canvas = tk.Canvas(center, bg='#353140' if self.dark else '#DAD6E4', highlightthickness=0)
        ys = ttk.Scrollbar(center, command=self.scroll)
        xs = ttk.Scrollbar(center, orient='horizontal', command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=lambda a, b_: (ys.set(a, b_), self.schedule_visible()), xscrollcommand=xs.set)
        ys.pack(side='right', fill='y')
        xs.pack(side='bottom', fill='x')
        self.canvas.pack(fill='both', expand=True)

        # RIGHT PANEL: Comments + Properties Inspector
        right = self.frame(paned)
        self.label(right, self.tr('โน้ตและคำอธิบาย', 'Comments'), 9, True).pack(pady=(4, 2))
        self.notes = tk.Listbox(right, width=22, bg=self.panel, fg=self.fg, selectbackground=self.accent, bd=0, exportselection=False, font=(self.family, 9))
        self.notes.pack(fill='both', expand=True, padx=4)
        self.notes.bind('<<ListboxSelect>>', self.select_note_from_list)
        self.notes.bind('<Double-Button-1>', lambda x: self.edit_selected_note())
        act_row = self.frame(right)
        act_row.pack(fill='x', padx=4, pady=2)
        self.button(act_row, self.tr('แก้ไข', 'Edit'), self.edit_selected_note).pack(side='left', fill='x', expand=True, padx=1)
        self.button(act_row, self.tr('สำเนา', 'Dup'), self.duplicate_selected_annotation).pack(side='left', fill='x', expand=True, padx=1)
        self.button(act_row, self.tr('ลบ', 'Del'), self.delete_note).pack(side='left', fill='x', expand=True, padx=1)

        self._props_frame = self.frame(right)
        self._props_frame.configure(highlightthickness=1, highlightbackground=self.edge)
        self._props_frame.pack(fill='x', padx=4, pady=(2, 4))
        self._refresh_properties_panel(force=True)

        paned.add(left, minsize=128, width=152)
        paned.add(center, minsize=340, stretch='always')
        paned.add(right, minsize=165, width=205)

        # Bind Canvas Interactions
        c = self.canvas
        c.bind('<ButtonPress-1>', self.start)
        c.bind('<B1-Motion>', self.drag)
        c.bind('<ButtonRelease-1>', self.end)
        c.bind('<Double-Button-1>', self.annotation_double_click)
        c.bind('<Button-3>', self._canvas_context_menu)
        c.bind('<Escape>', self._cancel_gesture)
        c.bind('<Delete>', self._delete_selected_key)
        c.bind('<BackSpace>', self._delete_selected_key)
        c.bind('<KeyPress-space>', self._space_down)
        c.bind('<KeyRelease-space>', self._space_up)
        c.bind('<Control-MouseWheel>', self._ctrl_wheel_zoom)
        c.bind('<MouseWheel>', lambda ev: self.scroll('scroll', -int(ev.delta / 120) * 4, 'units'))
        c.bind('<Button-4>', lambda ev: self.scroll('scroll', -4, 'units'))
        c.bind('<Button-5>', lambda ev: self.scroll('scroll', 4, 'units'))
        c.bind('<Configure>', lambda ev: self.schedule_visible())
        c.bind('<Motion>', self._tool_motion, add='+')
        c.bind('<Leave>', lambda ev: c.delete('tool_tip'), add='+')
        c.bind('<KeyPress>', self._tool_key, add='+')
        self._set_tool_cursor()
        self.render()
        self._update_redact_banner()
        self._schedule_left_thumbs()

    # ---------------- Interactive Left Thumbnail Panel (Async + Active Highlight + Page Controls) ----------------
    def _quick_move_page(self, delta: int):
        if not self.doc:
            return
        n = self.page + delta
        if 0 <= n < len(self.doc):
            def run():
                order = list(range(len(self.doc)))
                order[self.page], order[n] = order[n], order[self.page]
                self.doc.select(order)
                self.page = n
            self.edit(run)

    def _quick_add_blank_page(self):
        if not self.doc:
            return
        def run():
            self.doc.new_page(pno=self.page + 1, width=595.28, height=841.89)
            self.page += 1
        self.edit(run)

    def _quick_insert_pdf(self):
        if not self.doc:
            return
        path = self.choose()
        if not path:
            return
        def run():
            with e.open_pdf(path) as d:
                self.doc.insert_pdf(d, start_at=self.page + 1)
        self.edit(run)

    def _cancel_thumb_job(self):
        if self._thumb_job is not None:
            try:
                self.after_cancel(self._thumb_job)
            except Exception:
                pass
            self._thumb_job = None

    def _toggle_page_thumbs(self):
        self._show_thumbs = not self._show_thumbs
        if hasattr(self, '_thumb_toggle_btn') and self._thumb_toggle_btn.winfo_exists():
            self._thumb_toggle_btn.configure(text='รายการ' if self._show_thumbs else 'ภาพย่อ')
        if self._show_thumbs:
            self.pages.pack_forget()
            self._thumb_shell.pack(fill='both', expand=True, padx=2, pady=(0, 3))
            self._schedule_left_thumbs()
        else:
            self._cancel_thumb_job()
            self._thumb_shell.pack_forget()
            self.pages.pack(fill='both', expand=True, padx=4, pady=(0, 3))

    def _schedule_left_thumbs(self):
        """Render left-panel page thumbnails asynchronously (3 per tick) with active page border & drag reorder."""
        self._cancel_thumb_job()
        if not self._show_thumbs or not self.doc or not getattr(self, '_thumb_shell', None) or not self._thumb_shell.winfo_exists():
            return
        for child in self._thumb_shell.winfo_children():
            child.destroy()
        tc = tk.Canvas(self._thumb_shell, bg=self.panel, highlightthickness=0)
        ys = ttk.Scrollbar(self._thumb_shell, command=tc.yview)
        ys.pack(side='right', fill='y')
        tc.pack(side='left', fill='both', expand=True)
        tc.configure(yscrollcommand=ys.set)
        inner = self.frame(tc, self.panel)
        win_id = tc.create_window((0, 0), window=inner, anchor='nw')
        inner.bind('<Configure>', lambda ev: tc.configure(scrollregion=tc.bbox('all')))
        tc.bind('<Configure>', lambda ev: tc.itemconfigure(win_id, width=ev.width))
        self._thumb_canvas = tc
        self._page_thumb_cache = {}
        self._thumb_cards = {}
        total = len(self.doc)

        def wheel(ev):
            tc.yview_scroll(-int(ev.delta / 120) * 3 if getattr(ev, 'delta', 0) else (-2 if ev.num == 4 else 2), 'units')

        tc.bind('<MouseWheel>', wheel)
        inner.bind('<MouseWheel>', wheel)

        # Create lightweight placeholders immediately for ALL pages, then fill images lazily in batches
        for i in range(total):
            is_cur = (i == self.page)
            box = tk.Frame(inner, bg=self.accent if is_cur else self.edge, bd=0, padx=3, pady=3, cursor='hand2')
            box.pack(fill='x', padx=4, pady=3)
            card = tk.Frame(box, bg=self.panel, bd=0)
            card.pack(fill='both', expand=True)
            img_lbl = tk.Label(card, text=f'หน้า {i + 1}', bg=self.panel, fg=self.muted, height=4, cursor='hand2')
            img_lbl.pack(fill='x', padx=2, pady=(3, 1))
            num_lbl = tk.Label(
                card, text=f'หน้า {i + 1}' + ('  ●' if is_cur else ''),
                bg=self.accent if is_cur else self.panel,
                fg='white' if is_cur else self.fg,
                font=(self.family, 8, 'bold' if is_cur else 'normal'), pady=2, cursor='hand2',
            )
            num_lbl.pack(fill='x')
            self._thumb_cards[i] = (box, img_lbl, num_lbl)
            for wd in (box, card, img_lbl, num_lbl):
                wd.bind('<Button-1>', lambda ev, idx=i: self.goto(idx))
                wd.bind('<MouseWheel>', wheel)

        idx_cursor = [0]

        def render_batch():
            self._thumb_job = None
            if not self.doc or not tc.winfo_exists() or not self._show_thumbs:
                return
            end_i = min(total, idx_cursor[0] + 3)
            for i in range(idx_cursor[0], end_i):
                if i not in self._thumb_cards or i >= len(self.doc):
                    continue
                self._render_one_thumb(i)
            idx_cursor[0] = end_i
            if idx_cursor[0] < total:
                self._thumb_job = self.after(15, render_batch)
            else:
                try:
                    fitz.TOOLS.store_shrink(100)
                except Exception:
                    pass
                self._highlight_active_thumb()

        self._thumb_job = self.after(20, render_batch)

    def _render_one_thumb(self, i: int):
        if not self.doc or i not in self._thumb_cards or i >= len(self.doc):
            return
        _box, img_lbl, _num_lbl = self._thumb_cards[i]
        if not img_lbl.winfo_exists():
            return
        pg = self.doc[i]
        s = min(92 / max(1, pg.rect.width), 120 / max(1, pg.rect.height))
        pix = pg.get_pixmap(matrix=fitz.Matrix(s, s), alpha=False, annots=True)
        im = ImageTk.PhotoImage(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))
        self._page_thumb_cache[i] = im
        img_lbl.configure(image=im, text='', height=0)

    def _refresh_single_thumb(self, i: int):
        if self._show_thumbs and i in self._thumb_cards:
            self._render_one_thumb(i)

    def _highlight_active_thumb(self):
        """Update thick violet frame around active page thumbnail & keep it scrolled into view."""
        if not self._show_thumbs or not self._thumb_cards:
            return
        for i, (box, _img_lbl, num_lbl) in self._thumb_cards.items():
            if not box.winfo_exists():
                continue
            is_cur = (i == self.page)
            box.configure(bg=self.accent if is_cur else self.edge)
            num_lbl.configure(
                text=f'หน้า {i + 1}' + ('  ●' if is_cur else ''),
                bg=self.accent if is_cur else self.panel,
                fg='white' if is_cur else self.fg,
                font=(self.family, 8, 'bold' if is_cur else 'normal'),
            )
        tc = self._thumb_canvas
        if tc and tc.winfo_exists() and self.page in self._thumb_cards and len(self._thumb_cards) > 1:
            frac = max(0.0, min(1.0, (self.page - 0.5) / max(1, len(self._thumb_cards))))
            try:
                top_f, bot_f = tc.yview()
                cur_f = self.page / max(1, len(self._thumb_cards))
                if cur_f < top_f or cur_f > bot_f - 0.08:
                    tc.yview_moveto(frac)
            except tk.TclError:
                pass

    def _pick_fill_color(self):
        _, c = colorchooser.askcolor(self._fill_hex, parent=self)
        if c:
            self._fill_hex = c
            self._fill_swatch.configure(bg=c)
            self._fill_enabled.set(True)

    def _jump_from_entry(self):
        try:
            n = int(self._page_entry_var.get().strip()) - 1
            self.goto(max(0, min(len(self.doc) - 1, n)))
        except ValueError:
            self._page_entry_var.set(str(self.page + 1))

    # ---------------- Inline Find Bar (Ctrl+F) ----------------
    def _build_find_bar(self, host):
        self._find_var = tk.StringVar()
        self.label(host, 'ค้นหา:', 9, True).pack(side='left', padx=(8, 4), pady=3)
        ent = tk.Entry(host, textvariable=self._find_var, width=26, bg=self.bg, fg=self.fg, insertbackground=self.fg, relief='flat', font=(self.family, 10))
        ent.pack(side='left', padx=2, pady=3, ipady=2)
        self._find_entry = ent
        self._find_count_lbl = self.label(host, '', 9, fg=self.muted)
        self._find_count_lbl.pack(side='left', padx=6)
        self.button(host, 'ค้นหา', self._run_find, True).pack(side='left', padx=2)
        self.button(host, '◀ ก่อนหน้า', lambda: self._step_find(-1)).pack(side='left', padx=2)
        self.button(host, 'ถัดไป ▶', lambda: self._step_find(1)).pack(side='left', padx=2)
        self.button(host, '✕', self.close_find_bar).pack(side='right', padx=6)
        ent.bind('<Return>', lambda ev: self._run_find())
        ent.bind('<Escape>', lambda ev: self.close_find_bar())

    def _open_find_shortcut(self, ev=None):
        if self.view == 'editor' and self.doc:
            self.toggle_find_bar(force_open=True)
            return 'break'

    def toggle_find_bar(self, force_open: bool = False):
        if not self._find_bar or not self._find_bar.winfo_exists():
            return
        if self._find_bar.winfo_ismapped() and not force_open:
            self.close_find_bar()
            return
        self._find_bar.pack(fill='x', padx=8, pady=(0, 2), before=self.canvas.master.master)
        self._find_entry.focus_set()
        self._find_entry.select_range(0, 'end')

    def close_find_bar(self):
        self._find_matches = []
        self._find_query = ''
        if self._find_bar and self._find_bar.winfo_exists():
            self._find_bar.pack_forget()
        if getattr(self, 'canvas', None) and self.canvas.winfo_exists():
            self.canvas.delete('find_highlight')

    def _run_find(self):
        q = self._find_var.get().strip()
        self._find_matches = []
        self._find_idx = 0
        self._find_query = q
        if not q or not self.doc:
            self._find_count_lbl.configure(text='')
            self._draw_find_highlights()
            return
        for i, p in enumerate(self.doc):
            for rect in p.search_for(q):
                self._find_matches.append((i, rect))
        if not self._find_matches:
            self._find_count_lbl.configure(text='ไม่พบ (ลอง OCR หากเป็นภาพสแกน)')
            self._draw_find_highlights()
            return
        self._show_find_match(0)

    def _step_find(self, delta: int):
        if not self._find_matches:
            self._run_find()
            return
        self._show_find_match((self._find_idx + delta) % len(self._find_matches))

    def _show_find_match(self, idx: int):
        self._find_idx = idx
        pg_idx, _rect = self._find_matches[idx]
        self._find_count_lbl.configure(text=f'{idx + 1} / {len(self._find_matches)} (หน้า {pg_idx + 1})')
        self.goto(pg_idx)
        self._draw_find_highlights()

    def _draw_find_highlights(self):
        if not getattr(self, 'canvas', None) or not self.canvas.winfo_exists():
            return
        self.canvas.delete('find_highlight')
        if not self._find_matches:
            return
        layout_map = {t[0]: t for t in getattr(self, '_layout', [])}
        for k, (pg_idx, rect) in enumerate(self._find_matches):
            if pg_idx not in layout_map:
                continue
            coords = self.annotation_canvas_rect(pg_idx, rect)
            is_cur = (k == self._find_idx)
            self.canvas.create_rectangle(
                *coords,
                outline='#EA580C' if is_cur else '#CA8A04',
                fill='#FACC15', stipple='gray50' if is_cur else 'gray25',
                width=2 if is_cur else 1, tags='find_highlight',
            )
        self.canvas.tag_raise('find_highlight')

    def search(self):
        if self.view == 'editor' and self._find_bar and self._find_bar.winfo_exists():
            self.toggle_find_bar(force_open=True)
        else:
            super().search()

    # ---------------- Properties Inspector (Cached — zero unnecessary widget churn) ----------------
    def _refresh_properties_panel(self, force: bool = False):
        frame = getattr(self, '_props_frame', None)
        if not frame or not frame.winfo_exists():
            return
        sel = self.selected_annotation()
        sig = (id(self.doc), sel)
        if not force and sig == self._props_sig:
            return
        self._props_sig = sig
        for c in frame.winfo_children():
            c.destroy()
        self.label(frame, 'คุณสมบัติวัตถุ', 9, True).pack(anchor='w', padx=6, pady=(3, 2))
        if not sel or not self.doc:
            self.label(frame, 'คลิกเลือกวัตถุบนหน้า PDF\nเพื่อปรับสี ขนาด หรือสไตล์', 8, fg=self.muted, justify='left').pack(anchor='w', padx=6, pady=(0, 5))
            return
        i, xref = sel
        try:
            a = self.doc[i].load_annot(xref)
            lbl = _friendly_annot_label(a)
        except Exception:
            return
        self.label(frame, lbl, 9, True, wraplength=185, justify='left').pack(anchor='w', padx=6, pady=2)
        row = self.frame(frame)
        row.pack(fill='x', padx=6, pady=2)
        for hex_c in ('#111111', '#DC2626', '#2563EB', '#16A34A', '#FDE047', '#7C3AED'):
            sw = tk.Label(row, bg=hex_c, width=2, cursor='hand2', relief='solid', bd=1)
            sw.pack(side='left', padx=1)
            sw.bind('<Button-1>', lambda ev, c=hex_c: self._apply_quick_color(c))
        self.button(row, '+สี', self._pick_prop_color).pack(side='left', padx=2)
        if e.editable_annotation(a):
            self.button(frame, '🎨 แก้ข้อความ/ฟอนต์', self.edit_selected_note, True).pack(fill='x', padx=6, pady=(2, 4))
        else:
            op_row = self.frame(frame)
            op_row.pack(fill='x', padx=6, pady=2)
            self.label(op_row, 'ทึบ', 8).pack(side='left')
            op_var = tk.DoubleVar(value=round(a.opacity if a.opacity is not None else 1.0, 1))
            sc = tk.Scale(op_row, from_=.1, to=1.0, resolution=.1, orient='horizontal', variable=op_var, length=100, bg=self.panel, fg=self.fg, highlightthickness=0)
            sc.pack(side='left', padx=3)
            sc.bind('<ButtonRelease-1>', lambda ev, v=op_var: self._apply_quick_style({'opacity': v.get()}))

    def _apply_quick_color(self, hex_c: str):
        self._apply_quick_style({'color': hex_c})

    def _pick_prop_color(self):
        _, c = colorchooser.askcolor(self.ink, parent=self)
        if c:
            self._apply_quick_color(c)

    def _apply_quick_style(self, patch: dict):
        sel = self.selected_annotation()
        if not sel:
            return
        i, xref = sel
        self._props_sig = None
        self.apply_annotation_edit(i, xref, lambda: e.revise_annotation(self.doc[i], xref, style=patch))

    def duplicate_selected_annotation(self):
        sel = self.selected_annotation()
        if not sel:
            target = self._note_target()
            sel = (target[0], target[2]) if target else None
        if not sel:
            return
        i, xref = sel
        new_ref = [None]
        self.edit(lambda: new_ref.__setitem__(0, e.duplicate_annotation(self.doc[i], xref)))
        if new_ref[0]:
            self.set_annotation_selection(i, new_ref[0])

    def _delete_selected_key(self, _ev=None):
        if self.busy or not self.doc or self.view != 'editor':
            return
        sel = self.selected_annotation()
        if not sel:
            return
        i, xref = sel
        if i == self.page and xref in self.annots:
            self.notes.selection_clear(0, 'end')
            self.notes.selection_set(self.annots.index(xref))
            self.delete_note()
            return 'break'

    def _canvas_context_menu(self, ev):
        if not self.doc or self.view != 'editor':
            return
        xy = self.pos(ev)
        hit = next((r for r in self._layout if r[1] <= xy[0] <= r[1] + r[3] and r[2] <= xy[1] <= r[2] + r[4]), None)
        if hit:
            self.page = hit[0]
            pt = self.pdfpoint(xy)
            p = self.doc[self.page]
            cands = [a for a in p.annots() or [] if e.movable_annotation(a) and pt in (a.rect + (-3 / self.zoom, -3 / self.zoom, 3 / self.zoom, 3 / self.zoom))]
            if cands:
                self.select_tool('select')
                self.set_annotation_selection(self.page, cands[-1].xref)
        menu = tk.Menu(self, tearoff=False)
        sel = self.selected_annotation()
        if sel:
            menu.add_command(label='แก้ไขข้อความ / สไตล์', command=self.edit_selected_note)
            menu.add_command(label='ทำสำเนาวัตถุ (Duplicate)', command=self.duplicate_selected_annotation)
            menu.add_command(label='เปลี่ยนสี...', command=self._pick_prop_color)
            menu.add_separator()
            menu.add_command(label='ลบวัตถุที่เลือก (Delete)', command=self._delete_selected_key)
        else:
            menu.add_command(label='วางโน้ตตรงนี้', command=lambda: self.select_tool('note'))
            menu.add_command(label='วางข้อความตรงนี้', command=lambda: self.select_tool('text'))
            menu.add_command(label='ค้นหาข้อความ (Ctrl+F)', command=lambda: self.toggle_find_bar(True))
            menu.add_command(label='พอดีความกว้างหน้า', command=self.fit_width)
        try:
            menu.tk_popup(ev.x_root, ev.y_root)
        finally:
            menu.grab_release()

    def _space_down(self, _ev=None):
        self._space_held = True
        self._cursor('fleur', 'hand2')

    def _space_up(self, _ev=None):
        self._space_held = False
        self._panning = False
        self._set_tool_cursor()

    def _ctrl_wheel_zoom(self, ev):
        if not self.doc or self.view != 'editor':
            return 'break'
        self.change_zoom(0.15 if getattr(ev, 'delta', 0) > 0 else -0.15)
        return 'break'

    # ---------------- 2-Step Redaction Banner (ONLY checked when needed, zero scroll lag!) ----------------
    def _update_redact_banner(self):
        banner = getattr(self, '_redact_banner', None)
        if not banner or not banner.winfo_exists() or not self.doc:
            return
        count = e.pending_redactions_count(self.doc)
        if count > 0:
            self._redact_banner_lbl.configure(text=f'มีพื้นที่รอมาร์กปกปิด {count} จุด (ยังไม่ลบจริงจนกว่าจะกดยืนยัน)')
            if not banner.winfo_ismapped():
                banner.pack(fill='x', padx=8, pady=(0, 2), before=self.canvas.master.master)
        elif banner.winfo_ismapped():
            banner.pack_forget()

    def _apply_staged_redactions(self):
        if not self.doc:
            return
        count = e.pending_redactions_count(self.doc)
        if not count:
            return
        if not mb.askyesno(
            APP,
            f'ยืนยันลบข้อมูลในพื้นที่มาร์กปกปิดทั้ง {count} จุดอย่างถาวรจากสำเนา?\n(ข้อความ/ภาพใต้กรอบจะถูกลบออกจริงไม่สามารถกู้จากไฟล์ที่บันทึกได้)',
            parent=self,
        ):
            return
        self.edit(lambda: e.apply_all_redactions(self.doc))
        self._update_redact_banner()

    def _clear_staged_redactions(self):
        if not self.doc:
            return
        def run():
            for pg in self.doc:
                for a in list(pg.annots() or ()):
                    if a.type[1] == 'Redact':
                        pg.delete_annot(a)
        self.edit(run)
        self._update_redact_banner()

    # ---------------- Lightweight refresh_notes & Smooth Tool Drawing ----------------
    def refresh_notes(self):
        if not self.doc or self.view != 'editor':
            return
        self._scrolling = True
        if self.pages.size() != len(self.doc):
            self.pages.delete(0, 'end')
            for i in range(len(self.doc)):
                self.pages.insert('end', f'  {i + 1}')
        self.pages.selection_clear(0, 'end')
        self.pages.selection_set(self.page)
        self.pages.see(self.page)
        self._scrolling = False
        self.notes.delete(0, 'end')
        self.annots = []
        self._notes_identity = (self.doc, self.page, self.doc.page_xref(self.page))
        for a in self.doc[self.page].annots() or []:
            self.annots.append(a.xref)
            self.notes.insert('end', _friendly_annot_label(a))
        sel = self.selected_annotation()
        if sel and sel[0] == self.page and sel[1] in self.annots:
            self.notes.selection_set(self.annots.index(sel[1]))
        if hasattr(self, '_page_entry_var'):
            self._page_entry_var.set(str(self.page + 1))
        self.pagelabel.configure(text=f'{self.page + 1} / {len(self.doc)}  •  {self.zoom:.0%}' + ('  *' if self.dirty else ''))
        self._highlight_active_thumb()
        self._refresh_properties_panel()

    def set_annotation_selection(self, i, xref):
        super().set_annotation_selection(i, xref)
        self._refresh_properties_panel()

    def clear_annotation_selection(self):
        super().clear_annotation_selection()
        self._refresh_properties_panel()

    def visible_pages(self, follow=True):
        super().visible_pages(follow)
        self._draw_find_highlights()

    def start(self, ev):
        if self._space_held:
            self._panning = True
            self.canvas.scan_mark(ev.x, ev.y)
            return
        self._last_quad_ts = 0.0
        self._last_quads = []
        super().start(ev)

    def drag(self, ev):
        if self._panning:
            self.canvas.scan_dragto(ev.x, ev.y, gain=1)
            self.schedule_visible()
            return
        if not getattr(self, 'trace', None):
            return
        t = self.tool
        if t == 'highlight' and self._freehand_hl_var.get():
            self.trace.append(self.pos(ev))
            self.canvas.delete('gesture')
            w = max(8, self.width.get() * 4 * self.zoom)
            self.canvas.create_line(*[v for pt in self.trace for v in pt], fill=self.ink, width=w, capstyle='round', joinstyle='round', tags='gesture')
            return
        # Throttle expensive get_text() during highlight/underline/strike drag so it's 60fps smooth!
        if t in ('highlight', 'underline', 'strike'):
            c = self.canvas
            c.delete('tool_tip')
            ev = self._adjust(ev)
            self.trace.append(self.pos(ev))
            c.delete('gesture')
            x, y = self.trace[0]
            X, Y = self.trace[-1]
            now = time.monotonic()
            p = self.doc[self.page]
            r = fitz.Rect(self.pdfpoint((x, y)), self.pdfpoint((X, Y)))
            r.normalize()
            if r.width < 1 and r.height < 1:
                return
            if r.height < 6:
                r = fitz.Rect(r.x0, r.y0 - 4, r.x1, r.y1 + 4)
            if now - self._last_quad_ts > 0.05 or not self._last_quads:
                self._last_quads = e.markup_quads(p, r)
                self._last_quad_ts = now
            _, ox, oy, _, _ = next(z for z in self._layout if z[0] == self.page)
            for q in self._last_quads:
                tl, tr, bl, br = [((v := pt * p.rotation_matrix), (ox + v.x * self.zoom, oy + v.y * self.zoom))[1] for pt in (q.ul, q.ur, q.ll, q.lr)]
                if t == 'highlight':
                    op = self.opacity.get()
                    pat = 'gray12' if op < .25 else 'gray25' if op < .5 else 'gray50' if op < .8 else 'gray75'
                    c.create_polygon(*tl, *tr, *br, *bl, fill=self.ink, stipple=pat, outline='', tags='gesture')
                else:
                    a_pt, b_pt = (bl, br) if t == 'underline' else (((tl[0] + bl[0]) / 2, (tl[1] + bl[1]) / 2), ((tr[0] + br[0]) / 2, (tr[1] + br[1]) / 2))
                    c.create_line(*a_pt, *b_pt, fill=self.ink, width=max(1, self.zoom), tags='gesture')
            c.tag_raise('gesture')
            return
        super().drag(ev)

    def target_annotation_rect(self, a, b):
        r = super().target_annotation_rect(a, b)
        if self._resize_handle and self.drag_xref:
            p = self.doc[self.page]
            annot = p.load_annot(self.drag_xref)
            if annot.info.get('subject', '') == 'REO:image':
                orig = annot.rect * p.rotation_matrix
                if orig.height > 1:
                    aspect = orig.width / orig.height
                    view = r * p.rotation_matrix
                    new_w = max(24, view.width)
                    new_h = max(24, new_w / aspect)
                    if 'n' in self._resize_handle:
                        view.y0 = max(0, view.y1 - new_h)
                    else:
                        view.y1 = min(p.rect.height, view.y0 + new_h)
                    return view * p.derotation_matrix
        return r

    def end(self, ev):
        if self._panning:
            self._panning = False
            self.schedule_visible()
            return
        if not getattr(self, 'trace', None):
            return
        t = self.tool
        # Rich Text Note / Text placement
        if t in ('note', 'text'):
            ev = self._adjust(ev)
            coords = self.trace + [self.pos(ev)]
            self.trace = []
            self.canvas.delete('gesture')
            a, b_pt = [self.pdfpoint(x) for x in (coords[0], coords[-1])]
            r = fitz.Rect(a, b_pt)
            r.normalize()
            if r.width < 15 or r.height < 15:
                viewpt = a * self.doc[self.page].rotation_matrix
                r = fitz.Rect(viewpt.x, viewpt.y, viewpt.x + 250, viewpt.y + 110) * self.doc[self.page].derotation_matrix
            page = self.doc[self.page]
            r = r & (page.rect * page.derotation_matrix)
            if self.pending_text is not None:
                val = self.pending_text
                self.pending_text = None
                st = e.normalize_style({'font': self._default_note_font, 'size': self._default_note_size, 'color': self.ink}, t)
                if val.strip():
                    self.edit(lambda: e.overlay(self.doc[self.page], r, val, t, st['color'], st['size'], style=st))
                return
            init_style = e.normalize_style(
                {'font': self._default_note_font, 'size': self._default_note_size, 'color': '#27213A' if t == 'note' else self.ink},
                t,
            )
            res = self.ask_rich_text(
                self.tr('เพิ่มโน้ต (ปรับฟอนต์/สี/B/I/U ได้)', 'Add Rich Note') if t == 'note' else self.tr('เพิ่มข้อความบน PDF', 'Add Rich Text'),
                '', style=init_style, kind=t,
            )
            if res and res['text'].strip():
                self.edit(lambda: e.overlay(self.doc[self.page], r, res['text'], t, res['style']['color'], res['style']['size'], style=res['style']))
            return

        if t == 'signature' and not self.signature_path:
            ev = self._adjust(ev)
            coords = self.trace + [self.pos(ev)]
            self.trace = []
            self.canvas.delete('gesture')
            a, b_pt = [self.pdfpoint(x) for x in (coords[0], coords[-1])]
            r = fitz.Rect(a, b_pt)
            r.normalize()
            if r.width < 15 or r.height < 15:
                viewpt = a * self.doc[self.page].rotation_matrix
                r = fitz.Rect(viewpt.x, viewpt.y, viewpt.x + 160, viewpt.y + 65) * self.doc[self.page].derotation_matrix
            page = self.doc[self.page]
            r = r & (page.rect * page.derotation_matrix)
            chosen = self._quick_signature_picker()
            if chosen:
                self.edit(lambda: e.overlay(self.doc[self.page], r, kind='image', image_path=chosen))
            return

        if t == 'redact' and self._staged_redact_var.get():
            ev = self._adjust(ev)
            coords = self.trace + [self.pos(ev)]
            self.trace = []
            self.canvas.delete('gesture')
            pts = [self.pdfpoint(x) for x in coords]
            r = fitz.Rect(pts[0], pts[-1])
            r.normalize()
            if r.width < 4 or r.height < 4:
                return
            self.edit(lambda: e.add_redaction_mark(self.doc[self.page], r, self._redact_fill_hex, self._redact_overlay_text))
            self._update_redact_banner()
            return

        # Direct, reliable handling for ALL drawing tools (works cleanly on BOTH digital & scanned PDFs!)
        if t in ('highlight', 'underline', 'strike', 'pen', 'rect', 'ellipse', 'arrow'):
            ev = self._adjust(ev)
            coords = self.trace + [self.pos(ev)]
            self.trace = []
            self.canvas.delete('gesture')
            pts = [self.pdfpoint(x) for x in coords]
            r = fitz.Rect(pts[0], pts[-1])
            r.normalize()
            if t in ('highlight', 'underline', 'strike'):
                if t == 'highlight' and self._freehand_hl_var.get():
                    if len(pts) < 2:
                        return
                else:
                    if r.width < 3 and r.height < 3:
                        return
                    # Horizontal drag across scanned text line -> auto-expand vertical band so it NEVER drops!
                    min_h = 12 if t == 'highlight' else 8
                    if r.height < min_h:
                        cy = (r.y0 + r.y1) / 2
                        r = fitz.Rect(r.x0, max(0, cy - min_h / 2), r.x1, cy + min_h / 2)
            elif t in ('rect', 'ellipse'):
                if r.width < 3 or r.height < 3:
                    return
            elif t in ('pen', 'arrow'):
                if abs(pts[0] - pts[-1]) < 1.5 and len(coords) < 3:
                    return
            fill_c = self._fill_hex if (t in ('rect', 'ellipse') and self._fill_enabled.get()) else None
            self.edit(
                lambda: e.annotate(
                    self.doc[self.page], t, r, self.ink, self.opacity.get(), self.width.get(),
                    points=pts, fill_color=fill_c, dashed=self._dashed_var.get(),
                    freehand=(t == 'highlight' and self._freehand_hl_var.get()),
                    smooth=self._smooth_var.get(),
                )
            )
            return

        super().end(ev)
        self._sync_active_tab_doc()

    def _quick_signature_picker(self) -> str | None:
        root = self.pref / 'signatures'
        root.mkdir(exist_ok=True)
        w = self.dialog('เลือกหรือสร้างลายเซ็น / รูปภาพ', '580x440')
        w.grab_set()
        bar = self.frame(w, self.bg)
        bar.pack(side='bottom', fill='x', padx=16, pady=10)
        self.label(w, 'วางรูป / ลายเซ็นบนเอกสาร', 15, True).pack(anchor='w', padx=16, pady=(12, 4))
        remove_bg = tk.BooleanVar(value=True)
        tk.Checkbutton(
            w, text='ตัดพื้นหลังสีขาวให้โปร่งใสอัตโนมัติ (แนะนำสำหรับรูปลายเซ็นบนกระดาษขาว)',
            variable=remove_bg, bg=self.bg, fg=self.fg, selectcolor=self.panel,
        ).pack(anchor='w', padx=16, pady=4)
        items = sorted(root.glob('*.png'))
        ls = tk.Listbox(w, height=7, bg=self.panel, fg=self.fg, selectbackground=self.accent, font=(self.family, 10))
        ls.pack(fill='both', expand=True, padx=16, pady=6)
        for p in items:
            ls.insert('end', p.stem)
        chosen = [None]

        def use_lib():
            if not ls.curselection():
                return mb.showinfo(APP, 'กรุณาเลือกรายการจากคลัง หรือกดนำเข้ารูปใหม่', parent=w)
            chosen[0] = str(items[ls.curselection()[0]])
            w.destroy()

        def import_new():
            p = fd.askopenfilename(parent=w, filetypes=IMG)
            if not p:
                return
            if remove_bg.get():
                im = e.remove_white_background(p)
                fd_tmp, out_tmp = tempfile.mkstemp(suffix='.png')
                os.close(fd_tmp)
                im.save(out_tmp, format='PNG')
                chosen[0] = out_tmp
            else:
                chosen[0] = p
            w.destroy()

        def draw_new():
            w.destroy()
            drawn = self.draw_signature_dialog()
            if drawn:
                chosen[0] = drawn

        self.button(bar, 'นำเข้ารูปจากเครื่อง...', import_new).pack(side='left', padx=2)
        self.button(bar, 'วาดลายเซ็นด้วยเมาส์', draw_new).pack(side='left', padx=2)
        self.button(bar, 'ยกเลิก', w.destroy).pack(side='right', padx=2)
        self.button(bar, 'ใช้จากคลัง', use_lib, True).pack(side='right', padx=2)
        ls.bind('<Double-Button-1>', lambda ev: use_lib())
        self.wait_window(w)
        return chosen[0]
