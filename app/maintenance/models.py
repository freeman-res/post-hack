from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Enum as SAEnum
from app.database.base import Base
from datetime import datetime
import enum

class WorkStatus(str, enum.Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"

class Work(Base):
    __tablename__ = "works"

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    title = Column(String, nullable=False)  # "Замена лампы в холле"
    description = Column(String, nullable=True)
    status = Column(SAEnum(WorkStatus), default=WorkStatus.PLANNED, nullable=False)
    planned_date = Column(DateTime, nullable=False)
    completed_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)