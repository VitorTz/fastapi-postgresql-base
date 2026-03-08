from src.schemas.token import RefreshTokenCreate
from asyncpg import Connection
from typing import Literal
from src import types


RevokeReason = Literal['logout', 'logout_all', 'stolen', 'expired', 'rotated']


async def register_token(token: RefreshTokenCreate, conn: Connection):
    await conn.execute(
        """
        INSERT INTO refresh_tokens (
            user_id,
            token_hash,
            parent_id,
            family_id,
            device_type,
            device_name,
            user_agent,
            ip,
            expires_at
        ) VALUES (
            $1, $2, $3,
            COALESCE($4::UUID, uuid_generate_v7()),
            $5::device_type,
            $6, $7, $8::INET, $9
        )
        """,
        token.user_id,
        token.token_hash,
        token.parent_id,
        token.family_id,
        token.device_type.value,
        token.device_name,
        token.user_agent,
        token.ip,
        token.expires_at,
    )


async def revoke_refresh_token_family(
    family_id: types.TokenType, 
    conn: Connection,
    reason: RevokeReason = "logout"
):
    await conn.execute(
        """
            UPDATE 
                refresh_tokens
            SET 
                revoked_at = NOW(), 
                revoke_reason = $1
            WHERE 
                family_id = $2
                AND revoked_at IS NULL;
        """,
        reason,
        family_id
    )

    
async def active_user_sessions(user_id: types.TokenType, conn: Connection) -> list[dict]:
    rows = await conn.fetch(
        """
            SELECT 
                device_type, 
                device_name, 
                ip, 
                created_at, 
                expires_at
            FROM 
                refresh_tokens
            WHERE 
                user_id = $1
                AND revoked_at IS NULL
                AND expires_at > NOW()
            ORDER BY 
                created_at DESC;
        """,
        user_id
    )
    return [dict(r) for r in rows]


async def revoke_all_user_sessions(
    user_id: types.UUIDType, 
    conn: Connection, 
    reason: RevokeReason = "logout_all"
):
    await conn.execute(
        """
            UPDATE 
                refresh_tokens
            SET 
                revoked_at = NOW(), 
                revoke_reason = $1
            WHERE 
                user_id = $2
                AND revoked_at IS NULL;
        """,
        reason,
        user_id
    )