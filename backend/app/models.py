from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

def now(): return datetime.now(timezone.utc)

class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, nullable=False)

class User(TimestampMixin, Base):
    __tablename__="users"
    id: Mapped[str]=mapped_column(String(36),primary_key=True)
    email: Mapped[str]=mapped_column(String(320),unique=True,index=True)
    name: Mapped[str]=mapped_column(String(160))
    password_hash: Mapped[str]=mapped_column(String(256))
    role: Mapped[str]=mapped_column(String(24),default="operator")
    is_active: Mapped[bool]=mapped_column(Boolean,default=True)

class WebSession(Base):
    __tablename__="web_sessions"
    token_hash: Mapped[str]=mapped_column(String(64),primary_key=True)
    user_id: Mapped[str]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"),index=True)
    csrf_token: Mapped[str]=mapped_column(String(64))
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class Customer(Base):
    __tablename__="customers"
    id: Mapped[str]=mapped_column(String(80),primary_key=True)
    name: Mapped[str]=mapped_column(String(180))
    email: Mapped[str]=mapped_column(String(320),index=True)
    company: Mapped[str|None]=mapped_column(String(180),nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class Ticket(Base):
    __tablename__="tickets"
    id: Mapped[str]=mapped_column(String(80),primary_key=True)
    customer_id: Mapped[str]=mapped_column(ForeignKey("customers.id"),index=True)
    subject: Mapped[str]=mapped_column(String(500))
    category: Mapped[str]=mapped_column(String(80),default="Other")
    priority: Mapped[str]=mapped_column(String(8),default="P3")
    status: Mapped[str]=mapped_column(String(40),default="Open",index=True)
    assignee: Mapped[str]=mapped_column(String(180),default="AI Agent")
    handling: Mapped[str]=mapped_column(String(16),default="ai")
    summary: Mapped[str|None]=mapped_column(Text,nullable=True)
    escalation_reason: Mapped[str|None]=mapped_column(Text,nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now,onupdate=now)
    customer: Mapped[Customer]=relationship()

class Message(Base):
    __tablename__="messages"
    id: Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    ticket_id: Mapped[str]=mapped_column(ForeignKey("tickets.id",ondelete="CASCADE"),index=True)
    sender: Mapped[str]=mapped_column(String(32))
    body: Mapped[str]=mapped_column(Text)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class Order(Base):
    __tablename__="orders"
    id: Mapped[str]=mapped_column(String(80),primary_key=True)
    customer_id: Mapped[str]=mapped_column(ForeignKey("customers.id"),index=True)
    order_date: Mapped[str]=mapped_column(String(32))
    status: Mapped[str]=mapped_column(String(40))
    total: Mapped[float]=mapped_column(Float)
    payment_status: Mapped[str]=mapped_column(String(40))
    provider: Mapped[str|None]=mapped_column(String(100),nullable=True)
    tracking: Mapped[str|None]=mapped_column(String(100),nullable=True)
    eta: Mapped[str|None]=mapped_column(String(32),nullable=True)
    items: Mapped[list]=mapped_column(JSON,default=list)

class Subscription(Base):
    __tablename__="subscriptions"
    id: Mapped[str]=mapped_column(String(80),primary_key=True)
    customer_id: Mapped[str]=mapped_column(ForeignKey("customers.id"),index=True)
    plan: Mapped[str]=mapped_column(String(100))
    status: Mapped[str]=mapped_column(String(40))
    renewal_date: Mapped[str]=mapped_column(String(32))
    payment_status: Mapped[str]=mapped_column(String(40))

class KnowledgeDocument(TimestampMixin, Base):
    __tablename__="knowledge_documents"
    id: Mapped[str]=mapped_column(String(36),primary_key=True)
    title: Mapped[str]=mapped_column(String(240))
    filename: Mapped[str]=mapped_column(String(255))
    category: Mapped[str]=mapped_column(String(100),default="Uploaded")
    status: Mapped[str]=mapped_column(String(24),default="Ready")
    error: Mapped[str|None]=mapped_column(Text,nullable=True)
    chunks: Mapped[list["KnowledgeChunk"]]=relationship(cascade="all, delete-orphan",lazy="selectin")

class KnowledgeChunk(Base):
    __tablename__="knowledge_chunks"
    id: Mapped[str]=mapped_column(String(36),primary_key=True)
    document_id: Mapped[str]=mapped_column(ForeignKey("knowledge_documents.id",ondelete="CASCADE"),index=True)
    section: Mapped[str]=mapped_column(String(240))
    content: Mapped[str]=mapped_column(Text)
    qdrant_point_id: Mapped[str]=mapped_column(String(36),unique=True)
    chunk_index: Mapped[int]=mapped_column(Integer)

class ToolExecution(Base):
    __tablename__="tool_executions"
    id: Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    ticket_id: Mapped[str|None]=mapped_column(ForeignKey("tickets.id",ondelete="SET NULL"),index=True,nullable=True)
    tool: Mapped[str]=mapped_column(String(120))
    status: Mapped[str]=mapped_column(String(24))
    result: Mapped[dict]=mapped_column(JSON,default=dict)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class Escalation(Base):
    __tablename__="escalations"
    id: Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    ticket_id: Mapped[str]=mapped_column(ForeignKey("tickets.id",ondelete="CASCADE"),index=True)
    reason: Mapped[str]=mapped_column(Text)
    summary: Mapped[str]=mapped_column(Text)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class InternalNote(Base):
    __tablename__="internal_notes"
    id: Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    ticket_id: Mapped[str]=mapped_column(ForeignKey("tickets.id",ondelete="CASCADE"),index=True)
    body: Mapped[str]=mapped_column(Text)
    author: Mapped[str]=mapped_column(String(180))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class ReturnRequest(Base):
    __tablename__="return_requests"
    id: Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    order_id: Mapped[str]=mapped_column(ForeignKey("orders.id"),index=True)
    reason: Mapped[str]=mapped_column(Text)
    status: Mapped[str]=mapped_column(String(40),default="Requested")
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class RefundRequest(Base):
    __tablename__="refund_requests"
    id: Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    order_id: Mapped[str]=mapped_column(ForeignKey("orders.id"),index=True)
    amount: Mapped[float]=mapped_column(Float)
    reason: Mapped[str]=mapped_column(Text)
    status: Mapped[str]=mapped_column(String(40),default="Pending approval")
    approved_by: Mapped[str|None]=mapped_column(String(180),nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class AgentSetting(Base):
    __tablename__="agent_settings"
    key: Mapped[str]=mapped_column(String(120),primary_key=True)
    value: Mapped[str]=mapped_column(Text)

Index("ix_ticket_status_created",Ticket.status,Ticket.created_at)
