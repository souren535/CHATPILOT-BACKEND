import re
import uuid
from pathlib import Path

from app.core.config import settings


class LocalStorage:

    def __init__(self):
        self.upload_dir = Path(settings.UPLOAD_DIR).resolve()
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_file(
        self,
        file,
        max_size_mb: int | None = None,
    ):
        """Save an upload using a generated UUID filename."""

        if max_size_mb is None:
            max_size_mb = settings.MAX_UPLOAD_SIZE_MB

        if max_size_mb <= 0:
            raise ValueError("Maximum upload size must be positive.")

        storage_key = f"{uuid.uuid4().hex}.bin"
        file_path = self.upload_dir / storage_key

        max_size = max_size_mb * 1024 * 1024
        total_size = 0

        try:
            with file_path.open("xb") as destination:
                while chunk := await file.read(1024 * 1024):
                    total_size += len(chunk)

                    if total_size > max_size:
                        raise ValueError(
                            "File exceeds maximum upload size."
                        )

                    destination.write(chunk)

                if total_size == 0:
                    raise ValueError("Empty files are not allowed.")

            return storage_key, total_size

        except Exception:
            file_path.unlink(missing_ok=True)
            raise

        finally:
            await file.close()

    def delete_file(self, storage_key: str):
        """Delete a stored file safely."""

        if not re.fullmatch(r"[a-f0-9]{32}\.bin", storage_key):
            raise ValueError("Invalid storage key.")

        file_path = (self.upload_dir / storage_key).resolve()

        if file_path.parent != self.upload_dir:
            raise ValueError("Invalid storage path.")

        file_path.unlink(missing_ok=True)


local_storage = LocalStorage()
