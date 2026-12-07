from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select

from app.database import SessionLocal
from app.deps import CurrentUser, get_current_user, get_tenant_db, require_role
from app.models import Document, User
from app.security import create_access_token, verify_password

app = FastAPI(title="Week 7 - Auth and Multi-Tenancy")


class DocumentIn(BaseModel):
    title: str
    content: str = ""


def to_dict(d: Document) -> dict:
    return {"id": d.id, "title": d.title, "tenant_id": d.tenant_id}


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    db = SessionLocal()
    try:
        user = db.execute(select(User).where(User.username == form.username)).scalar_one_or_none()
    finally:
        db.close()
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Incorrect username or password",
                            headers={"WWW-Authenticate": "Bearer"})
    token = create_access_token(
        {"sub": user.username, "tenant_id": user.tenant_id, "role": user.role}
    )
    return {"access_token": token, "token_type": "bearer"}


@app.get("/documents")
def list_documents(user: CurrentUser = Depends(get_current_user), db=Depends(get_tenant_db)):
    rows = db.execute(
        select(Document).where(Document.tenant_id == user.tenant_id).order_by(Document.id)
    ).scalars().all()
    return [to_dict(d) for d in rows]


@app.get("/documents/{doc_id}")
def get_document(doc_id: int, user: CurrentUser = Depends(get_current_user), db=Depends(get_tenant_db)):
    doc = db.execute(
        select(Document).where(Document.id == doc_id, Document.tenant_id == user.tenant_id)
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(404, "Document not found")
    return to_dict(doc)


@app.post("/documents", status_code=201)
def create_document(body: DocumentIn, user: CurrentUser = Depends(get_current_user), db=Depends(get_tenant_db)):
    doc = Document(title=body.title, content=body.content, tenant_id=user.tenant_id)
    db.add(doc)
    db.commit()
    return to_dict(doc)


@app.delete("/documents/{doc_id}")
def delete_document(doc_id: int, user: CurrentUser = Depends(require_role("admin")), db=Depends(get_tenant_db)):
    doc = db.execute(
        select(Document).where(Document.id == doc_id, Document.tenant_id == user.tenant_id)
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(404, "Document not found")
    db.delete(doc)
    db.commit()
    return {"deleted": doc_id}