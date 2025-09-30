import os
import uvicorn

# Only set DATABASE_URL if it's not already set (allows CI to override)
if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = "postgresql+asyncpg://postgres:Tushar28@localhost:5432/healthcheck_test_db"

# Now import and run the app
from main import app
from database import settings

if __name__ == "__main__":
    print(f"Starting test server with database: {settings.database_url}")
    print(f"Server running on: http://{settings.host}:{settings.port}")
    print("=" * 60)
    uvicorn.run(app, host=settings.host, port=settings.port)