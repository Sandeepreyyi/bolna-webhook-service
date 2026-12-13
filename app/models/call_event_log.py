
from sqlalchemy import Column,Integer,String,DateTime,JSON,ForeignKey,Index,func

from app.database.session import Base

#stores call event history
class CallEventLog(Base):
    __tablename__ = "call_event_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(255), nullable=False, unique=True)
    call_id = Column(String(255), ForeignKey("call_records.call_id"), nullable=False)
    status = Column(String(50), nullable=False)
    event_timestamp = Column(DateTime(timezone=True), nullable=False)
    event_metadata = Column("metadata", JSON, default=dict, nullable=False)
    received_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_call_event_logs_call_id", "call_id"),
    )

    def __repr__(self) -> str:
        return f"<CallEventLog id={self.id} event_id={self.event_id} call_id={self.call_id} status={self.status}>"
