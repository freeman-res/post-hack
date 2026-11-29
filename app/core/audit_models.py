from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from datetime import datetime
from app.database.base import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String, nullable=False)  # create, update, delete
    entity_type = Column(String, nullable=False)  # user, branch, meter, reading
    entity_id = Column(Integer, nullable=False)
    changes = Column(Text, nullable=True)  # JSON с изменениями
    created_at = Column(DateTime, default=datetime.utcnow)
