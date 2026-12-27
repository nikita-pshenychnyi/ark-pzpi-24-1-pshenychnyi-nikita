"""Generic data access functions (CRUD) over SQLAlchemy ORM models."""
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base


class EntityNotFoundError(Exception):
    """Raised when a record with the requested id does not exist."""


class ConstraintViolationError(Exception):
    """Raised when a write breaks a unique or foreign key constraint."""


class Repository:
    """Create, read, update and delete operations for one ORM model."""

    def __init__(self, model: type[Base]):
        self.model = model

    def list(self, db: Session, offset: int = 0, limit: int = 100, **filters: Any) -> list[Base]:
        query = select(self.model).offset(offset).limit(limit).order_by(self.model.id)
        for field, value in filters.items():
            if value is not None:
                query = query.where(getattr(self.model, field) == value)
        return list(db.scalars(query))

    def get(self, db: Session, entity_id: int) -> Base:
        entity = db.get(self.model, entity_id)
        if entity is None:
            raise EntityNotFoundError(f"{self.model.__tablename__} id={entity_id} not found")
        return entity

    def create(self, db: Session, data: BaseModel) -> Base:
        entity = self.model(**data.model_dump())
        db.add(entity)
        return self._commit(db, entity)

    def update(self, db: Session, entity_id: int, data: BaseModel) -> Base:
        entity = self.get(db, entity_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(entity, field, value)
        return self._commit(db, entity)

    def delete(self, db: Session, entity_id: int) -> None:
        entity = self.get(db, entity_id)
        db.delete(entity)
        self._commit(db, None)

    @staticmethod
    def _commit(db: Session, entity: Base | None) -> Base | None:
        try:
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise ConstraintViolationError(str(error.orig)) from error
        if entity is not None:
            db.refresh(entity)
        return entity
