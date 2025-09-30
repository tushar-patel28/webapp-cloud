# Integration Test Execution Commands

## Basic Test Execution

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_health.py -v
pytest tests/test_user_positive.py -v
pytest tests/test_user_negative.py -v
pytest tests/test_product_positive.py -v
pytest tests/test_product_negative.py -v
pytest tests/test_auth_edge_cases.py -v

# Run tests by category
pytest tests/ -v -m positive
pytest tests/ -v -m negative
pytest tests/ -v -m edge_case
pytest tests/ -v -m integration

# Run tests with coverage
pytest tests/ --cov=. --cov-report=html
pytest tests/ --cov=. --cov-report=term-missing

# Run tests in parallel (faster execution)
pytest tests/ -n auto

# Run tests with detailed output
pytest tests/ -v -s

# Run specific test method
pytest tests/test_health.py::TestHealthEndpointPositive::test_health_check_success -v
```

## Advanced Test Options

```bash
# Generate HTML report
pytest tests/ --html=report.html --self-contained-html

# Run tests and stop on first failure
pytest tests/ -x

# Run only failed tests from last run
pytest tests/ --lf

# Run tests with warnings
pytest tests/ -v --disable-warnings

# Time the slowest tests
pytest tests/ --durations=10

# Run tests matching pattern
pytest tests/ -v -k "user"
pytest tests/ -v -k "product and positive"
pytest tests/ -v -k "not edge_case"
```

## Test Validation Commands

```bash
# Validate test structure
pytest tests/ --collect-only

# Check test dependencies
pytest tests/ --setup-only

# Dry run (no actual execution)
pytest tests/ --collect-only -q
```

## Performance Testing

```bash
# Run performance-sensitive tests
pytest tests/test_auth_edge_cases.py::TestConcurrencyTests -v

# Profile test execution time
pytest tests/ --durations=0
```

## CI/CD Commands

```bash
# Full test suite for CI/CD
pytest tests/ -v --cov=. --cov-report=xml --junitxml=test-results.xml

# Quick smoke test
pytest tests/test_health.py -v
```

## Prerequisites

1. **Start your FastAPI server** in another terminal:
   ```bash
   python main.py
   ```

2. **Ensure test database exists**:
   - Database: `healthcheck_test_db` 
   - Connection: `postgresql://postgres:Tushar28@localhost:5432/healthcheck_test_db`

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```