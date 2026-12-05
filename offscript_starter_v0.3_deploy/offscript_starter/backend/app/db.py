from datetime import date, datetime
from sqlalchemy import create_engine, String, Text, Date, DateTime, Boolean, Integer, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from app.config import settings

engine = create_engine(settings.database_url, future=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wa_message_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    phone: Mapped[str] = mapped_column(String(32), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Conversation(Base):
    __tablename__ = "conversations"
    phone: Mapped[str] = mapped_column(String(32), primary_key=True)
    human_takeover: Mapped[bool] = mapped_column(Boolean, default=False)  # bot stays silent when True
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ConfirmedStay(Base):
    """Created by staff after payment is confirmed. Gates release of lock codes / Wi-Fi / address."""
    __tablename__ = "confirmed_stays"
    __table_args__ = (UniqueConstraint("phone", "property_code", "check_in"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    phone: Mapped[str] = mapped_column(String(32), index=True)
    property_code: Mapped[str] = mapped_column(String(32))
    guest_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    check_in: Mapped[date] = mapped_column(Date)
    check_out: Mapped[date] = mapped_column(Date)
    guest_form_done: Mapped[bool] = mapped_column(Boolean, default=False)

def init_db():
    Base.metadata.create_all(engine)
