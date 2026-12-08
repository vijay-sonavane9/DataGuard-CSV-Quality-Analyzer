import os
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .analyzer import analyze_dataframe
from .database import Base, engine, get_db
from .models import AnalysisReport

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

app = FastAPI(title="DataGuard", description="Simple CSV data quality and anomaly analysis")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.on_event("startup")
def create_tables():
    Base.metadata.create_all(bind=engine)


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/analyze")
async def analyze_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail=f"File is too large. Maximum size is {MAX_UPLOAD_MB} MB.")

    try:
        dataframe = pd.read_csv(BytesIO(content))
        result = analyze_dataframe(dataframe)
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail=f"Could not read this CSV: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not analyze this CSV: {exc}") from exc

    summary = result["summary"]
    report = AnalysisReport(
        filename=Path(filename).name,
        row_count=summary["rows"],
        column_count=summary["columns"],
        missing_cells=summary["missing_cells"],
        duplicate_rows=summary["duplicate_rows"],
        anomaly_rows=summary["anomaly_rows"],
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    result["filename"] = Path(filename).name
    result["report_id"] = report.id
    return result


@app.get("/api/history")
def analysis_history(db: Session = Depends(get_db)):
    reports = db.query(AnalysisReport).order_by(AnalysisReport.created_at.desc()).limit(10).all()
    return [
        {
            "id": report.id,
            "filename": report.filename,
            "rows": report.row_count,
            "columns": report.column_count,
            "missing_cells": report.missing_cells,
            "duplicate_rows": report.duplicate_rows,
            "anomaly_rows": report.anomaly_rows,
            "created_at": report.created_at.isoformat() if report.created_at else None,
        }
        for report in reports
    ]
