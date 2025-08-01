"""Unit tests for data models and interfaces."""

import pytest
from datetime import datetime
from app.models import (
    ContainerInfo,
    OSBError,
    InstanceNotFoundError,
    InstanceAlreadyExistsError,
    ContainerOperationError,
    ValidationError,
    ServiceUnavailableError
)


class TestContainerInfo:
    """Test cases for ContainerInfo dataclass."""
    
    def test_container_info_creation(self):
        """Test creating a valid ContainerInfo instance."""
        now = datetime.now()
        container_info = ContainerInfo(
            instance_id="test-instance",
            container_id="container-123",
            container_name="osb-rabbitmq-test-instance",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=now,
            updated_at=now
        )
        
        assert container_info.instance_id == "test-instance"
        assert container_info.container_id == "container-123"
        assert container_info.is_running() is True
        assert container_info.is_healthy() is True
    
    def test_container_info_validation_empty_instance_id(self):
        """Test validation fails for empty instance_id."""
        now = datetime.now()
        with pytest.raises(ValueError, match="instance_id cannot be empty"):
            ContainerInfo(
                instance_id="",
                container_id="container-123",
                container_name="test-container",
                status="running",
                management_port=15672,
                amqp_port=5672,
                dashboard_url="http://localhost:15672",
                created_at=now,
                updated_at=now
            )
    
    def test_container_info_validation_invalid_port(self):
        """Test validation fails for invalid port numbers."""
        now = datetime.now()
        with pytest.raises(ValueError, match="Invalid management_port"):
            ContainerInfo(
                instance_id="test-instance",
                container_id="container-123",
                container_name="test-container",
                status="running",
                management_port=70000,  # Invalid port
                amqp_port=5672,
                dashboard_url="http://localhost:15672",
                created_at=now,
                updated_at=now
            )
    
    def test_container_info_status_methods(self):
        """Test status checking methods."""
        now = datetime.now()
        
        # Test running container
        running_container = ContainerInfo(
            instance_id="test-instance",
            container_id="container-123",
            container_name="test-container",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=now,
            updated_at=now
        )
        assert running_container.is_running() is True
        assert running_container.is_healthy() is True
        
        # Test stopped container
        stopped_container = ContainerInfo(
            instance_id="test-instance",
            container_id="container-123",
            container_name="test-container",
            status="stopped",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=now,
            updated_at=now
        )
        assert stopped_container.is_running() is False
        assert stopped_container.is_healthy() is False
    
    def test_container_info_to_dict(self):
        """Test converting ContainerInfo to dictionary."""
        now = datetime.now()
        container_info = ContainerInfo(
            instance_id="test-instance",
            container_id="container-123",
            container_name="test-container",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=now,
            updated_at=now,
            metadata={"key": "value"}
        )
        
        result = container_info.to_dict()
        
        assert result['instance_id'] == "test-instance"
        assert result['container_id'] == "container-123"
        assert result['status'] == "running"
        assert result['metadata'] == {"key": "value"}
        assert 'created_at' in result
        assert 'updated_at' in result
    
    def test_container_info_from_dict(self):
        """Test creating ContainerInfo from dictionary."""
        now = datetime.now()
        data = {
            'instance_id': "test-instance",
            'container_id': "container-123",
            'container_name': "test-container",
            'status': "running",
            'management_port': 15672,
            'amqp_port': 5672,
            'dashboard_url': "http://localhost:15672",
            'created_at': now.isoformat(),
            'updated_at': now.isoformat(),
            'metadata': {"key": "value"}
        }
        
        container_info = ContainerInfo.from_dict(data)
        
        assert container_info.instance_id == "test-instance"
        assert container_info.container_id == "container-123"
        assert container_info.metadata == {"key": "value"}


class TestOSBExceptions:
    """Test cases for OSB exception classes."""
    
    def test_osb_error_basic(self):
        """Test basic OSBError functionality."""
        error = OSBError(
            message="Test error",
            error_code="TestError",
            http_status=400
        )
        
        assert str(error) == "OSBError(TestError): Test error"
        assert error.message == "Test error"
        assert error.error_code == "TestError"
        assert error.http_status == 400
        
        error_dict = error.to_dict()
        assert error_dict['error'] == "TestError"
        assert error_dict['description'] == "Test error"
    
    def test_instance_not_found_error(self):
        """Test InstanceNotFoundError."""
        error = InstanceNotFoundError("test-instance")
        
        assert error.instance_id == "test-instance"
        assert error.http_status == 404
        assert error.error_code == "InstanceNotFound"
        assert "test-instance" in error.message
    
    def test_instance_already_exists_error(self):
        """Test InstanceAlreadyExistsError."""
        error = InstanceAlreadyExistsError("test-instance")
        
        assert error.instance_id == "test-instance"
        assert error.http_status == 409
        assert error.error_code == "InstanceAlreadyExists"
        assert "test-instance" in error.message
    
    def test_container_operation_error(self):
        """Test ContainerOperationError."""
        error = ContainerOperationError("create", "test-container", "Docker daemon not running")
        
        assert error.operation == "create"
        assert error.container_name == "test-container"
        assert error.cause == "Docker daemon not running"
        assert error.http_status == 500
        assert error.error_code == "ContainerOperationFailed"
        
        error_dict = error.to_dict()
        assert error_dict['operation'] == "create"
        assert error_dict['container_name'] == "test-container"
        assert error_dict['cause'] == "Docker daemon not running"
    
    def test_validation_error(self):
        """Test ValidationError."""
        error = ValidationError("service_id", "Service ID is required")
        
        assert error.field == "service_id"
        assert error.http_status == 400
        assert error.error_code == "ValidationFailed"
        assert "service_id" in error.message
        
        error_dict = error.to_dict()
        assert error_dict['field'] == "service_id"
    
    def test_service_unavailable_error(self):
        """Test ServiceUnavailableError."""
        error = ServiceUnavailableError()
        
        assert error.http_status == 503
        assert error.error_code == "ServiceUnavailable"
        assert "unavailable" in error.message.lower()
        
        # Test with custom message
        custom_error = ServiceUnavailableError("Custom unavailable message")
        assert custom_error.message == "Custom unavailable message"