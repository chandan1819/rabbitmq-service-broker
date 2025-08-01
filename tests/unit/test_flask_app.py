"""Unit tests for Flask application and API endpoints."""

import pytest
import json
from unittest.mock import Mock, patch
from flask import Flask

from app.flask_app import create_app
from app.models import (
    OSBError,
    InstanceNotFoundError,
    InstanceAlreadyExistsError,
    ValidationError,
    ContainerOperationError
)
from app.config import Config


class TestFlaskApp:
    """Test cases for Flask application."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.mock_osb_handler = Mock()
        self.app = create_app(osb_handler=self.mock_osb_handler)
        self.client = self.app.test_client()
        self.app.config['TESTING'] = True
    
    def test_create_app_with_handler(self):
        """Test creating app with provided OSB handler."""
        app = create_app(osb_handler=self.mock_osb_handler)
        assert app.osb_handler == self.mock_osb_handler
    
    @patch('app.flask_app.StateManager')
    @patch('app.flask_app.DockerManager')
    @patch('app.flask_app.OSBHandler')
    def test_create_app_without_handler(self, mock_osb_handler, mock_docker_manager, mock_state_manager):
        """Test creating app without provided OSB handler creates default components."""
        mock_handler_instance = Mock()
        mock_osb_handler.return_value = mock_handler_instance
        
        app = create_app()
        
        mock_state_manager.assert_called_once()
        mock_docker_manager.assert_called_once()
        mock_osb_handler.assert_called_once()
        assert app.osb_handler == mock_handler_instance
    
    def test_root_endpoint(self):
        """Test root endpoint returns API information."""
        response = self.client.get('/')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['name'] == "RabbitMQ OSB API"
        assert data['version'] == Config.OSB_API_VERSION
        assert 'endpoints' in data
        assert 'timestamp' in data
    
    def test_get_catalog_success(self):
        """Test successful catalog retrieval."""
        mock_catalog = {
            "services": [{
                "id": "test-service",
                "name": "Test Service"
            }]
        }
        self.mock_osb_handler.get_catalog.return_value = mock_catalog
        
        response = self.client.get('/v2/catalog')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data == mock_catalog
        self.mock_osb_handler.get_catalog.assert_called_once()
    
    def test_get_catalog_failure(self):
        """Test catalog retrieval failure."""
        self.mock_osb_handler.get_catalog.side_effect = Exception("Catalog error")
        
        response = self.client.get('/v2/catalog')
        
        assert response.status_code == 500
        data = json.loads(response.data)
        assert data['error'] == "CatalogRetrievalFailed"
    
    def test_provision_instance_success(self):
        """Test successful instance provisioning."""
        mock_response = {
            "dashboard_url": "http://localhost:15672",
            "operation": "provision-test-instance"
        }
        self.mock_osb_handler.provision_instance.return_value = mock_response
        
        request_data = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "parameters": {"management_port": 15672}
        }
        
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data=json.dumps(request_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = json.loads(response.data)
        assert data == mock_response
        
        self.mock_osb_handler.provision_instance.assert_called_once_with(
            instance_id="test-instance",
            service_id=Config.SERVICE_ID,
            plan_id=Config.PLAN_ID,
            parameters={"management_port": 15672}
        )
    
    def test_provision_instance_missing_content_type(self):
        """Test provisioning with missing content type."""
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data='{"service_id": "test"}'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        assert "content_type" in data['description']
    
    def test_provision_instance_missing_body(self):
        """Test provisioning with missing request body."""
        response = self.client.put(
            '/v2/service_instances/test-instance',
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        # Flask's built-in handler catches this before our validation
        assert data['error'] == "BadRequest"
    
    def test_provision_instance_empty_body(self):
        """Test provisioning with empty JSON body."""
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data=json.dumps({}),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        # Empty JSON body will fail on missing service_id validation
        assert "service_id" in data['description']
    
    def test_provision_instance_missing_service_id(self):
        """Test provisioning with missing service_id."""
        request_data = {
            "plan_id": Config.PLAN_ID
        }
        
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data=json.dumps(request_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        assert "service_id" in data['description']
    
    def test_provision_instance_missing_plan_id(self):
        """Test provisioning with missing plan_id."""
        request_data = {
            "service_id": Config.SERVICE_ID
        }
        
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data=json.dumps(request_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        assert "plan_id" in data['description']
    
    def test_provision_instance_already_exists(self):
        """Test provisioning instance that already exists."""
        self.mock_osb_handler.provision_instance.side_effect = InstanceAlreadyExistsError("test-instance")
        
        request_data = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID
        }
        
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data=json.dumps(request_data),
            content_type='application/json'
        )
        
        assert response.status_code == 409
        data = json.loads(response.data)
        assert data['error'] == "InstanceAlreadyExists"
    
    def test_provision_instance_validation_error(self):
        """Test provisioning with validation error."""
        self.mock_osb_handler.provision_instance.side_effect = ValidationError("service_id", "Invalid service ID")
        
        request_data = {
            "service_id": "invalid-service",
            "plan_id": Config.PLAN_ID
        }
        
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data=json.dumps(request_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
    
    def test_deprovision_instance_success(self):
        """Test successful instance deprovisioning."""
        mock_response = {
            "operation": "deprovision-test-instance"
        }
        self.mock_osb_handler.deprovision_instance.return_value = mock_response
        
        response = self.client.delete(
            f'/v2/service_instances/test-instance?service_id={Config.SERVICE_ID}&plan_id={Config.PLAN_ID}'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data == mock_response
        
        self.mock_osb_handler.deprovision_instance.assert_called_once_with("test-instance")
    
    def test_deprovision_instance_missing_service_id(self):
        """Test deprovisioning with missing service_id query parameter."""
        response = self.client.delete(
            f'/v2/service_instances/test-instance?plan_id={Config.PLAN_ID}'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        assert "service_id" in data['description']
    
    def test_deprovision_instance_missing_plan_id(self):
        """Test deprovisioning with missing plan_id query parameter."""
        response = self.client.delete(
            f'/v2/service_instances/test-instance?service_id={Config.SERVICE_ID}'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        assert "plan_id" in data['description']
    
    def test_deprovision_instance_invalid_service_id(self):
        """Test deprovisioning with invalid service_id."""
        response = self.client.delete(
            f'/v2/service_instances/test-instance?service_id=invalid&plan_id={Config.PLAN_ID}'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        assert "Invalid service ID" in data['description']
    
    def test_deprovision_instance_invalid_plan_id(self):
        """Test deprovisioning with invalid plan_id."""
        response = self.client.delete(
            f'/v2/service_instances/test-instance?service_id={Config.SERVICE_ID}&plan_id=invalid'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['error'] == "ValidationFailed"
        assert "Invalid plan ID" in data['description']
    
    def test_deprovision_instance_not_found(self):
        """Test deprovisioning non-existent instance."""
        self.mock_osb_handler.deprovision_instance.side_effect = InstanceNotFoundError("nonexistent")
        
        response = self.client.delete(
            f'/v2/service_instances/nonexistent?service_id={Config.SERVICE_ID}&plan_id={Config.PLAN_ID}'
        )
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert data['error'] == "InstanceNotFound"
    
    def test_get_instance_success(self):
        """Test successful instance information retrieval."""
        mock_response = {
            "instance_id": "test-instance",
            "status": "running"
        }
        self.mock_osb_handler.get_instance_info.return_value = mock_response
        
        response = self.client.get('/v2/service_instances/test-instance')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data == mock_response
        
        self.mock_osb_handler.get_instance_info.assert_called_once_with("test-instance")
    
    def test_get_instance_not_found(self):
        """Test getting info for non-existent instance."""
        self.mock_osb_handler.get_instance_info.side_effect = InstanceNotFoundError("nonexistent")
        
        response = self.client.get('/v2/service_instances/nonexistent')
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert data['error'] == "InstanceNotFound"
    
    def test_health_check_healthy(self):
        """Test health check when system is healthy."""
        mock_health = {
            "status": "healthy",
            "components": {}
        }
        self.mock_osb_handler.health_check.return_value = mock_health
        
        response = self.client.get('/health')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data == mock_health
    
    def test_health_check_unhealthy(self):
        """Test health check when system is unhealthy."""
        mock_health = {
            "status": "unhealthy",
            "error": "Docker daemon not available"
        }
        self.mock_osb_handler.health_check.return_value = mock_health
        
        response = self.client.get('/health')
        
        assert response.status_code == 503
        data = json.loads(response.data)
        assert data == mock_health
    
    def test_health_check_exception(self):
        """Test health check with exception."""
        self.mock_osb_handler.health_check.side_effect = Exception("Health check failed")
        
        response = self.client.get('/health')
        
        assert response.status_code == 503
        data = json.loads(response.data)
        assert data['status'] == "unhealthy"
        assert "error" in data
    
    def test_list_instances_success(self):
        """Test successful instance listing."""
        mock_response = {
            "instances": [
                {"instance_id": "instance-1", "status": "running"},
                {"instance_id": "instance-2", "status": "stopped"}
            ],
            "total_count": 2
        }
        self.mock_osb_handler.list_instances.return_value = mock_response
        
        response = self.client.get('/instances')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data == mock_response
    
    def test_list_instances_failure(self):
        """Test instance listing failure."""
        self.mock_osb_handler.list_instances.side_effect = Exception("List failed")
        
        response = self.client.get('/instances')
        
        assert response.status_code == 500
        data = json.loads(response.data)
        assert data['error'] == "InstanceListFailed"
    
    def test_cors_headers(self):
        """Test CORS headers are added to responses."""
        response = self.client.get('/')
        
        assert response.headers['Access-Control-Allow-Origin'] == '*'
        assert 'GET, POST, PUT, DELETE, OPTIONS' in response.headers['Access-Control-Allow-Methods']
        assert 'Content-Type' in response.headers['Access-Control-Allow-Headers']
        assert response.headers['X-Broker-API-Version'] == Config.OSB_API_VERSION
    
    def test_options_requests(self):
        """Test CORS preflight OPTIONS requests."""
        endpoints = [
            '/v2/catalog',
            '/v2/service_instances/test-instance',
            '/health',
            '/instances'
        ]
        
        for endpoint in endpoints:
            response = self.client.options(endpoint)
            assert response.status_code == 200
            assert response.data == b''
    
    def test_404_handler(self):
        """Test 404 error handler."""
        response = self.client.get('/nonexistent')
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert data['error'] == "NotFound"
    
    def test_405_handler(self):
        """Test 405 method not allowed handler."""
        response = self.client.post('/v2/catalog')
        
        assert response.status_code == 405
        data = json.loads(response.data)
        assert data['error'] == "MethodNotAllowed"
    
    def test_container_operation_error_handler(self):
        """Test container operation error handler."""
        self.mock_osb_handler.provision_instance.side_effect = ContainerOperationError(
            "create", "test-container", "Docker daemon not available"
        )
        
        request_data = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID
        }
        
        response = self.client.put(
            '/v2/service_instances/test-instance',
            data=json.dumps(request_data),
            content_type='application/json'
        )
        
        assert response.status_code == 500
        data = json.loads(response.data)
        assert data['error'] == "ContainerOperationFailed"
    
    def test_request_logging(self):
        """Test request and response logging."""
        with patch('app.flask_app.logger') as mock_logger:
            response = self.client.get('/')
            
            # Verify logging calls were made
            assert mock_logger.info.call_count >= 2  # Before and after request
            
            # Check that request start was logged
            start_calls = [call for call in mock_logger.info.call_args_list 
                          if 'HTTP request started' in str(call)]
            assert len(start_calls) > 0
    
    def test_json_request_body_logging(self):
        """Test JSON request body logging."""
        with patch('app.flask_app.logger') as mock_logger:
            request_data = {
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID
            }
            
            response = self.client.put(
                '/v2/service_instances/test-instance',
                data=json.dumps(request_data),
                content_type='application/json'
            )
            
            # Check that request body was logged
            body_calls = [call for call in mock_logger.info.call_args_list 
                         if 'Request body received' in str(call)]
            assert len(body_calls) > 0