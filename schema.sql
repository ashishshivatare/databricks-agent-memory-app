-- =============================================================================
-- schema.sql - Run this in the Lakebase SQL Editor BEFORE deploying the app.
-- =============================================================================

-- 1. Enable the Databricks authentication extension
CREATE EXTENSION IF NOT EXISTS databricks_auth;

-- 2. Create a Postgres role for the app's service principal
--    Replace <DATABRICKS_CLIENT_ID> with your app's client ID (UUID).
SELECT databricks_create_role('<DATABRICKS_CLIENT_ID>', 'SERVICE_PRINCIPAL');

-- 3. Grant database-level permissions
GRANT CONNECT ON DATABASE databricks_postgres TO "<DATABRICKS_CLIENT_ID>";
GRANT CREATE, USAGE ON SCHEMA public TO "<DATABRICKS_CLIENT_ID>";

-- 4. Create the agent memory tables
-- ---------------------------------

-- conversations: one row per chat session
CREATE TABLE IF NOT EXISTS conversations (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL DEFAULT 'New conversation',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- messages: individual messages within a conversation
CREATE TABLE IF NOT EXISTS messages (
    id              SERIAL PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content         TEXT NOT NULL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- memories: long-term facts extracted from conversations
CREATE TABLE IF NOT EXISTS memories (
    id              SERIAL PRIMARY KEY,
    conversation_id TEXT,
    key             TEXT NOT NULL,
    value           TEXT NOT NULL,
    source          TEXT DEFAULT 'extracted',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at      TIMESTAMP,
    CONSTRAINT uq_memory_key UNIQUE (key)
);

-- Create indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages(conversation_id, created_at);

CREATE INDEX IF NOT EXISTS idx_memories_key
    ON memories(key);

-- 5. Grant table permissions to the service principal
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE conversations TO "<DATABRICKS_CLIENT_ID>";
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE messages TO "<DATABRICKS_CLIENT_ID>";
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE memories TO "<DATABRICKS_CLIENT_ID>";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "<DATABRICKS_CLIENT_ID>";
