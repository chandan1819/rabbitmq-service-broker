# Integration Tests

This directory contains comprehensive integration tests for the RabbitMQ OSB API project. These tests verify end-to-end functionality using real Docker containers and HTTP requests.

## Test Structure

### Test Files

- **`test_osb_compliance.py`** - OSB API specification compliance tests
- **`test_end_to_end.py`** - Complete end-to-end workflow tests
- **`test_docker_integration.py`** - Docker container operation tests
- **`test_osb_api_integration.py`** - OSB API endpoint integration tests
- **`test_error_scenarios.py`** - Error handling and failure scenario tests
- **`test_performance.py`** - Performance and concurrent operation tests

### Support Files

- **`conftest.py`** - Pytest configuration and shared fixtures
- **`fixtures/`** - Test fixtures and validation utilities
- **`run_integration_tests.py`** - Comprehensive test runner with reporting
- **`validate_tests.py`** - Test structure validation script

## Prerequisites

### Docker Requirements

Integration tests require Docker to be installed and running:

```bash
# Check Docker installation
docker --version
docker info
```

### Python Dependencies

Install required dependencies:

```bash
pip install -r requirements.txt
```

Required packages:
- `pytest` - Testing framework
- `docker` - Docker SDK for Python
- `requests` - HTTP client for API testing
- `jsonschema` - JSON schema validation for OSB compliance
- `psutil` - System monitoring for performance tests
- `flask` - Web framework (for application under test)

## Running Tests

### Quick Start

Run all integration tests:

```bash
# Using pytest directly
python -m pytest tests/integration/ -v

# Using the test runner (recommended)
python tests/integration/run_integration_tests.py
```

### Test Categories

Run specific test categories:

```bash
# OSB compliance tests
python tests/integration/run_integration_tests.py --category compliance

# End-to-end workflow tests
python tests/integration/run_integration_tests.py --category end_to_end

# Docker integration tests
python tests/integration/run_integration_tests.py --category docker

# API integration tests
python tests/integration/run_integration_tests.py --category api

# Error scenario tests
python tests/integration/run_integration_tests.py --category errors

# Performance tests
python tests/integration/run_integration_tests.py --category performance
```

### Test Patterns

Run tests matching specific patterns:

```bash
# Run tests with "provision" in the name
python tests/integration/run_integration_tests.py --pattern provision

# Run tests with "concurrent" in the name
python tests/integration/run_integration_tests.py --pattern concurrent
```

### Advanced Options

```bash
# Skip container cleanup before tests
python tests/integration/run_integration_tests.py --no-cleanup

# Generate HTML report
python tests/integration/run_integration_tests.py --html-report report.html

# Run with pytest options
python -m pytest tests/integration/ -v --tb=short -x
```

## Test Validation

Validate test structure and dependencies:

```bash
python tests/integration/validate_tests.py
```

This script checks:
- All test files can be imported
- Required dependencies are available
- Test methods and classes are properly structured
- Expected test categories are covered

## Test Coverage

### OSB Compliance Tests (`test_osb_compliance.py`)

- **Catalog Schema Validation** - Verifies catalog response structure
- **Provision Response Schema** - Validates provision response format
- **Error Response Schema** - Checks error response compliance
- **HTTP Methods Compliance** - Tests proper HTTP method usage
- **Parameter Validation** - Validates request parameter handling
- **Header Requirements** - Checks required OSB headers

### End-to-End Tests (`test_end_to_end.py`)

- **Complete Service Lifecycle** - Full provision-deprovision cycle
- **Multiple Instance Management** - Concurrent instance handling
- **HTTP Request Testing** - Real HTTP requests to running Flask app
- **Error Scenarios** - End-to-end error handling
- **Concurrent Operations** - Multi-threaded operation testing
- **OSB Specification Compliance** - Full spec compliance verification

### Docker Integration Tests (`test_docker_integration.py`)

- **Container Creation/Removal** - Basic Docker operations
- **Port Configuration** - Custom port mapping tests
- **Container Health Checks** - Container readiness verification
- **Resource Management** - Container resource usage
- **Error Handling** - Docker operation failure scenarios
- **Container Lifecycle** - Complete container management

### API Integration Tests (`test_osb_api_integration.py`)

- **Catalog Endpoint** - GET /v2/catalog testing
- **Provision Endpoint** - PUT /v2/service_instances/{id} testing
- **Deprovision Endpoint** - DELETE /v2/service_instances/{id} testing
- **Parameter Validation** - Request parameter testing
- **Error Response Testing** - API error handling
- **CORS Headers** - Cross-origin request support

