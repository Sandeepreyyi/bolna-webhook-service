from sqlalchemy import Column,Integer,String,DateTime,JSON,ForeignKey,Index,func

from app.database.session import Base

#stores the latest state
class CallRecord(Base):
    __tablename__ = "call_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    call_id = Column(String(255), unique=True, nullable=False, index=True)
    status = Column(String(50), nullable=False)
    latest_event_timestamp = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    def __repr__(self) -> str:
        return f"<CallRecord id={self.id} call_id={self.call_id} status={self.status}>"
