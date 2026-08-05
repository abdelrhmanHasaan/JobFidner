import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, String
from sqlalchemy.orm import relationship

from app.database import Base


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    cv_id = Column(
        String, ForeignKey("cvs.id", ondelete="SET NULL"), nullable=True
    )  # Linked CV being built
    messages_json = Column(
        JSON, nullable=False, default=list
    )  # Array of message dicts {role: "user"|"assistant", content: "..."}
    created_at = Column(DateTime, default=lambda: datetime.now(UTC), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    user = relationship("User", backref="chat_sessions")
    cv = relationship("CV", backref="chat_sessions")
