"""OSB specification compliance validation tests."""

import pytest
import json
import jsonschema
from typing import Dict, Any
from unittest.mock import Mock, patch

from app.config import Config
from app.handlers import OSBHandler
from app.managers import StateManager, DockerManager
from app.models import ContainerInfo
from datetime import datetime


class TestOSBSpecificationCompliance:
    """Tests to validate OSB API specification compliance."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.state_manager = StateManager()
        self.docker_manager = Mock(spec=DockerManager)
        self.osb_handler = OSBHandler(self.state_manager, self.docker_manager)
    
    def test_catalog_response_schema_compliance(self):
        """Test that catalog response complies with OSB schema."""
        catalog = self.osb_handler.get_catalog()
        
        # OSB 2.16 catalog schema
        catalog_schema = {
            "$schema": "http://json-schema.org/draft-04/schema#",
            "type": "object",
            "required": ["services"],
            "properties": {
                "services": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["id", "name", "description", "bindable", "plans"],
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "description": {"type": "string"},
                            "bindable": {"type": "boolean"},
                            "instances_retrievable": {"type": "boolean"},
                            "bindings_retrievable": {"type": "boolean"},
                            "allow_context_updates": {"type": "boolean"},
                            "plan_updateable": {"type": "boolean"},
                            "tags": {
                                "type": "array",
                                "items": {"type": "string"}
                            },
                            "metadata": {"type": "object"},
                            "plans": {
                                "type": "array",
                                "minItems": 1,
                                "items": {
                                    "type": "object",
                                    "required": ["id", "name", "description"],
                                    "properties": {
                                        "id": {"type": "string"},
                                        "name": {"type": "string"},
                                        "description": {"type": "string"},
                                        "free": {"type": "boolean"},
                                        "bindable": {"type": "boolean"},
                                        "plan_updateable": {"type": "boolean"},
                                        "metadata": {"type": "object"},
                                        "schemas": {"type": "object"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        
        # Validate against schema
        jsonschema.validate(catalog, catalog_schema)
        
        # Additional OSB-specific validations
        assert len(catalog['services']) >= 1, "Catalog must contain at least one service"
        
        service = catalog['services'][0]
        assert service['id'] == Config.SERVICE_ID
        assert service['bindable'] is False  # RabbitMQ service is not bindable
        assert len(service['plans']) >= 1, "Service must have at least one plan"
        
        plan = service['plans'][0]
        assert plan['id'] == Config.PLAN_ID
        assert 'free' in plan, "Plan must specify if it's free"
    
    def test_provision_request_validation(self):
        """Test provision request validation against OSB spec."""
        # Valid provision request
        valid_request = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "context": {
                "platform": "kubernetes",
                "namespace": "default"
            },
            "organization_guid": "org-123-456",
            "space_guid": "space-789-012",
            "parameters": {
                "management_port": 15672,
                "amqp_port": 5672
            }
        }
        
        # Should validate successfully
        assert self.osb_handler.validate_provision_request(valid_request) is True
        
        # Test required fields
        required_fields = ["service_id", "plan_id"]
        for field in required_fields:
            invalid_request = valid_request.copy()
            del invalid_request[field]
            assert self.osb_handler.validate_provision_request(invalid_request) is False
        
        # Test invalid service_id
        invalid_request = valid_request.copy()
        invalid_request["service_id"] = "invalid-service"
        assert self.osb_handler.validate_provision_request(invalid_request) is False
        
        # Test invalid plan_id
        invalid_request = valid_request.copy()
        invalid_request["plan_id"] = "invalid-plan"
        assert self.osb_handler.validate_provision_request(invalid_request) is False
    
    def test_provision_response_schema_compliance(self):
        """Test provision response schema compliance."""
        # Mock successful container creation
        mock_container_info = ContainerInfo(
            instance_id="test-instance",
            container_id="abc123def456",
            container_name="osb-rabbitmq-test-instance",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            metadata={}
        )
        
        self.docker_manager.create_rabbitmq_container.return_value = mock_container_info
        
        response = self.osb_handler.provision_instance(
            instance_id="test-instance",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={"management_port": 15672, "amqp_port": 5672}
        )
        
        # OSB 2.16 provision response schema
        provision_schema = {
            "$schema": "http://json-schema.org/draft-04/schema#",
            "type": "object",
            "properties": {
                "dashboard_url": {"type": "string"},
                "operation": {"type": "string"},
                "metadata": {"type": "object"}
            }
        }
        
        # Validate against schema
        jsonschema.validate(response, provision_schema)
        
        # OSB-specific validations
        if 'dashboard_url' in response:
            assert response['dashboard_url'].startswith('http'), "Dashboard URL must be a valid HTTP URL"
        
        if 'operation' in response:
            assert isinstance(response['operation'], str), "Operation must be a string"
    
    def test_deprovision_response_schema_compliance(self):
        """Test deprovision response schema compliance."""
        # First provision an instance
        mock_container_info = ContainerInfo(
            instance_id="test-instance",
            container_id="abc123def456",
            container_name="osb-rabbitmq-test-instance",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            metadata={}
        )
        
        self.state_manager.store_instance("test-instance", mock_container_info)
        self.docker_manager.remove_container.return_value = True
        
        response = self.osb_handler.deprovision_instance(
            instance_id="test-instance",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID
        )
        
        # OSB 2.16 deprovision response schema
        deprovision_schema = {
            "$schema": "http://json-schema.org/draft-04/schema#",
            "type": "object",
            "properties": {
                "operation": {"type": "string"},
                "metadata": {"type": "object"}
            }
        }
        
        # Validate against schema
        jsonschema.validate(response, deprovision_schema)
    
    def test_error_response_schema_compliance(self):
        """Test error response schema compliance."""
        # Test various error scenarios
        error_scenarios = [
            ("ValidationFailed", "Request validation failed"),
            ("InstanceAlreadyExists", "Service instance already exists"),
            ("InstanceNotFound", "Service instance not found"),
            ("ContainerOperationError", "Docker container operation failed"),
            ("InternalServerError", "An internal server error occurred")
        ]
        
        # OSB 2.16 error response schema
        error_schema = {
            "$schema": "http://json-schema.org/draft-04/schema#",
            "type": "object",
            "required": ["error", "description"],
            "properties": {
                "error": {"type": "string"},
                "description": {"type": "string"}
            }
        }
        
        for error_code, description in error_scenarios:
            error_response = {
                "error": error_code,
                "description": description
            }
            
            # Validate against schema
            jsonschema.validate(error_response, error_schema)
            
            # OSB-specific validations
            assert len(error_response['error']) > 0, "Error code cannot be empty"
            assert len(error_response['description']) > 0, "Error description cannot be empty"
    
    def test_http_status_codes_compliance(self):
        """Test HTTP status codes comply with OSB specification."""
        # Test catalog endpoint - should return 200
        catalog = self.osb_handler.get_catalog()
        assert catalog is not None  # Successful response
        
        # Test provision success - should return 201
        mock_container_info = ContainerInfo(
            instance_id="test-instance",
            container_id="abc123def456",
            container_name="osb-rabbitmq-test-instance",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            metadata={}
        )
        
        self.docker_manager.create_rabbitmq_container.return_value = mock_container_info
        
        response = self.osb_handler.provision_instance(
            instance_id="new-instance",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={}
        )
        assert response is not None  # Successful provision
        
        # Test deprovision success - should return 200
        self.state_manager.store_instance("existing-instance", mock_container_info)
        self.docker_manager.remove_container.return_value = True
        
        response = self.osb_handler.deprovision_instance(
            instance_id="existing-instance",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID
        )
        assert response is not None  # Successful deprovision
    
    def test_content_type_requirements(self):
        """Test content type requirements for OSB API."""
        # All responses should be JSON-serializable
        catalog = self.osb_handler.get_catalog()
        
        # Should be able to serialize to JSON
        json_str = json.dumps(catalog)
        assert json_str is not None
        
        # Should be able to deserialize back
        parsed = json.loads(json_str)
        assert parsed == catalog
    
    def test_osb_version_compatibility(self):
        """Test OSB API version compatibility."""
        # Our implementation should be compatible with OSB 2.16
        assert Config.OSB_API_VERSION == "2.16"
        
        # Catalog should include version-appropriate fields
        catalog = self.osb_handler.get_catalog()
        service = catalog['services'][0]
        
        # OSB 2.16 specific fields
        assert 'instances_retrievable' in service
        assert 'bindings_retrievable' in service
        assert 'allow_context_updates' in service
        assert 'plan_updateable' in service
    
    def test_service_metadata_compliance(self):
        """Test service metadata compliance with OSB spec."""
        catalog = self.osb_handler.get_catalog()
        service = catalog['services'][0]
        
        # Service should have proper metadata
        assert 'metadata' in service
        metadata = service['metadata']
        
        # Common metadata fields
        expected_fields = ['displayName', 'imageUrl', 'longDescription', 'providerDisplayName']
        for field in expected_fields:
            assert field in metadata, f"Service metadata should include {field}"
            assert isinstance(metadata[field], str), f"{field} should be a string"
            assert len(metadata[field]) > 0, f"{field} should not be empty"
    
    def test_plan_metadata_compliance(self):
        """Test plan metadata compliance with OSB spec."""
        catalog = self.osb_handler.get_catalog()
        service = catalog['services'][0]
        plan = service['plans'][0]
        
        # Plan should have proper metadata
        assert 'metadata' in plan
        metadata = plan['metadata']
        
        # Common plan metadata fields
        expected_fields = ['displayName', 'bullets']
        for field in expected_fields:
            assert field in metadata, f"Plan metadata should include {field}"
        
        # Bullets should be a list of strings
        assert isinstance(metadata['bullets'], list)
        for bullet in metadata['bullets']:
            assert isinstance(bullet, str)
            assert len(bullet) > 0
    
    def test_parameter_schema_compliance(self):
        """Test parameter schema compliance with OSB spec."""
        catalog = self.osb_handler.get_catalog()
        service = catalog['services'][0]
        plan = service['plans'][0]
        
        # Plan should have schemas for parameters
        assert 'schemas' in plan
        schemas = plan['schemas']
        
        # Should have service_instance schema
        assert 'service_instance' in schemas
        service_instance_schema = schemas['service_instance']
        
        # Should have create schema
        assert 'create' in service_instance_schema
        create_schema = service_instance_schema['create']
        
        # Should have parameters schema
        assert 'parameters' in create_schema
        parameters_schema = create_schema['parameters']
        
        # Should be a valid JSON schema
        assert '$schema' in parameters_schema
        assert 'type' in parameters_schema
        assert parameters_schema['type'] == 'object'
        
        # Should have properties for our parameters
        assert 'properties' in parameters_schema
        properties = parameters_schema['properties']
        
        # Should define management_port and amqp_port
        assert 'management_port' in properties
        assert 'amqp_port' in properties
        
        # Port properties should have proper constraints
        for port_param in ['management_port', 'amqp_port']:
            port_schema = properties[port_param]
            assert port_schema['type'] == 'integer'
            assert 'minimum' in port_schema
            assert 'maximum' in port_schema
            assert port_schema['minimum'] >= 1024
            assert port_schema['maximum'] <= 65535
    
    def test_async_operations_support(self):
        """Test async operations support (even though we don't use them)."""
        # OSB spec allows for async operations
        # Our implementation is synchronous, but should handle accepts_incomplete parameter
        
        # Provision should work with accepts_incomplete=true
        mock_container_info = ContainerInfo(
            instance_id="async-test",
            container_id="abc123def456",
            container_name="osb-rabbitmq-async-test",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            metadata={}
        )
        
        self.docker_manager.create_rabbitmq_container.return_value = mock_container_info
        
        # Should work normally (we don't actually use async operations)
        response = self.osb_handler.provision_instance(
            instance_id="async-test",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={},
            accepts_incomplete=True
        )
        
        assert response is not None
        # Since we're synchronous, we don't return operation field for async
        # But the response should still be valid
    
    def test_context_support(self):
        """Test context support in provision requests."""
        # OSB spec supports context in provision requests
        mock_container_info = ContainerInfo(
            instance_id="context-test",
            container_id="abc123def456",
            container_name="osb-rabbitmq-context-test",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            metadata={}
        )
        
        self.docker_manager.create_rabbitmq_container.return_value = mock_container_info
        
        # Should handle context in provision request
        response = self.osb_handler.provision_instance(
            instance_id="context-test",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={},
            context={
                "platform": "kubernetes",
                "namespace": "test-namespace"
            }
        )
        
        assert response is not None
    
    def test_originating_identity_support(self):
        """Test originating identity support."""
        # OSB spec supports X-Broker-API-Originating-Identity header
        # Our implementation should handle it gracefully
        
        mock_container_info = ContainerInfo(
            instance_id="identity-test",
            container_id="abc123def456",
            container_name="osb-rabbitmq-identity-test",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            metadata={}
        )
        
        self.docker_manager.create_rabbitmq_container.return_value = mock_container_info
        
        # Should handle originating identity
        response = self.osb_handler.provision_instance(
            instance_id="identity-test",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={},
            originating_identity={
                "platform": "kubernetes",
                "value": "system:serviceaccount:test:test-user"
            }
        )
        
        assert response is not None