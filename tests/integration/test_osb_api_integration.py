"""Integration tests for OSB API endpoints with real Docker containers."""

import pytest
import json
import time
import requests
from typing import Dict, Any

from app.config import Config


class TestOSBAPIIntegration:
    """Integration tests for OSB API endpoints."""
    
    def test_get_catalog_integration(self, flask_client, osb_api_headers):
        """Test GET /v2/catalog endpoint integration."""
        response = flask_client.get('/v2/catalog', headers=osb_api_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        # Verify catalog structure
        assert 'services' in data
        assert len(data['services']) == 1
        
        service = data['services'][0]
        assert service['id'] == Config.SERVICE_ID
        assert service['name'] == 'RabbitMQ'
        assert service['bindable'] is False
        assert service['instances_retrievable'] is True
        
        # Verify plans
        assert 'plans' in service
        assert len(service['plans']) == 1
        
        plan = service['plans'][0]
        assert plan['id'] == Config.PLAN_ID
        assert plan['name'] == 'small'
        assert plan['free'] is True
    
    def test_provision_deprovision_lifecycle(
        self,
        flask_client,
        osb_api_headers,
        sample_provision_request,
        clean_docker_environment,
        docker_client,
        wait_for_container_ready
    ):
        """Test complete provision-deprovision lifecycle with real containers."""
        instance_id = "test-integration-instance"
        
        # Step 1: Provision instance
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(sample_provision_request),
            headers=osb_api_headers
        )
        
        assert response.status_code == 201
        provision_data = json.loads(response.data)
        
        # Verify provision response
        assert 'dashboard_url' in provision_data
        assert 'operation' in provision_data
        assert 'metadata' in provision_data
        assert provision_data['operation'] == f'provision-{instance_id}'
        
        metadata = provision_data['metadata']
        assert metadata['instance_id'] == instance_id
        assert 'container_id' in metadata
        assert 'credentials' in metadata
        
        container_id = metadata['container_id']
        
        # Step 2: Verify container was created and is running
        container = docker_client.containers.get(container_id)
        assert container.status == 'running'
        assert Config.CONTAINER_NAME_PREFIX in container.name
        
        # Step 3: Wait for container to be ready
        assert wait_for_container_ready(container_id, docker_client, timeout=60)
        
        # Step 4: Verify container ports are accessible
        port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
        assert '15672/tcp' in port_bindings
        assert '5672/tcp' in port_bindings
        
        management_port = int(port_bindings['15672/tcp'][0]['HostPort'])
        
        # Try to access RabbitMQ management interface
        try:
            mgmt_response = requests.get(
                f"http://localhost:{management_port}",
                timeout=5,
                auth=(Config.RABBITMQ_DEFAULT_USER, Config.RABBITMQ_DEFAULT_PASS)
            )
            # Should get 200 or redirect, not connection error
            assert mgmt_response.status_code in [200, 302, 401]
        except requests.exceptions.RequestException as e:
            pytest.fail(f"Could not connect to RabbitMQ management interface: {e}")
        
        # Step 5: Get instance information
        response = flask_client.get(f'/v2/service_instances/{instance_id}')
        assert response.status_code == 200
        
        instance_data = json.loads(response.data)
        assert instance_data['instance_id'] == instance_id
        assert instance_data['status'] == 'running'
        assert instance_data['is_healthy'] is True
        
        # Step 6: Deprovision instance
        response = flask_client.delete(
            f'/v2/service_instances/{instance_id}',
            query_string={
                'service_id': Config.SERVICE_ID,
                'plan_id': Config.PLAN_ID
            },
            headers=osb_api_headers
        )
        
        assert response.status_code == 200
        deprovision_data = json.loads(response.data)
        
        # Verify deprovision response
        assert 'operation' in deprovision_data
        assert deprovision_data['operation'] == f'deprovision-{instance_id}'
        assert 'metadata' in deprovision_data
        
        # Step 7: Verify container was removed
        time.sleep(2)  # Give some time for cleanup
        
        with pytest.raises(docker.errors.NotFound):
            docker_client.containers.get(container_id)
        
        # Step 8: Verify instance no longer exists
        response = flask_client.get(f'/v2/service_instances/{instance_id}')
        assert response.status_code == 404
    
    def test_provision_duplicate_instance(
        self,
        flask_client,
        osb_api_headers,
        sample_provision_request,
        clean_docker_environment
    ):
        """Test provisioning duplicate instance returns 409."""
        instance_id = "test-duplicate-instance"
        
        # First provision should succeed
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(sample_provision_request),
            headers=osb_api_headers
        )
        assert response.status_code == 201
        
        # Second provision should fail with 409
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(sample_provision_request),
            headers=osb_api_headers
        )
        assert response.status_code == 409
        
        error_data = json.loads(response.data)
        assert error_data['error'] == 'InstanceAlreadyExists'
    
    def test_deprovision_nonexistent_instance(self, flask_client, osb_api_headers):
        """Test deprovisioning non-existent instance returns 404."""
        response = flask_client.delete(
            '/v2/service_instances/nonexistent-instance',
            query_string={
                'service_id': Config.SERVICE_ID,
                'plan_id': Config.PLAN_ID
            },
            headers=osb_api_headers
        )
        
        assert response.status_code == 404
        error_data = json.loads(response.data)
        assert error_data['error'] == 'InstanceNotFound'
    
    def test_provision_with_custom_ports(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment,
        docker_client
    ):
        """Test provisioning with custom port parameters."""
        instance_id = "test-custom-ports"
        custom_request = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "parameters": {
                "management_port": 15675,
                "amqp_port": 5675
            }
        }
        
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(custom_request),
            headers=osb_api_headers
        )
        
        assert response.status_code == 201
        data = json.loads(response.data)
        
        # Verify custom ports in response
        metadata = data['metadata']
        assert metadata['management_port'] == 15675
        assert metadata['amqp_port'] == 5675
        
        # Verify container has correct port mappings
        container_id = metadata['container_id']
        container = docker_client.containers.get(container_id)
        
        port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
        assert port_bindings['15672/tcp'][0]['HostPort'] == '15675'
        assert port_bindings['5672/tcp'][0]['HostPort'] == '5675'
    
    def test_provision_with_invalid_parameters(self, flask_client, osb_api_headers):
        """Test provisioning with invalid parameters returns 400."""
        instance_id = "test-invalid-params"
        
        # Test with invalid port range
        invalid_request = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "parameters": {
                "management_port": 70000,  # Invalid port
                "amqp_port": 5672
            }
        }
        
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(invalid_request),
            headers=osb_api_headers
        )
        
        assert response.status_code == 400
        error_data = json.loads(response.data)
        assert error_data['error'] == 'ValidationFailed'
    
    def test_provision_with_same_ports(self, flask_client, osb_api_headers):
        """Test provisioning with same management and AMQP ports returns 400."""
        instance_id = "test-same-ports"
        
        invalid_request = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "parameters": {
                "management_port": 5672,
                "amqp_port": 5672  # Same as management port
            }
        }
        
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(invalid_request),
            headers=osb_api_headers
        )
        
        assert response.status_code == 400
        error_data = json.loads(response.data)
        assert error_data['error'] == 'ValidationFailed'
        assert 'cannot be the same' in error_data['description']
    
    def test_health_endpoint_integration(self, flask_client):
        """Test health endpoint returns system status."""
        response = flask_client.get('/health')
        
        # Health endpoint should return 200 or 503
        assert response.status_code in [200, 503]
        
        data = json.loads(response.data)
        assert 'status' in data
        assert 'timestamp' in data
        assert data['status'] in ['healthy', 'unhealthy']
    
    def test_list_instances_integration(
        self,
        flask_client,
        osb_api_headers,
        sample_provision_request,
        clean_docker_environment
    ):
        """Test listing instances shows provisioned instances."""
        # Initially should be empty
        response = flask_client.get('/instances')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['total_count'] == 0
        assert len(data['instances']) == 0
        
        # Provision an instance
        instance_id = "test-list-instance"
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(sample_provision_request),
            headers=osb_api_headers
        )
        assert response.status_code == 201
        
        # Now list should show the instance
        response = flask_client.get('/instances')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['total_count'] == 1
        assert len(data['instances']) == 1
        assert data['instances'][0]['instance_id'] == instance_id
    
    def test_cors_headers_integration(self, flask_client):
        """Test CORS headers are present in responses."""
        response = flask_client.get('/v2/catalog')
        
        assert response.headers['Access-Control-Allow-Origin'] == '*'
        assert 'GET, POST, PUT, DELETE, OPTIONS' in response.headers['Access-Control-Allow-Methods']
        assert response.headers['X-Broker-API-Version'] == Config.OSB_API_VERSION
        assert 'X-Request-ID' in response.headers
    
    def test_options_requests_integration(self, flask_client):
        """Test OPTIONS requests for CORS preflight."""
        endpoints = [
            '/v2/catalog',
            '/v2/service_instances/test-instance',
            '/health',
            '/instances'
        ]
        
        for endpoint in endpoints:
            response = flask_client.options(endpoint)
            assert response.status_code == 200
            assert response.data == b''