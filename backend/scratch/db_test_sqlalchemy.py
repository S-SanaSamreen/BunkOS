import asyncio
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app.core.database import engine

async def main():
    try:
        async with engine.begin() as conn:
            await conn.execute('SELECT 1')
        print('✅ DB connection successful')
    except Exception as e:
        print('❌ DB connection failed:', e)

if __name__ == '__main__':
    asyncio.run(main())
