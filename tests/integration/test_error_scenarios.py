"""Integration tests for error scenarios and Docker failures."""

import pytest
import json
import time
import docker
from unittest.mock import patch, MagicMock
from typing import Dict, Any

from app.config import Config
from tests.integration.fixtures import OSBFixtures


class TestErrorScenarios:
    """Integration tests for error scenarios and failure handling."""
    
    def test_docker_daemon_unavailable(self, flask_client, osb_api_headers):
        """Test behavior when Docker daemon is unavailable."""
        instance_id = "test-docker-unavailable"
        
        # Mock Docker client to raise connection error
        with patch('app.managers.docker_manager.docker.from_env') as mock_docker:
            mock_docker.side_effect = docker.errors.DockerException("Cannot connect to Docker daemon")
            
            # Try to provision instance
            provision_request = OSBFixtures.get_valid_provision_request()
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            # Should return 500 internal server error
            assert response.status_code == 500
            error_data = json.loads(response.data)
            assert error_data['error'] == 'InternalServerError'
            assert 'docker' in error_data['description'].lower()
    
    def test_container_creation_failure(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test handling of container creation failures."""
        instance_id = "test-creation-failure"
        
        # Mock Docker client to fail container creation
        with patch('app.managers.docker_manager.DockerManager.create_rabbitmq_container') as mock_create:
            mock_create.side_effect = docker.errors.APIError("Container creation failed")
            
            provision_request = OSBFixtures.get_valid_provision_request()
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            assert response.status_code == 500
            error_data = json.loads(response.data)
            assert error_data['error'] == 'ContainerOperationError'
    
    def test_container_removal_failure(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test handling of container removal failures."""
        instance_id = "test-removal-failure"
        
        # First provision an instance successfully
        provision_request = OSBFixtures.get_valid_provision_request()
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(provision_request),
            headers=osb_api_headers
        )
        
        if response.status_code == 201:
            # Mock container removal to fail
            with patch('app.managers.docker_manager.DockerManager.remove_container') as mock_remove:
                mock_remove.side_effect = docker.errors.APIError("Container removal failed")
                
                # Try to deprovision
                response = flask_client.delete(
                    f'/v2/service_instances/{instance_id}',
                    query_string={
                        'service_id': Config.SERVICE_ID,
                        'plan_id': Config.PLAN_ID
                    },
                    headers=osb_api_headers
                )
                
                assert response.status_code == 500
                error_data = json.loads(response.data)
                assert error_data['error'] == 'ContainerOperationError'
    
    def test_port_conflict_scenario(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment,
        docker_client
    ):
        """Test handling of port conflicts during container creation."""
        # First, create a container that uses a specific port
        try:
            # Create a simple container that binds to port 15690
            test_container = docker_client.containers.run(
                'nginx:alpine',
                ports={'80/tcp': 15690},
                detach=True,
                name='port-conflict-test'
            )
            
            # Now try to provision RabbitMQ instance with the same port
            instance_id = "test-port-conflict"
            provision_request = {
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID,
                "parameters": {
                    "management_port": 15690,  # Conflicting port
                    "amqp_port": 5690
                }
            }
            
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            # Should fail due to port conflict
            assert response.status_code == 500
            error_data = json.loads(response.data)
            assert error_data['error'] == 'ContainerOperationError'
            assert 'port' in error_data['description'].lower()
            
        finally:
            # Clean up the test container
            try:
                test_container.remove(force=True)
            except Exception:
                pass
    
    def test_invalid_docker_image(self, flask_client, osb_api_headers):
        """Test handling of invalid Docker image."""
        instance_id = "test-invalid-image"
        
        # Mock config to use invalid image
        with patch('app.config.Config.RABBITMQ_IMAGE', 'nonexistent-image:latest'):
            provision_request = OSBFixtures.get_valid_provision_request()
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            assert response.status_code == 500
            error_data = json.loads(response.data)
            assert error_data['error'] == 'ContainerOperationError'
    
    def test_container_startup_timeout(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test handling of container startup timeout."""
        instance_id = "test-startup-timeout"
        
        # Mock container to never become ready
        with patch('app.managers.docker_manager.DockerManager._wait_for_container_ready') as mock_wait:
            mock_wait.return_value = False  # Simulate timeout
            
            provision_request = OSBFixtures.get_valid_provision_request()
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            # Should still succeed but container might not be fully ready
            # This depends on implementation - adjust based on actual behavior
            assert response.status_code in [201, 500]
    
    def test_concurrent_provision_same_instance(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test concurrent provisioning of the same instance ID."""
        import threading
        import queue
        
        instance_id = "test-concurrent-same"
        results = queue.Queue()
        
        def provision_instance():
            """Provision instance in separate thread."""
            try:
                provision_request = OSBFixtures.get_valid_provision_request()
                response = flask_client.put(
                    f'/v2/service_instances/{instance_id}',
                    data=json.dumps(provision_request),
                    headers=osb_api_headers
                )
                results.put({
                    'status_code': response.status_code,
                    'data': json.loads(response.data) if response.data else {}
                })
            except Exception as e:
                results.put({'error': str(e)})
        
        # Start two threads trying to provision the same instance
        threads = []
        for _ in range(2):
            thread = threading.Thread(target=provision_instance)
            threads.append(thread)
            thread.start()
        
        # Wait for both threads to complete
        for thread in threads:
            thread.join()
        
        # Collect results
        thread_results = []
        while not results.empty():
            thread_results.append(results.get())
        
        # One should succeed (201), one should fail (409)
        status_codes = [r.get('status_code') for r in thread_results if 'status_code' in r]
        assert 201 in status_codes
        assert 409 in status_codes
        
        # Clean up if instance was created
        flask_client.delete(
            f'/v2/service_instances/{instance_id}',
            query_string={
                'service_id': Config.SERVICE_ID,
                'plan_id': Config.PLAN_ID
            },
            headers=osb_api_headers
        )
    
    def test_malformed_json_request(self, flask_client, osb_api_headers):
        """Test handling of malformed JSON requests."""
        instance_id = "test-malformed-json"
        
        # Send malformed JSON
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data='{"service_id": "test", invalid json}',
            headers=osb_api_headers
        )
        
        assert response.status_code == 400
        error_data = json.loads(response.data)
        assert error_data['error'] == 'ValidationFailed'
        assert 'json' in error_data['description'].lower()
    
    def test_missing_content_type_header(self, flask_client):
        """Test handling of missing Content-Type header."""
        instance_id = "test-missing-content-type"
        
        headers = {
            'X-Broker-API-Version': Config.OSB_API_VERSION
            # Missing Content-Type
        }
        
        provision_request = OSBFixtures.get_valid_provision_request()
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(provision_request),
            headers=headers
        )
        
        assert response.status_code == 400
        error_data = json.loads(response.data)
        assert error_data['error'] == 'ValidationFailed'
    
    def test_missing_osb_version_header(self, flask_client):
        """Test handling of missing OSB API version header."""
        instance_id = "test-missing-osb-version"
        
        headers = {
            'Content-Type': 'application/json'
            # Missing X-Broker-API-Version
        }
        
        provision_request = OSBFixtures.get_valid_provision_request()
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(provision_request),
            headers=headers
        )
        
        assert response.status_code == 400
        error_data = json.loads(response.data)
        assert error_data['error'] == 'ValidationFailed'
    
    def test_unsupported_osb_version(self, flask_client):
        """Test handling of unsupported OSB API version."""
        instance_id = "test-unsupported-version"
        
        headers = {
            'Content-Type': 'application/json',
            'X-Broker-API-Version': '1.0'  # Unsupported version
        }
        
        provision_request = OSBFixtures.get_valid_provision_request()
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(provision_request),
            headers=headers
        )
        
        assert response.status_code == 412  # Precondition Failed
        error_data = json.loads(response.data)
        assert error_data['error'] == 'UnsupportedAPIVersion'
    
    def test_extremely_long_instance_id(self, flask_client, osb_api_headers):
        """Test handling of extremely long instance IDs."""
        # Create a very long instance ID
        instance_id = "a" * 1000
        
        provision_request = OSBFixtures.get_valid_provision_request()
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(provision_request),
            headers=osb_api_headers
        )
        
        # Should handle gracefully - either accept or reject with proper error
        assert response.status_code in [201, 400, 409]
        
        if response.status_code == 400:
            error_data = json.loads(response.data)
            assert error_data['error'] == 'ValidationFailed'
    
    def test_special_characters_in_instance_id(self, flask_client, osb_api_headers):
        """Test handling of special characters in instance IDs."""
        special_ids = [
            "test-instance-with-spaces and-more",
            "test@instance#with$special%chars",
            "test/instance\\with/slashes",
            "test.instance.with.dots"
        ]
        
        for instance_id in special_ids:
            provision_request = OSBFixtures.get_valid_provision_request()
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            # Should handle gracefully
            assert response.status_code in [201, 400, 409]
            
            # Clean up if created
            if response.status_code == 201:
                flask_client.delete(
                    f'/v2/service_instances/{instance_id}',
                    query_string={
                        'service_id': Config.SERVICE_ID,
                        'plan_id': Config.PLAN_ID
                    },
                    headers=osb_api_headers
                )
    
    def test_resource_exhaustion_scenario(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test behavior under resource exhaustion."""
        # This test simulates resource exhaustion by creating many instances
        instance_ids = []
        max_instances = 5  # Reasonable limit for testing
        
        try:
            for i in range(max_instances):
                instance_id = f"resource-test-{i}"
                instance_ids.append(instance_id)
                
                provision_request = {
                    "service_id": Config.SERVICE_ID,
                    "plan_id": Config.PLAN_ID,
                    "parameters": {
                        "management_port": 15700 + i,
                        "amqp_port": 5700 + i
                    }
                }
                
                response = flask_client.put(
                    f'/v2/service_instances/{instance_id}',
                    data=json.dumps(provision_request),
                    headers=osb_api_headers
                )
                
                # Should succeed for reasonable number of instances
                if i < 3:  # First few should succeed
                    assert response.status_code == 201
                # Later ones might fail due to resource constraints
                else:
                    assert response.status_code in [201, 500]
        
        finally:
            # Clean up all created instances
            for instance_id in instance_ids:
                try:
                    flask_client.delete(
                        f'/v2/service_instances/{instance_id}',
                        query_string={
                            'service_id': Config.SERVICE_ID,
                            'plan_id': Config.PLAN_ID
                        },
                        headers=osb_api_headers
                    )
                except Exception:
                    pass  # Ignore cleanup errors
    
    def test_network_connectivity_issues(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test handling of network connectivity issues."""
        instance_id = "test-network-issues"
        
        # Mock network-related Docker errors
        with patch('app.managers.docker_manager.DockerManager.create_rabbitmq_container') as mock_create:
            mock_create.side_effect = docker.errors.APIError("Network connectivity error")
            
            provision_request = OSBFixtures.get_valid_provision_request()
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            assert response.status_code == 500
            error_data = json.loads(response.data)
            assert error_data['error'] == 'ContainerOperationError'
            assert 'network' in error_data['description'].lower() or 'connectivity' in error_data['description'].lower()