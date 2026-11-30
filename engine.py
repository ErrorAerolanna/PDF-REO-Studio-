"""Local PDF operations. All output paths are new files; original is never overwritten."""
import os, sys, re, html, tempfile, subprocess, shutil, uuid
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

def markup_quads(page,rect):
    r=fitz.Rect(rect);r.normalize();qs=[]
    for block in page.get_text('dict',clip=r)['blocks']:
        for line in block.get('lines',[]):
            b=fitz.Rect(line['bbox']) & r
            if not b.is_empty: qs.append(fitz.Quad(b.tl,b.tr,b.bl,b.br))
    return qs or [fitz.Quad(r.tl,r.tr,r.bl,r.br)]

def annotate(page,tool,rect,hexcode='#FACC15',opacity=.45,width=2,text='',points=None):
    c=color(hexcode); r=fitz.Rect(rect); r.normalize(); a=None
    if tool in ('highlight','underline','strike'):
        # area selection: use actual text line fragments when possible, otherwise rectangle for scans
        qs=markup_quads(page,r)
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
    page.parent.reload_page(page)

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

def overlay(page,rect,text='',kind='text',hexcode='#202020',size=15,image_path=None):
    """Create a movable PDF stamp with a custom vector/image appearance and Unicode note metadata."""
    d=page.parent; index=page.number; r=fitz.Rect(rect);r.normalize()
    if r.width<12 or r.height<12:raise ValueError('Please draw a larger box')
    with fitz.open() as src:
        rot=page.rotation; w,h=(r.height,r.width) if rot in (90,270) else (r.width,r.height)
        op=src.new_page(width=w,height=h)
        if kind=='note':
            op.draw_rect(op.rect,fill=(1,.96,.70),color=(.72,.58,.17),width=1)
        if image_path:op.insert_image(op.rect,filename=str(image_path),keep_proportion=True)
        else:text_box(op,op.rect+(5,5,-5,-5),text,hexcode,size)
        scratch=d.new_page(width=r.width,height=r.height)
        form=scratch.show_pdf_page(scratch.rect,src,0,rotate=rot)
        xobjs=scratch.get_xobjects(); wrapper=next((x[0] for x in xobjs if x[2]==0),form)
        d.delete_page(-1); p=d[index]
        # Raw annotation object: never schedule a default APPROVED stamp appearance regeneration.
        x=d.get_new_xref();pdfrect=r * ~p.transformation_matrix
        bounds=' '.join(str(v) for v in pdfrect)
        d.update_object(x,f'<< /Type /Annot /Subtype /Stamp /Name /REO /NM (reo-{uuid.uuid4().hex}) /Rect [{bounds}] /P {p.xref} 0 R /F 4 /AP << /N {wrapper} 0 R >> /Contents {fitz.get_pdf_str(text or "Signature / image")} /Subj {fitz.get_pdf_str("REO:"+kind)} /T (PDF REO Studio) >>')
        typ,arr=d.xref_get_key(p.xref,'Annots')
        if typ=='xref':
            ax=int(arr.split()[0]);arr=d.xref_object(ax);d.update_object(ax,arr.strip()[:-1]+f' {x} 0 R ]')
        elif typ=='array':d.xref_set_key(p.xref,'Annots',arr.strip()[:-1]+f' {x} 0 R ]')
        else:d.xref_set_key(p.xref,'Annots',f'[{x} 0 R]')
        d.xref_set_key(x,"REOColor",fitz.get_pdf_str(hexcode))
        d.xref_set_key(x,"REOSize",str(float(size)))
        d.reload_page(p)
        return x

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
    return a.info.get('subject','') in ('REO:note','REO:text','REO:image')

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

def revise_annotation(page,xref,rect=None,text=None):
    """Update note/text appearance, preserving its annotation identity. Resize image AP only."""
    a=page.load_annot(xref);d=page.parent;i=page.number
    kind=a.info.get('subject','');r=fitz.Rect(rect if rect is not None else a.rect);r.normalize()
    if kind=='REO:image' and rect is not None and text is None:
        d.xref_set_key(xref,'Rect',_pdf_rect(page,r));d.reload_page(page);return xref
    if kind not in ('REO:note','REO:text'):
        if a.type[1]=='Text' and text is not None and rect is None:
            a.set_info(content=text);d.reload_page(page);return xref
        raise ValueError('Only REO note/text boxes support editing and resizing')
    content=a.info.get('content','') if text is None else text
    if not content.strip():raise ValueError('กรุณากรอกข้อความ / Enter text')
    typ,hexcode=d.xref_get_key(xref,'REOColor')
    if typ!='string' or not re.fullmatch(r'#[0-9a-fA-F]{6}',hexcode):hexcode='#27213A'
    typ,value=d.xref_get_key(xref,'REOSize');size=float(value) if typ in ('int','real') else 14.
    new=overlay(page,r,content,kind.split(':',1)[1],hexcode,size)
    p=d[i];typ,appearance=d.xref_get_key(new,'AP')
    if typ!='dict':raise RuntimeError('Cannot create note appearance')
    # New appearance belongs to the same document; retain it via the old xref.
    d.xref_set_key(xref,'AP',appearance)
    d.xref_set_key(xref,'Rect',_pdf_rect(p,r))
    d.xref_set_key(xref,'Contents',fitz.get_pdf_str(content))
    d.xref_set_key(xref,'REOColor',fitz.get_pdf_str(hexcode));d.xref_set_key(xref,'REOSize',str(size))
    p.delete_annot(p.load_annot(new));d.reload_page(p)
    return xref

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
