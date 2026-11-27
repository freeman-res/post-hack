import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.branches.models import Branch
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role
from app.core.config import settings

router = APIRouter(tags=["photos"])

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

@router.post("/{branch_id}/photos")
def upload_branch_photo(
    branch_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD]))
):
    branch = db.query(Branch).filter(Branch.id == branch_id).first()
    if not branch:
        raise HTTPException(status_code=404, detail="Отделение не найдено")
    
    if branch.is_archived:
        raise HTTPException(status_code=400, detail="Нельзя загрузить фото для архивного отделения")
    
    file_extension = file.filename.split(".")[-1].lower() if file.filename else ""
    if file_extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Недопустимый формат файла. Разрешены: {ALLOWED_EXTENSIONS}")
    
    file_content = file.file.read()
    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail=f"Файл слишком большой. Максимальный размер: {MAX_FILE_SIZE // (1024 * 1024)} MB")
    
    upload_dir = settings.UPLOAD_DIR
    os.makedirs(upload_dir, exist_ok=True)
    
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    file_path = os.path.join(upload_dir, unique_filename)
    
    with open(file_path, "wb") as f:
        f.write(file_content)
    
    photo_url = f"/uploads/photos/{unique_filename}"
    branch.photo_url = photo_url
    
    db.commit()
    db.refresh(branch)
    
    return {"message": "Фото успешно загружено", "photo_url": photo_url}