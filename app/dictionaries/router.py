from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_role
from app.database.session import get_db
from app.dictionaries import schemas, service
from app.dictionaries.models import CustomField
from app.users.models import User, UserRole

router = APIRouter(prefix="/api", tags=["dictionaries"])
admin = require_role([UserRole.ADMIN])
values_editor = require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD])


@router.get("/dictionaries/{kind}", response_model=list[schemas.ItemOut])
def list_items(kind: schemas.Kind, include_archived: bool = False,
               db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.list_items(db, kind, include_archived)


@router.post("/dictionaries/{kind}", response_model=schemas.ItemOut, status_code=201)
def create_item(kind: schemas.Kind, data: schemas.ItemCreate,
                db: Session = Depends(get_db), user: User = Depends(admin)):
    return service.create_item(db, kind, data)


@router.patch("/dictionaries/{kind}/{item_id}", response_model=schemas.ItemOut)
def update_item(kind: schemas.Kind, item_id: int, data: schemas.ItemUpdate,
                db: Session = Depends(get_db), user: User = Depends(admin)):
    return service.update_item(db, kind, item_id, data)


@router.get("/custom-fields", response_model=list[schemas.FieldOut])
def list_fields(include_archived: bool = False, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    query = db.query(CustomField)
    if not include_archived:
        query = query.filter(CustomField.is_archived.is_(False))
    return query.order_by(CustomField.id).all()


@router.post("/custom-fields", response_model=schemas.FieldOut, status_code=201)
def create_field(data: schemas.FieldCreate, db: Session = Depends(get_db),
                 user: User = Depends(admin)):
    return service.create_field(db, data)


@router.patch("/custom-fields/{field_id}", response_model=schemas.FieldOut)
def update_field(field_id: int, data: schemas.FieldUpdate, db: Session = Depends(get_db),
                 user: User = Depends(admin)):
    return service.update_field(db, field_id, data)


@router.get("/branches/{branch_id}/custom-values", response_model=list[schemas.ValueOut])
def get_values(branch_id: int, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    return service.get_values(db, user, branch_id)


@router.put("/branches/{branch_id}/custom-values", response_model=list[schemas.ValueOut])
def save_values(branch_id: int, data: schemas.ValuesUpdate, db: Session = Depends(get_db),
                user: User = Depends(values_editor)):
    return service.save_values(db, user, branch_id, data)
