import sys, os, asyncio, asyncpg
# Add project root to PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app.core.config import settings

async def main():
    try:
        dsn = f"postgresql://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}@{settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}?sslmode=require"
        conn = await asyncpg.connect(dsn)
        await conn.execute('SELECT 1')
        result = "✅ Connected"
        await conn.close()
    except Exception as e:
        result = f"❌ Connection failed: {e}"
    # write to file
    out_path = os.path.abspath(os.path.join(os.path.dirname(__file__), 'db_test_result.txt'))
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(result)
    print(result)

if __name__ == '__main__':
    asyncio.run(main())
