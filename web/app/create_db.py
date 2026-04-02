import asyncio

from web.app.db import engine
from web.app.flow.models import Base


async def create_db() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


if __name__ == "__main__":
    asyncio.run(create_db())
