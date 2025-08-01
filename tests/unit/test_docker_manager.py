"""Unit tests for DockerManager class."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import docker

from app.managers import DockerManager
from app.models import (
    ContainerInfo,
    ContainerOperationError,
    OSBError
)
from app.config import Config


class TestDockerManager:
    """Test cases for DockerManager class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.mock_client = Mock(spec=docker.DockerClient)
        self.docker_manager = DockerManager(docker_client=self.mock_client)
    
    def test_init_with_client(self):
        """Test initializing DockerManager with provided client."""
        mock_client = Mock(spec=docker.DockerClient)
        mock_client.ping.return_value = True
        
        manager = DockerManager(docker_client=mock_client)
        assert manager._client == mock_client
        mock_client.ping.assert_called_once()
    
    @patch('docker.from_env')
    def test_init_without_client(self, mock_from_env):
        """Test initializing DockerManager without provided client."""
        mock_client = Mock(spec=docker.DockerClient)
        mock_client.ping.return_value = True
        mock_from_env.return_value = mock_client
        
        manager = DockerManager()
        assert manager._client == mock_client
        mock_from_env.assert_called_once()
        mock_client.ping.assert_called_once()
    
    @patch('docker.from_env')
    def test_init_connection_failure(self, mock_from_env):
        """Test initialization failure when Docker daemon is not available."""
        mock_client = Mock(spec=docker.DockerClient)
        mock_client.ping.side_effect = Exception("Connection refused")
        mock_from_env.return_value = mock_client
        
        with pytest.raises(OSBError) as exc_info:
            DockerManager()
        
        assert exc_info.value.error_code == "DockerConnectionFailed"
        assert exc_info.value.http_status == 503
    
    def test_create_rabbitmq_container_success(self):
        """Test successfully creating a RabbitMQ container."""
        # Mock container list (no existing containers)
        self.mock_client.containers.list.return_value = []
        
        # Mock container creation
        mock_container = Mock()
        mock_container.id = "container-123"
        mock_container.status = "running"
        mock_container.reload.return_value = None
        
        self.mock_client.containers.run.return_value = mock_container
        
        # Test container creation
        result = self.docker_manager.create_rabbitmq_container(
            instance_id="test-instance",
            management_port=15672,
            amqp_port=5672
        )
        
        # Verify result
        assert isinstance(result, ContainerInfo)
        assert result.instance_id == "test-instance"
        assert result.container_id == "container-123"
        assert result.status == "running"
        assert result.management_port == 15672
        assert result.amqp_port == 5672
        
        # Verify Docker client calls
        self.mock_client.containers.list.assert_called_once()
        self.mock_client.containers.run.assert_called_once()
        
        # Verify run parameters
        run_call = self.mock_client.containers.run.call_args
        assert run_call[1]['image'] == Config.RABBITMQ_IMAGE
        assert run_call[1]['name'] == Config.get_container_name("test-instance")
        assert run_call[1]['ports']['15672/tcp'] == 15672
        assert run_call[1]['ports']['5672/tcp'] == 5672
        assert run_call[1]['detach'] is True
    
    def test_create_rabbitmq_container_empty_instance_id(self):
        """Test creating container with empty instance ID raises error."""
        with pytest.raises(ContainerOperationError) as exc_info:
            self.docker_manager.create_rabbitmq_container(
                instance_id="",
                management_port=15672,
                amqp_port=5672
            )
        
        assert exc_info.value.operation == "create"
        assert "Instance ID cannot be empty" in exc_info.value.message
    
    def test_create_rabbitmq_container_already_exists(self):
        """Test creating container when one already exists raises error."""
        # Mock existing container
        mock_existing_container = Mock()
        self.mock_client.containers.list.return_value = [mock_existing_container]
        
        with pytest.raises(ContainerOperationError) as exc_info:
            self.docker_manager.create_rabbitmq_container(
                instance_id="test-instance",
                management_port=15672,
                amqp_port=5672
            )
        
        assert exc_info.value.operation == "create"
        assert "already exists" in exc_info.value.message
    
    def test_create_rabbitmq_container_image_not_found(self):
        """Test creating container with non-existent image raises error."""
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.side_effect = docker.errors.ImageNotFound("Image not found")
        
        with pytest.raises(ContainerOperationError) as exc_info:
            self.docker_manager.create_rabbitmq_container(
                instance_id="test-instance",
                management_port=15672,
                amqp_port=5672
            )
        
        assert exc_info.value.operation == "create"
        assert "not found" in exc_info.value.message
    
    def test_create_rabbitmq_container_api_error(self):
        """Test creating container with Docker API error raises error."""
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.side_effect = docker.errors.APIError("API Error")
        
        with pytest.raises(ContainerOperationError) as exc_info:
            self.docker_manager.create_rabbitmq_container(
                instance_id="test-instance",
                management_port=15672,
                amqp_port=5672
            )
        
        assert exc_info.value.operation == "create"
        assert "Docker API error" in exc_info.value.message
    
    def test_remove_container_success(self):
        """Test successfully removing a container."""
        mock_container = Mock()
        mock_container.name = "test-container"
        mock_container.status = "running"
        mock_container.stop.return_value = None
        mock_container.remove.return_value = None
        
        self.mock_client.containers.get.return_value = mock_container
        
        result = self.docker_manager.remove_container("container-123")
        
        assert result is True
        self.mock_client.containers.get.assert_called_once_with("container-123")
        mock_container.stop.assert_called_once_with(timeout=10)
        mock_container.remove.assert_called_once_with(force=True)
    
    def test_remove_container_not_running(self):
        """Test removing a container that is not running."""
        mock_container = Mock()
        mock_container.name = "test-container"
        mock_container.status = "stopped"
        mock_container.remove.return_value = None
        
        self.mock_client.containers.get.return_value = mock_container
        
        result = self.docker_manager.remove_container("container-123")
        
        assert result is True
        mock_container.stop.assert_not_called()
        mock_container.remove.assert_called_once_with(force=True)
    
    def test_remove_container_not_found(self):
        """Test removing a non-existent container returns False."""
        self.mock_client.containers.get.side_effect = docker.errors.NotFound("Container not found")
        
        result = self.docker_manager.remove_container("nonexistent")
        
        assert result is False
    
    def test_remove_container_empty_id(self):
        """Test removing container with empty ID returns False."""
        result = self.docker_manager.remove_container("")
        assert result is False
    
    def test_remove_container_api_error(self):
        """Test removing container with API error raises exception."""
        mock_container = Mock()
        mock_container.name = "test-container"
        mock_container.status = "running"
        mock_container.stop.side_effect = docker.errors.APIError("API Error")
        
        self.mock_client.containers.get.return_value = mock_container
        
        with pytest.raises(ContainerOperationError) as exc_info:
            self.docker_manager.remove_container("container-123")
        
        assert exc_info.value.operation == "remove"
        assert "Docker API error" in exc_info.value.message
    
    def test_get_container_info_success(self):
        """Test successfully getting container information."""
        mock_container = Mock()
        mock_container.id = "container-123"
        mock_container.name = f"{Config.CONTAINER_NAME_PREFIX}-test-instance"
        mock_container.status = "running"
        mock_container.image.tags = ["rabbitmq:3-management"]
        mock_container.attrs = {
            'Created': '2023-01-01T00:00:00.000000000Z',
            'NetworkSettings': {
                'Ports': {
                    '15672/tcp': [{'HostPort': '15672'}],
                    '5672/tcp': [{'HostPort': '5672'}]
                }
            },
            'State': {'Status': 'running'}
        }
        
        self.mock_client.containers.get.return_value = mock_container
        
        result = self.docker_manager.get_container_info("container-123")
        
        assert isinstance(result, ContainerInfo)
        assert result.instance_id == "test-instance"
        assert result.container_id == "container-123"
        assert result.status == "running"
        assert result.management_port == 15672
        assert result.amqp_port == 5672
    
    def test_get_container_info_not_found(self):
        """Test getting info for non-existent container returns None."""
        self.mock_client.containers.get.side_effect = docker.errors.NotFound("Container not found")
        
        result = self.docker_manager.get_container_info("nonexistent")
        assert result is None
    
    def test_get_container_info_empty_id(self):
        """Test getting container info with empty ID returns None."""
        result = self.docker_manager.get_container_info("")
        assert result is None
    
    def test_is_container_running_true(self):
        """Test checking if container is running returns True."""
        mock_container = Mock()
        mock_container.status = "running"
        
        self.mock_client.containers.get.return_value = mock_container
        
        result = self.docker_manager.is_container_running("container-123")
        assert result is True
    
    def test_is_container_running_false(self):
        """Test checking if container is running returns False for stopped container."""
        mock_container = Mock()
        mock_container.status = "stopped"
        
        self.mock_client.containers.get.return_value = mock_container
        
        result = self.docker_manager.is_container_running("container-123")
        assert result is False
    
    def test_is_container_running_not_found(self):
        """Test checking if non-existent container is running returns False."""
        self.mock_client.containers.get.side_effect = docker.errors.NotFound("Container not found")
        
        result = self.docker_manager.is_container_running("nonexistent")
        assert result is False
    
    def test_is_container_running_empty_id(self):
        """Test checking if container with empty ID is running returns False."""
        result = self.docker_manager.is_container_running("")
        assert result is False
    
    def test_cleanup_containers_success(self):
        """Test successfully cleaning up containers."""
        # Mock containers to clean up
        mock_container1 = Mock()
        mock_container1.name = "osb-rabbitmq-instance1"
        mock_container1.status = "running"
        mock_container1.stop.return_value = None
        mock_container1.remove.return_value = None
        
        mock_container2 = Mock()
        mock_container2.name = "osb-rabbitmq-instance2"
        mock_container2.status = "stopped"
        mock_container2.remove.return_value = None
        
        self.mock_client.containers.list.return_value = [mock_container1, mock_container2]
        
        result = self.docker_manager.cleanup_containers("osb-rabbitmq")
        
        assert result == 2
        self.mock_client.containers.list.assert_called_once_with(
            all=True,
            filters={'name': 'osb-rabbitmq'}
        )
        mock_container1.stop.assert_called_once_with(timeout=10)
        mock_container1.remove.assert_called_once_with(force=True)
        mock_container2.stop.assert_not_called()
        mock_container2.remove.assert_called_once_with(force=True)
    
    def test_cleanup_containers_empty_prefix(self):
        """Test cleanup with empty prefix returns 0."""
        result = self.docker_manager.cleanup_containers("")
        assert result == 0
    
    def test_cleanup_containers_partial_failure(self):
        """Test cleanup with some containers failing to be removed."""
        mock_container1 = Mock()
        mock_container1.name = "osb-rabbitmq-instance1"
        mock_container1.status = "running"
        mock_container1.stop.return_value = None
        mock_container1.remove.return_value = None
        
        mock_container2 = Mock()
        mock_container2.name = "osb-rabbitmq-instance2"
        mock_container2.status = "stopped"
        mock_container2.remove.side_effect = Exception("Remove failed")
        
        self.mock_client.containers.list.return_value = [mock_container1, mock_container2]
        
        result = self.docker_manager.cleanup_containers("osb-rabbitmq")
        
        # Should return 1 (only one successfully cleaned up)
        assert result == 1
    
    def test_get_container_logs_success(self):
        """Test successfully getting container logs."""
        mock_container = Mock()
        mock_container.logs.return_value = b"Log line 1\nLog line 2\n"
        
        self.mock_client.containers.get.return_value = mock_container
        
        result = self.docker_manager.get_container_logs("container-123", tail=50)
        
        assert result == "Log line 1\nLog line 2\n"
        mock_container.logs.assert_called_once_with(tail=50, timestamps=True)
    
    def test_get_container_logs_not_found(self):
        """Test getting logs for non-existent container."""
        self.mock_client.containers.get.side_effect = docker.errors.NotFound("Container not found")
        
        result = self.docker_manager.get_container_logs("nonexistent")
        
        assert "not found" in result.lower()
    
    def test_get_container_logs_empty_id(self):
        """Test getting logs with empty container ID."""
        result = self.docker_manager.get_container_logs("")
        assert result == ""
    
    def test_list_rabbitmq_containers(self):
        """Test listing all RabbitMQ containers."""
        mock_container1 = Mock()
        mock_container1.id = "container-1"
        mock_container2 = Mock()
        mock_container2.id = "container-2"
        
        self.mock_client.containers.list.return_value = [mock_container1, mock_container2]
        
        # Mock get_container_info calls
        with patch.object(self.docker_manager, 'get_container_info') as mock_get_info:
            mock_info1 = Mock(spec=ContainerInfo)
            mock_info2 = Mock(spec=ContainerInfo)
            mock_get_info.side_effect = [mock_info1, mock_info2]
            
            result = self.docker_manager.list_rabbitmq_containers()
            
            assert len(result) == 2
            assert result[0] == mock_info1
            assert result[1] == mock_info2
            
            self.mock_client.containers.list.assert_called_once_with(
                all=True,
                filters={'name': Config.CONTAINER_NAME_PREFIX}
            )
    
    def test_health_check_healthy(self):
        """Test health check when Docker daemon is healthy."""
        self.mock_client.info.return_value = {
            'ContainersRunning': 5,
            'Containers': 10,
            'Images': 20
        }
        self.mock_client.version.return_value = {
            'Version': '20.10.0',
            'ApiVersion': '1.41'
        }
        
        result = self.docker_manager.health_check()
        
        assert result['status'] == 'healthy'
        assert result['docker_version'] == '20.10.0'
        assert result['api_version'] == '1.41'
        assert result['containers_running'] == 5
        assert result['containers_total'] == 10
        assert result['images_count'] == 20
    
    def test_health_check_unhealthy(self):
        """Test health check when Docker daemon is unhealthy."""
        self.mock_client.info.side_effect = Exception("Connection failed")
        
        result = self.docker_manager.health_check()
        
        assert result['status'] == 'unhealthy'
        assert 'error' in result