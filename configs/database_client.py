import asyncpg
import json
class DatabaseClient:
    """Wraps methods for use in the app"""

    def __init__(self, pool:asyncpg.Pool):
        self.pool = pool

    async def create_session(self, user_id, session_name=None):
        query = """
            INSERT INTO sessions (user_id, session_name)
            VALUES ($1, $2)
            RETURNING session_id;
        """
        async with self.pool.acquire() as conn:
            session_id = await conn.fetchval(query, user_id, session_name)
        return session_id

    async def save_conversation(self, session_id, agent_type, user_prompt, agent_response, response_efficacy=None):
        query = """
            INSERT INTO conversations (session_id, agent_type, user_prompt, agent_response, response_efficacy)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING prompt_id;
        """
        async with self.pool.acquire() as conn:
            prompt_id = await conn.fetchval(query, session_id, agent_type, user_prompt, agent_response, response_efficacy)
        return prompt_id

    async def get_session_history(self, session_id):
        query = """
            SELECT agent_type, user_prompt, agent_response, response_efficacy, created_at
            FROM conversations
            WHERE session_id = $1
            ORDER BY created_at ASC;
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, session_id)
        return [dict(row) for row in rows]

    async def list_sessions(self, user_id):
        query = """
            SELECT session_id, session_name, created_at
            FROM sessions
            WHERE user_id = $1
            ORDER BY created_at DESC;
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, user_id)
        return [dict(row) for row in rows]

    async def save_pending_plan(self, session_id, plan: dict):
        query = """
            UPDATE sessions
            SET pending_plan = $1
            WHERE session_id = $2;
        """
        async with self.pool.acquire() as conn:
            await conn.execute(query, json.dumps(plan, default=str), session_id)

    async def get_pending_plan(self, session_id):
        query = """
            SELECT pending_plan
            FROM sessions
            WHERE session_id = $1;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, session_id)
        if row and row["pending_plan"]:
            return json.loads(row["pending_plan"])
        return None

    async def clear_pending_plan(self, session_id):
        query = """
            UPDATE sessions
            SET pending_plan = NULL
            WHERE session_id = $1;
        """
        async with self.pool.acquire() as conn:
            await conn.execute(query, session_id)


    # ---------- auth ----------

    async def get_user_by_name(self, user_name):
        query = "SELECT user_id, user_name, hashed_password FROM users WHERE user_name = $1;"
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, user_name)

    async def get_user_by_id(self, user_id):
        query = "SELECT user_id, user_name FROM users WHERE user_id = $1;"
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, user_id)

    async def create_token(self, token, user_id, expires_at):
        query = """
            INSERT INTO auth_tokens (token, user_id, expires_at)
            VALUES ($1, $2, $3);
        """
        async with self.pool.acquire() as conn:
            await conn.execute(query, token, user_id, expires_at)

    async def get_token(self, token):
        query = """
            SELECT token, user_id, expires_at
            FROM auth_tokens
            WHERE token = $1 AND expires_at > now();
        """
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, token)

    async def delete_token(self, token):
        query = "DELETE FROM auth_tokens WHERE token = $1;"
        async with self.pool.acquire() as conn:
            await conn.execute(query, token)

    async def session_belongs_to(self, session_id, user_id) -> bool:
        query = "SELECT 1 FROM sessions WHERE session_id = $1 AND user_id = $2;"
        async with self.pool.acquire() as conn:
            return await conn.fetchval(query, session_id, user_id) is not None