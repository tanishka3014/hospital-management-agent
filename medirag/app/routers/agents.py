from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.security import current_user
from app.db import get_db
from sqlalchemy.orm import Session
from app.routers.rag import retrieve
router=APIRouter(prefix="/agents",tags=["Agent orchestration"])
class ChatIn(BaseModel):
    message:str
    branch_id:str|None=None
@router.post("/chat")
def supervisor_chat(data:ChatIn,user=Depends(current_user),db:Session=Depends(get_db)):
    # Explicit, inspectable supervisor routing baseline. Connect an approved LLM and LangGraph nodes
    # after model/GPU availability is confirmed; never fabricate a completed transaction.
    msg=data.message.lower()
    if any(x in msg for x in ["appointment","book","doctor","slot"]): agent="appointment_agent"
    elif any(x in msg for x in ["ot","equipment","steril","inventory","stock"]): agent="operations_agent"
    elif any(x in msg for x in ["payroll","billing","revenue","finance"]): agent="finance_agent"
    elif any(x in msg for x in ["patient","handover","clinical","report","investigation"]): agent="clinical_agent"
    else: agent="policy_rag_agent"
    chunks=db.query(__import__("app.models",fromlist=["KnowledgeChunk"]).KnowledgeChunk).limit(0).all()
    return {"supervisor":"mediRAG_supervisor","selected_agent":agent,"user_role":user.role,"branch_id":data.branch_id,"message":data.message,"next_step":"Agent tool execution and LLM generation must be configured; no hospital action was executed.","rag_required":True}
