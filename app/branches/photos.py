import os
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.branches.models import Branch
from app.branches.photo_models import BranchPhoto
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role, check_branch_access
from app.core.config import settings

router = APIRouter(tags=["photos"])

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
CHUNK_SIZE = 64 * 1024           # читаем чанками, чтобы не тащить большой файл в память

# Сигнатуры реальных изображений (ТЗ п. 4: "проверкой формата"):
# расширение — не доказательство, смотрим на заголовок файла.
JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
RIFF_MAGIC = b"RIFF"
WEBP_TAG = b"WEBP"


def _sniff_image_format(head: bytes) -> str:
    """Определяет формат по магическим байтам. Бросает 400, если не изображение."""
    if head.startswith(JPEG_MAGIC):
        return "jpg"
    if head.startswith(PNG_MAGIC):
        return "png"
    if head.startswith(RIFF_MAGIC) and head[8:12] == WEBP_TAG:
        return "webp"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Файл не является изображением (разрешены JPEG, PNG, WebP)",
    )


@router.post("/{branch_id}/photos", status_code=201)
def upload_branch_photo(
    branch_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD]))
):
    # 1. Проверка области доступа ДО загрузки файла (ТЗ п. 3)
    branch = check_branch_access(current_user, branch_id, db, require_write=True)

    if branch.is_archived:
        raise HTTPException(status_code=400, detail="Нельзя загрузить фото для архивного отделения")

    # 2. Читаем чанками; обрыв при превышении 5 МБ (HTTP 413)
    chunks = []
    total = 0
    while True:
        chunk = file.file.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Файл слишком большой. Максимальный размер: {MAX_FILE_SIZE // (1024 * 1024)} MB",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    if not content:
        raise HTTPException(status_code=400, detail="Пустой файл")

    # 3. Реальный формат по заголовку файла (не по расширению!)
    ext = _sniff_image_format(content[:16])

    # 4. Сохраняем файл на постоянный том (монтируется docker-compose)
    upload_dir = settings.UPLOAD_DIR
    os.makedirs(upload_dir, exist_ok=True)
    unique_filename = f"{uuid.uuid4()}.{ext}"
    file_path = os.path.join(upload_dir, unique_filename)
    with open(file_path, "wb") as f:
        f.write(content)

    photo_url = f"/uploads/photos/{unique_filename}"

    # 5. История фото теряется не была (ТЗ п. 4): новая запись в branch_photos +
    #    photo_url отделения обновляем как «обложку»
    photo = BranchPhoto(
        branch_id=branch.id,
        photo_url=photo_url,
        uploaded_by=current_user.id,
        uploaded_at=datetime.utcnow(),
    )
    db.add(photo)
    branch.photo_url = photo_url
    db.commit()

    return {"message": "Фото успешно загружено", "photo_url": photo_url, "photo_id": photo.id}


@router.get("/{branch_id}/photos")
def list_branch_photos(
    branch_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # История фотографий отделения доступна всем ролям в пределах их области
    check_branch_access(current_user, branch_id, db)
    photos = db.query(BranchPhoto).filter(BranchPhoto.branch_id == branch_id).order_by(BranchPhoto.uploaded_at.desc()).all()
    return {
        "items": [
            {
                "id": p.id,
                "photo_url": p.photo_url,
                "uploaded_at": p.uploaded_at,
                "uploaded_by": p.uploaded_by,
            }
            for p in photos
        ],
        "total": len(photos),
    }
