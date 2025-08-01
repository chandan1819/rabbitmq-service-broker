# RabbitMQ OSB API

A production-ready Open Service Broker (OSB) API implementation for managing RabbitMQ instances via Docker containers.

## Overview

This project implements the Open Service Broker API 2.16 specification to provide RabbitMQ-as-a-Service capabilities. It manages RabbitMQ container instances through Docker, providing a standardized interface for service provisioning, binding, and lifecycle management.

## Features

- **Complete OSB 2.16 API Implementation**
  - Service catalog endpoint
  - Service instance provisioning/deprovisioning
  - Service binding/unbinding
  - Asynchronous operations support

- **Docker Integration**
  - Full container lifecycle management
  - Automatic port allocation
  - Health monitoring and status tracking

- **Production Ready**
  - Comprehensive error handling
  - Structured logging with configurable levels
  - Metrics and monitoring capabilities
  - Thread-safe state management

- **Multiple Deployment Options**
  - Docker containers
  - Kubernetes deployments
  - Systemd services
  - Direct Python execution

## Quick Start

### Prerequisites

- Python 3.8+
- Docker Engine
- pip or poetry for dependency management

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd rabbitmq-osb-api
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Start the service:
```bash
python app.py
```

The API will be available at `http://localhost:5000`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/v2/catalog` | Get service catalog |
| PUT | `/v2/service_instances/{instance_id}` | Provision service instance |
| DELETE | `/v2/service_instances/{instance_id}` | Deprovision service instance |
| PUT | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Create service binding |
| DELETE | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Delete service binding |

## Configuration

The application supports multiple configuration profiles:

- `development` - Local development with debug logging
- `production` - Production deployment with optimized settings
- `testing` - Test environment configuration

Set the environment with:
```bash
export FLASK_ENV=production
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `FLASK_ENV` | Environment profile | `development` |
| `PORT` | Server port | `5000` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `DOCKER_HOST` | Docker daemon URL | `unix://var/run/docker.sock` |

## Deployment

### Docker

```bash
# Build image
docker build -f deployment/docker/Dockerfile -t rabbitmq-osb-api .

# Run container
docker run -p 5000:5000 -v /var/run/docker.sock:/var/run/docker.sock rabbitmq-osb-api
```

### Docker Compose

```bash
docker-compose -f deployment/docker/docker-compose.yml up
```

### Kubernetes

```bash
kubectl apply -f deployment/kubernetes/
```

### Systemd Service

```bash
# Copy service file
sudo cp deployment/systemd/rabbitmq-osb-api.service /etc/systemd/system/

# Enable and start
sudo systemctl enable rabbitmq-osb-api
sudo systemctl start rabbitmq-osb-api
```

## Development

### Running Tests

```bash
# Unit tests
python -m pytest tests/unit/ -v

# Integration tests (requires Docker)
python -m pytest tests/integration/ -v

# Coverage report
python tests/coverage_report.py
```

### Project Structure

```
rabbitmq-osb-api/
├── app/                    # Main application code
│   ├── models/            # Data models and exceptions
│   ├── managers/          # State and Docker management
│   ├── handlers/          # OSB business logic
│   ├── utils/            # Logging, monitoring, utilities
│   ├── config.py         # Configuration management
│   └── flask_app.py      # Flask application
├── tests/                 # Test suite
│   ├── unit/             # Unit tests
│   └── integration/      # Integration tests
├── config/               # Configuration profiles
├── deployment/           # Deployment configurations
│   ├── docker/          # Docker & Docker Compose
│   ├── kubernetes/      # Kubernetes manifests
│   └── systemd/         # Systemd service
├── app.py               # Main entry point
├── deploy.py            # Deployment utility
└── requirements.txt     # Python dependencies
```

## Architecture

The application follows a layered architecture:

- **Flask App Layer** - HTTP API endpoints and request handling
- **Handler Layer** - OSB business logic and orchestration
- **Manager Layer** - State management and Docker operations
- **Model Layer** - Data structures and validation

### Key Components

- **StateManager** - Thread-safe in-memory state storage
- **DockerManager** - Docker container lifecycle management
- **OSBHandler** - Open Service Broker API business logic
- **ContainerInfo** - Service instance data model

## Monitoring

The application provides comprehensive monitoring capabilities:

- **Health Checks** - Container and service health monitoring
- **Metrics** - Performance and usage statistics
- **Logging** - Structured logging with correlation IDs
- **Error Tracking** - Detailed error reporting and handling

## Security

- Input validation on all API endpoints
- Secure container configuration
- Resource limits and quotas
- Error message sanitization

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Submit a pull request

## Testing

The project maintains 90% test coverage with comprehensive test suites:

- **Unit Tests** - 249 tests covering all components
- **Integration Tests** - End-to-end API testing
- **Property-Based Tests** - Fuzz testing for edge cases
- **Performance Tests** - Load and stress testing

## License

[Add your license information here]

## Support

For issues and questions:
- Create an issue in the repository
- Check the documentation in `/docs`
- Review the test cases for usage examples