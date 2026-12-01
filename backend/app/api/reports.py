from __future__ import annotations

import io
import json
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import Dataset, Report, Workspace
from app.reporting.report_engine import (
    build_report_content,
    export_report_excel_bytes,
    export_report_pdf_bytes,
)
from app.schemas.schemas import ReportCreateRequest

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("")
def list_reports(workspace_id: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = (
        db.query(Report)
        .filter(Report.workspace_id == workspace_id)
        .order_by(Report.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "workspace_id": r.workspace_id,
            "dataset_id": r.dataset_id,
            "title": r.title,
            "report_type": r.report_type,
            "reporting_period": r.reporting_period,
            "content": json.loads(r.content_json or "{}"),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def generate_report(payload: ReportCreateRequest, db: Session = Depends(get_db)) -> dict:
    ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    ds = None
    if payload.dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.workspace_id == ws.id).first()
        if not ds:
            raise HTTPException(status_code=404, detail="Dataset not found in this workspace.")

    content = build_report_content(db, ws, ds, payload.report_type, payload.reporting_period)
    rec = Report(
        workspace_id=ws.id,
        dataset_id=ds.id if ds else None,
        title=payload.title.strip() or "Marketing Intelligence Report",
        report_type=payload.report_type,
        reporting_period=payload.reporting_period,
        content_json=json.dumps(content),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "workspace_id": rec.workspace_id,
        "dataset_id": rec.dataset_id,
        "title": rec.title,
        "report_type": rec.report_type,
        "reporting_period": rec.reporting_period,
        "content": content,
        "created_at": rec.created_at.isoformat(),
    }


@router.get("/documentation/download")
def download_project_documentation():
    from pathlib import Path
    from fastapi.responses import FileResponse
    doc_path = Path("c:/marketing/MarketingFlow_AI_Project_Documentation.docx")
    if not doc_path.exists():
        raise HTTPException(status_code=404, detail="Documentation file not found.")
    return FileResponse(
        path=str(doc_path),
        filename="MarketingFlow_AI_Project_Documentation.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@router.get("/{report_id}/export/pdf")
def export_report_pdf(report_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    rec = db.query(Report).filter(Report.id == report_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    content = json.loads(rec.content_json or "{}")
    pdf_bytes = export_report_pdf_bytes(rec.title, content)
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="marketingflow_report_{rec.id}.pdf"'},
    )


@router.get("/{report_id}/export/excel")
def export_report_excel(report_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    rec = db.query(Report).filter(Report.id == report_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    content = json.loads(rec.content_json or "{}")
    xlsx_bytes = export_report_excel_bytes(rec.title, content)
    return StreamingResponse(
        io.BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="marketingflow_report_{rec.id}.xlsx"'},
    )
