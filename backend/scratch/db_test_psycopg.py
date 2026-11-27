import sys, os, asyncio, asyncpg
# Add project root to PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app.core.config import settings

async def main():
    try:
        dsn = f"postgresql://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}@{settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}?sslmode=require"
        conn = await asyncpg.connect(dsn)
        await conn.execute('SELECT 1')
        print('✅ Connected to DB')
        await conn.close()
    except Exception as e:
        print('❌ Connection failed:', e)

if __name__ == '__main__':
    asyncio.run(main())
