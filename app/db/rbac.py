from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class Role(Base):
    __tablename__ = "rbac_roles"
    name: Mapped[str] = mapped_column(String(40), primary_key=True)


class Permission(Base):
    __tablename__ = "rbac_permissions"
    name: Mapped[str] = mapped_column(String(40), primary_key=True)


class RolePermission(Base):
    __tablename__ = "rbac_role_permissions"
    role: Mapped[str] = mapped_column(ForeignKey("rbac_roles.name"), primary_key=True)
    permission: Mapped[str] = mapped_column(ForeignKey("rbac_permissions.name"), primary_key=True)


class UserRole(Base):
    __tablename__ = "rbac_user_roles"
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    role: Mapped[str] = mapped_column(ForeignKey("rbac_roles.name"), primary_key=True)
