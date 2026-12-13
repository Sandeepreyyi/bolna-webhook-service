
import pytest
import pytest_asyncio

from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)

from app.main import app
from app.core.config import settings
from app.database.session import Base, get_db

# Import models so their tables are registered in Base.metadata
from app.models.call_event_log import CallEventLog
from app.models.call_records import CallRecord


@pytest_asyncio.fixture
async def client():

    if not settings.TEST_DATABASE_URL:
        raise RuntimeError("TEST_DATABASE_URL is not configured")

    # Create a separate engine for testing
    test_engine = create_async_engine(
        settings.TEST_DATABASE_URL,
        pool_pre_ping=True
    )

    TestSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    app.state.test_session_factory = TestSessionLocal

    # Create database tables before running tests
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    # Override the application's database dependency
    async def override_get_db():
        async with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    # Create an HTTPX test client
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as test_client:
        yield test_client

    # Restore the original dependency
    app.dependency_overrides.clear()

    # Remove test tables after tests
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await test_engine.dispose()
