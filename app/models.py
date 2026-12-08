from sqlalchemy import Column, DateTime, Integer, JSON, String, func
from .database import Base


class AnalysisReport(Base):
    __tablename__ = "analysis_reports"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    row_count = Column(Integer, nullable=False)
    column_count = Column(Integer, nullable=False)
    missing_cells = Column(Integer, nullable=False)
    duplicate_rows = Column(Integer, nullable=False)
    anomaly_rows = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

