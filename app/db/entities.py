"""Authoritative core entities; records is only an ID registry for these kinds."""
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class User(Base):
    __tablename__ = "users"
    kind = "user"
    owner = 0
    id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    alias: Mapped[str] = mapped_column(String(40))
    age: Mapped[int | None]
    language: Mapped[str | None] = mapped_column(String(10))
    role: Mapped[str] = mapped_column(String(40))  # legacy primary/display role; RBAC is authoritative
    password_hash: Mapped[str] = mapped_column(Text)
    disabled: Mapped[bool | None] = mapped_column(Boolean)
    __table_args__ = (CheckConstraint("age IS NULL OR (age >= 18 AND age <= 120)"),)

    @property
    def key(self):
        return self.email

    @property
    def data(self):
        result = {"alias": self.alias, "role": self.role, "password": self.password_hash}
        for field in ("age", "language", "disabled"):
            value = getattr(self, field)
            if value is not None:
                result[field] = value
        return result

    @data.setter
    def data(self, value):
        self.alias = value["alias"]
        self.role = value["role"]
        self.password_hash = value["password"]
        self.age = value.get("age")
        self.language = value.get("language")
        self.disabled = value.get("disabled")


class Listener(Base):
    __tablename__ = "listeners"
    kind = "listener"
    id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    language: Mapped[str] = mapped_column(Text)
    approved: Mapped[bool] = mapped_column(Boolean)
    available: Mapped[bool] = mapped_column(Boolean)
    topics: Mapped[list["ListenerTopic"]] = relationship(
        cascade="all, delete-orphan", order_by="ListenerTopic.position", lazy="selectin"
    )
    __table_args__ = (Index("ix_listeners_matching", "language", "approved", "available"),)

    @property
    def key(self):
        return str(self.owner)

    @property
    def data(self):
        return {"language": self.language, "approved": self.approved, "available": self.available,
                "topics": [topic.topic for topic in self.topics]}

    @data.setter
    def data(self, value):
        self.language = value["language"]
        self.approved = value["approved"]
        self.available = value["available"]
        if [t.topic for t in self.topics] != value["topics"]:
            self.topics = [ListenerTopic(position=i, topic=t) for i, t in enumerate(value["topics"])]


class ListenerTopic(Base):
    __tablename__ = "listener_topics"
    listener_id: Mapped[int] = mapped_column(ForeignKey("listeners.id"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    topic: Mapped[str] = mapped_column(String(40))
    __table_args__ = (CheckConstraint("position >= 0"),)


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    kind = "chat"
    key = None
    id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    listener_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    topics: Mapped[list["ChatTopic"]] = relationship(
        cascade="all, delete-orphan", order_by="ChatTopic.position", lazy="selectin"
    )
    __table_args__ = (
        CheckConstraint("owner <> listener_id"),
        CheckConstraint("status IN ('ACTIVE', 'COMPLETED')"),
    )

    @property
    def data(self):
        return {"listener": self.listener_id, "status": self.status, "topics": [t.topic for t in self.topics]}

    @data.setter
    def data(self, value):
        self.listener_id = value["listener"]
        self.status = value["status"]
        if [t.topic for t in self.topics] != value["topics"]:
            self.topics = [ChatTopic(position=i, topic=t) for i, t in enumerate(value["topics"])]


class ChatTopic(Base):
    __tablename__ = "chat_topics"
    chat_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    topic: Mapped[str] = mapped_column(String(40))
    __table_args__ = (CheckConstraint("position >= 0"),)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    kind = "message"
    key = None
    id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id"))
    text: Mapped[str] = mapped_column(Text)
    __table_args__ = (Index("ix_chat_messages_chat_id_id", "chat_id", "id"),)

    @property
    def data(self):
        return {"chat": self.chat_id, "text": self.text}

    @data.setter
    def data(self, value):
        self.chat_id = value["chat"]
        self.text = value["text"]


ENTITIES = {"user": User, "listener": Listener, "chat": ChatSession, "message": ChatMessage}
