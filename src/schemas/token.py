from pydantic import BaseModel, Field, field_validator
from datetime import datetime, timezone, timedelta
from enum import Enum
import hashlib
import secrets


class DeviceType(str, Enum):
    
    browser = "browser"
    mobile  = "mobile"
    desktop = "desktop"
    tablet  = "tablet"
    unknown = "unknown"


class RefreshTokenCreate(BaseModel):
    
    user_id:     int
    device_type: DeviceType = DeviceType.unknown
    device_name: str | None = Field(None, max_length=255)
    user_agent:  str | None = Field(None, max_length=512)
    ip:          str | None = None
    parent_id:   int  | None = None
    family_id:   str  | None = None  # None = nova sessão, gera um novo UUID no insert
    expires_at:  datetime    = Field(
        default_factory=lambda: datetime.now(timezone.utc) + timedelta(days=30)
    )

    # gerados automaticamente, não vêm do cliente
    token:       str = Field(default_factory=lambda: secrets.token_urlsafe(64))
    token_hash:  str = ""

    model_config = {"str_strip_whitespace": True}

    def model_post_init(self, __context):
        self.token_hash = hashlib.sha256(self.token.encode()).hexdigest()

    @field_validator("ip")
    @classmethod
    def validate_ip(cls, v):
        if v is None:
            return v
        import ipaddress
        try:
            ipaddress.ip_address(v)
        except ValueError:
            raise ValueError(f"IP inválido: {v}")
        return v

    @field_validator("expires_at")
    @classmethod
    def must_be_future(cls, v):
        if v <= datetime.now(timezone.utc):
            raise ValueError("expires_at deve ser uma data futura")
        return v

    def is_rotation(self) -> bool:
        """Verifica se é uma rotação (tem pai) ou login novo"""
        return self.parent_id is not None