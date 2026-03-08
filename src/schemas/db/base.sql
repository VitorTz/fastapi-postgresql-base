-- ============================================================================
-- DB
-- ============================================================================


-- ============================================================================
-- EXTENSIONS
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "citext";


-- ============================================================================
-- TYPES
-- ============================================================================

DO $$ BEGIN
    CREATE TYPE device_type AS ENUM ('browser', 'mobile', 'desktop', 'tablet', 'unknown');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- ============================================================================
-- FUNCTIONS
-- ============================================================================

CREATE OR REPLACE FUNCTION uuid_generate_v7()
RETURNS uuid
AS $$
DECLARE
    -- Variable to hold the current timestamp in milliseconds
    v_timestamp bigint;
    -- Variable to hold cryptographic random bytes
    v_random_bytes bytea;
    -- Variable to hold the hex string representation
    v_random_hex text;
BEGIN
    -- 1. Extract current epoch time in milliseconds
    v_timestamp := (EXTRACT(EPOCH FROM clock_timestamp()) * 1000)::bigint;
    
    -- 2. Generate 10 random bytes (which translates to 20 hex characters)
    v_random_bytes := gen_random_bytes(10);
    v_random_hex := encode(v_random_bytes, 'hex');
    
    -- 3. Assemble the UUID v7 string components:
    --    - 48 bits: timestamp in hex (padded to 12 chars)
    --    - 4 bits: version identifier ('7')
    --    - 12 bits: random sequence (3 chars)
    --    - 4 bits: variant identifier ('a')
    --    - 60 bits: random sequence (15 chars)
    RETURN (
        lpad(to_hex(v_timestamp), 12, '0') ||
        '7' ||
        substr(v_random_hex, 1, 3) ||
        'a' || 
        substr(v_random_hex, 4, 15)
    )::uuid;
END;
$$ LANGUAGE plpgsql VOLATILE PARALLEL SAFE;

-- ============================================================================
-- TABLES
-- ============================================================================



-- ============================================================================
-- REFRESH TOKENS
CREATE TABLE IF NOT EXISTS refresh_tokens (
    id              BIGINT        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         UUID          NOT NULL,
    token_hash      TEXT          NOT NULL UNIQUE,       -- nunca armazene o token em plain text
    parent_id       BIGINT        REFERENCES refresh_tokens(id) ON DELETE SET NULL,
    family_id       UUID          NOT NULL DEFAULT uuid_generate_v7(), -- rastreia toda a cadeia de rotação

    -- dispositivo
    device_type     device_type   NOT NULL DEFAULT 'unknown',
    device_name     TEXT,                                -- "iPhone 15", "Chrome on Windows"
    user_agent      TEXT,
    ip              INET,

    -- ciclo de vida
    expires_at      TIMESTAMPTZ   NOT NULL,
    used_at         TIMESTAMPTZ,                         -- quando foi trocado por um novo
    revoked_at      TIMESTAMPTZ,
    revoke_reason   TEXT,                                -- 'logout', 'stolen', 'expired', 'rotated'

    created_at      TIMESTAMPTZ   NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_rt_token_hash     ON refresh_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_rt_user_active           ON refresh_tokens(user_id, expires_at DESC) WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_rt_family                ON refresh_tokens(family_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_rt_user_device           ON refresh_tokens(user_id, device_type);
-- ============================================================================




-- ============================================================================
-- LOGS
CREATE TABLE IF NOT EXISTS logs (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    level       VARCHAR(10)  NOT NULL,
    message     TEXT         NOT NULL,
    path        TEXT,
    method      VARCHAR(10),
    status_code SMALLINT,
    duration_ms INT,
    ip          INET,
    user_id     BIGINT,
    stacktrace  TEXT,
    metadata    JSONB,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_log_level CHECK (level IN ('DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL'))
);

CREATE INDEX IF NOT EXISTS idx_logs_created_at  ON logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_logs_level       ON logs(level, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_logs_status_code ON logs(status_code, created_at DESC);

ALTER TABLE logs SET (
    autovacuum_vacuum_scale_factor = 0.05,
    autovacuum_analyze_scale_factor = 0.02,
    toast_tuple_target = 8160
);
-- ============================================================================
