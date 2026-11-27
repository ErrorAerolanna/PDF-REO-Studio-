"""Local PDF operations. All output paths are new files; original is never overwritten."""
import os, sys, re, html, tempfile, subprocess, shutil
from pathlib import Path
from contextlib import contextmanager
import fitz
from PIL import Image, ImageOps
ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))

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

def images_to_pdf(paths,out):
    with fitz.open() as d:
        for p in paths:
            with Image.open(p) as im:
                im=ImageOps.exif_transpose(im).convert('RGBA'); bg=Image.new('RGB',im.size,'white'); bg.paste(im,mask=im.getchannel('A'))
                import io
                b=io.BytesIO(); bg.save(b,format='PNG'); w,h=bg.size
                pw,ph=(842,595) if w>h else (595,842)
                page=d.new_page(width=pw,height=ph); page.insert_image(page.rect+ (24,24,-24,-24),stream=b.getvalue())
        return save(d,out)

def to_images(path,folder,dpi=150):
    with open_pdf(path) as d:
        files=[Path(folder)/f'{Path(path).stem}_{i+1:03}.png' for i in range(len(d))]
        for p in files: fresh(p)
        for page,p in zip(d,files): page.get_pixmap(dpi=dpi).save(str(p))
    return files

def optimize(path,out):
    with open_pdf(path) as d: return save(d,out, use_objstms=1)

def protect(path,out,password):
    if not password: raise ValueError('กรุณากำหนดรหัสผ่าน')
    with open_pdf(path) as d: return save(d,out,encryption=fitz.PDF_ENCRYPT_AES_256,owner_pw=password,user_pw=password)

def unlock(path,out,password):
    with open_pdf(path,password) as d: return save(d,out,encryption=fitz.PDF_ENCRYPT_NONE)

def color(hexcode): return tuple(int(hexcode[i:i+2],16)/255 for i in (1,3,5))

def text_box(page,rect,text,hexcode='#111111',size=14):
    # MuPDF Story supports Unicode shaping, including Thai; do not use Helvetica for Thai.
    css=f'body {{font-family: sans-serif; font-size:{size}pt; color:{hexcode}; margin:0;}}'
    result=page.insert_htmlbox(rect,html.escape(text).replace('\n','<br>'),css=css,scale_low=0)
    if result[0]<0: raise ValueError('กล่องข้อความเล็กเกินไป')

def annotate(page,tool,rect,hexcode='#FACC15',opacity=.45,width=2,text='',points=None):
    c=color(hexcode); r=fitz.Rect(rect); r.normalize(); a=None
    if tool in ('highlight','underline','strike'):
        # area selection: use actual text line fragments when possible, otherwise rectangle for scans
        qs=[]
        for block in page.get_text('dict',clip=r)['blocks']:
            for line in block.get('lines',[]):
                b=fitz.Rect(line['bbox']) & r
                if not b.is_empty: qs.append(fitz.Quad(b.tl,b.tr,b.bl,b.br))
        if not qs: qs=[fitz.Quad(r.tl,r.tr,r.bl,r.br)]
        a={'highlight':page.add_highlight_annot,'underline':page.add_underline_annot,'strike':page.add_strikeout_annot}[tool](qs)
    elif tool=='pen': a=page.add_ink_annot([[tuple(p) for p in points]])
    elif tool=='note': a=page.add_text_annot(r.tl,text,icon='Note')
    elif tool=='rect': a=page.add_rect_annot(r)
    elif tool=='ellipse': a=page.add_circle_annot(r)
    elif tool=='arrow':
        a=page.add_line_annot(points[0],points[-1]); a.set_line_ends(fitz.PDF_ANNOT_LE_NONE,fitz.PDF_ANNOT_LE_OPEN_ARROW)
    elif tool=='text': text_box(page,r,text,hexcode, max(10,width*4)); return
    elif tool=='redact':
        page.add_redact_annot(r,fill=(0,0,0)); page.apply_redactions(); return
    else: raise ValueError('Unknown annotation')
    a.set_colors(stroke=c); a.set_opacity(opacity if tool=='highlight' else 1)
    if tool in ('pen','rect','ellipse','arrow'): a.set_border(width=width)
    a.update()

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
