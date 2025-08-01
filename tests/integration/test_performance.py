"""Performance integration tests for concurrent operations."""

import pytest
import json
import time
import threading
import queue
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.config import Config
from tests.integration.fixtures import OSBFixtures


class TestPerformance:
    """Performance tests for concurrent operations and load testing."""
    
    def test_concurrent_provisioning_performance(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test performance of concurrent provisioning operations."""
        num_instances = 3  # Reasonable number for testing
        results = queue.Queue()
        
        def provision_instance(instance_index: int):
            """Provision an instance and measure timing."""
            instance_id = f"perf-test-{instance_index}"
            start_time = time.time()
            
            try:
                provision_request = {
                    "service_id": Config.SERVICE_ID,
                    "plan_id": Config.PLAN_ID,
                    "parameters": {
                        "management_port": 15800 + instance_index,
                        "amqp_port": 5800 + instance_index
                    }
                }
                
                response = flask_client.put(
                    f'/v2/service_instances/{instance_id}',
                    data=json.dumps(provision_request),
                    headers=osb_api_headers
                )
                
                end_time = time.time()
                duration = end_time - start_time
                
                results.put({
                    'instance_id': instance_id,
                    'status_code': response.status_code,
                    'duration': duration,
                    'success': response.status_code == 201,
                    'container_id': json.loads(response.data).get('metadata', {}).get('container_id') if response.status_code == 201 else None
                })
                
            except Exception as e:
                end_time = time.time()
                duration = end_time - start_time
                results.put({
                    'instance_id': instance_id,
                    'error': str(e),
                    'duration': duration,
                    'success': False
                })
        
        # Start concurrent provisioning
        threads = []
        start_time = time.time()
        
        for i in range(num_instances):
            thread = threading.Thread(target=provision_instance, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        total_time = time.time() - start_time
        
        # Collect and analyze results
        provision_results = []
        container_ids = []
        
        while not results.empty():
            result = results.get()
            provision_results.append(result)
            if result.get('container_id'):
                container_ids.append(result['container_id'])
        
        # Performance assertions
        successful_provisions = [r for r in provision_results if r['success']]
        assert len(successful_provisions) >= num_instances // 2  # At least half should succeed
        
        # Check timing constraints
        avg_duration = sum(r['duration'] for r in successful_provisions) / len(successful_provisions) if successful_provisions else 0
        assert avg_duration < 30.0  # Each provision should take less than 30 seconds
        assert total_time < 60.0  # Total time should be less than 60 seconds
        
        # Clean up created containers
        for result in provision_results:
            if result['success']:
                try:
                    flask_client.delete(
                        f'/v2/service_instances/{result["instance_id"]}',
                        query_string={
                            'service_id': Config.SERVICE_ID,
                            'plan_id': Config.PLAN_ID
                        },
                        headers=osb_api_headers
                    )
                except Exception:
                    pass  # Ignore cleanup errors
    
    def test_concurrent_deprovision_performance(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test performance of concurrent deprovisioning operations."""
        num_instances = 3
        instance_ids = []
        
        # First, provision instances
        for i in range(num_instances):
            instance_id = f"deprov-perf-test-{i}"
            instance_ids.append(instance_id)
            
            provision_request = {
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID,
                "parameters": {
                    "management_port": 15810 + i,
                    "amqp_port": 5810 + i
                }
            }
            
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            if response.status_code != 201:
                pytest.skip(f"Could not provision instance {instance_id} for deprovisioning test")
        
        # Wait a moment for containers to be ready
        time.sleep(5)
        
        # Now test concurrent deprovisioning
        results = queue.Queue()
        
        def deprovision_instance(instance_id: str):
            """Deprovision an instance and measure timing."""
            start_time = time.time()
            
            try:
                response = flask_client.delete(
                    f'/v2/service_instances/{instance_id}',
                    query_string={
                        'service_id': Config.SERVICE_ID,
                        'plan_id': Config.PLAN_ID
                    },
                    headers=osb_api_headers
                )
                
                end_time = time.time()
                duration = end_time - start_time
                
                results.put({
                    'instance_id': instance_id,
                    'status_code': response.status_code,
                    'duration': duration,
                    'success': response.status_code == 200
                })
                
            except Exception as e:
                end_time = time.time()
                duration = end_time - start_time
                results.put({
                    'instance_id': instance_id,
                    'error': str(e),
                    'duration': duration,
                    'success': False
                })
        
        # Start concurrent deprovisioning
        threads = []
        start_time = time.time()
        
        for instance_id in instance_ids:
            thread = threading.Thread(target=deprovision_instance, args=(instance_id,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        total_time = time.time() - start_time
        
        # Collect and analyze results
        deprovision_results = []
        while not results.empty():
            deprovision_results.append(results.get())
        
        # Performance assertions
        successful_deprovisions = [r for r in deprovision_results if r['success']]
        assert len(successful_deprovisions) >= num_instances // 2  # At least half should succeed
        
        # Check timing constraints
        avg_duration = sum(r['duration'] for r in successful_deprovisions) / len(successful_deprovisions) if successful_deprovisions else 0
        assert avg_duration < 15.0  # Each deprovision should take less than 15 seconds
        assert total_time < 30.0  # Total time should be less than 30 seconds
    
    def test_mixed_operations_performance(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test performance of mixed provision/deprovision operations."""
        results = queue.Queue()
        
        def mixed_operation(operation_index: int):
            """Perform mixed operations."""
            instance_id = f"mixed-perf-test-{operation_index}"
            start_time = time.time()
            
            try:
                # Provision
                provision_request = {
                    "service_id": Config.SERVICE_ID,
                    "plan_id": Config.PLAN_ID,
                    "parameters": {
                        "management_port": 15820 + operation_index,
                        "amqp_port": 5820 + operation_index
                    }
                }
                
                provision_response = flask_client.put(
                    f'/v2/service_instances/{instance_id}',
                    data=json.dumps(provision_request),
                    headers=osb_api_headers
                )
                
                provision_success = provision_response.status_code == 201
                
                if provision_success:
                    # Wait a moment then deprovision
                    time.sleep(1)
                    
                    deprovision_response = flask_client.delete(
                        f'/v2/service_instances/{instance_id}',
                        query_string={
                            'service_id': Config.SERVICE_ID,
                            'plan_id': Config.PLAN_ID
                        },
                        headers=osb_api_headers
                    )
                    
                    deprovision_success = deprovision_response.status_code == 200
                else:
                    deprovision_success = False
                
                end_time = time.time()
                duration = end_time - start_time
                
                results.put({
                    'instance_id': instance_id,
                    'provision_success': provision_success,
                    'deprovision_success': deprovision_success,
                    'duration': duration,
                    'success': provision_success and deprovision_success
                })
                
            except Exception as e:
                end_time = time.time()
                duration = end_time - start_time
                results.put({
                    'instance_id': instance_id,
                    'error': str(e),
                    'duration': duration,
                    'success': False
                })
        
        # Start mixed operations
        num_operations = 3
        threads = []
        start_time = time.time()
        
        for i in range(num_operations):
            thread = threading.Thread(target=mixed_operation, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        total_time = time.time() - start_time
        
        # Collect and analyze results
        operation_results = []
        while not results.empty():
            operation_results.append(results.get())
        
        # Performance assertions
        successful_operations = [r for r in operation_results if r['success']]
        assert len(successful_operations) >= num_operations // 2  # At least half should succeed
        
        # Check timing constraints
        avg_duration = sum(r['duration'] for r in successful_operations) / len(successful_operations) if successful_operations else 0
        assert avg_duration < 45.0  # Each full cycle should take less than 45 seconds
        assert total_time < 90.0  # Total time should be less than 90 seconds
    
    def test_catalog_endpoint_performance(self, flask_client, osb_api_headers):
        """Test performance of catalog endpoint under load."""
        num_requests = 10
        results = []
        
        def get_catalog():
            """Get catalog and measure timing."""
            start_time = time.time()
            response = flask_client.get('/v2/catalog', headers=osb_api_headers)
            end_time = time.time()
            
            return {
                'status_code': response.status_code,
                'duration': end_time - start_time,
                'success': response.status_code == 200
            }
        
        # Use ThreadPoolExecutor for concurrent requests
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(get_catalog) for _ in range(num_requests)]
            
            for future in as_completed(futures):
                results.append(future.result())
        
        # Analyze results
        successful_requests = [r for r in results if r['success']]
        assert len(successful_requests) == num_requests  # All should succeed
        
        # Performance assertions
        avg_duration = sum(r['duration'] for r in successful_requests) / len(successful_requests)
        max_duration = max(r['duration'] for r in successful_requests)
        
        assert avg_duration < 1.0  # Average response time should be less than 1 second
        assert max_duration < 2.0  # Max response time should be less than 2 seconds
    
    def test_health_endpoint_performance(self, flask_client):
        """Test performance of health endpoint under load."""
        num_requests = 20
        results = []
        
        def get_health():
            """Get health status and measure timing."""
            start_time = time.time()
            response = flask_client.get('/health')
            end_time = time.time()
            
            return {
                'status_code': response.status_code,
                'duration': end_time - start_time,
                'success': response.status_code in [200, 503]
            }
        
        # Use ThreadPoolExecutor for concurrent requests
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(get_health) for _ in range(num_requests)]
            
            for future in as_completed(futures):
                results.append(future.result())
        
        # Analyze results
        successful_requests = [r for r in results if r['success']]
        assert len(successful_requests) == num_requests  # All should succeed
        
        # Performance assertions
        avg_duration = sum(r['duration'] for r in successful_requests) / len(successful_requests)
        max_duration = max(r['duration'] for r in successful_requests)
        
        assert avg_duration < 0.5  # Average response time should be less than 0.5 seconds
        assert max_duration < 1.0  # Max response time should be less than 1 second
    
    def test_memory_usage_during_operations(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test memory usage during intensive operations."""
        import psutil
        import os
        
        # Get current process
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Perform multiple operations
        num_cycles = 3
        for cycle in range(num_cycles):
            instance_id = f"memory-test-{cycle}"
            
            # Provision
            provision_request = {
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID,
                "parameters": {
                    "management_port": 15830 + cycle,
                    "amqp_port": 5830 + cycle
                }
            }
            
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps(provision_request),
                headers=osb_api_headers
            )
            
            if response.status_code == 201:
                # Wait a moment
                time.sleep(2)
                
                # Deprovision
                flask_client.delete(
                    f'/v2/service_instances/{instance_id}',
                    query_string={
                        'service_id': Config.SERVICE_ID,
                        'plan_id': Config.PLAN_ID
                    },
                    headers=osb_api_headers
                )
        
        # Check final memory usage
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be reasonable (less than 100MB for test operations)
        assert memory_increase < 100, f"Memory increased by {memory_increase:.2f}MB, which seems excessive"
    
    def test_response_time_consistency(
        self,
        flask_client,
        osb_api_headers,
        clean_docker_environment
    ):
        """Test consistency of response times across multiple requests."""
        num_requests = 5
        catalog_times = []
        
        # Test catalog endpoint consistency
        for _ in range(num_requests):
            start_time = time.time()
            response = flask_client.get('/v2/catalog', headers=osb_api_headers)
            end_time = time.time()
            
            assert response.status_code == 200
            catalog_times.append(end_time - start_time)
        
        # Check consistency (standard deviation should be low)
        import statistics
        if len(catalog_times) > 1:
            avg_time = statistics.mean(catalog_times)
            std_dev = statistics.stdev(catalog_times)
            
            # Standard deviation should be less than 50% of average time
            assert std_dev < (avg_time * 0.5), f"Response times are inconsistent: avg={avg_time:.3f}s, std_dev={std_dev:.3f}s"
    
    def test_error_handling_performance(self, flask_client, osb_api_headers):
        """Test performance of error handling under load."""
        num_requests = 10
        results = []
        
        def send_invalid_request(request_index: int):
            """Send invalid request and measure timing."""
            start_time = time.time()
            
            # Send request with invalid service ID
            invalid_request = {
                "service_id": "invalid-service-id",
                "plan_id": Config.PLAN_ID
            }
            
            response = flask_client.put(
                f'/v2/service_instances/error-perf-test-{request_index}',
                data=json.dumps(invalid_request),
                headers=osb_api_headers
            )
            
            end_time = time.time()
            
            return {
                'status_code': response.status_code,
                'duration': end_time - start_time,
                'success': response.status_code == 400  # Expected error code
            }
        
        # Use ThreadPoolExecutor for concurrent error requests
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(send_invalid_request, i) for i in range(num_requests)]
            
            for future in as_completed(futures):
                results.append(future.result())
        
        # Analyze results
        successful_errors = [r for r in results if r['success']]
        assert len(successful_errors) == num_requests  # All should return proper errors
        
        # Performance assertions for error handling
        avg_duration = sum(r['duration'] for r in successful_errors) / len(successful_errors)
        max_duration = max(r['duration'] for r in successful_errors)
        
        assert avg_duration < 1.0  # Error responses should be fast
        assert max_duration < 2.0  # Even under load, errors should be handled quickly