### Error Scenario Tests (`test_error_scenarios.py`)

- **Docker Daemon Failures** - Docker connectivity issues
- **Container Operation Failures** - Creation/removal failures
- **Port Conflicts** - Port binding conflict handling
- **Invalid Parameters** - Malformed request handling
- **Resource Exhaustion** - High load scenario testing
- **Network Issues** - Network connectivity problems

### Performance Tests (`test_performance.py`)

- **Concurrent Provisioning** - Multiple simultaneous provisions
- **Concurrent Deprovisioning** - Multiple simultaneous deprovisions
- **Mixed Operations** - Combined provision/deprovision cycles
- **Endpoint Performance** - Response time measurements
- **Memory Usage** - Memory consumption monitoring
- **Response Time Consistency** - Performance stability testing

## Test Configuration

### Environment Variables

Tests respect the following environment variables:

```bash
# Docker configuration
RABBITMQ_IMAGE=rabbitmq:3-management
CONTAINER_NAME_PREFIX=osb-rabbitmq

# Port configuration
MANAGEMENT_PORT=15672
AMQP_PORT=5672

# Flask configuration
FLASK_HOST=0.0.0.0
FLASK_PORT=5000
```

### Test Fixtures

Common fixtures available in `conftest.py`:

- `docker_client` - Docker client instance
- `test_config` - Test-specific configuration
- `clean_docker_environment` - Container cleanup
- `state_manager` - StateManager instance
- `docker_manager` - DockerManager instance
- `osb_handler` - OSBHandler instance
- `flask_app` - Flask application instance
- `flask_client` - Flask test client
- `running_flask_app` - Running Flask app in thread
- `sample_provision_request` - Sample OSB provision request
- `wait_for_container_ready` - Container readiness utility
- `osb_api_headers` - Standard OSB headers

## Troubleshooting

### Common Issues

1. **Docker Not Available**
   ```
   Error: Docker not available: Error while fetching server API version
   ```
   - Ensure Docker Desktop is running
   - Check Docker daemon connectivity: `docker info`

2. **Port Conflicts**
   ```
   Error: Port already in use
   ```
   - Tests use dynamic port allocation to avoid conflicts
   - Clean up existing containers: `docker container prune`

3. **Container Cleanup Issues**
   ```
   Warning: Could not remove container
   ```
   - Run manual cleanup: `docker container rm -f $(docker container ls -aq --filter name=osb-rabbitmq)`

4. **Test Timeouts**
   ```
   Error: Container failed to start within timeout
   ```
   - Increase timeout values in test configuration
   - Check system resources and Docker performance

### Debug Mode

Run tests with verbose output:

```bash
python -m pytest tests/integration/ -v -s --tb=long
```

Enable debug logging:

```bash
export FLASK_DEBUG=true
python tests/integration/run_integration_tests.py
```

### Container Inspection

Inspect test containers during debugging:

```bash
# List test containers
docker container ls --filter name=osb-rabbitmq

# View container logs
docker logs <container-id>

# Execute commands in container
docker exec -it <container-id> /bin/bash
```

## Performance Benchmarks

Expected performance characteristics:

- **Catalog Response**: < 1 second average
- **Container Provision**: < 30 seconds average
- **Container Deprovision**: < 15 seconds average
- **Concurrent Operations**: 3+ simultaneous operations
- **Memory Usage**: < 100MB increase during test cycles

## Contributing

When adding new integration tests:

1. Follow the existing test structure and naming conventions
2. Use appropriate fixtures from `conftest.py`
3. Include proper cleanup in test teardown
4. Add performance assertions where applicable
5. Update this README with new test descriptions
6. Run validation script to ensure test structure compliance

### Test Naming Convention

- Test files: `test_<category>.py`
- Test classes: `Test<Category>`
- Test methods: `test_<specific_scenario>`

### Example Test Structure

```python
class TestNewCategory:
    """Tests for new category functionality."""
    
    def test_specific_scenario(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test specific scenario with proper fixtures."""
        # Test implementation
        pass
```

## Continuous Integration

These integration tests are designed to run in CI/CD environments:

- Docker-in-Docker support for containerized CI
- Configurable timeouts for different environments
- Comprehensive reporting for CI dashboards
- Cleanup procedures for resource management

For CI configuration, ensure:
- Docker service is available
- Sufficient resources for container operations
- Network access for Docker image pulls
- Proper cleanup after test execution