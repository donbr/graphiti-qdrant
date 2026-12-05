# Verification policy (2026-12-05)

Run `uv run python -m pytest` for offline tests. Embedding and Qdrant dependencies are mocked. Network modules are excluded before collection and individual live tests are skipped.

Run `uv run python -m pytest --live -m live` for specifically marked service checks, or `uv run python -m pytest --live tests/test_mcp_server.py tests/test_http_local.py tests/test_cloud_deployment.py` for legacy service suites. These commands require configured services and credentials; publication does not run them.

The reports below and in `reports/` are historical evidence, not fresh publication results.

---

# Test Suite

Comprehensive test suite for graphiti-qdrant MCP servers and data pipelines.

---

## Overview

**18 tests total** with **100% pass rate** (when properly configured):
- **11 in-memory tests** - Fast, no external server required
- **7 HTTP transport tests** - Requires `run_http_server.py` running

---

## Test Files

### MCP Server Tests

#### test_mcp_server.py (11 tests)
**Purpose**: Validate MCP server functionality using in-memory test client

**What it tests**:
- Server connectivity and initialization
- Tool discovery (search_docs, list_sources)
- Search functionality (basic, with k parameter, with source filter)
- Error handling (invalid parameters, empty results)
- Performance (search latency)

**Requirements**:
- Valid `.env` configuration
- Qdrant API access (makes real API calls)
- Collection must exist (run pipeline first)

**Run time**: ~24 seconds (includes real vector search operations)

**Example**:
```bash
# Run all MCP server tests
uv run pytest tests/test_mcp_server.py -v

# Run specific test
uv run pytest tests/test_mcp_server.py::test_search_docs_basic -v
```

---

#### test_http_local.py (7 tests)
**Purpose**: Validate HTTP transport layer and SSE communication

**What it tests**:
- HTTP server connectivity
- Tool listing via HTTP
- Search via HTTP/SSE
- Performance under HTTP transport
- Error handling over HTTP
- Source filtering via HTTP
- Multiple search requests

**Requirements**:
- `run_http_server.py` running in separate terminal
- Server at `http://localhost:8000`
- Valid `.env` configuration

**Run time**: ~30 seconds (includes HTTP round-trips)

**Example**:
```bash
# Terminal 1: Start HTTP server
uv run python run_http_server.py

# Terminal 2: Run HTTP tests
uv run python tests/test_http_local.py
```

**Performance target**: < 5.0s per search request

---

#### test_cloud_deployment.py
**Purpose**: Validate FastMCP Cloud deployment

**What it tests**:
- Cloud endpoint connectivity
- Search functionality via cloud
- Tool availability on cloud deployment

**Requirements**:
- FastMCP Cloud deployment at https://qdrant-docs.fastmcp.app/mcp
- Valid API credentials

**Example**:
```bash
uv run python tests/test_cloud_deployment.py
```

---

### Pipeline Tests

#### test_refresh_pipeline.py
**Purpose**: Test the refresh pipeline skills and orchestration

**What it tests**:
- `download_docs.py` - Async source downloads
- `process_docs.py` - Page splitting and parsing
- `sync_docs.py` - Qdrant upload and embedding
- End-to-end pipeline execution
- Error handling and recovery

**Requirements**:
- Valid `.env` configuration
- Network access to documentation sources
- Qdrant API access

**Example**:
```bash
# Run all refresh pipeline tests
uv run pytest tests/test_refresh_pipeline.py -v

# Run specific skill test
uv run pytest tests/test_refresh_pipeline.py::test_download_skill -v
```

---

#### test_incremental_pipeline.py
**Purpose**: Test incremental pipeline state management and delta detection

**What it tests**:
- Change detection (HTTP headers, content hash)
- Page-level delta tracking
- Snapshot creation and rollback
- Audit trail logging
- Cost analysis
- Idempotency

**Requirements**:
- Valid `.env` configuration
- Qdrant API access
- State files in `data/pipeline_state/`

**Example**:
```bash
# Run all incremental pipeline tests
uv run pytest tests/test_incremental_pipeline.py -v

# Run specific test
uv run pytest tests/test_incremental_pipeline.py::test_change_detection -v
```

---

## Running Tests

### All Tests

```bash
# Run all tests
uv run pytest tests/ -v

# Run with coverage
uv run pytest tests/ --cov=scripts --cov-report=html

# View coverage report
open htmlcov/index.html
```

---

### Specific Test Files

```bash
# MCP server tests only
uv run pytest tests/test_mcp_server.py -v

# HTTP tests only (requires server running)
uv run python tests/test_http_local.py

# Pipeline tests only
uv run pytest tests/test_refresh_pipeline.py -v
uv run pytest tests/test_incremental_pipeline.py -v
```

---

### Single Tests

```bash
# Run single test
uv run pytest tests/test_mcp_server.py::test_search_docs_basic -v

# Run tests matching pattern
uv run pytest tests/ -k "search" -v
```

---

## Test Configuration

### Environment Setup

**Required** `.env` file:
```bash
QDRANT_API_URL=https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333
QDRANT_API_KEY=your_qdrant_api_key
OPENAI_API_KEY=sk-proj-your_openai_api_key
```

