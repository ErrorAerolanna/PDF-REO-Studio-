"""Local PDF operations. All output paths are new files; original is never overwritten."""
import os, sys, re, html, json, io, datetime, tempfile, subprocess, shutil, uuid
from pathlib import Path
from contextlib import contextmanager
import fitz
from PIL import Image, ImageOps
ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))

THAI_DIGITS = str.maketrans('0123456789', '๐๑๒๓๔๕๖๗๘๙')
THAI_MONTHS = ('ม.ค.', 'ก.พ.', 'มี.ค.', 'เม.ย.', 'พ.ค.', 'มิ.ย.', 'ก.ค.', 'ส.ค.', 'ก.ย.', 'ต.ค.', 'พ.ย.', 'ธ.ค.')

FONT_FILE_CANDIDATES = {
    'TH Sarabun New': ('THSarabunNew.ttf', 'THSarabunNew Bold.ttf', 'THSarabunNew Italic.ttf', 'THSarabunNew BoldItalic.ttf'),
    'TH SarabunPSK': ('THSarabun.ttf', 'THSarabun Bold.ttf', 'THSarabun Italic.ttf', 'THSarabun BoldItalic.ttf'),
    'IBM Plex Sans Thai': ('IBMPlexSansThai-Regular.ttf', 'IBMPlexSansThai-Bold.ttf', 'IBMPlexSansThai-Regular.ttf', 'IBMPlexSansThai-Bold.ttf'),
    'Angsana New': ('angsa.ttf', 'angsab.ttf', 'angsai.ttf', 'angsaz.ttf'),
    'Cordia New': ('cordia.ttf', 'cordiab.ttf', 'cordiai.ttf', 'cordiaz.ttf'),
    'Leelawadee UI': ('LeelawUI.ttf', 'LeelaUIb.ttf', 'LeelawUI.ttf', 'LeelaUIb.ttf'),
    'Tahoma': ('tahoma.ttf', 'tahomabd.ttf', 'tahoma.ttf', 'tahomabd.ttf'),
    'Segoe UI': ('segoeui.ttf', 'segoeuib.ttf', 'segoeuii.ttf', 'segoeuiz.ttf'),
}

DEFAULT_NOTE_STYLE = {
    'font': 'IBM Plex Sans Thai',
    'size': 14.0,
    'bold': False,
    'italic': False,
    'underline': False,
    'align': 'left',
    'color': '#27213A',
    'bg_color': '#FFF5B3',
    'border_color': '#B8942B',
    'border_width': 1.0,
    'line_height': 1.35,
    'rich_html': '',
}

DEFAULT_TEXT_STYLE = {
    'font': 'IBM Plex Sans Thai',
    'size': 15.0,
    'bold': False,
    'italic': False,
    'underline': False,
    'align': 'left',
    'color': '#111111',
    'bg_color': '',
    'border_color': '',
    'border_width': 0.0,
    'line_height': 1.35,
    'rich_html': '',
}


def to_thai_numerals(value) -> str:
    return str(value).translate(THAI_DIGITS)


def thai_date_string(dt: datetime.date | None = None, thai_digits: bool = True) -> str:
    d = dt or datetime.date.today()
    text = f'{d.day} {THAI_MONTHS[d.month - 1]} {d.year + 543}'
    return to_thai_numerals(text) if thai_digits else text


