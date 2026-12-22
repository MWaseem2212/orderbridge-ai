from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import relationship, Mapped, mapped_column

from backend.models.base import Base


class OrderDocument(Base):
    __tablename__ = "order_documents"

    __table_args__ = (
        CheckConstraint(
            "extraction_status IN ('uploaded', 'extracted', 'failed')",
            name="ck_order_documents_extraction_status",
        ),
        Index("ix_order_documents_order_id", "order_id"),
        Index(
            "ix_order_documents_uploaded_by_id",
            "uploaded_by_id",
        ),
        CheckConstraint(
            "matching_status IN "
            "('not_started', 'completed', 'review_required')",
            name="ck_order_documents_matching_status",
        ),
        CheckConstraint(
            "validation_status IN "
            "('not_started', 'passed', 'review_required', 'failed')",
            name="ck_order_documents_validation_status",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )

    uploaded_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    storage_key: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    file_size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    extraction_status: Mapped[str] = mapped_column(
        String(20),
        default="uploaded",
        server_default="uploaded",
        nullable=False,
    )

    extracted_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    extracted_data: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    extraction_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    order = relationship(
        "Order",
        back_populates="documents",
    )

    uploaded_by = relationship(
        "User",
        back_populates="documents",
    )
    matching_status: Mapped[str] = mapped_column(
        String(20),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )

    matching_results: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )
    validation_status: Mapped[str] = mapped_column(
        String(20),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )

    validation_results: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )
