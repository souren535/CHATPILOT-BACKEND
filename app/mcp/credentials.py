
from cryptography.fernet import Fernet

from app.core.config import settings


def get_fernet() -> Fernet:
    return Fernet(
        settings.MCP_ENCRYPTION_KEY.encode("utf-8")
    )

def encrypt_credential(credentials: dict) -> str:
    import json
    
    serialized = json.dumps(credentials).encode("utf-8")
    
    return get_fernet().encrypt(serialized).decode("utf-8")

def decrypt_credential(encrypted_value: str) -> dict:
    
    import json
    
    decryted = get_fernet().decrypt(
        encrypted_value.encode("utf-8")
    )
    
    return json.loads(decryted.decode("utf-8"))

