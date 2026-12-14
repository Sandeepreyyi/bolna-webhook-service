# Bolna Webhook Service

A FastAPI-based webhook processing service that receives call-status events, stores event history, and maintains the latest state of each call using PostgreSQL.

## 1. Project Overview

This service processes call-status webhook events from an external telephony provider.

### Features

- Receives call-status webhook events.
- Maintains the current status of each call.
- Stores webhook event history.
- Prevents duplicate event processing using unique event IDs.
- Handles out-of-order events using event timestamps.
- Validates call lifecycle transitions.
- Prevents completed or failed calls from transitioning back to non-terminal states.
- Retrieves the latest status of a call.
- Validates incoming webhook payloads.
- Uses database transactions for consistent event processing.
- Returns structured success and error responses.

## 2. Technology Stack

| Technology | Purpose |
| ---------- | ------- |
| Python | Backend programming language |
| FastAPI | REST API framework |
| PostgreSQL | Relational database |
| SQLAlchemy | ORM and database operations |
| Alembic | Database migrations |
| Pydantic | Request and response validation |
| Pytest | Automated testing |
| HTTPX | API testing |

## 3. Project Architecture

The application follows a layered architecture:

- **Routes:** Handle incoming HTTP requests.
- **Schemas:** Validate request and response data.
- **Services:** Implement webhook processing and business logic.
- **Models:** Define database tables and relationships.
- **Database:** Manage PostgreSQL connections and sessions.

### Database Design

The application uses two main tables:

**call_records**

Stores the latest state of each call.

- `id`
- `call_id`
- `status`
- `latest_event_timestamp`
- `created_at`
- `updated_at`

**call_event_logs**

Stores the history of received webhook events.

- `id`
- `event_id`
- `call_id`
- `status`
- `event_timestamp`
- `metadata`
- `received_at`

A call can have multiple event records, while only one current call record is maintained for each `call_id`.

## 4. Installation and Environment Setup

### Prerequisites

- Python
- PostgreSQL
- pip

### Step 1: Clone the Repository

```bash
git clone https://github.com/Sandeepreyyi/bolna-webhook-service.git
cd bolna-webhook-service
```
OR

**Note:** Cloning the GitHub repository is not required to run the application when using the submitted ZIP file. The GitHub repository is provided for code review and commit history.

### Step 2: Create a Virtual Environment

**Windows:**

```powershell
python -m venv venv
venv\Scripts\activate
```

**Linux / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as a reference.

## 5. PostgreSQL Database Configuration

Create the development and test databases in PostgreSQL:

```sql
CREATE DATABASE bolna_webhook_db;

CREATE DATABASE bolna_webhook_test_db;
```

### Database Connection Types

| Variable | Driver | Purpose |
| -------- | ------ | ------- |
| `DATABASE_URL` | asyncpg | Asynchronous FastAPI database operations |
| `SYNC_DATABASE_URL` | psycopg2 | Synchronous Alembic migrations |
| `TEST_DATABASE_URL` | asyncpg | Automated testing |

The application and Alembic use separate database drivers but connect to the same development database.

### Run Database Migrations

Apply the existing migrations:

```bash
alembic upgrade head
```

Check the current migration revision:

```bash
alembic current
```

View migration history:

```bash
alembic history
```

To generate a migration after modifying SQLAlchemy models:

```bash
alembic revision --autogenerate -m "migration description"
```

## 6. Running the Application

Start the FastAPI application:

```bash
uvicorn app.main:app --reload
```

The application will be available at:

`http://127.0.0.1:8000`

### Interactive API Documentation

Swagger UI:

`http://127.0.0.1:8000/docs`

## 7. API Documentation

### 1. Receive Call Status Webhook

**Endpoint:** `POST /webhooks/calls`

Receives and processes call-status events.

**Request Body:**

```json
{
  "event_id": "evt_001",
  "call_id": "call_001",
  "status": "initiated",
  "timestamp": "2024-01-15T10:00:00Z",
  "metadata": {}
}
```

**Supported Status Values:**

- `initiated`
- `ringing`
- `in-progress`
- `completed`
- `failed`

**Successful Response – HTTP 200:**

```json
{
  "message": "Call status updated successfully",
  "event_id": "evt_001",
  "call_id": "call_001",
  "status": "initiated"
}
```

The response `status` represents the current call status after processing, not necessarily the incoming event status. For example, an older event does not overwrite a newer call state.

**Error Response – HTTP 400:**

The API returns an error when a duplicate event is received or an invalid call lifecycle transition is attempted.

Example: Duplicate event

```json
{
  "message": "This webhook event has already been processed. Duplicate event submissions are not allowed."
}
```

Example: Call already completed

```json
{
  "message": "This call has already been completed. Its status cannot be changed by subsequent webhook events."
}
```

Example: Call already failed

```json
{
  "message": "This call has already failed. Its status cannot be changed by subsequent webhook events."
}
```

**Validation Error – HTTP 422:**

The API returns the actual validation message for an invalid or missing request field.

```json
{
  "message": "Field required"
}
```

### 2. Retrieve Current Call Status

**Endpoint:** `GET /calls/{call_id}`

Retrieves the latest known status of a call.

**Example Request:**

```http
GET /calls/call_001
```

**Successful Response – HTTP 200:**

```json
{
  "call_id": "call_001",
  "status": "completed",
  "latest_event_timestamp": "2024-01-15T10:05:00Z"
}
```

