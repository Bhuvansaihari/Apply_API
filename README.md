# Apply API - Webhook Listener

FastAPI application that listens to Supabase webhooks for the `cand_job_matching` table and executes SQL Server stored procedures when certain conditions are met.

## Features

- **Webhook Processing**: Listens to Supabase webhook events for `cand_job_matching` table
- **Smart Filtering**: Only processes events where `similarity_score >= 0.7`
- **Data Integration**: Fetches candidate data from `auto_apply_cand` table
- **Stored Procedure Execution**: Executes `Usp_SC_JobSeeker_IU_ApplyJob` stored procedure on SQL Server
- **Application Tracking**: Automatically inserts records into `job_application_tracking` table
- **Connection Pooling**: Efficient SQL Server connection management (5-20 connections)
- **Async Operations**: Non-blocking I/O for high concurrency
- **Retry Logic**: Automatic retry with exponential backoff for transient failures
- **Production Ready**: Handles 5000+ candidates with high reliability

## Architecture

```
Supabase Webhook → FastAPI → Validation → Supabase (fetch candidate) 
                                    ↓
                            SQL Server (stored procedure)
                                    ↓
                            Supabase (tracking insert)
```

## Setup

### 1. Prerequisites

- Python 3.9+ (required for `asyncio.to_thread()`)
- ODBC Driver 18 for SQL Server
- Supabase account with service role key
- SQL Server access

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the root directory:

```env
# Supabase Configuration
SUPABASE_URL=your_supabase_url
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key

# SQL Server Configuration
SQL_SERVER_HOST=your_sql_server_host
SQL_SERVER_DATABASE=your_database_name
SQL_SERVER_USER=your_username
SQL_SERVER_PASSWORD=your_password
SQL_SERVER_PORT=1433
SQL_SERVER_DRIVER=ODBC Driver 18 for SQL Server

# Connection Pool Configuration
SQL_SERVER_POOL_MIN=5
SQL_SERVER_POOL_MAX=20

# Retry Configuration
RETRY_MAX_ATTEMPTS=3
RETRY_INITIAL_DELAY=1.0
RETRY_MAX_DELAY=60.0
RETRY_EXPONENTIAL_BASE=2.0

# Application Configuration
LOG_LEVEL=INFO
```

### 4. SQL Server Driver

Ensure you have **ODBC Driver 18 for SQL Server** installed:

- **Windows**: Download from [Microsoft](https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server)
- **Linux**: `sudo apt-get install msodbcsql18` (Ubuntu/Debian)
- **macOS**: `brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release`

### 5. Run the Application

**Development mode:**
```bash
python main.py
```

**Production mode (using uvicorn):**
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

**Using Gunicorn (recommended for production):**
```bash
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

## API Endpoints

### Health Check

- `GET /` - Basic health check
- `GET /health` - Detailed health check with version info

### Webhook Endpoint

- `POST /webhook/cand-job-matching` - Receives Supabase webhook events

**Request Body:**
```json
{
  "type": "INSERT",
  "table": "cand_job_matching",
  "record": {
    "matching_id": 1,
    "cand_id": 123,
    "requirement_id": "456",
    "similarity_score": 0.85,
    "match_reason": "High skill match",
    "matched_skills": ["Python", "FastAPI", "SQL"],
    "matched_at": "2025-01-20T10:00:00Z",
    "is_active": true
  }
}
```

**Response:**
```json
{
  "success": true,
  "message": "Stored procedure executed successfully",
  "matching_id": 1,
  "cand_id": 123,
  "requirement_id": "456",
  "similarity_score": 0.85,
  "selection_id": null,
  "application_id": 14
}
```

## Supabase Webhook Configuration

1. Go to your Supabase project dashboard
2. Navigate to Database → Webhooks
3. Create a new webhook with:
   - **Name**: `cand_job_matching_webhook`
   - **Table**: `cand_job_matching`
   - **Events**: `INSERT`
   - **HTTP Request**: `POST`
   - **URL**: `https://your-domain.com/webhook/cand-job-matching`
   - **HTTP Headers**: (optional) Add authentication headers if needed

## Processing Flow

1. **Webhook Received**: FastAPI receives INSERT event from Supabase
2. **Validation**: Checks event type and table name
3. **Similarity Check**: Validates `similarity_score >= 0.7`
4. **Fetch Candidate**: Retrieves candidate data from `auto_apply_cand` table
5. **Execute Stored Procedure**: Calls `Usp_SC_JobSeeker_IU_ApplyJob` on SQL Server
6. **Track Application**: Inserts/updates record in `job_application_tracking` table
7. **Response**: Returns success/failure status

## Performance & Reliability

### Capacity

