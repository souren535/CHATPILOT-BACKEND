
from app.storage.local_storage import local_storage


async def store_uploaded_file(file, max_size_mb=None):
    return await local_storage.save_file(
        file,
        max_size_mb=max_size_mb,
    )

def remove_stored_file(storage_key: str):
    local_storage.delete_file(storage_key) 
