import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func, CheckConstraint, Index, BigInteger
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Document(Base):
    __tablename__ = "documents"
    
    __table_args__ = (
        CheckConstraint(
            "NOT (project_id IS NOT NULL AND conversation_id IS NOT NULL)",
            name="ck_documents_single_scope",
        ),
        Index("ix_documents_owner_id", "owner_id"),
        Index("ix_documents_project_id", "project_id"),
        Index("ix_documents_conversation_id", "conversation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
    )
    
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=True
    )

    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(150), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    
    status: Mapped[str] = mapped_column(
        String(30), default="uploaded", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )
    
    owner = relationship("User")
    project = relationship("Project", back_populates="documents")
    conversation = relationship("Conversation")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan",
    
    )
    