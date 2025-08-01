"""Unit tests for OSBHandler class."""

import pytest
from unittest.mock import Mock, patch
from datetime import datetime

from app.handlers import OSBHandler
from app.models import (
    ContainerInfo,
    StateManagerInterface,
    DockerManagerInterface,
    OSBError,
    InstanceNotFoundError,
    InstanceAlreadyExistsError,
    ValidationError,
    ContainerOperationError
)
from app.config import Config


class TestOSBHandler:
    """Test cases for OSBHandler class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.mock_state_manager = Mock()
        self.mock_docker_manager = Mock()
        self.osb_handler = OSBHandler(
            state_manager=self.mock_state_manager,
            docker_manager=self.mock_docker_manager
        )
        
        # Sample container info for tests
        self.sample_container_info = ContainerInfo(
            instance_id="test-instance",
            container_id="container-123",
            container_name="osb-rabbitmq-test-instance",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    
    def test_init_success(self):
        """Test successful initialization of OSBHandler."""
        handler = OSBHandler(self.mock_state_manager, self.mock_docker_manager)
        assert handler.state_manager == self.mock_state_manager
        assert handler.docker_manager == self.mock_docker_manager
    
    def test_init_missing_state_manager(self):
        """Test initialization fails with missing state manager."""
        with pytest.raises(OSBError) as exc_info:
            OSBHandler(None, self.mock_docker_manager)
        
        assert exc_info.value.error_code == "InvalidConfiguration"
        assert "State manager is required" in exc_info.value.message
    
    def test_init_missing_docker_manager(self):
        """Test initialization fails with missing docker manager."""
        with pytest.raises(OSBError) as exc_info:
            OSBHandler(self.mock_state_manager, None)
        
        assert exc_info.value.error_code == "InvalidConfiguration"
        assert "Docker manager is required" in exc_info.value.message
    
    def test_get_catalog(self):
        """Test getting OSB service catalog."""
        catalog = self.osb_handler.get_catalog()
        
        # Verify catalog structure
        assert "services" in catalog
        assert len(catalog["services"]) == 1
        
        service = catalog["services"][0]
        assert service["id"] == Config.SERVICE_ID
        assert service["name"] == "RabbitMQ"
        assert service["bindable"] is False
        assert service["instances_retrievable"] is True
        
        # Verify plans
        assert "plans" in service
        assert len(service["plans"]) == 1
        
        plan = service["plans"][0]
        assert plan["id"] == Config.PLAN_ID
        assert plan["name"] == "small"
        assert plan["free"] is True
        
        # Verify schema
        assert "schemas" in plan
        assert "service_instance" in plan["schemas"]
        assert "create" in plan["schemas"]["service_instance"]
    
    def test_provision_instance_success(self):
        """Test successfully provisioning an instance."""
        # Mock state manager
        self.mock_state_manager.instance_exists.return_value = False
        self.mock_state_manager.store_instance.return_value = None
        
        # Mock docker manager
        self.mock_docker_manager.create_rabbitmq_container.return_value = self.sample_container_info
        
        # Test provisioning
        result = self.osb_handler.provision_instance(
            instance_id="test-instance",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={"management_port": 15672, "amqp_port": 5672}
        )
        
        # Verify result
        assert "dashboard_url" in result
        assert "operation" in result
        assert "metadata" in result
        assert result["dashboard_url"] == self.sample_container_info.dashboard_url
        assert result["operation"] == "provision-test-instance"
        
        # Verify metadata
        metadata = result["metadata"]
        assert metadata["instance_id"] == "test-instance"
        assert metadata["container_id"] == "container-123"
        assert metadata["management_port"] == 15672
        assert metadata["amqp_port"] == 5672
        assert "credentials" in metadata
        
        # Verify manager calls
        self.mock_state_manager.instance_exists.assert_called_once_with("test-instance")
        self.mock_docker_manager.create_rabbitmq_container.assert_called_once_with(
            instance_id="test-instance",
            management_port=15672,
            amqp_port=5672
        )
        self.mock_state_manager.store_instance.assert_called_once_with("test-instance", self.sample_container_info)
    
    def test_provision_instance_default_parameters(self):
        """Test provisioning instance with default parameters."""
        self.mock_state_manager.instance_exists.return_value = False
        self.mock_docker_manager.create_rabbitmq_container.return_value = self.sample_container_info
        
        result = self.osb_handler.provision_instance(
            instance_id="test-instance",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID
        )
        
        # Verify default ports were used
        self.mock_docker_manager.create_rabbitmq_container.assert_called_once_with(
            instance_id="test-instance",
            management_port=Config.MANAGEMENT_PORT,
            amqp_port=Config.AMQP_PORT
        )
    
    def test_provision_instance_already_exists(self):
        """Test provisioning instance that already exists raises error."""
        self.mock_state_manager.instance_exists.return_value = True
        
        with pytest.raises(InstanceAlreadyExistsError) as exc_info:
            self.osb_handler.provision_instance(
                instance_id="test-instance",
                service_id=Config.SERVICE_ID,
                plan_id=Config.PLAN_ID
            )
        
        assert exc_info.value.instance_id == "test-instance"
    
    def test_provision_instance_invalid_service_id(self):
        """Test provisioning with invalid service ID raises validation error."""
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.provision_instance(
                instance_id="test-instance",
                service_id="invalid-service",
                plan_id=Config.PLAN_ID
            )
        
        assert exc_info.value.field == "service_id"
        assert "Invalid service ID" in exc_info.value.message
    
    def test_provision_instance_invalid_plan_id(self):
        """Test provisioning with invalid plan ID raises validation error."""
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.provision_instance(
                instance_id="test-instance",
                service_id=Config.SERVICE_ID,
                plan_id="invalid-plan"
            )
        
        assert exc_info.value.field == "plan_id"
        assert "Invalid plan ID" in exc_info.value.message
    
    def test_provision_instance_invalid_port_parameters(self):
        """Test provisioning with invalid port parameters raises validation error."""
        self.mock_state_manager.instance_exists.return_value = False
        
        # Test invalid management port
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.provision_instance(
                instance_id="test-instance",
                service_id=Config.SERVICE_ID,
                plan_id=Config.PLAN_ID,
                parameters={"management_port": 70000}
            )
        
        assert exc_info.value.field == "management_port"
        
        # Test same ports
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.provision_instance(
                instance_id="test-instance",
                service_id=Config.SERVICE_ID,
                plan_id=Config.PLAN_ID,
                parameters={"management_port": 5672, "amqp_port": 5672}
            )
        
        assert exc_info.value.field == "ports"
    
    def test_provision_instance_container_creation_failure(self):
        """Test provisioning with container creation failure cleans up state."""
        self.mock_state_manager.instance_exists.return_value = False
        self.mock_docker_manager.create_rabbitmq_container.side_effect = ContainerOperationError(
            "create", "test-container", "Docker daemon not available"
        )
        
        with pytest.raises(ContainerOperationError):
            self.osb_handler.provision_instance(
                instance_id="test-instance",
                service_id=Config.SERVICE_ID,
                plan_id=Config.PLAN_ID
            )
        
        # Verify cleanup was attempted
        self.mock_state_manager.remove_instance.assert_called_once_with("test-instance")
    
    def test_deprovision_instance_success(self):
        """Test successfully deprovisioning an instance."""
        # Mock state manager
        self.mock_state_manager.get_instance.return_value = self.sample_container_info
        self.mock_state_manager.remove_instance.return_value = True
        
        # Mock docker manager
        self.mock_docker_manager.remove_container.return_value = True
        
        # Test deprovisioning
        result = self.osb_handler.deprovision_instance("test-instance")
        
        # Verify result
        assert "operation" in result
        assert "metadata" in result
        assert result["operation"] == "deprovision-test-instance"
        
        metadata = result["metadata"]
        assert metadata["instance_id"] == "test-instance"
        assert metadata["container_id"] == "container-123"
        assert metadata["container_removed"] is True
        assert metadata["state_removed"] is True
        
        # Verify manager calls
        self.mock_state_manager.get_instance.assert_called_once_with("test-instance")
        self.mock_docker_manager.remove_container.assert_called_once_with("container-123")
        self.mock_state_manager.remove_instance.assert_called_once_with("test-instance")
    
    def test_deprovision_instance_not_found(self):
        """Test deprovisioning non-existent instance raises error."""
        self.mock_state_manager.get_instance.return_value = None
        
        with pytest.raises(InstanceNotFoundError) as exc_info:
            self.osb_handler.deprovision_instance("nonexistent")
        
        assert exc_info.value.instance_id == "nonexistent"
    
    def test_deprovision_instance_container_removal_failure(self):
        """Test deprovisioning with container removal failure still cleans up state."""
        self.mock_state_manager.get_instance.return_value = self.sample_container_info
        self.mock_docker_manager.remove_container.side_effect = ContainerOperationError(
            "remove", "container-123", "Container removal failed"
        )
        
        with pytest.raises(ContainerOperationError):
            self.osb_handler.deprovision_instance("test-instance")
        
        # Verify state cleanup was still attempted
        self.mock_state_manager.remove_instance.assert_called_once_with("test-instance")
    
    def test_validate_provision_request_success(self):
        """Test successful provision request validation."""
        # Should not raise any exception
        self.osb_handler.validate_provision_request(
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={"management_port": 15672, "amqp_port": 5672}
        )
    
    def test_validate_provision_request_empty_service_id(self):
        """Test validation fails for empty service ID."""
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.validate_provision_request("", Config.PLAN_ID)
        
        assert exc_info.value.field == "service_id"
        assert "Service ID is required" in exc_info.value.message
    
    def test_validate_provision_request_invalid_parameters(self):
        """Test validation fails for invalid parameters."""
        # Test non-dict parameters
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.validate_provision_request(
                Config.SERVICE_ID, Config.PLAN_ID, "invalid"
            )
        
        assert exc_info.value.field == "parameters"
        
        # Test invalid port type
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.validate_provision_request(
                Config.SERVICE_ID, Config.PLAN_ID, {"management_port": "invalid"}
            )
        
        assert exc_info.value.field == "management_port"
        
        # Test unknown parameters
        with pytest.raises(ValidationError) as exc_info:
            self.osb_handler.validate_provision_request(
                Config.SERVICE_ID, Config.PLAN_ID, {"unknown_param": "value"}
            )
        
        assert exc_info.value.field == "parameters"
        assert "Unknown parameters" in exc_info.value.message
    
    def test_get_instance_info_success(self):
        """Test successfully getting instance information."""
        self.mock_state_manager.get_instance_or_raise.return_value = self.sample_container_info
        self.mock_docker_manager.is_container_running.return_value = True
        
        result = self.osb_handler.get_instance_info("test-instance")
        
        # Verify result structure
        assert result["instance_id"] == "test-instance"
        assert result["service_id"] == Config.SERVICE_ID
        assert result["plan_id"] == Config.PLAN_ID
        assert result["container_id"] == "container-123"
        assert result["status"] == "running"
        assert result["is_healthy"] is True
        assert "credentials" in result
        assert "created_at" in result
        assert "updated_at" in result
        
        # Verify credentials
        credentials = result["credentials"]
        assert credentials["username"] == Config.RABBITMQ_DEFAULT_USER
        assert credentials["password"] == Config.RABBITMQ_DEFAULT_PASS
        assert "management_url" in credentials
        assert "amqp_url" in credentials
    
    def test_get_instance_info_status_update(self):
        """Test getting instance info updates status when changed."""
        # Container info shows running, but Docker shows stopped
        self.mock_state_manager.get_instance_or_raise.return_value = self.sample_container_info
        self.mock_docker_manager.is_container_running.return_value = False
        
        result = self.osb_handler.get_instance_info("test-instance")
        
        # Verify status was updated
        assert result["status"] == "stopped"
        self.mock_state_manager.update_instance_status.assert_called_once_with("test-instance", "stopped")
    
    def test_get_instance_info_not_found(self):
        """Test getting info for non-existent instance raises error."""
        self.mock_state_manager.get_instance_or_raise.side_effect = InstanceNotFoundError("nonexistent")
        
        with pytest.raises(InstanceNotFoundError):
            self.osb_handler.get_instance_info("nonexistent")
    
    def test_list_instances_success(self):
        """Test successfully listing all instances."""
        self.mock_state_manager.list_instances.return_value = ["instance-1", "instance-2"]
        self.mock_state_manager.get_storage_info.return_value = {
            "total_instances": 2,
            "running_instances": 1,
            "stopped_instances": 1
        }
        
        # Mock get_instance_info calls
        with patch.object(self.osb_handler, 'get_instance_info') as mock_get_info:
            mock_get_info.side_effect = [
                {"instance_id": "instance-1", "status": "running"},
                {"instance_id": "instance-2", "status": "stopped"}
            ]
            
            result = self.osb_handler.list_instances()
            
            assert "instances" in result
            assert "total_count" in result
            assert "storage_info" in result
            assert len(result["instances"]) == 2
            assert result["total_count"] == 2
    
    def test_list_instances_with_errors(self):
        """Test listing instances handles individual instance errors."""
        self.mock_state_manager.list_instances.return_value = ["instance-1", "instance-2"]
        self.mock_state_manager.get_storage_info.return_value = {"total_instances": 2}
        
        # Mock get_instance_info with one success and one error
        with patch.object(self.osb_handler, 'get_instance_info') as mock_get_info:
            mock_get_info.side_effect = [
                {"instance_id": "instance-1", "status": "running"},
                Exception("Instance error")
            ]
            
            result = self.osb_handler.list_instances()
            
            assert len(result["instances"]) == 2
            assert result["instances"][0]["instance_id"] == "instance-1"
            assert result["instances"][1]["status"] == "error"
    
    def test_health_check_healthy(self):
        """Test health check when all components are healthy."""
        self.mock_docker_manager.health_check.return_value = {"status": "healthy"}
        self.mock_state_manager.get_storage_info.return_value = {"total_instances": 5}
        
        result = self.osb_handler.health_check()
        
        assert result["status"] == "healthy"
        assert "timestamp" in result
        assert "components" in result
        assert result["components"]["docker"]["status"] == "healthy"
        assert result["components"]["state_manager"]["status"] == "healthy"
    
    def test_health_check_docker_unhealthy(self):
        """Test health check when Docker is unhealthy."""
        self.mock_docker_manager.health_check.return_value = {"status": "unhealthy"}
        self.mock_state_manager.get_storage_info.return_value = {"total_instances": 5}
        
        result = self.osb_handler.health_check()
        
        assert result["status"] == "unhealthy"
        assert "Docker daemon is unhealthy" in result["message"]
    
    def test_health_check_exception(self):
        """Test health check handles exceptions gracefully."""
        self.mock_docker_manager.health_check.side_effect = Exception("Health check failed")
        
        result = self.osb_handler.health_check()
        
        assert result["status"] == "unhealthy"
        assert "error" in result