**Not Found Response – HTTP 404:**

```json
{
  "message": "Call not found"
}
```

### 3. Health Check APIs

| Method | Endpoint | Description |
| ------ | -------- | ----------- |
| GET | `/health` | Checks application health |
| GET | `/health/db` | Checks database connectivity |

## 8. Testing

The project uses a separate PostgreSQL database for automated testing.

### Test Database Configuration

Configure `TEST_DATABASE_URL` in `.env`:

```env
TEST_DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/bolna_webhook_test_db
```

**Important:** Use a dedicated test database. The test fixture creates and drops tables during its execution.

### Run the Test Suite

Activate the virtual environment:

```powershell
venv\Scripts\activate
```

Run all tests:

```bash
pytest -v
```

Run a specific test file:

```bash
pytest -v test_suit/test_call_webhook.py
```

```bash
pytest -v test_suit/test_call_details.py
```

Run an individual test:

```bash
pytest -v test_suit/test_call_webhook.py::test_normal_webhook_processing
```

### Test Database Isolation

The test fixture:

1. Creates an asynchronous SQLAlchemy engine for the test database.
2. Creates the required database tables.
3. Overrides the application's `get_db` dependency.
4. Sends API requests using HTTPX ASGI transport.
5. Removes test tables after the fixture completes.
6. Disposes of the test engine.

The latest test run completed successfully with **13 passed tests**.

## 9. Key Design Decisions

### Idempotency

- Uses `event_id` as the unique identifier for each webhook event.
- Performs an application-level duplicate check.
- Uses a database UNIQUE constraint to prevent duplicate event insertion.
- Handles concurrent duplicate insertion using `IntegrityError`.
- Returns HTTP 400 when an already-processed event is submitted again.

### Out-of-Order Event Processing

- Uses the provider-supplied event timestamp to determine event order.
- Updates the current call state only when the incoming event timestamp is newer.
- Retains older events in event history without allowing them to overwrite the current state.
- Returns the current call status in the successful webhook response.

### Call Lifecycle Validation

The service validates status transitions before updating the current call state.

Allowed transitions:

| Current Status | Allowed Next Statuses |
| -------------- | --------------------- |
| `initiated` | `ringing`, `in-progress`, `completed`, `failed` |
| `ringing` | `in-progress`, `completed`, `failed` |
| `in-progress` | `completed`, `failed` |
| `completed` | None |
| `failed` | None |

- `completed` and `failed` are treated as terminal states.
- A call cannot transition from a terminal state back to a non-terminal state.
- Invalid lifecycle transitions return HTTP 400.
- Rejected lifecycle transitions are not inserted into the event log.
- Older events are retained in event history but do not update the current call state.

These transition rules should be aligned with the telephony provider's actual lifecycle contract.

### Database Transactions

Uses SQLAlchemy transactions to process event insertion and current-state updates together.

```python
async with db.begin():
    # Event insertion and call state update
```

If an operation fails, the transaction is rolled back.

### Database Design

- `call_event_logs` maintains webhook event history.
- `call_records` maintains the latest known state of each call.

## 10. Future Improvements

The following improvements can make the service more robust and production-ready:

1. **Atomic Duplicate Handling**

   - Use PostgreSQL `ON CONFLICT DO NOTHING` instead of exception-based duplicate handling.

2. **Row-Level Locking**

   - Introduce `SELECT FOR UPDATE` to protect concurrent updates to the same call record.

3. **Safe Concurrent Call Creation**

   - Use atomic database operations to avoid conflicts when multiple events create the same call record simultaneously.

4. **Improved Concurrency Testing**

   - Add tests for concurrent events with different event IDs targeting the same call.

5. **Webhook Signature Verification**

   - Validate webhook signatures to ensure events originate from the trusted provider.

6. **Global Unhandled Exception Handling**
   - Add centralized handling for unexpected server-side exceptions and consistent error logging.

7. **Authenticated Swagger Documentation**
   - Protect Swagger UI and API documentation endpoints with username and password authentication.

8. **API Versioning**
   - Introduce API versioning, such as `/api/v1/`, to support future API changes without breaking existing clients.

9. **Observability**
   - Introduce structured logging, monitoring, and error tracking.

10. **Retry and Failure Handling**
    - Introduce retry policies and dead-letter handling for failed webhook processing.

11. **Audit Trail**
    - Implement a dedicated audit trail table to maintain a complete history of call status changes, including previous status, new status, event timestamp, and event details.

## 11. Known Gaps and Limitations

- Concurrent duplicate event delivery is handled using the unique event ID constraint, but concurrent updates involving different events for the same call are not fully protected.
- Concurrent creation of the same call record is not fully protected.
- Equal event timestamps do not have a dedicated tie-breaking strategy.
- Reusing an existing `event_id` with a different `call_id` is not explicitly rejected.
- The lifecycle transition rules may need adjustment based on the provider's actual event contract.
- Webhook signature verification is not implemented.
- Unexpected server-side exception handling is not fully implemented.
- Swagger documentation is not protected by username and password authentication.
- API versioning is not implemented.
- Retry policies and dead-letter handling are not implemented.

These limitations are documented as potential improvements and are outside the current assignment implementation scope.

## 12. Requirement Clarifications

### Failed Call Retry Handling

The requirements do not specify whether a failed call can be restarted. Therefore, both `completed` and `failed` are treated as terminal states, and retries require a new `call_id`.