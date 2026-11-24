from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from alsgit_api.db import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProjectMember(Base):
    __tablename__ = "project_members"
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)


class Blob(Base):
    __tablename__ = "blobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    hash: Mapped[str]
    size: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("project_id", "hash"),)


class Commit(Base):
    __tablename__ = "commits"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    message: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    files: Mapped[list["CommitFile"]] = relationship()
    parent_links: Mapped[list["CommitParent"]] = relationship(
        foreign_keys="CommitParent.commit_id", order_by="CommitParent.position"
    )


class CommitParent(Base):
    __tablename__ = "commit_parents"
    commit_id: Mapped[int] = mapped_column(ForeignKey("commits.id"), primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("commits.id"))
    # Inicates which parent commit this is.
    # Two cases: 0 = branch you were on, 1 = branch merged in.
    position: Mapped[int] = mapped_column(primary_key=True)


class CommitFile(Base):
    __tablename__ = "commit_files"
    commit_id: Mapped[int] = mapped_column(ForeignKey("commits.id"), primary_key=True)
    path: Mapped[str] = mapped_column(primary_key=True)
    blob_id: Mapped[int] = mapped_column(ForeignKey("blobs.id"))


class Branch(Base):
    __tablename__ = "branches"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    name: Mapped[str]
    head_commit_id: Mapped[int] = mapped_column(ForeignKey("commits.id"))
    __table_args__ = (UniqueConstraint("project_id", "name"),)
    head: Mapped["Commit"] = relationship()


class Merge(Base):
    __tablename__ = "merges"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    base_commit_id: Mapped[int] = mapped_column(ForeignKey("commits.id"))
    ours_commit_id: Mapped[int] = mapped_column(ForeignKey("commits.id"))
    theirs_commit_id: Mapped[int] = mapped_column(ForeignKey("commits.id"))
    target_branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    source_branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    status: Mapped[str]
    conflicts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    resolutions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    merge_commit_id: Mapped[int | None] = mapped_column(ForeignKey("commits.id"))
