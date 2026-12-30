import asyncio
import os
import getpass
import asyncpg
from dotenv import load_dotenv
from configs.auth import hash_password

load_dotenv()


async def main():
    username = input("Username: ").strip()
    if not username:
        print("Username required.")
        return

    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Confirm: "):
        print("Passwords do not match.")
        return
    if len(password) < 8:
        print("Use at least 8 characters.")
        return

    conn = await asyncpg.connect(
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
    )

    try:
        user_id = await conn.fetchval(
            "INSERT INTO users (user_name, hashed_password) VALUES ($1, $2) RETURNING user_id;",
            username, hash_password(password)
        )
        print(f"Created {username} ({user_id})")
    except asyncpg.UniqueViolationError:
        print(f"'{username}' already exists.")
    finally:
        await conn.close()


asyncio.run(main())