"""End-to-end integration tests for the complete OSB API workflow."""

import pytest
import json
import time
import requests
from typing import Dict, Any

from app.config import Config


class TestEndToEndWorkflow:
    """End-to-end integration tests for complete workflows."""
    
    def test_complete_service_lifecycle_with_http_requests(
        self,
        running_flask_app,
        osb_api_headers,
        clean_docker_environment,
        docker_client,
        wait_for_container_ready
    ):
        """Test complete service lifecycle using HTTP requests to running Flask app."""
        base_url = running_flask_app
        instance_id = "e2e-http-test-instance"
        
        # Step 1: Get catalog
        response = requests.get(f"{base_url}/v2/catalog", headers=osb_api_headers)
        assert response.status_code == 200
        
        catalog = response.json()
        assert len(catalog['services']) == 1
        assert catalog['services'][0]['id'] == Config.SERVICE_ID
        
        # Step 2: Provision instance
        provision_request = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "parameters": {
                "management_port": 15690,
                "amqp_port": 5690
            }
        }
        
        response = requests.put(
            f"{base_url}/v2/service_instances/{instance_id}",
            json=provision_request,
            headers=osb_api_headers
        )
        assert response.status_code == 201
        
        provision_data = response.json()
        container_id = provision_data['metadata']['container_id']
        
        # Step 3: Wait for container to be ready
        assert wait_for_container_ready(container_id, docker_client, timeout=60)
        
        # Step 4: Verify instance is accessible
        response = requests.get(f"{base_url}/v2/service_instances/{instance_id}")
        assert response.status_code == 200
        
        instance_data = response.json()
        assert instance_data['status'] == 'running'
        assert instance_data['is_healthy'] is True
        
        # Step 5: Test RabbitMQ connectivity
        management_url = instance_data['credentials']['management_url']
        try:
            rabbitmq_response = requests.get(
                management_url,
                auth=(Config.RABBITMQ_DEFAULT_USER, Config.RABBITMQ_DEFAULT_PASS),
                timeout=10
            )
            assert rabbitmq_response.status_code in [200, 302]
        except requests.exceptions.RequestException as e:
            pytest.fail(f"Could not connect to RabbitMQ: {e}")
        
        # Step 6: List instances
        response = requests.get(f"{base_url}/instances")
        assert response.status_code == 200
        
        instances_data = response.json()
        assert instances_data['total_count'] == 1
        assert instances_data['instances'][0]['instance_id'] == instance_id
        
        # Step 7: Check health
        response = requests.get(f"{base_url}/health")
        assert response.status_code in [200, 503]
        
        health_data = response.json()
        assert 'status' in health_data
        
        # Step 8: Deprovision instance
        response = requests.delete(
            f"{base_url}/v2/service_instances/{instance_id}",
            params={
                'service_id': Config.SERVICE_ID,
                'plan_id': Config.PLAN_ID
            },
            headers=osb_api_headers
        )
        assert response.status_code == 200
        
        # Step 9: Verify container is removed
        time.sleep(3)  # Give time for cleanup
        with pytest.raises(docker.errors.NotFound):
            docker_client.containers.get(container_id)
        
        # Step 10: Verify instance no longer exists
        response = requests.get(f"{base_url}/v2/service_instances/{instance_id}")
        assert response.status_code == 404
    
    def test_multiple_instances_lifecycle(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment,
        docker_client,
        wait_for_container_ready
    ):
        """Test managing multiple service instances simultaneously."""
        instances = [
            {"id": "multi-test-1", "mgmt_port": 15691, "amqp_port": 5691},
            {"id": "multi-test-2", "mgmt_port": 15692, "amqp_port": 5692},
            {"id": "multi-test-3", "mgmt_port": 15693, "amqp_port": 5693}
        ]
        
        container_ids = []
        
        try:
            # Step 1: Provision multiple instances
            for instance in instances:
                provision_request = {
                    "service_id": Config.SERVICE_ID,
                    "plan_id": Config.PLAN_ID,
                    "parameters": {
                        "management_port": instance["mgmt_port"],
                        "amqp_port": instance["amqp_port"]
                    }
                }
                
                response = flask_client.put(
                    f'/v2/service_instances/{instance["id"]}',
                    data=json.dumps(provision_request),
                    headers=osb_api_headers
                )
                assert response.status_code == 201
                
                provision_data = json.loads(response.data)
                container_ids.append(provision_data['metadata']['container_id'])
            
            # Step 2: Wait for all containers to be ready
            for container_id in container_ids:
                assert wait_for_container_ready(container_id, docker_client, timeout=60)
            
            # Step 3: Verify all instances are listed
            response = flask_client.get('/instances')
            assert response.status_code == 200
            
            instances_data = json.loads(response.data)
            assert instances_data['total_count'] == len(instances)
            
            instance_ids = [inst['instance_id'] for inst in instances_data['instances']]
            for instance in instances:
                assert instance["id"] in instance_ids
            
            # Step 4: Verify each instance individually
            for instance in instances:
                response = flask_client.get(f'/v2/service_instances/{instance["id"]}')
                assert response.status_code == 200
                
                instance_data = json.loads(response.data)
                assert instance_data['status'] == 'running'
                assert instance_data['management_port'] == instance["mgmt_port"]
                assert instance_data['amqp_port'] == instance["amqp_port"]
            
            # Step 5: Deprovision all instances
            for instance in instances:
                response = flask_client.delete(
                    f'/v2/service_instances/{instance["id"]}',
                    query_string={
                        'service_id': Config.SERVICE_ID,
                        'plan_id': Config.PLAN_ID
                    },
                    headers=osb_api_headers
                )
                assert response.status_code == 200
            
            # Step 6: Verify all containers are removed
            time.sleep(3)
            for container_id in container_ids:
                with pytest.raises(docker.errors.NotFound):
                    docker_client.containers.get(container_id)
            
            # Step 7: Verify no instances remain
            response = flask_client.get('/instances')
            assert response.status_code == 200
            
            instances_data = json.loads(response.data)
            assert instances_data['total_count'] == 0
        
        except Exception:
            # Cleanup on failure
            for container_id in container_ids:
                try:
                    container = docker_client.containers.get(container_id)
                    container.remove(force=True)
                except Exception:
                    pass
            raise
    
    def test_error_scenarios_end_to_end(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test various error scenarios in end-to-end workflow."""
        
        # Test 1: Invalid service ID
        response = flask_client.put(
            '/v2/service_instances/error-test-1',
            data=json.dumps({
                "service_id": "invalid-service",
                "plan_id": Config.PLAN_ID
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
        
        # Test 2: Invalid plan ID
        response = flask_client.put(
            '/v2/service_instances/error-test-2',
            data=json.dumps({
                "service_id": Config.SERVICE_ID,
                "plan_id": "invalid-plan"
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
        
        # Test 3: Invalid port parameters
        response = flask_client.put(
            '/v2/service_instances/error-test-3',
            data=json.dumps({
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID,
                "parameters": {
                    "management_port": 80,  # Too low
                    "amqp_port": 5672
                }
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
        
        # Test 4: Missing required fields
        response = flask_client.put(
            '/v2/service_instances/error-test-4',
            data=json.dumps({
                "plan_id": Config.PLAN_ID
                # Missing service_id
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
        
        # Test 5: Deprovision non-existent instance
        response = flask_client.delete(
            '/v2/service_instances/non-existent',
            query_string={
                'service_id': Config.SERVICE_ID,
                'plan_id': Config.PLAN_ID
            },
            headers=osb_api_headers
        )
        assert response.status_code == 404
        
        # Test 6: Get non-existent instance
        response = flask_client.get('/v2/service_instances/non-existent')
        assert response.status_code == 404
    
    def test_concurrent_operations(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment,
        docker_client
    ):
        """Test concurrent provisioning operations."""
        import threading
        import queue
        
        results = queue.Queue()
        
        def provision_instance(instance_id: str, port_offset: int):
            """Provision an instance in a separate thread."""
            try:
                provision_request = {
                    "service_id": Config.SERVICE_ID,
                    "plan_id": Config.PLAN_ID,
                    "parameters": {
                        "management_port": 15700 + port_offset,
                        "amqp_port": 5700 + port_offset
                    }
                }
                
                response = flask_client.put(
                    f'/v2/service_instances/{instance_id}',
                    data=json.dumps(provision_request),
                    headers=osb_api_headers
                )
                
                results.put({
                    'instance_id': instance_id,
                    'status_code': response.status_code,
                    'success': response.status_code == 201
                })
                
                if response.status_code == 201:
                    data = json.loads(response.data)
                    results.put({
                        'instance_id': instance_id,
                        'container_id': data['metadata']['container_id']
                    })
            
            except Exception as e:
                results.put({
                    'instance_id': instance_id,
                    'error': str(e),
                    'success': False
                })
        
        # Start multiple provisioning operations concurrently
        threads = []
        instance_count = 3
        
        for i in range(instance_count):
            thread = threading.Thread(
                target=provision_instance,
                args=(f"concurrent-test-{i}", i)
            )
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Collect results
        provision_results = []
        container_ids = []
        
        while not results.empty():
            result = results.get()
            if 'status_code' in result:
                provision_results.append(result)
            elif 'container_id' in result:
                container_ids.append(result['container_id'])
        
        # Verify all provisions succeeded
        successful_provisions = [r for r in provision_results if r['success']]
        assert len(successful_provisions) == instance_count
        
        # Clean up containers
        time.sleep(2)
        for container_id in container_ids:
            try:
                container = docker_client.containers.get(container_id)
                container.remove(force=True)
            except Exception:
                pass
    
    def test_osb_spec_compliance(self, flask_client, osb_api_headers):
        """Test OSB specification compliance."""
        
        # Test catalog endpoint compliance
        response = flask_client.get('/v2/catalog', headers=osb_api_headers)
        assert response.status_code == 200
        
        catalog = json.loads(response.data)
        
        # Verify required catalog fields
        assert 'services' in catalog
        service = catalog['services'][0]
        
        required_service_fields = ['id', 'name', 'description', 'bindable', 'plans']
        for field in required_service_fields:
            assert field in service
        
        # Verify plan structure
        plan = service['plans'][0]
        required_plan_fields = ['id', 'name', 'description', 'free']
        for field in required_plan_fields:
            assert field in plan
        
        # Test provision endpoint compliance
        instance_id = "osb-compliance-test"
        provision_request = {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID
        }
        
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(provision_request),
            headers=osb_api_headers
        )
        
        if response.status_code == 201:
            # Verify provision response structure
            provision_data = json.loads(response.data)
            assert 'dashboard_url' in provision_data
            
            # Clean up
            flask_client.delete(
                f'/v2/service_instances/{instance_id}',
                query_string={
                    'service_id': Config.SERVICE_ID,
                    'plan_id': Config.PLAN_ID
                },
                headers=osb_api_headers
            )
    
    def test_request_tracing(self, flask_client):
        """Test request tracing with X-Request-ID headers."""
        response = flask_client.get('/v2/catalog')
        
        # Should have request ID in response headers
        assert 'X-Request-ID' in response.headers
        request_id = response.headers['X-Request-ID']
        
        # Request ID should be a valid UUID format
        import re
        uuid_pattern = re.compile(
            r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
            re.IGNORECASE
        )
        assert uuid_pattern.match(request_id)
        
        # Each request should have a unique ID
        response2 = flask_client.get('/v2/catalog')
        request_id2 = response2.headers['X-Request-ID']
        assert request_id != request_id2