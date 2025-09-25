# Cloud-Native Web Application - Assignment 2

A RESTful web API built with cloud-native principles, featuring user management, product management, and comprehensive authentication/authorization.

## Overview

This application implements a multi-tier cloud-native web API that provides:

- **User Management**: Account creation, authentication, and profile management
- **Product Management**: CRUD operations for product inventory with user ownership
- **Health Monitoring**: Database connectivity monitoring for load balancers
- **Security**: BCrypt password hashing with HTTP Basic Authentication

## Architecture

### Project Structure

```
├── main.py                     # Application entry point
├── database.py                 # Database configuration & connection
├── models/                     # SQLAlchemy ORM models
│   ├── __init__.py
│   ├── base.py                # Base model class
│   ├── user.py                # User model
│   ├── product.py             # Product model
│   └── health_check.py        # Health check model
├── schemas/                    # Pydantic request/response models
│   ├── __init__.py
│   ├── user.py                # User API schemas
│   └── product.py             # Product API schemas
├── routers/                    # FastAPI route handlers
│   ├── __init__.py
│   ├── health.py              # Health check endpoints
│   ├── user.py                # User management endpoints
│   └── product.py             # Product management endpoints
├── auth/                       # Authentication & authorization
│   ├── __init__.py
│   ├── basic_auth.py          # HTTP Basic Auth implementation
│   └── password_utils.py      # BCrypt password utilities
├── core/                       # Core utilities
│   ├── __init__.py
│   └── exceptions.py          # Error handling utilities
├── requirements.txt            # Python dependencies
├── .env                       # Environment variables
├── .gitignore                 # Git ignore rules
└── README.md                  # This file
```

## Technology Stack

- **Programming Language**: Python 3.9+
- **Web Framework**: FastAPI (async/await support)
- **Database**: PostgreSQL 14+ with asyncpg driver
- **ORM**: SQLAlchemy 2.0 (async)
- **Authentication**: HTTP Basic Authentication
- **Password Hashing**: BCrypt with salt
- **Validation**: Pydantic for request/response validation
- **Server**: Uvicorn ASGI server

## API Endpoints

### Health Check

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| GET    | `/healthz` | Database connectivity check | No |

### User Management

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| POST   | `/v1/user` | Create user account | No |
| GET    | `/v1/user/{userId}` | Get user information | Yes (self only) |
| PUT    | `/v1/user/{userId}` | Update user information | Yes (self only) |

### Product Management

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| POST   | `/v1/product` | Create product | Yes |
| GET    | `/v1/product/{productId}` | Get product information | No |
| PUT    | `/v1/product/{productId}` | Update product (complete) | Yes (owner only) |
| PATCH  | `/v1/product/{productId}` | Update product (partial) | Yes (owner only) |
| DELETE | `/v1/product/{productId}` | Delete product | Yes (owner only) |

## Setup Instructions

### Prerequisites

- Python 3.9 or higher
- PostgreSQL 14 or higher
- Git

### Database Setup

1. **Install PostgreSQL** and ensure it's running
2. **Create the application database**:
   ```sql
   -- Connect as postgres user
   psql -U postgres
   
   -- Create database
   CREATE DATABASE healthcheck_db;
   
   -- Create user (optional)
   CREATE USER app_user WITH PASSWORD 'your_password';
   GRANT ALL PRIVILEGES ON DATABASE healthcheck_db TO app_user;
   ```

### Application Setup

1. **Clone the repository** (or extract submission zip)
   ```bash
   git clone <repository-url>
   cd cloud-native-webapp
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   
   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   # Copy example environment file
   cp .env.example .env
   
   # Edit .env with your database credentials
   ```

5. **Run the application**
   ```bash
   python main.py
   ```

The application will start on `http://127.0.0.1:8080` and automatically create database tables.

## Configuration

### Environment Variables

Create a `.env` file in the project root:

```env
# Database Configuration
DATABASE_URL=postgresql+asyncpg://postgres:your_password@localhost:5432/healthcheck_db

# Server Configuration  
HOST=127.0.0.1
PORT=8080
```