### Pre-Test Setup

**Before running tests**:
1. **Create Qdrant collection** (if not exists):
   ```bash
   uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai
   ```

2. **Verify environment variables**:
   ```bash
   cat .env
   ```

3. **For HTTP tests**: Start HTTP server:
   ```bash
   uv run python run_http_server.py
   ```

---

## Test Categories

### Unit Tests
**What**: Test individual functions in isolation
**Examples**:
- `test_download_skill` - Tests download logic only
- `test_process_skill` - Tests parsing logic only

**Run**:
```bash
uv run pytest tests/ -m unit -v
```

---

### Integration Tests
**What**: Test component interactions
**Examples**:
- `test_mcp_server` - Tests MCP server + Qdrant integration
- `test_sync_skill` - Tests embedding + Qdrant upload

**Run**:
```bash
uv run pytest tests/ -m integration -v
```

---

### End-to-End Tests
**What**: Test full workflow from start to finish
**Examples**:
- `test_refresh_pipeline_e2e` - Tests complete pipeline
- `test_cloud_deployment` - Tests deployed server

**Run**:
```bash
uv run pytest tests/ -m e2e -v
```

---

## Baseline Metrics

**From initial testing** (Week 1, documented in `docs/fastmcp-promotion/WEEK1_TESTING_SUMMARY.md`):

### In-Memory Tests
- **Total tests**: 11
- **Pass rate**: 100%
- **Average duration**: ~24s
- **Coverage**: Server, tools, search, filtering

### HTTP Tests
- **Total tests**: 7
- **Pass rate**: 100%
- **Average response time**: ~2.4s
- **Performance target**: < 5.0s per search

**Note**: Run tests before making changes to establish new baseline.

---

## Troubleshooting

### Tests fail with "Collection not found"
**Fix**: Run pipeline to create collection:
```bash
uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai
```

---

### HTTP tests fail with "Connection refused"
**Fix**: Start HTTP server first:
```bash
# Terminal 1
uv run python run_http_server.py

# Terminal 2
uv run python tests/test_http_local.py
```

---

### Tests fail with "Environment variable not set"
**Fix**: Create `.env` file:
```bash
cp .env.example .env
# Edit .env with your API keys
```

---

### Tests are slow
**Reasons**:
- In-memory tests make **real Qdrant API calls** (not mocked)
- HTTP tests include **network round-trips**
- Pipeline tests **download documentation** from sources

**Not a bug**: This is intentional for integration testing.

---

### Some tests are skipped
**Reasons**:
- HTTP tests skipped if server not running
- Cloud tests skipped if no deployment
- Temporal tests skipped if no server

**Fix**: Start required services or run specific test subsets.

---

## Writing New Tests

### Test Template

```python
import pytest
from scripts.skills.my_skill import my_function

def test_my_function_basic():
    """Test my_function with basic input."""
    # Setup
    input_data = "test"

    # Execute
    result = my_function(input_data)

    # Verify
    assert result is not None
    assert result.status == "success"

@pytest.mark.asyncio
async def test_async_function():
    """Test async function."""
    result = await my_async_function()
    assert result is not None
```

### Best Practices

1. **Use descriptive names**: `test_search_docs_filters_by_source`
2. **Add docstrings**: Explain what the test does
3. **Test both success and failure**: Don't just test happy path
4. **Use fixtures**: For common setup (see `conftest.py`)
5. **Keep tests independent**: No shared state between tests

---

## CI/CD Integration

### GitHub Actions (Example)

```yaml
name: Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Install uv
        run: pip install uv
      - name: Install dependencies
        run: uv sync
      - name: Run tests
        run: uv run pytest tests/ -v
        env:
          QDRANT_API_URL: ${{ secrets.QDRANT_API_URL }}
          QDRANT_API_KEY: ${{ secrets.QDRANT_API_KEY }}
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

---

## Coverage

### Viewing Coverage

```bash
# Generate HTML coverage report
uv run pytest tests/ --cov=scripts --cov-report=html

# Open in browser
open htmlcov/index.html
```

### Coverage Goals
- **Target**: 80%+ code coverage
- **Critical paths**: 100% coverage (MCP tools, pipeline skills)
- **Lower priority**: Logging, error messages

---

## Performance Benchmarks

### Expected Performance

| Test Category | Expected Duration |
|--------------|------------------|
| Unit tests | < 1s per test |
| MCP server tests | ~2s per test |
| HTTP tests | ~3-5s per test |
| Pipeline tests | ~60s (full pipeline) |

### Performance Regression

**If tests become slower**:
1. Check network latency (Qdrant API)
2. Check documentation source availability
3. Profile with `pytest --profile`
4. Review recent code changes

---

## See Also

- **[CONTRIBUTING.md](../CONTRIBUTING.md)** - Testing guidelines for contributors
- **[docs/fastmcp-promotion/WEEK1_TESTING_SUMMARY.md](../docs/fastmcp-promotion/WEEK1_TESTING_SUMMARY.md)** - Baseline metrics
- **[pytest documentation](https://docs.pytest.org/)** - pytest framework guide

---

**Test often, test early, and keep tests green!** 🟢
