"""REST API routers. Each resource gets the same set of CRUD endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import models, schemas
from .crud import ConstraintViolationError, EntityNotFoundError, Repository
from .database import Base, get_db


def build_crud_router(
    prefix: str,
    model: type[Base],
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    read_schema: type[BaseModel],
) -> APIRouter:
    """Build GET (list/one), POST, PATCH and DELETE endpoints for one resource."""
    router = APIRouter(prefix=f"/api/{prefix}", tags=[prefix])
    repository = Repository(model)

    def run(action):
        try:
            return action()
        except EntityNotFoundError as error:
            raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
        except ConstraintViolationError as error:
            raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error

    @router.get("", response_model=list[read_schema])
    def list_items(offset: int = 0, limit: int = 100, db: Session = Depends(get_db)):
        return repository.list(db, offset, limit)

    @router.get("/{item_id}", response_model=read_schema)
    def get_item(item_id: int, db: Session = Depends(get_db)):
        return run(lambda: repository.get(db, item_id))

    @router.post("", response_model=read_schema, status_code=status.HTTP_201_CREATED)
    def create_item(data: create_schema, db: Session = Depends(get_db)):
        return run(lambda: repository.create(db, data))

    @router.patch("/{item_id}", response_model=read_schema)
    def update_item(item_id: int, data: update_schema, db: Session = Depends(get_db)):
        return run(lambda: repository.update(db, item_id, data))

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_item(item_id: int, db: Session = Depends(get_db)):
        run(lambda: repository.delete(db, item_id))
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router


RESOURCES = [
    ("users", models.User, schemas.UserCreate, schemas.UserUpdate, schemas.UserRead),
    ("expeditions", models.Expedition, schemas.ExpeditionCreate, schemas.ExpeditionUpdate, schemas.ExpeditionRead),
    ("kits", models.Kit, schemas.KitCreate, schemas.KitUpdate, schemas.KitRead),
    ("modules", models.Module, schemas.ModuleCreate, schemas.ModuleUpdate, schemas.ModuleRead),
    ("checkouts", models.Checkout, schemas.CheckoutCreate, schemas.CheckoutUpdate, schemas.CheckoutRead),
    ("discrepancies", models.Discrepancy, schemas.DiscrepancyCreate, schemas.DiscrepancyUpdate,
     schemas.DiscrepancyRead),
    ("readings", models.SensorReading, schemas.SensorReadingCreate, schemas.SensorReadingUpdate,
     schemas.SensorReadingRead),
]

crud_routers = [build_crud_router(*resource) for resource in RESOURCES]

kit_modules_router = APIRouter(prefix="/api/kits", tags=["kits"])


@kit_modules_router.get("/{kit_id}/modules", response_model=list[schemas.ModuleRead])
def list_kit_modules(kit_id: int, db: Session = Depends(get_db)):
    """Planned contents of a kit: all modules attached to it."""
    try:
        Repository(models.Kit).get(db, kit_id)
    except EntityNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    return Repository(models.Module).list(db, kit_id=kit_id)
