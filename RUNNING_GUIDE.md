# How to Run the RabbitMQ OSB API - Step by Step Guide

This guide provides detailed instructions for running the RabbitMQ OSB API application in different environments.

## Prerequisites

Before running the application, ensure you have the following installed:

### 1. System Requirements
- **Python 3.7+** (Python 3.8+ recommended)
- **Docker Engine** (for container management)
- **pip** (Python package manager)

### 2. Verify Prerequisites

Check Python version:
```bash
python3 --version
# Should show Python 3.7 or higher
```

Check Docker installation:
```bash
docker --version
docker ps
# Should show Docker version and running containers (if any)
```

Check pip:
```bash
pip3 --version
```

## Step-by-Step Setup and Execution

### Step 1: Navigate to Project Directory
```bash
cd rabbitmq-osb-api
```

### Step 2: Install Python Dependencies
```bash
# Install all required packages
pip3 install -r requirements.txt
```

**Expected output:**
```
Successfully installed Flask-3.0.0 Werkzeug-3.0.1 docker-7.0.0 pytest-7.4.3 ...
```

### Step 3: Verify Installation
```bash
# Validate configuration
python3 app.py --validate-config
```

**Expected output:**
```
Validating configuration...
✓ Configuration is valid
```

### Step 4: Check Docker Connectivity
```bash
# Test Docker connection
python3 app.py --health-check
```

**Expected output:**
```
Performing health check...
Health status: healthy
✓ All components are healthy
```

### Step 5: Run the Application

#### Option A: Basic Run (Development Mode)
```bash
python3 app.py
```

#### Option B: Production Mode
```bash
python3 app.py --profile production --host 0.0.0.0 --port 5000
```

#### Option C: Debug Mode
```bash
python3 app.py --debug --log-level DEBUG
```

### Step 6: Verify Application is Running

**Expected startup output:**
```
2024-01-08 10:30:15,123 - INFO - Validating application environment...
2024-01-08 10:30:15,124 - INFO - Docker connectivity verified
2024-01-08 10:30:15,125 - INFO - Environment validation completed successfully
2024-01-08 10:30:15,126 - INFO - Initializing application components...
2024-01-08 10:30:15,127 - INFO - Application components initialized successfully
2024-01-08 10:30:15,128 - INFO - Starting OSB API server on 127.0.0.1:5000
2024-01-08 10:30:15,129 - INFO - OSB API server started successfully
2024-01-08 10:30:15,130 - INFO - Service catalog available at: http://127.0.0.1:5000/v2/catalog
```

### Step 7: Test the API

Open a new terminal and test the service catalog endpoint:

```bash
# Test the catalog endpoint
curl http://localhost:5000/v2/catalog
```

**Expected response:**
```json
{
  "services": [
    {
      "id": "rabbitmq-service",
      "name": "RabbitMQ Message Broker",
      "description": "A reliable and mature messaging and streaming broker",
      "bindable": true,
      "plans": [
        {
          "id": "small-plan",
          "name": "Small",
          "description": "Small RabbitMQ instance with 1GB memory"
        }
      ]
    }
  ]
}
```

## Running Options and Configuration

### Command Line Options

| Option | Description | Example |
|--------|-------------|---------|
| `--host` | Host to bind to | `--host 0.0.0.0` |
| `--port` | Port to bind to | `--port 8080` |
| `--debug` | Enable debug mode | `--debug` |
| `--profile` | Configuration profile | `--profile production` |
| `--log-level` | Logging level | `--log-level DEBUG` |
| `--health-check` | Perform health check | `--health-check` |

### Configuration Profiles

#### Development Profile (Default)
```bash
python3 app.py --profile development
```
- Host: 127.0.0.1
- Debug: Enabled
- Log Level: DEBUG

#### Production Profile
```bash
python3 app.py --profile production
```
- Host: 0.0.0.0
- Debug: Disabled
- Log Level: INFO

#### Testing Profile
```bash
python3 app.py --profile testing
```
- Host: 127.0.0.1
- Port: 5001
- Log Level: WARNING

### Environment Variables

You can also configure the application using environment variables:

```bash
# Set environment variables
export FLASK_HOST=0.0.0.0
export FLASK_PORT=8080
export LOG_LEVEL=INFO
export FLASK_DEBUG=false

# Run the application
python3 app.py
```

## Testing the Application

### 1. Service Catalog
```bash
curl -X GET http://localhost:5000/v2/catalog
```

### 2. Provision a Service Instance
```bash
curl -X PUT http://localhost:5000/v2/service_instances/my-rabbitmq-1 \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "rabbitmq-service",
    "plan_id": "small-plan",
    "organization_guid": "org-123",
    "space_guid": "space-456"
  }'
```

### 3. Create a Service Binding
```bash
curl -X PUT http://localhost:5000/v2/service_instances/my-rabbitmq-1/service_bindings/binding-1 \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "rabbitmq-service",
    "plan_id": "small-plan"
  }'
```

### 4. Check Running Containers
```bash
docker ps
# Should show a RabbitMQ container running
```

## Troubleshooting

### Common Issues and Solutions

#### 1. "Docker daemon not running"
**Error:** `docker.errors.DockerException: Error while fetching server API version`

**Solution:**
```bash
# Start Docker daemon
sudo systemctl start docker
# Or on macOS
open -a Docker
```

#### 2. "Permission denied" for Docker socket
**Error:** `PermissionError: [Errno 13] Permission denied`

**Solution:**
```bash
# Add user to docker group (Linux)
sudo usermod -aG docker $USER
# Log out and log back in, or run:
newgrp docker
```

#### 3. "Port already in use"
**Error:** `OSError: [Errno 48] Address already in use`

**Solution:**
```bash
# Use a different port
python3 app.py --port 5001

# Or find and kill the process using the port
lsof -ti:5000 | xargs kill -9
```

#### 4. "Module not found" errors
**Error:** `ModuleNotFoundError: No module named 'flask'`

**Solution:**
```bash
# Reinstall dependencies
pip3 install -r requirements.txt

# Or use virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Checking Logs

The application provides detailed logging. To see more verbose output:

```bash
# Run with debug logging
python3 app.py --log-level DEBUG

# Or check specific component health
python3 app.py --health-check
```

### Container Cleanup

If you need to clean up orphaned containers:

```bash
# Clean up containers created by the OSB API
python3 app.py --cleanup-containers

# Or manually remove all containers with the prefix
docker ps -a --filter "name=osb-rabbitmq-" --format "{{.ID}}" | xargs docker rm -f
```

## Stopping the Application

To stop the application gracefully:

1. **Ctrl+C** in the terminal where the app is running
2. The application will perform graceful shutdown:
   - Stop accepting new requests
   - Clean up active RabbitMQ containers
   - Remove orphaned containers
   - Exit cleanly

**Expected shutdown output:**
```
^C2024-01-08 10:35:20,456 - INFO - Received SIGINT signal, initiating graceful shutdown...
2024-01-08 10:35:20,457 - INFO - Starting graceful shutdown...
2024-01-08 10:35:20,458 - INFO - Cleaning up 1 active instances...
2024-01-08 10:35:20,459 - INFO - Cleaned up instance my-rabbitmq-1
2024-01-08 10:35:20,460 - INFO - Graceful shutdown completed
```

## Next Steps

Once the application is running successfully:

1. **Explore the API** - Use the endpoints documented in the README.md
2. **Run Tests** - Execute the test suite to verify functionality
3. **Deploy** - Use one of the deployment options (Docker, Kubernetes, etc.)
4. **Monitor** - Check logs and health endpoints for monitoring

For more advanced usage, see the main README.md file.