# Django Database Connection Retry

A robust Django application that automatically handles database connection failures and retries with intelligent error handling and logging.

## The Problem

Django applications often face database connectivity issues in production environments:

- **Network interruptions** causing connection drops
- **Database server restarts** or maintenance windows
- **Connection pool exhaustion** during high load
- **Temporary network latency** or DNS resolution issues

When these issues occur, Django typically fails immediately with `OperationalError` or `InterfaceError`, causing:

- Request failures
- Application crashes requiring manual intervention
- Lost transactions and data inconsistency
- Increased operational overhead

## The Solution

This package provides automatic retry logic for database operations by monkey-patching Django's core database components:

### Key Features

- **Connection-level retries**: Automatically retries failed database connections
- **Cursor-level retries**: Handles cursor operation failures with fresh cursors
- **Configurable retry limits**: Set maximum retry attempts via `MAX_DBCONN_RETRY_TIMES` setting
- **Comprehensive logging**: Detailed structured logging for monitoring and debugging
- **Signal support**: `pre_reconnect` and `post_reconnect` signals for custom logic
- **Multi-database support**: Works with PostgreSQL, MySQL, SQLite, and other Django backends

## Installation & Usage

### 1. Add to Django Settings

Add the app to your `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    # ... your other apps
    'nipyco.django_extra.dbconn_retry',
]
```

### 2. Import in Project Root

**Important**: Import the package in your Django project's root `__init__.py` file (located near your `manage.py` and project settings):

```python
# myproject/__init__.py
from nipyco.django_extra.dbconn_retry import monkeypatch_django_once

monkeypatch_django_once()
```

### 3. Configure Retry Settings (Optional)

Add to your Django settings:

```python
# Maximum number of retry attempts (default: 1)
MAX_DBCONN_RETRY_TIMES = 3
```

### 4. Monitor with Logs

The package provides detailed structured logging:

```log
connection.retry_attempt database=myapp host=db.example.com attempt=1 max_retries=3
connection.established_after_retries database=myapp host=db.example.com retry_count=2
cursor.execute_retry_attempt database=myapp host=db.example.com
```