def _font_search_dirs() -> list[Path]:
    dirs = []
    for candidate in (ROOT / 'assets' / 'fonts', Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts', Path.home() / 'AppData/Local/Microsoft/Windows/Fonts'):
        if candidate.exists() and candidate.is_dir():
            dirs.append(candidate)
    return dirs


_FONT_CACHE = None
_ARCHIVE_CACHE = {}


def _scan_font_files() -> dict[str, tuple[Path, str]]:
    """Scan local font directories once and cache lowercase filename -> (dir, actual_name)."""
    global _FONT_CACHE
    if _FONT_CACHE is not None:
        return _FONT_CACHE
    mapping: dict[str, tuple[Path, str]] = {}
    for d in _font_search_dirs():
        try:
            for item in d.iterdir():
                if item.suffix.lower() == '.ttf':
                    key = item.name.lower()
                    if key not in mapping:
                        mapping[key] = (d, item.name)
        except OSError:
            pass
    _FONT_CACHE = mapping
    return mapping


def available_pdf_fonts() -> list[str]:
    """Return prioritized Thai-capable font names available on this system (cached)."""
    found = []
    fmap = _scan_font_files()
    for name, files in FONT_FILE_CANDIDATES.items():
        if files[0].lower() in fmap:
            found.append(name)
    for fallback in ('IBM Plex Sans Thai', 'TH Sarabun New', 'Segoe UI', 'sans-serif'):
        if fallback not in found:
            found.append(fallback)
    return found


def _build_font_css_and_archive(font_name: str):
    """Build @font-face CSS and fitz.Archive using cached font map (fast, zero repeated disk scan)."""
    if font_name in _ARCHIVE_CACHE:
        return _ARCHIVE_CACHE[font_name]
    files = FONT_FILE_CANDIDATES.get(font_name)
    if not files:
        return '', None
    fmap = _scan_font_files()
    variants = [
        (files[0], 'normal', 'normal'),
        (files[1], 'bold', 'normal'),
        (files[2], 'normal', 'italic'),
        (files[3], 'bold', 'italic'),
    ]
    used_dirs = []
    rules = []
    safe_family = re.sub(r'[^a-zA-Z0-9 _-]', '', font_name) or 'REOFont'
    for fname, weight, fstyle in variants:
        hit = fmap.get(fname.lower())
        if hit:
            d, actual = hit
            if str(d) not in used_dirs:
                used_dirs.append(str(d))
            rules.append(
                f"@font-face {{ font-family: '{safe_family}'; src: url('{actual}'); font-weight: {weight}; font-style: {fstyle}; }}"
            )
    if not rules:
        _ARCHIVE_CACHE[font_name] = ('', None)
        return '', None
    archive = fitz.Archive(used_dirs[0])
    for extra in used_dirs[1:]:
        archive.add(extra)
    res = ('\n'.join(rules) + '\n', archive)
    _ARCHIVE_CACHE[font_name] = res
    return res


def _valid_hex(value: str, fallback: str = '') -> str:
    if isinstance(value, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', value.strip()):
        return value.strip()
    return fallback


def normalize_style(style: dict | None, kind: str = 'text', hexcode: str | None = None, size: float | None = None) -> dict:
    base = dict(DEFAULT_NOTE_STYLE if kind == 'note' else DEFAULT_TEXT_STYLE)
    if isinstance(style, dict):
        if style.get('font'):
            base['font'] = str(style['font'])[:60]
        if style.get('size') is not None:
            try:
                base['size'] = max(6.0, min(144.0, float(style['size'])))
            except (TypeError, ValueError):
                pass
        for flag in ('bold', 'italic', 'underline'):
            if flag in style:
                base[flag] = bool(style[flag])
        if style.get('align') in ('left', 'center', 'right'):
            base['align'] = style['align']
        if 'color' in style:
            base['color'] = _valid_hex(style['color'], base['color'])
        if 'bg_color' in style:
            base['bg_color'] = _valid_hex(style['bg_color'], '') if style['bg_color'] else ''
        if 'border_color' in style:
            base['border_color'] = _valid_hex(style['border_color'], '') if style['border_color'] else ''
        if 'border_width' in style:
            try:
                base['border_width'] = max(0.0, min(8.0, float(style['border_width'])))
            except (TypeError, ValueError):
                pass
        if 'line_height' in style:
            try:
                base['line_height'] = max(1.0, min(2.5, float(style['line_height'])))
            except (TypeError, ValueError):
                pass
        if isinstance(style.get('rich_html'), str):
            base['rich_html'] = style['rich_html']
    if hexcode is not None and not (isinstance(style, dict) and 'color' in style):
        base['color'] = _valid_hex(hexcode, base['color'])
    if size is not None and not (isinstance(style, dict) and 'size' in style):
        try:
            base['size'] = max(6.0, min(144.0, float(size)))
        except (TypeError, ValueError):
            pass
    return base


_SAFE_TAG_RE = re.compile(
    r'<(/?)(b|i|u|br|span)(?:\s+style="color:\s*(#[0-9a-fA-F]{6});?")?\s*/?>',
    re.IGNORECASE,
)


def sanitize_rich_html(raw_html: str) -> str:
    """Allow only safe inline formatting tags (b, i, u, br, span color); escape all else."""
    if not raw_html:
        return ''
    out = []
    pos = 0
    for m in _SAFE_TAG_RE.finditer(raw_html):
        out.append(html.escape(raw_html[pos:m.start()]))
        slash, tag, col = m.group(1), m.group(2).lower(), m.group(3)
        if tag == 'br':
            out.append('<br/>')
        elif tag == 'span':
            if slash:
                out.append('</span>')
            elif col:
                out.append(f'<span style="color:{col}">')
        else:
            out.append(f'<{slash}{tag}>')
        pos = m.end()
    out.append(html.escape(raw_html[pos:]))
    return ''.join(out)

def open_pdf(path, password=''):
    d = fitz.open(str(path))
    if not d.is_pdf or not len(d):
        d.close(); raise ValueError('ไฟล์ PDF ไม่ถูกต้องหรือไม่มีหน้า')
    if d.needs_pass and not d.authenticate(password):
        d.close(); raise ValueError('PDF มีรหัสผ่าน หรือรหัสผ่านไม่ถูกต้อง')
    return d

def fresh(path):
    p=Path(path)
    if p.exists(): raise FileExistsError(f'ไฟล์มีอยู่แล้ว กรุณาเลือกชื่อใหม่: {p.name}')
    return p

def save(d, path, **kwargs):
    p=fresh(path); fd,tmp=tempfile.mkstemp(suffix='.pdf',dir=p.parent); os.close(fd)
    try:
        d.save(tmp, garbage=4, deflate=True, **kwargs)
        if p.exists(): raise FileExistsError(str(p))
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return p

def ranges(s,n):
    out=[]
    for part in s.split(','):
        m=re.fullmatch(r'\s*(\d+)\s*(?:-\s*(\d+)\s*)?',part)
        if not m: raise ValueError('รูปแบบหน้า เช่น 1-3,5,7-9')
        a,b=int(m[1]),int(m[2] or m[1]);
        if not 1<=a<=b<=n: raise ValueError(f'ช่วงหน้าต้องอยู่ระหว่าง 1 ถึง {n}')
        out.append(list(range(a-1,b)))
    return out

def merge(paths,out):
    with fitz.open() as d:
        for p in paths:
            with open_pdf(p) as s: d.insert_pdf(s)
        return save(d,out)

def split(path,s,folder):
    with open_pdf(path) as d:
        groups=ranges(s,len(d)) if s.strip() else [[i] for i in range(len(d))]
        outputs=[Path(folder)/f'{Path(path).stem}_part_{i+1:03}.pdf' for i in range(len(groups))]
        for p in outputs: fresh(p)
        for pages,p in zip(groups,outputs):
            with fitz.open() as t:
                for i in pages: t.insert_pdf(d,from_page=i,to_page=i)
                save(t,p)
    return outputs

def images_to_pdf(paths, out, page_size='A4', margin=24):
    margin = max(0, min(100, int(margin)))
    with fitz.open() as d:
        for p in paths:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im).convert('RGBA')
                bg = Image.new('RGB', im.size, 'white')
                bg.paste(im, mask=im.getchannel('A'))
                b = io.BytesIO()
                bg.save(b, format='PNG')
                w, h = bg.size
                if page_size == 'Fit':
                    pw, ph = w * 72 / 96 + margin * 2, h * 72 / 96 + margin * 2
                elif page_size == 'Letter':
                    pw, ph = (792, 612) if w > h else (612, 792)
                else:
                    pw, ph = (842, 595) if w > h else (595, 842)
                page = d.new_page(width=pw, height=ph)
                page.insert_image(page.rect + (margin, margin, -margin, -margin), stream=b.getvalue(), keep_proportion=True)
        return save(d, out)


def to_images(path, folder, dpi=150, fmt='png', indices=None):
    ext = 'jpg' if str(fmt).lower() in ('jpg', 'jpeg') else 'png'
    with open_pdf(path) as d:
        pages = list(range(len(d))) if indices is None else [i for i in indices if 0 <= i < len(d)]
        if not pages:
            raise ValueError('ไม่มีหน้าที่เลือก')
        files = [Path(folder) / f'{Path(path).stem}_{i+1:03}.{ext}' for i in pages]
        for p in files:
            fresh(p)
        for i, p in zip(pages, files):
            pix = d[i].get_pixmap(dpi=dpi, alpha=False)
            if ext == 'jpg':
                Image.frombytes('RGB', (pix.width, pix.height), pix.samples).save(str(p), format='JPEG', quality=92)
            else:
                pix.save(str(p))
    return files


def optimize(path, out):
    with open_pdf(path) as d:
        return save(d, out, use_objstms=1)


def protect(path, out, password, owner_password=None, permissions=None):
    if not password and not owner_password:
        raise ValueError('กรุณากำหนดรหัสผ่าน')
    user_pw = password or ''
    owner_pw = owner_password if owner_password is not None else (password or '')
    kwargs = dict(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw=owner_pw, user_pw=user_pw)
    if permissions is not None:
        kwargs['permissions'] = int(permissions)
    with open_pdf(path) as d:
        return save(d, out, **kwargs)


def unlock(path, out, password):
    with open_pdf(path, password) as d:
        return save(d, out, encryption=fitz.PDF_ENCRYPT_NONE)


def merge_specs(specs, out):
    """Merge list of (path, range_string_or_empty) tuples into a new PDF."""
    with fitz.open() as d:
        for path, rstr in specs:
            with open_pdf(path) as s:
                if rstr and str(rstr).strip():
                    pages = [i for grp in ranges(str(rstr), len(s)) for i in grp]
                    for i in pages:
                        d.insert_pdf(s, from_page=i, to_page=i)
                else:
                    d.insert_pdf(s)
        if not len(d):
            raise ValueError('ไม่มีหน้าเอกสารสำหรับรวม')
        return save(d, out)


def split_advanced(path, mode, value, folder, prefix=None):
    """Split PDF by 'ranges', 'every_n', or 'bookmarks' with optional custom prefix."""
    stem = (prefix or '').strip() or Path(path).stem
    stem = re.sub(r'[\\/:*?"<>|]', '_', stem)
    with open_pdf(path) as d:
        n = len(d)
        if mode == 'every_n':
            step = int(value)
            if step < 1:
                raise ValueError('จำนวนหน้าต่อไฟล์ต้องอย่างน้อย 1')
            groups = [list(range(i, min(i + step, n))) for i in range(0, n, step)]
        elif mode == 'bookmarks':
            toc = [row for row in d.get_toc() if row[0] == 1 and 1 <= row[2] <= n]
            if not toc:
                raise ValueError('ไม่พบสารบัญ (Bookmarks) ระดับหลักในเอกสารนี้')
            starts = sorted(set(row[2] - 1 for row in toc))
            if starts[0] > 0:
                starts.insert(0, 0)
            groups = [list(range(starts[k], starts[k + 1] if k + 1 < len(starts) else n)) for k in range(len(starts))]
        else:
            groups = ranges(str(value), n) if str(value or '').strip() else [[i] for i in range(n)]
        outputs = [Path(folder) / f'{stem}_part_{i+1:03}.pdf' for i in range(len(groups))]
        for p in outputs:
            fresh(p)
        for pages, p in zip(groups, outputs):
            with fitz.open() as t:
                for i in pages:
                    t.insert_pdf(d, from_page=i, to_page=i)
                save(t, p)
    return outputs


def remove_white_background(image_or_path, threshold=235):
    """Convert white/near-white paper background into transparent alpha for signatures."""
    im = Image.open(image_or_path) if not isinstance(image_or_path, Image.Image) else image_or_path
    im = im.convert('RGBA')
    raw = bytearray(im.tobytes())
    soft_band = max(1, 255 - threshold)
    for i in range(0, len(raw), 4):
        a = raw[i + 3]
        if a == 0:
            continue
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        lum = (r * 299 + g * 587 + b * 114) // 1000
        if lum >= threshold and max(r, g, b) - min(r, g, b) < 28:
            alpha = int(max(0, min(255, (255 - lum) * 255 / soft_band)))
            raw[i + 3] = min(a, alpha)
    return Image.frombytes('RGBA', im.size, bytes(raw))


def color(hexcode):
    return tuple(int(hexcode[i:i+2], 16) / 255 for i in (1, 3, 5))


def text_box(page, rect, text, hexcode='#111111', size=14, style=None):
    # MuPDF Story supports Unicode shaping, including Thai; do not use Helvetica for Thai.
    st = normalize_style(style, 'text', hexcode=hexcode, size=size)
    font_css, archive = _build_font_css_and_archive(st['font'])
    safe_family = re.sub(r'[^a-zA-Z0-9 _-]', '', st['font']) or 'sans-serif'
    family_css = f"'{safe_family}', sans-serif" if font_css else 'sans-serif'
    weight = 'bold' if st['bold'] else 'normal'
    fstyle = 'italic' if st['italic'] else 'normal'
    deco = 'underline' if st['underline'] else 'none'
    css = (
        f"{font_css}"
        f"body {{font-family: {family_css}; font-size:{st['size']}pt; font-weight:{weight}; "
        f"font-style:{fstyle}; text-decoration:{deco}; text-align:{st['align']}; "
        f"line-height:{st['line_height']}; color:{st['color']}; margin:0; padding:0;}}"
    )
    body_html = sanitize_rich_html(st['rich_html']) if st['rich_html'] else html.escape(text).replace('\n', '<br/>')
    kwargs = {'css': css, 'scale_low': 0}
    if archive is not None:
        kwargs['archive'] = archive
    result = page.insert_htmlbox(rect, body_html, **kwargs)
    if result[0] < 0:
        raise ValueError('กล่องข้อความเล็กเกินไป กรุณาขยายกรอบหรือลดขนาดตัวอักษร')

def markup_quads(page,rect):
    r=fitz.Rect(rect);r.normalize();qs=[]
    for block in page.get_text('dict',clip=r)['blocks']:
        for line in block.get('lines',[]):
            b=fitz.Rect(line['bbox']) & r
            if not b.is_empty: qs.append(fitz.Quad(b.tl,b.tr,b.bl,b.br))
    return qs or [fitz.Quad(r.tl,r.tr,r.bl,r.br)]

def smooth_points(points, iterations=1):
    """Chaikin corner-cutting for smoother freehand pen strokes."""
    pts = list(points or [])
    if len(pts) < 4:
        return pts
    for _ in range(iterations):
        out = [pts[0]]
        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            out.append(fitz.Point(0.75 * p0.x + 0.25 * p1.x, 0.75 * p0.y + 0.25 * p1.y))
            out.append(fitz.Point(0.25 * p0.x + 0.75 * p1.x, 0.25 * p0.y + 0.75 * p1.y))
        out.append(pts[-1])
        pts = out
    return pts


def annotate(page, tool, rect, hexcode='#FACC15', opacity=.45, width=2, text='', points=None,
             fill_color=None, dashed=False, freehand=False, overlay_text='', smooth=False):
    c = color(hexcode)
    r = fitz.Rect(rect)
    r.normalize()
    a = None
    if tool in ('highlight', 'underline', 'strike'):
        if tool == 'highlight' and freehand and points and len(points) >= 2:
            pts = smooth_points(points, 1) if smooth else points
            a = page.add_ink_annot([[tuple(p) for p in pts]])
            a.set_colors(stroke=c)
            a.set_opacity(opacity)
            a.set_border(width=max(8, width * 4))
            a.set_info(subject='REO:freehand_highlight')
            a.update()
            page.parent.reload_page(page)
            return
        qs = markup_quads(page, r)
        a = {'highlight': page.add_highlight_annot, 'underline': page.add_underline_annot, 'strike': page.add_strikeout_annot}[tool](qs)
    elif tool == 'pen':
        pts = smooth_points(points, 1) if smooth and points else points
        a = page.add_ink_annot([[tuple(p) for p in pts]])
    elif tool == 'note':
        a = page.add_text_annot(r.tl, text, icon='Note')
    elif tool == 'rect':
        a = page.add_rect_annot(r)
    elif tool == 'ellipse':
        a = page.add_circle_annot(r)
    elif tool == 'arrow':
        a = page.add_line_annot(points[0], points[-1])
        a.set_line_ends(fitz.PDF_ANNOT_LE_NONE, fitz.PDF_ANNOT_LE_OPEN_ARROW)
    elif tool == 'text':
        text_box(page, r, text, hexcode, max(10, width * 4))
        return
    elif tool == 'redact':
        fill_rgb = color(fill_color) if _valid_hex(fill_color or '') else (0, 0, 0)
        page.add_redact_annot(r, text=overlay_text or '', fill=fill_rgb, text_color=(1, 1, 1) if sum(fill_rgb) < 1.5 else (0, 0, 0))
        page.apply_redactions()
        return
    else:
        raise ValueError('Unknown annotation')
    colors_kw = {'stroke': c}
    if tool in ('rect', 'ellipse') and _valid_hex(fill_color or ''):
        colors_kw['fill'] = color(fill_color)
    a.set_colors(**colors_kw)
    a.set_opacity(opacity if (tool == 'highlight' or (tool in ('rect', 'ellipse') and 'fill' in colors_kw)) else 1)
    if tool in ('pen', 'rect', 'ellipse', 'arrow'):
        a.set_border(width=width, dashes=[5, 3] if dashed else None)
    a.update()
    page.parent.reload_page(page)


def add_redaction_mark(page, rect, fill_hex='#000000', overlay_text=''):
    """Stage a redaction mark on the page without applying yet (2-step redact workflow)."""
    r = fitz.Rect(rect)
    r.normalize()
    fill_rgb = color(_valid_hex(fill_hex, '#000000'))
    txt_rgb = (1, 1, 1) if sum(fill_rgb) < 1.5 else (0, 0, 0)
    a = page.add_redact_annot(r, text=overlay_text or '', fill=fill_rgb, text_color=txt_rgb)
    a.set_colors(stroke=(0.94, 0.27, 0.27), fill=fill_rgb)
    a.set_info(subject='REO:redact_mark')
    a.update()
    xref = a.xref
    page.parent.reload_page(page)
    return xref


def pending_redactions_count(doc) -> int:
    total = 0
    for pg in doc:
        for a in pg.annots() or ():
            if a.type[1] == 'Redact':
                total += 1
    return total


def apply_all_redactions(doc) -> int:
    """Apply all staged Redact annotations permanently across every page."""
    count = 0
    for pg in doc:
        marks = [a for a in pg.annots() or () if a.type[1] == 'Redact']
        if marks:
            count += len(marks)
            pg.apply_redactions()
    return count

def ocr_exe():
    p=ROOT/'vendor'/'tesseract'/'tesseract.exe'
    return str(p) if p.exists() else shutil.which('tesseract')

def ocr(path,out=None,lang='tha+eng',dpi=300):
    exe=ocr_exe()
    if not exe: raise RuntimeError('ไม่พบ Tesseract OCR กรุณา Build แบบ Full')
    data=ROOT/'vendor'/'tesseract'/'tessdata'; texts=[]
    with tempfile.TemporaryDirectory() as tmp, open_pdf(path) as d, fitz.open() as result:
        for i,page in enumerate(d):
            png=Path(tmp)/'page.png'; base=Path(tmp)/'ocr'; page.get_pixmap(dpi=dpi,alpha=False).save(str(png))
            cmd=[exe,str(png),str(base),'-l',lang,'--dpi',str(dpi)]
            if data.exists(): cmd += ['--tessdata-dir',str(data)]
            cmd += ['pdf','txt']
            proc=subprocess.run(cmd,capture_output=True,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if proc.returncode: raise RuntimeError(proc.stderr.decode('utf-8','replace'))
            texts.append(base.with_suffix('.txt').read_text(encoding='utf-8'))
            if out:
                with fitz.open(base.with_suffix('.pdf')) as x: result.insert_pdf(x)
        if out: save(result,out)
    return '\n\n'.join(texts)

# V0.2: validate edited PDFs against the live document, including annotation appearances.
import hashlib

def fingerprint(doc):
    # Flush MuPDF's decoded-image cache so prior tiny thumbnail renders never serve subsampled JPEGs.
    try:
        fitz.TOOLS.store_shrink(100)
    except Exception:
        pass
    result=[]
    for page in doc:
        scale=min(.65,700/max(page.rect.width,page.rect.height))
        pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False,annots=True)
        result.append((tuple(page.rect),page.rotation,pix.width,pix.height,hashlib.sha256(pix.samples).hexdigest()))
    return result

def save_verified(doc,path):
    target=fresh(path); expected=fingerprint(doc)
    fd,tmp=tempfile.mkstemp(suffix='.pdf',dir=target.parent);os.close(fd)
    try:
        # Avoid aggressive object merging; preserve original page and annotation streams.
        snapshot=doc.tobytes(garbage=0,deflate=False,encryption=fitz.PDF_ENCRYPT_NONE)
        with fitz.open(stream=snapshot,filetype='pdf') as copied:
            copied.save(tmp,garbage=0,deflate=True,encryption=fitz.PDF_ENCRYPT_NONE)
        with fitz.open(tmp) as check:
            if fingerprint(check)!=expected: raise RuntimeError('Saved PDF differs from preview. Original and edits are retained; no output published.')
        fresh(target);os.replace(tmp,target);return target
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def overlay(page, rect, text='', kind='text', hexcode='#202020', size=15, image_path=None, style=None):
    """Create a movable PDF stamp with custom vector/rich-text/image appearance and Unicode metadata."""
    d = page.parent
    index = page.number
    r = fitz.Rect(rect)
    r.normalize()
    if r.width < 12 or r.height < 12:
        raise ValueError('Please draw a larger box')
    st = normalize_style(style, kind, hexcode=hexcode, size=size)
    with fitz.open() as src:
        rot = page.rotation
        w, h = (r.height, r.width) if rot in (90, 270) else (r.width, r.height)
        op = src.new_page(width=w, height=h)
        if not image_path:
            bg_rgb = color(st['bg_color']) if st['bg_color'] else None
            bd_rgb = color(st['border_color']) if (st['border_color'] and st['border_width'] > 0) else None
            if bg_rgb is not None or bd_rgb is not None:
                op.draw_rect(op.rect, fill=bg_rgb, color=bd_rgb, width=st['border_width'] if bd_rgb else 0)
        if image_path:
            op.insert_image(op.rect, filename=str(image_path), keep_proportion=True)
        else:
            pad = 5 if (st['bg_color'] or st['border_width'] > 0) else 2
            text_box(op, op.rect + (pad, pad, -pad, -pad), text, st['color'], st['size'], style=st)
        scratch = d.new_page(width=r.width, height=r.height)
        form = scratch.show_pdf_page(scratch.rect, src, 0, rotate=rot)
        xobjs = scratch.get_xobjects()
        wrapper = next((x[0] for x in xobjs if x[2] == 0), form)
        d.delete_page(-1)
        p = d[index]
        x = d.get_new_xref()
        pdfrect = r * ~p.transformation_matrix
        bounds = ' '.join(str(v) for v in pdfrect)
        d.update_object(
            x,
            f'<< /Type /Annot /Subtype /Stamp /Name /REO /NM (reo-{uuid.uuid4().hex}) /Rect [{bounds}] '
            f'/P {p.xref} 0 R /F 4 /AP << /N {wrapper} 0 R >> '
            f'/Contents {fitz.get_pdf_str(text or "Signature / image")} '
            f'/Subj {fitz.get_pdf_str("REO:" + kind)} /T (PDF REO Studio) >>',
        )
        typ, arr = d.xref_get_key(p.xref, 'Annots')
        if typ == 'xref':
            ax = int(arr.split()[0])
            arr = d.xref_object(ax)
            d.update_object(ax, arr.strip()[:-1] + f' {x} 0 R ]')
        elif typ == 'array':
            d.xref_set_key(p.xref, 'Annots', arr.strip()[:-1] + f' {x} 0 R ]')
        else:
            d.xref_set_key(p.xref, 'Annots', f'[{x} 0 R]')
        d.xref_set_key(x, 'REOColor', fitz.get_pdf_str(st['color']))
        d.xref_set_key(x, 'REOSize', str(float(st['size'])))
        d.xref_set_key(x, 'REOStyle', fitz.get_pdf_str(json.dumps(st, ensure_ascii=False)))
        d.reload_page(p)
        return x


def get_annotation_style(page, xref) -> dict:
    """Read persisted REOStyle JSON (or infer style from legacy REOColor/REOSize/annot)."""
    d = page.parent
    a = page.load_annot(xref)
    subj = a.info.get('subject', '')
    kind = 'note' if subj == 'REO:note' else 'text'
    typ, raw = d.xref_get_key(xref, 'REOStyle')
    if typ == 'string' and raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return normalize_style(parsed, kind)
        except (ValueError, TypeError):
            pass
    t_col, hexcode = d.xref_get_key(xref, 'REOColor')
    t_sz, size_val = d.xref_get_key(xref, 'REOSize')
    col = hexcode if (t_col == 'string' and _valid_hex(hexcode)) else None
    sz = float(size_val) if t_sz in ('int', 'real') else None
    if col is None and subj not in ('REO:note', 'REO:text'):
        stroke = (a.colors or {}).get('stroke')
        if stroke and len(stroke) == 3:
            col = '#{:02x}{:02x}{:02x}'.format(*(max(0, min(255, round(v * 255))) for v in stroke))
    return normalize_style(None, kind, hexcode=col, size=sz)

def move_overlay(page,xref,dx,dy):
    a=page.load_annot(xref)
    if not a.info.get('subject','').startswith('REO:'):raise ValueError('Only REO notes, text and images can be moved')
    r=(a.rect+(dx,dy,dx,dy))*~page.transformation_matrix
    d=page.parent;d.xref_set_key(xref,'Rect','['+' '.join(str(v) for v in r)+']');d.reload_page(page)

# Annotation editing. Preserve the existing appearance stream when moving; translate
# geometry arrays too so PDF viewers and future edits agree with the visible position.
MOVABLE_ANNOTATIONS = {'Text','FreeText','Line','Square','Circle','Polygon','PolyLine',
                       'Highlight','Underline','Squiggly','StrikeOut','Stamp','Ink','Caret'}

def movable_annotation(a):
    return a.type[1] in MOVABLE_ANNOTATIONS

def resizable_annotation(a):
    return a.info.get('subject', '') in ('REO:note', 'REO:text', 'REO:image') or a.type[1] in ('Square', 'Circle', 'Redact')

def editable_annotation(a):
    return a.info.get('subject','') in ('REO:note','REO:text') or a.type[1]=='Text'

def _pdf_rect(page,rect):
    r=fitz.Rect(rect)*~page.transformation_matrix
    return '['+' '.join(f'{v:.8f}' for v in r)+']'

def move_annotation(page,xref,dx,dy):
    a=page.load_annot(xref)
    if not movable_annotation(a):raise ValueError('Annotation type cannot be moved safely')
    d=page.parent; r=a.rect+(dx,dy,dx,dy)
    inverse=~page.transformation_matrix
    origin=fitz.Point(0,0)*inverse; end=fitz.Point(dx,dy)*inverse
    delta=end-origin
    # Numeric-only arrays, including nested InkList arrays. Do not alter unsupported
    # indirect objects or other PDF syntax.
    for key in ('QuadPoints','InkList','L','Vertices','CL'):
        typ,val=d.xref_get_key(xref,key)
        if typ=='null':continue
        if typ!='array':raise ValueError('Unsupported annotation geometry: '+key)
        nums=r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
        if re.sub(nums,'',val).strip('[] \r\n\t'):raise ValueError('Invalid annotation geometry')
        count=[0]
        def translate(m):
            axis=count[0]%2;count[0]+=1
            return f'{float(m.group())+(delta.x if axis==0 else delta.y):.8f}'
        out=re.sub(nums,translate,val)
        if count[0]%2:raise ValueError('Invalid annotation geometry')
        d.xref_set_key(xref,key,out)
    d.xref_set_key(xref,'Rect',_pdf_rect(page,r))
    # Attached comment popups should follow the parent annotation.
    typ,popup=d.xref_get_key(xref,'Popup')
    if typ=='xref':
        px=int(popup.split()[0]);rt,rv=d.xref_get_key(px,'Rect')
        if rt=='array':
            values=[float(n) for n in re.findall(r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)',rv)]
            if len(values)==4:d.xref_set_key(px,'Rect','['+' '.join(str(v+(delta.x if i%2==0 else delta.y)) for i,v in enumerate(values))+']')
    d.reload_page(page)
    return xref

def revise_annotation(page, xref, rect=None, text=None, style=None):
    """Update note/text appearance (including rich style), resize shapes/images, or update vector props."""
    a = page.load_annot(xref)
    d = page.parent
    i = page.number
    kind = a.info.get('subject', '')
    r = fitz.Rect(rect if rect is not None else a.rect)
    r.normalize()
    if kind == 'REO:image' and rect is not None and text is None:
        d.xref_set_key(xref, 'Rect', _pdf_rect(page, r))
        d.reload_page(page)
        return xref
    if kind not in ('REO:note', 'REO:text'):
        if a.type[1] == 'Text' and text is not None and rect is None and style is None:
            a.set_info(content=text)
            d.reload_page(page)
            return xref
        changed = False
        if rect is not None and a.type[1] in ('Square', 'Circle', 'Redact'):
            a.set_rect(r)
            changed = True
        if isinstance(style, dict):
            colors_kw = {}
            if _valid_hex(style.get('color', '')):
                colors_kw['stroke'] = color(style['color'])
            if 'bg_color' in style and a.type[1] in ('Square', 'Circle'):
                colors_kw['fill'] = color(style['bg_color']) if _valid_hex(style['bg_color']) else None
            if colors_kw:
                a.set_colors(**colors_kw)
                changed = True
            if 'opacity' in style:
                a.set_opacity(max(0.05, min(1.0, float(style['opacity']))))
                changed = True
            if 'width' in style and a.type[1] in ('Square', 'Circle', 'Line', 'Ink'):
                a.set_border(width=max(1.0, min(20.0, float(style['width']))))
                changed = True
        if changed:
            a.update()
            d.reload_page(page)
            return xref
        raise ValueError('Only REO note/text boxes support editing and resizing')
    content = a.info.get('content', '') if text is None else text
    if not content.strip():
        raise ValueError('กรุณากรอกข้อความ / Enter text')
    existing_style = get_annotation_style(page, xref)
    if text is not None and (not isinstance(style, dict) or 'rich_html' not in style):
        existing_style['rich_html'] = ''
    merged_style = normalize_style({**existing_style, **(style or {})}, kind.split(':', 1)[1])
    new = overlay(page, r, content, kind.split(':', 1)[1], merged_style['color'], merged_style['size'], style=merged_style)
    p = d[i]
    typ, appearance = d.xref_get_key(new, 'AP')
    if typ != 'dict':
        raise RuntimeError('Cannot create note appearance')
    d.xref_set_key(xref, 'AP', appearance)
    d.xref_set_key(xref, 'Rect', _pdf_rect(p, r))
    d.xref_set_key(xref, 'Contents', fitz.get_pdf_str(content))
    d.xref_set_key(xref, 'REOColor', fitz.get_pdf_str(merged_style['color']))
    d.xref_set_key(xref, 'REOSize', str(float(merged_style['size'])))
    d.xref_set_key(xref, 'REOStyle', fitz.get_pdf_str(json.dumps(merged_style, ensure_ascii=False)))
    p.delete_annot(p.load_annot(new))
    d.reload_page(p)
    return xref


def duplicate_annotation(page, xref, dx=18, dy=18):
    """Duplicate a REO note/text/shape annotation slightly offset on the same page."""
    a = page.load_annot(xref)
    subj = a.info.get('subject', '')
    r = fitz.Rect(a.rect) + (dx, dy, dx, dy)
    bounds = page.rect * page.derotation_matrix
    if r.x1 > bounds.x1:
        r = r + (bounds.x1 - r.x1, 0, bounds.x1 - r.x1, 0)
    if r.y1 > bounds.y1:
        r = r + (0, bounds.y1 - r.y1, 0, bounds.y1 - r.y1)
    if subj in ('REO:note', 'REO:text'):
        st = get_annotation_style(page, xref)
        return overlay(page, r, a.info.get('content', ''), subj.split(':', 1)[1], st['color'], st['size'], style=st)
    if a.type[1] in ('Square', 'Circle'):
        d = page.parent
        pno = page.number
        colors = a.colors or {}
        stroke = colors.get('stroke') or (0.48, 0.23, 0.93)
        hex_stroke = '#{:02x}{:02x}{:02x}'.format(*(max(0, min(255, round(v * 255))) for v in stroke))
        fill = colors.get('fill')
        hex_fill = '#{:02x}{:02x}{:02x}'.format(*(max(0, min(255, round(v * 255))) for v in fill)) if fill else None
        width = (a.border or {}).get('width', 2) or 2
        op_val = a.opacity if a.opacity is not None else 1.0
        kind_t = 'rect' if a.type[1] == 'Square' else 'ellipse'
        del a
        annotate(page, kind_t, r, hex_stroke, op_val, width, fill_color=hex_fill)
        return list(d[pno].annots())[-1].xref
    raise ValueError('ยังไม่รองรับการทำสำเนาวัตถุประเภทนี้')


def add_stamp(doc, indices, text, mode='watermark', hexcode='#B91C1C', size=36, opacity=0.35,
              position='center', border=True, add_date=False, thai_digits=True, font='IBM Plex Sans Thai'):
    """Apply diagonal watermark or official boxed stamp across selected page indices."""
    label = (text or '').strip()
    if not label:
        raise ValueError('กรุณากรอกข้อความตราประทับ')
    if add_date:
        label = f'{label}\nวันที่ {thai_date_string(thai_digits=thai_digits)}'
    col_hex = _valid_hex(hexcode, '#B91C1C')
    op = max(0.08, min(1.0, float(opacity)))
    sz = max(10.0, min(120.0, float(size)))
    for i in indices:
        if not 0 <= i < len(doc):
            continue
        p = doc[i]
        w, h = p.rect.width, p.rect.height
        if mode == 'watermark':
            # Render semi-transparent diagonal watermark via temporary vector PDF stamp.
            box_w = max(240, min(w * 0.85, len(label.splitlines()[0]) * sz * 0.72 + 80))
            box_h = max(80, sz * (1.8 * len(label.splitlines()) + 0.8))
            with fitz.open() as src:
                sp = src.new_page(width=box_w, height=box_h)
                st = normalize_style({'font': font, 'size': sz, 'bold': True, 'align': 'center', 'color': col_hex}, 'text')
                text_box(sp, sp.rect + (6, 6, -6, -6), label, col_hex, sz, style=st)
                pix = sp.get_pixmap(dpi=180, alpha=True)
            im = Image.frombytes('RGBA', (pix.width, pix.height), pix.samples)
            alpha = im.getchannel('A').point(lambda v: int(v * op))
            im.putalpha(alpha)
            im = im.rotate(40, expand=True, resample=Image.Resampling.BICUBIC)
            buf = io.BytesIO()
            im.save(buf, format='PNG')
            iw, ih = im.width * 72 / 180, im.height * 72 / 180
            cx, cy = w / 2, h / 2
            rect = fitz.Rect(cx - iw / 2, cy - ih / 2, cx + iw / 2, cy + ih / 2) * p.derotation_matrix
            with tempfile.TemporaryDirectory() as td:
                wm_path = Path(td) / 'wm.png'
                im.save(wm_path, format='PNG')
                overlay(p, rect, text=label, kind='image', image_path=wm_path)
        else:
            lines = label.splitlines()
            box_w = max(160, min(w - 48, max(len(ln) for ln in lines) * sz * 0.58 + 34))
            box_h = max(46, len(lines) * sz * 1.6 + 20)
            pad = 24
            pos_map = {
                'top-left': (pad, pad),
                'top-center': ((w - box_w) / 2, pad),
                'top-right': (w - box_w - pad, pad),
                'center': ((w - box_w) / 2, (h - box_h) / 2),
                'bottom-left': (pad, h - box_h - pad),
                'bottom-center': ((w - box_w) / 2, h - box_h - pad),
                'bottom-right': (w - box_w - pad, h - box_h - pad),
            }
            x0, y0 = pos_map.get(position, pos_map['top-right'])
            rect = fitz.Rect(x0, y0, x0 + box_w, y0 + box_h) * p.derotation_matrix
            st = {
                'font': font, 'size': sz, 'bold': True, 'align': 'center',
                'color': col_hex, 'bg_color': '',
                'border_color': col_hex if border else '', 'border_width': 2.0 if border else 0.0,
            }
            overlay(p, rect, label, 'text', col_hex, sz, style=st)


def add_page_numbers(doc, fmt='{n}', position='bottom-right', thai_digits=False,
                     start_page=1, start_num=1, size=12, hexcode='#475569', font='IBM Plex Sans Thai'):
    """Add formatted Thai or Arabic page numbers with skip-cover support."""
    total = len(doc)
    sp = max(1, min(total, int(start_page)))
    sn = int(start_num)
    sz = max(8.0, min(36.0, float(size)))
    col_hex = _valid_hex(hexcode, '#475569')
    for idx in range(sp - 1, total):
        p = doc[idx]
        w, h = p.rect.width, p.rect.height
        num_val = sn + (idx - (sp - 1))
        total_val = sn + (total - sp)
        n_str = to_thai_numerals(num_val) if thai_digits else str(num_val)
        t_str = to_thai_numerals(total_val) if thai_digits else str(total_val)
        text = fmt.replace('{n}', n_str).replace('{total}', t_str)
        bw, bh = 160, max(26, sz * 1.8)
        align = 'center' if 'center' in position else ('right' if 'right' in position else 'left')
        x0 = 20 if 'left' in position else ((w - bw) / 2 if 'center' in position else w - bw - 20)
        y0 = 16 if 'top' in position else h - bh - 16
        rect = fitz.Rect(x0, y0, x0 + bw, y0 + bh) * p.derotation_matrix
        st = {'font': font, 'size': sz, 'align': align, 'color': col_hex}
        text_box(p, rect, text, col_hex, sz, style=st)

def ocr_snapshot(data,indices,dpi=300,lang='tha+eng',out=None):
    """OCR chosen pages of current edited snapshot, not a separately selected source."""
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'selection.pdf'
        with fitz.open(stream=data,filetype='pdf') as src,fitz.open() as selected:
            for i in indices:selected.insert_pdf(src,from_page=i,to_page=i)
            selected.save(path)
        return ocr(path,out,lang,dpi)

def compress_to_target(path,out,target_bytes):
    """Try progressively stronger image compression on independent copies; never promise a target."""
    fresh(out)
    if target_bytes<=0:raise ValueError('Invalid target size')
    with tempfile.TemporaryDirectory() as tmp:
        best=None
        for n,(dpi,quality) in enumerate([(0,0),(180,82),(150,72),(120,62),(96,48),(72,35)]):
            candidate=Path(tmp)/f'candidate{n}.pdf'
            with open_pdf(path) as d:
                if dpi:d.rewrite_images(dpi_threshold=dpi+20,dpi_target=dpi,quality=quality,lossy=True,lossless=True,bitonal=False)
                d.save(candidate,garbage=3,deflate=True,use_objstms=1)
            if best is None or candidate.stat().st_size<best.stat().st_size:best=candidate
            if best.stat().st_size<=target_bytes:break
        with open_pdf(best) as check,open_pdf(path) as original:
            if len(check)!=len(original):raise RuntimeError('Page count mismatch')
        with open_pdf(best) as check:save_verified(check,out)
    size=Path(out).stat().st_size
    return size,size<=target_bytes

def compare_text(path1,path2):
    import difflib
    with open_pdf(path1) as a,open_pdf(path2) as b:
        aa=[f'[Page {i+1}]\n'+p.get_text(sort=True) for i,p in enumerate(a)];bb=[f'[Page {i+1}]\n'+p.get_text(sort=True) for i,p in enumerate(b)]
    if not ''.join(x.split(']\n',1)[-1] for x in aa+bb).strip():raise ValueError('No searchable text. OCR both documents first.')
    return '\n'.join(difflib.unified_diff('\n'.join(aa).splitlines(),'\n'.join(bb).splitlines(),fromfile=Path(path1).name,tofile=Path(path2).name,lineterm='')) or 'No difference in extracted text (layout and images not compared).'

def office_to_pdf(path,out):
    fresh(out);exe=shutil.which('soffice') or shutil.which('libreoffice')
    if not exe and sys.platform=='win32':
        p=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'LibreOffice/program/soffice.exe';exe=str(p) if p.exists() else None
    if not exe:raise RuntimeError('LibreOffice not found. Install LibreOffice to enable Office to PDF conversion.')
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);profile=(root/'profile').as_uri();proc=subprocess.run([exe,'-env:UserInstallation='+profile,'--headless','--convert-to','pdf','--outdir',tmp,str(Path(path).resolve())],capture_output=True,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));res=root/(Path(path).stem+'.pdf')
        if proc.returncode or not res.exists():raise RuntimeError('Office conversion failed: '+proc.stderr.decode('utf-8','replace'))
        with open_pdf(res) as d:return save_verified(d,out)


def delete_annotation(doc, page_index, page_xref, annot_xref):
    """Resolve a fresh page and exact annotation; never guess from position or list index."""
    if not 0 <= page_index < len(doc) or doc.page_xref(page_index) != page_xref:
        raise ValueError('หน้าที่เลือกเปลี่ยนไป กรุณาเลือกคำอธิบายใหม่')
    page=doc[page_index]
    if not any(x[0]==annot_xref for x in page.annot_xrefs()):
        raise ValueError('ไม่พบคำอธิบายที่เลือกในหน้านี้ กรุณาเลือกใหม่')
    annot=next((a for a in page.annots() or () if a.xref==annot_xref),None)
    if annot is None:
        raise ValueError('ไม่สามารถโหลดคำอธิบายที่เลือก กรุณาเลือกใหม่')
    page.delete_annot(annot)
    if any(x[0]==annot_xref for x in page.annot_xrefs()):
        raise RuntimeError('ลบคำอธิบายไม่สำเร็จ งานเดิมยังคงอยู่')
