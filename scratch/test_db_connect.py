import asyncio, asyncpg, os, sys
from app.core.config import settings

async def main():
    try:
        conn = await asyncpg.connect(settings.database_url)
        print('Connected successfully')
        await conn.close()
    except Exception as e:
        print('Connection failed:', e)

if __name__ == '__main__':
    asyncio.run(main())
