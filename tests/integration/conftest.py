"""Pytest configuration and fixtures for integration tests."""

import pytest
import docker
import time
import requests
from typing import Generator, Dict, Any
import threading
from flask import Flask

from app.flask_app import create_app
from app.managers import StateManager, DockerManager
from app.handlers import OSBHandler
from app.config import Config


@pytest.fixture(scope="session")
def docker_client():
    """Provide a Docker client for integration tests."""
    try:
        client = docker.from_env()
        client.ping()  # Test connection
        return client
    except Exception as e:
        pytest.skip(f"Docker not available: {e}")


@pytest.fixture(scope="session")
def test_config():
    """Provide test configuration with unique ports."""
    return {
        'management_port': 15673,  # Different from default to avoid conflicts
        'amqp_port': 5673,
        'flask_port': 5001,
        'rabbitmq_image': 'rabbitmq:3-management'
    }


@pytest.fixture(scope="function")
def clean_docker_environment(docker_client, test_config):
    """Ensure clean Docker environment before and after tests."""
    # Clean up before test
    cleanup_test_containers(docker_client)
    
    yield
    
    # Clean up after test
    cleanup_test_containers(docker_client)


def cleanup_test_containers(docker_client):
    """Clean up any test containers."""
    try:
        containers = docker_client.containers.list(
            all=True,
            filters={'name': Config.CONTAINER_NAME_PREFIX}
        )
        for container in containers:
            try:
                if container.status == 'running':
                    container.stop(timeout=5)
                container.remove(force=True)
            except Exception:
                pass  # Ignore cleanup errors
    except Exception:
        pass  # Ignore if Docker is not available


@pytest.fixture(scope="function")
def state_manager():
    """Provide a fresh StateManager instance for each test."""
    return StateManager()


@pytest.fixture(scope="function")
def docker_manager(docker_client):
    """Provide a DockerManager instance for each test."""
    return DockerManager(docker_client=docker_client)


@pytest.fixture(scope="function")
def osb_handler(state_manager, docker_manager):
    """Provide an OSBHandler instance for each test."""
    return OSBHandler(state_manager=state_manager, docker_manager=docker_manager)


@pytest.fixture(scope="function")
def flask_app(osb_handler):
    """Provide a Flask application instance for each test."""
    app = create_app(osb_handler=osb_handler)
    app.config['TESTING'] = True
    return app


@pytest.fixture(scope="function")
def flask_client(flask_app):
    """Provide a Flask test client for each test."""
    return flask_app.test_client()


@pytest.fixture(scope="function")
def running_flask_app(flask_app, test_config):
    """Provide a running Flask application in a separate thread."""
    port = test_config['flask_port']
    
    # Start the Flask app in a separate thread
    def run_app():
        flask_app.run(host='127.0.0.1', port=port, debug=False, use_reloader=False)
    
    thread = threading.Thread(target=run_app, daemon=True)
    thread.start()
    
    # Wait for the app to start
    base_url = f"http://127.0.0.1:{port}"
    for _ in range(30):  # Wait up to 30 seconds
        try:
            response = requests.get(f"{base_url}/health", timeout=1)
            if response.status_code in [200, 503]:  # App is responding
                break
        except requests.exceptions.RequestException:
            pass
        time.sleep(1)
    else:
        pytest.fail("Flask app failed to start within 30 seconds")
    
    yield base_url
    
    # Thread will be cleaned up automatically as it's a daemon thread


@pytest.fixture(scope="function")
def sample_provision_request():
    """Provide a sample OSB provision request."""
    return {
        "service_id": Config.SERVICE_ID,
        "plan_id": Config.PLAN_ID,
        "parameters": {
            "management_port": 15674,
            "amqp_port": 5674
        }
    }


@pytest.fixture(scope="function")
def wait_for_container_ready():
    """Utility fixture to wait for container to be ready."""
    def _wait_for_ready(container_id: str, docker_client, timeout: int = 30) -> bool:
        """Wait for container to be ready and healthy."""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                container = docker_client.containers.get(container_id)
                if container.status == 'running':
                    # Additional check: try to connect to management port
                    port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
                    if '15672/tcp' in port_bindings and port_bindings['15672/tcp']:
                        management_port = int(port_bindings['15672/tcp'][0]['HostPort'])
                        try:
                            response = requests.get(
                                f"http://localhost:{management_port}",
                                timeout=2,
                                auth=(Config.RABBITMQ_DEFAULT_USER, Config.RABBITMQ_DEFAULT_PASS)
                            )
                            if response.status_code in [200, 401]:  # 401 is expected for auth
                                return True
                        except requests.exceptions.RequestException:
                            pass
                
                time.sleep(1)
            except docker.errors.NotFound:
                return False
            except Exception:
                time.sleep(1)
        
        return False
    
    return _wait_for_ready


@pytest.fixture(scope="function")
def osb_api_headers():
    """Provide standard OSB API headers."""
    return {
        'Content-Type': 'application/json',
        'X-Broker-API-Version': Config.OSB_API_VERSION
    }