# Health Check API – Assignment 1 (Cloud Computing)

This project implements a **cloud-native health check API** using **FastAPI**, **PostgreSQL**, and **SQLAlchemy (async)**.  
It satisfies the requirements of Assignment 1 by providing a `GET /healthz` endpoint with strict HTTP compliance.

---

## 📦 Requirements

- **Python** 3.10+  
- **PostgreSQL** 14+ (17 in this setup)  
- **pip/venv** for Python environment  

Python dependencies (see `requirements.txt`):

fastapi==0.104.1
uvicorn[standard]==0.24.0
sqlalchemy==2.0.23
asyncpg==0.30.0
pydantic-settings==2.0.3
python-dotenv==1.0.0
greenlet

---

## ⚙️ Setup & Run

1. **Clone / unzip project**  
   ```bash
   cd <project-folder>

2. Create and activate virtual environment
   
    python -m venv venv
    .\venv\Scripts\Activate.ps1

3. Install dependencies

    pip install -r requirements.txt

4. Configure database
    Create a database in PostgreSQL:

    CREATE DATABASE healthcheck_db;
    DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/healthcheck_db
    HOST=127.0.0.1
    PORT=8080

5. Run the application
   python main.py

API Endpoints
1. GET /healthz

Purpose: Readiness/liveness check. Inserts a row into health_checks table.

Responses:
200 OK → DB insert successful (healthy)
400 Bad Request → Request contains payload, query params, or unauthorized headers
503 Service Unavailable → DB insert failed (e.g., database down)

2. Non-GET /healthz (POST, PUT, PATCH, DELETE)

Purpose: Enforce HTTP compliance.

Response:
405 Method Not Allowed → Only GET is supported (Allow: GET in headers)

3. Any other path (e.g. /wrongurl)

Response:
400 Bad Request → Invalid URL

Table: health_checks

| Column           | Type            | Constraints                          | Description                     |
| ---------------- | --------------- | ------------------------------------ | ------------------------------- |
| `check_id`       | BIGINT          | PRIMARY KEY, AUTO INCREMENT          | Unique ID for each health check |
| `check_datetime` | TIMESTAMP (UTC) | NOT NULL, DEFAULT CURRENT\_TIMESTAMP | Time of health check insertion  |