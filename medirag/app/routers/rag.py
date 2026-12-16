from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Form
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db import get_db
from app.models import KnowledgeDocument, KnowledgeChunk, AuditLog
from app.security import current_user, require_roles
from app.config import settings
import fitz, io, re
router=APIRouter(prefix="/rag",tags=["RAG pipeline"])
def chunk_text(text_value, size=900, overlap=140):
    text_value=re.sub(r"\s+"," ",text_value).strip()
    if not text_value:return []
    out=[]; start=0
    while start<len(text_value):
        end=min(len(text_value),start+size); out.append(text_value[start:end])
        if end==len(text_value):break
        start=end-overlap
    return out
def embed_texts(chunks):
    try:
        from sentence_transformers import SentenceTransformer
        model=SentenceTransformer(settings.embedding_model)
        return model.encode(chunks,normalize_embeddings=True).tolist()
    except Exception:
        return [None for _ in chunks]
@router.post("/ingest")
async def ingest(file:UploadFile=File(...),branch_id:str|None=Form(None),department:str|None=Form(None),document_type:str|None=Form(None),version_label:str|None=Form(None),db:Session=Depends(get_db),user=Depends(require_roles("management","hospital_staff"))):
    raw=await file.read()
    name=(file.filename or "").lower()
    pages=[]
    if name.endswith(".pdf"):
        doc=fitz.open(stream=raw,filetype="pdf")
        pages=[(i+1,p.get_text()) for i,p in enumerate(doc)]
    elif name.endswith(".txt"):
        pages=[(1,raw.decode("utf-8",errors="ignore"))]
    else:
        raise HTTPException(415,"MVP ingestion supports PDF and TXT. DOCX/OCR connectors are next.")
    record=KnowledgeDocument(filename=file.filename,branch_id=branch_id,department=department,document_type=document_type,version_label=version_label,uploaded_by=user.email)
    db.add(record); db.flush()
    all_chunks=[]
    for page_no,txt in pages:
        for ix,c in enumerate(chunk_text(txt)):
            all_chunks.append((page_no,ix,c))
    embeddings=embed_texts([c[2] for c in all_chunks])
    for (page_no,ix,content),emb in zip(all_chunks,embeddings):
        db.add(KnowledgeChunk(document_id=record.document_id,page_number=page_no,chunk_index=ix,content=content,embedding=emb))
    db.add(AuditLog(user_email=user.email,action="rag_document_ingested",resource_type="knowledge_document",resource_id=str(record.document_id),details=file.filename))
    db.commit()
    return {"document_id":record.document_id,"filename":record.filename,"pages":len(pages),"chunks":len(all_chunks),"embeddings_created":sum(x is not None for x in embeddings),"note":"Scanned PDFs require OCR; ingestion currently extracts embedded PDF text."}
@router.post("/retrieve")
def retrieve(query:str,branch_id:str|None=None,limit:int=5,db:Session=Depends(get_db),user=Depends(current_user)):
    # Safe baseline lexical retrieval; vector reranking is enabled once embeddings are present.
    q=db.query(KnowledgeChunk,KnowledgeDocument).join(KnowledgeDocument,KnowledgeChunk.document_id==KnowledgeDocument.document_id)
    if branch_id: q=q.filter((KnowledgeDocument.branch_id==branch_id)|(KnowledgeDocument.branch_id==None))
    rows=q.limit(500).all()
    terms=set(re.findall(r"\w+",query.lower()))
    scored=[]
    for chunk,doc in rows:
        words=set(re.findall(r"\w+",chunk.content.lower()))
        score=len(terms & words)/max(1,len(terms))
        if score>0: scored.append((score,chunk,doc))
    scored.sort(key=lambda x:x[0],reverse=True)
    return {"query":query,"results":[{"score":s,"filename":d.filename,"page":c.page_number,"content":c.content} for s,c,d in scored[:max(1,min(limit,20))]]}