- **Concurrent Requests**: 100-200 (with async operations)
- **Throughput**: 50-100 requests/second
- **Connection Pool**: 5-20 SQL Server connections
- **Retry Logic**: Automatic retry with exponential backoff (3 attempts)

### Test Results

Based on reliability testing:
- **Success Rate**: 98.9%+ (100% for valid requests)
- **Average Response Time**: ~3 seconds
- **Median Response Time**: ~2 seconds
- **95th Percentile**: ~11 seconds
- **Handles**: 5000+ candidates efficiently

### Retry Logic

The system automatically retries transient failures:
- **Retryable Errors**: Connection errors, timeouts, network issues, deadlocks
- **Non-Retryable Errors**: Foreign key violations, syntax errors, authentication failures
- **Backoff Strategy**: Exponential backoff (1s, 2s, 4s) with jitter

## Testing

### Quick Test

```bash
python test_quick.py
```

### Full Reliability Test Suite

```bash
python test_reliability.py
```

The test suite includes:
- Health check validation
- Different similarity score scenarios
- Concurrent request testing (50-100 requests)
- Burst load testing (20 simultaneous requests)
- Sustained load testing (5 req/s for 10 seconds)
- High concurrency stress test (100 requests, 20 concurrent)

**Update test data** in `test_reliability.py`:
```python
TEST_CAND_ID = 2928  # Replace with valid cand_id
TEST_REQUIREMENT_ID = "1001"  # Replace with valid requirement_id
```

## Project Structure

```
Apply_API/
├── main.py                 # FastAPI application and routes
├── config.py              # Configuration management
├── models.py              # Pydantic models
├── database.py            # Database connections (Supabase & SQL Server)
├── services.py            # Business logic and webhook processing
├── retry_utils.py         # Retry logic with exponential backoff
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables (not in git)
├── .gitignore            # Git ignore rules
├── test_quick.py         # Quick test script
├── test_reliability.py    # Comprehensive test suite
└── README.md             # This file
```

## Configuration Options

### Connection Pool

- `SQL_SERVER_POOL_MIN`: Minimum connections in pool (default: 5)
- `SQL_SERVER_POOL_MAX`: Maximum connections in pool (default: 20)

### Retry Configuration

- `RETRY_MAX_ATTEMPTS`: Maximum retry attempts (default: 3)
- `RETRY_INITIAL_DELAY`: Initial delay in seconds (default: 1.0)
- `RETRY_MAX_DELAY`: Maximum delay in seconds (default: 60.0)
- `RETRY_EXPONENTIAL_BASE`: Exponential backoff base (default: 2.0)

### Logging

- `LOG_LEVEL`: Logging level (DEBUG, INFO, WARNING, ERROR) (default: INFO)

## Error Handling

The system handles various error scenarios:

- **Invalid Webhook Type**: Returns error, doesn't process
- **Low Similarity Score**: Returns success but skips processing
- **Missing Candidate**: Returns error, doesn't execute stored procedure
- **Database Errors**: Retries automatically (transient errors)
- **Foreign Key Violations**: Logs warning, doesn't retry
- **Connection Failures**: Retries with exponential backoff

## Monitoring

### Logs

The application logs all operations:
- Webhook receipt and processing
- Database operations
- Stored procedure execution
- Retry attempts
- Errors and warnings

### Health Checks

Monitor the `/health` endpoint to ensure the service is running:
```bash
curl http://localhost:8000/health
```

## Production Deployment

### Recommended Setup

1. **Use Gunicorn** with multiple workers:
   ```bash
   gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker
   ```

2. **Set up reverse proxy** (Nginx/Traefik) for SSL termination

3. **Use process manager** (systemd, supervisor, PM2) for auto-restart

4. **Monitor logs** and set up alerts for errors

5. **Configure connection pool** based on your SQL Server capacity

6. **Set appropriate retry settings** based on your network conditions

### Environment Variables

Ensure all production environment variables are set securely (use secrets management).

## Troubleshooting

### Common Issues

1. **Connection Pool Exhausted**
   - Increase `SQL_SERVER_POOL_MAX`
   - Check SQL Server connection limits

2. **Slow Response Times**
   - Check stored procedure execution time
   - Monitor database performance
   - Consider increasing connection pool

3. **Retry Failures**
   - Check network connectivity
   - Verify SQL Server availability
   - Review error logs for specific issues

4. **Foreign Key Violations**
   - Ensure `requirement_id` exists in `parsed_requirements` table
   - Ensure `matching_id` exists in `cand_job_matching` table
   - Verify `cand_id` exists in `auto_apply_cand` table

## License

[Add your license here]

## Support

For issues and questions, please [create an issue](https://github.com/your-repo/issues) or contact the development team.