### Configuration Options

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:Tushar28@localhost:5432/healthcheck_db` | PostgreSQL connection string |
| `HOST` | `127.0.0.1` | Server bind address |
| `PORT` | `8080` | Server port |

## Security Features

### Authentication

- **Method**: HTTP Basic Authentication only
- **Format**: `Authorization: Basic base64(username:password)`
- **Scope**: Required for all user/product modification endpoints

### Password Security

- **Hashing**: BCrypt with automatic salt generation
- **Strength Requirements**:
  - Minimum 8 characters
  - At least one uppercase letter
  - At least one lowercase letter  
  - At least one digit
- **Protection**: Passwords never included in API responses

### Authorization

- **User Access**: Users can only access/modify their own account data
- **Product Ownership**: Users can only modify/delete products they created
- **Public Access**: Product information is publicly readable

### Input Validation

- **Email Validation**: Only valid email addresses accepted as usernames
- **Data Sanitization**: Input strings trimmed and validated
- **Constraint Enforcement**: Database-level constraints for data integrity

## Database Schema

### Users Table

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Unique user identifier |
| `username` | VARCHAR(255) | UNIQUE, NOT NULL | User's email address |
| `password` | VARCHAR(255) | NOT NULL | BCrypt hashed password |
| `first_name` | VARCHAR(100) | NOT NULL | User's first name |
| `last_name` | VARCHAR(100) | NOT NULL | User's last name |
| `account_created` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Account creation timestamp |
| `account_updated` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Last update timestamp |

### Products Table

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | INTEGER | PRIMARY KEY, AUTO_INCREMENT | Unique product identifier |
| `name` | VARCHAR(255) | NOT NULL | Product name |
| `description` | VARCHAR(1000) | NOT NULL | Product description |
| `sku` | VARCHAR(100) | UNIQUE, NOT NULL | Product SKU |
| `manufacturer` | VARCHAR(255) | NOT NULL | Product manufacturer |
| `quantity` | INTEGER | NOT NULL, CHECK >= 0 | Product quantity |
| `date_added` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Product creation timestamp |
| `date_last_updated` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Last update timestamp |
| `owner_user_id` | INTEGER | FOREIGN KEY REFERENCES users(id) | Product owner |

### Health Checks Table

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `check_id` | BIGINT | PRIMARY KEY, AUTO_INCREMENT | Unique check identifier |
| `check_datetime` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Check execution timestamp |

## Error Handling

### HTTP Status Codes

| Code | Description | When Used |
|------|-------------|-----------|
| 200 | OK | Successful GET requests |
| 201 | Created | Successful resource creation |
| 204 | No Content | Successful PUT/PATCH/DELETE |
| 400 | Bad Request | Invalid input data |
| 401 | Unauthorized | Missing or invalid authentication |
| 403 | Forbidden | Valid auth but insufficient permissions |
| 404 | Not Found | Resource does not exist |
| 405 | Method Not Allowed | Invalid HTTP method |
| 503 | Service Unavailable | Database connectivity issues |

### Error Response Format

```json
{
  "detail": "Error description"
}
```

## Development Notes

### Cloud-Native Features

- **Automated Schema Management**: Database tables created automatically on startup
- **Health Monitoring**: `/healthz` endpoint for container orchestration
- **External Configuration**: All settings configurable via environment variables
- **Stateless Operation**: No server-side session storage
- **Graceful Startup**: Application starts even if database is temporarily unavailable

### API Design Decisions

- **Integer IDs**: Used for better performance and simplicity
- **UTC Timestamps**: All timestamps stored in UTC timezone
- **Username as Email**: Email addresses serve as unique usernames
- **Owner-Only Access**: Users can only modify resources they own
- **Public Product Reads**: Product information is publicly accessible
- **PUT vs PATCH**: PUT requires all fields, PATCH allows partial updates

## Troubleshooting

### Common Issues

**Database Connection Failed**
```bash
# Check PostgreSQL is running
pg_isready -h localhost -p 5432

# Verify database exists
psql -U postgres -l | grep healthcheck_db
```

**Authentication Issues**
- Verify email format in username field
- Check password meets strength requirements
- Ensure Basic Auth header format: `Basic base64(email:password)`

**Permission Denied Errors**
- Users can only access their own data
- Product modifications require ownership
- Check user ID matches authenticated user

### Logs and Debugging

Application logs are written to stdout with the following levels:
- **INFO**: Normal operation events
- **ERROR**: Application errors and exceptions
- **DEBUG**: Detailed execution information (if enabled)

## Dependencies

See `requirements.txt` for complete dependency list:

- `fastapi==0.104.1` - Web framework
- `uvicorn[standard]==0.24.0` - ASGI server
- `sqlalchemy==2.0.35` - Database ORM
- `asyncpg==0.30.0` - PostgreSQL driver
- `bcrypt>=4.0.0` - Password hashing
- `pydantic-settings==2.0.3` - Configuration management
- `email-validator` - Email validation

## Assignment Compliance

This application meets all Assignment 2 requirements:

- ✅ **Technology Stack**: Python + FastAPI + PostgreSQL
- ✅ **Authentication**: HTTP Basic Authentication with BCrypt
- ✅ **Database Integration**: Automated schema management
- ✅ **API Specification**: Compliant with provided Swagger documentation
- ✅ **Error Handling**: Proper HTTP status codes and graceful degradation
- ✅ **Security**: Password protection and access controls
- ✅ **Cloud-Native Design**: Stateless, configurable, monitored