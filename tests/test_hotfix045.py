import io,json,fitz,pytest
import engine as e
import studio_upgrade as u

@pytest.mark.parametrize('rotation',[0,90,180,270])
def test_delete_draft_preserves_other_marks_and_text(tmp_path,rotation):
    with fitz.open() as d:
        p=d.new_page();p.set_rotation(rotation);p.insert_text((30,40),'Original text');a=p.add_line_annot((10,10),(40,50));line=a.xref
        x=e.overlay(p,fitz.Rect(50,80,220,170),'ร่างเกษียน','text');p=d[0]
        snapshot=d.tobytes(garbage=0);px=d.page_xref(0)
        e.delete_annotation(d,0,px,x)
        assert [a.xref for a in d[0].annots()]==[line]
        assert 'Original text' in d[0].get_text()
        e.save_verified(d,tmp_path/'out.pdf')
        with fitz.open(tmp_path/'out.pdf') as check:assert [a.xref for a in check[0].annots()]==[line]
        with fitz.open(stream=snapshot,filetype='pdf') as undo:assert any(a.xref==x for a in undo[0].annots())

def test_stale_and_wrong_page_rejected():
    with fitz.open() as d:
        d.new_page();d.new_page();a=d[1].add_rect_annot(fitz.Rect(30,30,80,80));x=a.xref
        with pytest.raises(ValueError):e.delete_annotation(d,0,d.page_xref(0),x)
        with pytest.raises(ValueError):e.delete_annotation(d,1,d.page_xref(0),x)
        assert [a.xref for a in d[1].annots()]==[x]
        e.delete_annotation(d,1,d.page_xref(1),x)
        with pytest.raises(ValueError):e.delete_annotation(d,1,d.page_xref(1),x)

def test_model_catalog_pagination(monkeypatch):
    calls=[]
    class Opener:
        def open(self,req,timeout):
            calls.append(req.full_url);assert req.get_header('X-goog-api-key')=='AQ.synthetic';assert 'AQ.synthetic' not in req.full_url;assert req.data is None
            models=[{'name':'models/gemini-9-flash','supportedGenerationMethods':['generateContent']},{'name':'models/gemini-9-tts','supportedGenerationMethods':['generateContent']},{'name':'models/gemini-9-embedding','supportedGenerationMethods':['embedContent']}]
            body={'models':models,'nextPageToken':'next'} if len(calls)==1 else {'models':[{'name':'models/gemini-9-pro','supportedGenerationMethods':['generateContent']}]}
            return io.BytesIO(json.dumps(body).encode())
    monkeypatch.setattr(u.urllib.request,'build_opener',lambda *a:Opener())
    assert u.list_gemini_models('AQ.synthetic')==['gemini-9-flash','gemini-9-pro'];assert 'pageToken=next' in calls[1]

def test_model_catalog_auth_error_no_secret(monkeypatch):
    class Opener:
        def open(self,req,timeout):raise u.urllib.error.HTTPError(req.full_url,401,'AQ.synthetic',{},None)
    monkeypatch.setattr(u.urllib.request,'build_opener',lambda *a:Opener())
    with pytest.raises(RuntimeError,match='ยืนยันตัวตน') as ex:u.list_gemini_models('AQ.synthetic')
    assert 'AQ.synthetic' not in str(ex.value)
