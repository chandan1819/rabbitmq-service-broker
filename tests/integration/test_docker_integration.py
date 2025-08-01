"""Integration tests for Docker operations with real containers."""

import pytest
import time
import requests
from typing import Dict, Any

from app.config import Config
from app.managers import DockerManager
from app.models import ContainerOperationError


class TestDockerIntegration:
    """Integration tests for Docker operations."""
    
    def test_create_and_remove_rabbitmq_container(
        self,
        docker_manager,
        clean_docker_environment,
        docker_client,
        wait_for_container_ready
    ):
        """Test creating and removing a RabbitMQ container."""
        instance_id = "test-docker-integration"
        management_port = 15676
        amqp_port = 5676
        
        # Create container
        container_info = docker_manager.create_rabbitmq_container(
            instance_id=instance_id,
            management_port=management_port,
            amqp_port=amqp_port
        )
        
        # Verify container info
        assert container_info.instance_id == instance_id
        assert container_info.management_port == management_port
        assert container_info.amqp_port == amqp_port
        assert container_info.status == 'running'
        assert container_info.container_name == Config.get_container_name(instance_id)
        
        container_id = container_info.container_id
        
        # Verify container exists in Docker
        container = docker_client.containers.get(container_id)
        assert container.status == 'running'
        
        # Wait for container to be ready
        assert wait_for_container_ready(container_id, docker_client, timeout=60)
        
        # Verify port mappings
        port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
        assert port_bindings['15672/tcp'][0]['HostPort'] == str(management_port)
        assert port_bindings['5672/tcp'][0]['HostPort'] == str(amqp_port)
        
        # Verify environment variables
        env_vars = container.attrs.get('Config', {}).get('Env', [])
        env_dict = {}
        for env in env_vars:
            if '=' in env:
                key, value = env.split('=', 1)
                env_dict[key] = value
        
        assert env_dict.get('RABBITMQ_DEFAULT_USER') == Config.RABBITMQ_DEFAULT_USER
        assert env_dict.get('RABBITMQ_DEFAULT_PASS') == Config.RABBITMQ_DEFAULT_PASS
        
        # Test container accessibility
        try:
            response = requests.get(
                f"http://localhost:{management_port}",
                timeout=5,
                auth=(Config.RABBITMQ_DEFAULT_USER, Config.RABBITMQ_DEFAULT_PASS)
            )
            assert response.status_code in [200, 302, 401]  # Any response means it's accessible
        except requests.exceptions.RequestException as e:
            pytest.fail(f"Container not accessible: {e}")
        
        # Remove container
        removed = docker_manager.remove_container(container_id)
        assert removed is True
        
        # Verify container is removed
        time.sleep(2)  # Give some time for cleanup
        with pytest.raises(docker.errors.NotFound):
            docker_client.containers.get(container_id)
    
    def test_create_container_with_existing_name_fails(
        self,
        docker_manager,
        clean_docker_environment
    ):
        """Test creating container with existing name fails."""
        instance_id = "test-duplicate-container"
        
        # Create first container
        container_info1 = docker_manager.create_rabbitmq_container(
            instance_id=instance_id,
            management_port=15677,
            amqp_port=5677
        )
        
        # Try to create second container with same instance_id
        with pytest.raises(ContainerOperationError) as exc_info:
            docker_manager.create_rabbitmq_container(
                instance_id=instance_id,
                management_port=15678,
                amqp_port=5678
            )
        
        assert "already exists" in str(exc_info.value)
        
        # Clean up
        docker_manager.remove_container(container_info1.container_id)
    
    def test_remove_nonexistent_container(self, docker_manager):
        """Test removing non-existent container returns False."""
        result = docker_manager.remove_container("nonexistent-container-id")
        assert result is False
    
    def test_get_container_info(
        self,
        docker_manager,
        clean_docker_environment,
        wait_for_container_ready,
        docker_client
    ):
        """Test getting container information."""
        instance_id = "test-container-info"
        
        # Create container
        container_info = docker_manager.create_rabbitmq_container(
            instance_id=instance_id,
            management_port=15679,
            amqp_port=5679
        )
        
        container_id = container_info.container_id
        
        # Wait for container to be ready
        wait_for_container_ready(container_id, docker_client, timeout=30)
        
        # Get container info
        retrieved_info = docker_manager.get_container_info(container_id)
        
        assert retrieved_info is not None
        assert retrieved_info.instance_id == instance_id
        assert retrieved_info.container_id == container_id
        assert retrieved_info.status == 'running'
        assert retrieved_info.management_port == 15679
        assert retrieved_info.amqp_port == 5679
        
        # Clean up
        docker_manager.remove_container(container_id)
    
    def test_get_container_info_nonexistent(self, docker_manager):
        """Test getting info for non-existent container returns None."""
        info = docker_manager.get_container_info("nonexistent-container-id")
        assert info is None
    
    def test_is_container_running(
        self,
        docker_manager,
        clean_docker_environment,
        docker_client
    ):
        """Test checking if container is running."""
        instance_id = "test-container-running"
        
        # Create container
        container_info = docker_manager.create_rabbitmq_container(
            instance_id=instance_id,
            management_port=15680,
            amqp_port=5680
        )
        
        container_id = container_info.container_id
        
        # Should be running
        assert docker_manager.is_container_running(container_id) is True
        
        # Stop container
        container = docker_client.containers.get(container_id)
        container.stop()
        
        # Wait a moment for status to update
        time.sleep(2)
        
        # Should not be running
        assert docker_manager.is_container_running(container_id) is False
        
        # Clean up
        docker_manager.remove_container(container_id)
    
    def test_cleanup_containers(
        self,
        docker_manager,
        clean_docker_environment
    ):
        """Test cleaning up containers by name prefix."""
        # Create multiple containers
        instance_ids = ["cleanup-test-1", "cleanup-test-2", "cleanup-test-3"]
        container_ids = []
        
        for i, instance_id in enumerate(instance_ids):
            container_info = docker_manager.create_rabbitmq_container(
                instance_id=instance_id,
                management_port=15681 + i,
                amqp_port=5681 + i
            )
            container_ids.append(container_info.container_id)
        
        # Cleanup containers
        cleaned_count = docker_manager.cleanup_containers(Config.CONTAINER_NAME_PREFIX)
        
        # Should have cleaned up all test containers
        assert cleaned_count >= len(instance_ids)
        
        # Verify containers are removed
        time.sleep(2)
        for container_id in container_ids:
            with pytest.raises(docker.errors.NotFound):
                docker_manager.docker_client.containers.get(container_id)
    
    def test_get_container_logs(
        self,
        docker_manager,
        clean_docker_environment,
        wait_for_container_ready,
        docker_client
    ):
        """Test getting container logs."""
        instance_id = "test-container-logs"
        
        # Create container
        container_info = docker_manager.create_rabbitmq_container(
            instance_id=instance_id,
            management_port=15682,
            amqp_port=5682
        )
        
        container_id = container_info.container_id
        
        # Wait for container to generate some logs
        wait_for_container_ready(container_id, docker_client, timeout=30)
        time.sleep(5)  # Give it time to generate logs
        
        # Get logs
        logs = docker_manager.get_container_logs(container_id, tail=50)
        
        assert isinstance(logs, str)
        assert len(logs) > 0
        # RabbitMQ logs should contain some expected content
        assert any(keyword in logs.lower() for keyword in ['rabbitmq', 'started', 'ready'])
        
        # Clean up
        docker_manager.remove_container(container_id)
    
    def test_list_rabbitmq_containers(
        self,
        docker_manager,
        clean_docker_environment
    ):
        """Test listing RabbitMQ containers."""
        # Initially should be empty
        containers = docker_manager.list_rabbitmq_containers()
        assert len(containers) == 0
        
        # Create a container
        instance_id = "test-list-containers"
        container_info = docker_manager.create_rabbitmq_container(
            instance_id=instance_id,
            management_port=15683,
            amqp_port=5683
        )
        
        # Now should list the container
        containers = docker_manager.list_rabbitmq_containers()
        assert len(containers) == 1
        assert containers[0].instance_id == instance_id
        
        # Clean up
        docker_manager.remove_container(container_info.container_id)
    
    def test_health_check(self, docker_manager):
        """Test Docker manager health check."""
        health = docker_manager.health_check()
        
        assert isinstance(health, dict)
        assert 'status' in health
        assert health['status'] == 'healthy'  # Should be healthy if Docker is available
        assert 'docker_version' in health
        assert 'containers_running' in health
    
    def test_container_restart_policy(
        self,
        docker_manager,
        clean_docker_environment,
        docker_client
    ):
        """Test that containers are created with proper restart policy."""
        instance_id = "test-restart-policy"
        
        # Create container
        container_info = docker_manager.create_rabbitmq_container(
            instance_id=instance_id,
            management_port=15684,
            amqp_port=5684
        )
        
        container_id = container_info.container_id
        
        # Check restart policy
        container = docker_client.containers.get(container_id)
        restart_policy = container.attrs.get('HostConfig', {}).get('RestartPolicy', {})
        
        assert restart_policy.get('Name') == 'unless-stopped'
        
        # Clean up
        docker_manager.remove_container(container_id)
    
    def test_container_with_different_ports(
        self,
        docker_manager,
        clean_docker_environment,
        docker_client
    ):
        """Test creating containers with different port configurations."""
        test_cases = [
            {"management": 15685, "amqp": 5685},
            {"management": 15686, "amqp": 5686},
            {"management": 15687, "amqp": 5687}
        ]
        
        container_ids = []
        
        try:
            for i, ports in enumerate(test_cases):
                instance_id = f"test-ports-{i}"
                
                container_info = docker_manager.create_rabbitmq_container(
                    instance_id=instance_id,
                    management_port=ports["management"],
                    amqp_port=ports["amqp"]
                )
                
                container_ids.append(container_info.container_id)
                
                # Verify port mappings
                container = docker_client.containers.get(container_info.container_id)
                port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
                
                assert port_bindings['15672/tcp'][0]['HostPort'] == str(ports["management"])
                assert port_bindings['5672/tcp'][0]['HostPort'] == str(ports["amqp"])
        
        finally:
            # Clean up all containers
            for container_id in container_ids:
                try:
                    docker_manager.remove_container(container_id)
                except Exception:
                    pass  # Ignore cleanup errors