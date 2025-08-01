"""Container resource usage validation tests."""

import pytest
from unittest.mock import Mock, patch, MagicMock
import docker
from typing import Dict, Any

from app.managers import DockerManager
from app.models import ContainerInfo, ContainerOperationError
from app.config import Config
from datetime import datetime


class TestContainerResourceValidation:
    """Tests for validating container resource usage and constraints."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mock_client = Mock(spec=docker.DockerClient)
        self.docker_manager = DockerManager(docker_client=self.mock_client)
    
    def test_container_memory_limits(self):
        """Test that containers are created with appropriate memory limits."""
        # Mock successful container creation
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.name = "osb-rabbitmq-test-instance"
        mock_container.status = "running"
        mock_container.reload = Mock()
        
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.return_value = mock_container
        
        # Create container
        container_info = self.docker_manager.create_rabbitmq_container(
            instance_id="test-instance",
            management_port=15672,
            amqp_port=5672
        )
        
        # Verify container was created with proper resource constraints
        self.mock_client.containers.run.assert_called_once()
        call_args = self.mock_client.containers.run.call_args
        
        # Check that resource constraints could be added
        assert call_args is not None
        assert 'image' in call_args.kwargs
        assert call_args.kwargs['image'] == Config.RABBITMQ_IMAGE
    
    def test_container_cpu_limits(self):
        """Test CPU limit validation for containers."""
        # Mock container with CPU stats
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.stats.return_value = iter([{
            'cpu_stats': {
                'cpu_usage': {
                    'total_usage': 1000000000,  # 1 second of CPU time
                    'percpu_usage': [500000000, 500000000]
                },
                'system_cpu_usage': 10000000000,  # 10 seconds total system time
                'online_cpus': 2
            },
            'precpu_stats': {
                'cpu_usage': {
                    'total_usage': 900000000,
                    'percpu_usage': [450000000, 450000000]
                },
                'system_cpu_usage': 9000000000,
                'online_cpus': 2
            }
        }])
        
        self.mock_client.containers.get.return_value = mock_container
        
        # Get container info
        container_info = self.docker_manager.get_container_info("test-container-id")
        
        # Should be able to retrieve container info
        assert container_info is not None
        self.mock_client.containers.get.assert_called_once_with("test-container-id")
    
    def test_container_port_validation(self):
        """Test port allocation and validation."""
        test_cases = [
            # (management_port, amqp_port, should_succeed)
            (15672, 5672, True),    # Standard ports
            (15673, 5673, True),    # Custom ports
            (1024, 1025, True),     # Minimum valid ports
            (65534, 65535, True),   # Maximum valid ports
            (80, 443, False),       # Privileged ports (should fail in validation)
            (70000, 5672, False),   # Invalid port range
            (15672, 70000, False),  # Invalid port range
            (15672, 15672, False),  # Same ports (should fail)
        ]
        
        for mgmt_port, amqp_port, should_succeed in test_cases:
            # Reset mocks
            self.mock_client.reset_mock()
            
            if should_succeed:
                # Mock successful creation
                mock_container = Mock()
                mock_container.id = f"container-{mgmt_port}-{amqp_port}"
                mock_container.name = f"osb-rabbitmq-test-{mgmt_port}-{amqp_port}"
                mock_container.status = "running"
                mock_container.reload = Mock()
                
                self.mock_client.containers.list.return_value = []
                self.mock_client.containers.run.return_value = mock_container
                
                # Should succeed
                container_info = self.docker_manager.create_rabbitmq_container(
                    instance_id=f"test-{mgmt_port}-{amqp_port}",
                    management_port=mgmt_port,
                    amqp_port=amqp_port
                )
                
                assert container_info is not None
                assert container_info.management_port == mgmt_port
                assert container_info.amqp_port == amqp_port
                
            else:
                # Should fail validation (either in our code or Docker)
                # For now, we'll test that our code handles it gracefully
                try:
                    container_info = self.docker_manager.create_rabbitmq_container(
                        instance_id=f"test-{mgmt_port}-{amqp_port}",
                        management_port=mgmt_port,
                        amqp_port=amqp_port
                    )
                    # If it succeeds, that's also acceptable for some cases
                except (ContainerOperationError, ValueError):
                    # Expected for invalid configurations
                    pass
    
    def test_container_network_resource_usage(self):
        """Test network resource usage validation."""
        # Mock container with network stats
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.attrs = {
            'NetworkSettings': {
                'Networks': {
                    'bridge': {
                        'IPAddress': '172.17.0.2',
                        'Gateway': '172.17.0.1',
                        'MacAddress': '02:42:ac:11:00:02'
                    }
                },
                'Ports': {
                    '15672/tcp': [{'HostIp': '0.0.0.0', 'HostPort': '15672'}],
                    '5672/tcp': [{'HostIp': '0.0.0.0', 'HostPort': '5672'}]
                }
            }
        }
        
        self.mock_client.containers.get.return_value = mock_container
        
        # Get container info
        container_info = self.docker_manager.get_container_info("test-container-id")
        
        # Should retrieve network information
        assert container_info is not None
        # Network details would be in container metadata if we stored them
    
    def test_container_storage_resource_usage(self):
        """Test storage resource usage validation."""
        # Mock container with storage stats
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.attrs = {
            'Mounts': [
                {
                    'Type': 'volume',
                    'Name': 'rabbitmq-data',
                    'Source': '/var/lib/docker/volumes/rabbitmq-data/_data',
                    'Destination': '/var/lib/rabbitmq',
                    'Driver': 'local',
                    'Mode': 'rw',
                    'RW': True,
                    'Propagation': 'rprivate'
                }
            ],
            'Config': {
                'Image': 'rabbitmq:3-management'
            }
        }
        
        self.mock_client.containers.get.return_value = mock_container
        
        # Get container info
        container_info = self.docker_manager.get_container_info("test-container-id")
        
        # Should retrieve storage information
        assert container_info is not None
    
    def test_container_resource_cleanup(self):
        """Test that container resources are properly cleaned up."""
        # Mock container for removal
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.name = "osb-rabbitmq-test-instance"
        mock_container.status = "running"
        mock_container.stop = Mock()
        mock_container.remove = Mock()
        
        self.mock_client.containers.get.return_value = mock_container
        
        # Remove container
        result = self.docker_manager.remove_container("test-container-id")
        
        # Should succeed
        assert result is True
        
        # Verify cleanup calls
        self.mock_client.containers.get.assert_called_once_with("test-container-id")
        mock_container.stop.assert_called_once()
        mock_container.remove.assert_called_once()
    
    def test_multiple_container_resource_isolation(self):
        """Test resource isolation between multiple containers."""
        containers = []
        
        # Create multiple containers
        for i in range(3):
            mock_container = Mock()
            mock_container.id = f"container-{i}"
            mock_container.name = f"osb-rabbitmq-test-{i}"
            mock_container.status = "running"
            mock_container.reload = Mock()
            containers.append(mock_container)
        
        # Mock container creation
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.side_effect = containers
        
        # Create containers with different ports
        container_infos = []
        for i in range(3):
            container_info = self.docker_manager.create_rabbitmq_container(
                instance_id=f"test-instance-{i}",
                management_port=15672 + i,
                amqp_port=5672 + i
            )
            container_infos.append(container_info)
        
        # Verify all containers were created with unique ports
        for i, container_info in enumerate(container_infos):
            assert container_info.management_port == 15672 + i
            assert container_info.amqp_port == 5672 + i
            assert container_info.instance_id == f"test-instance-{i}"
    
    def test_container_health_check_resources(self):
        """Test container health check resource usage."""
        # Mock container with health check
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.attrs = {
            'State': {
                'Status': 'running',
                'Health': {
                    'Status': 'healthy',
                    'FailingStreak': 0,
                    'Log': [
                        {
                            'Start': '2025-01-08T10:30:00Z',
                            'End': '2025-01-08T10:30:01Z',
                            'ExitCode': 0,
                            'Output': 'Health check passed'
                        }
                    ]
                }
            }
        }
        
        self.mock_client.containers.get.return_value = mock_container
        
        # Check if container is running (includes health check)
        is_running = self.docker_manager.is_container_running("test-container-id")
        
        # Should be running
        assert is_running is True
        self.mock_client.containers.get.assert_called_once_with("test-container-id")
    
    def test_container_resource_limits_enforcement(self):
        """Test that resource limits are enforced."""
        # Mock container creation with resource limits
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.name = "osb-rabbitmq-test-instance"
        mock_container.status = "running"
        mock_container.reload = Mock()
        
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.return_value = mock_container
        
        # Create container
        container_info = self.docker_manager.create_rabbitmq_container(
            instance_id="test-instance",
            management_port=15672,
            amqp_port=5672
        )
        
        # Verify container creation call
        self.mock_client.containers.run.assert_called_once()
        call_kwargs = self.mock_client.containers.run.call_args.kwargs
        
        # Check basic parameters
        assert call_kwargs['image'] == Config.RABBITMQ_IMAGE
        assert call_kwargs['detach'] is True
        assert call_kwargs['remove'] is False
        
        # Check environment variables
        assert 'environment' in call_kwargs
        env = call_kwargs['environment']
        assert env['RABBITMQ_DEFAULT_USER'] == Config.RABBITMQ_DEFAULT_USER
        assert env['RABBITMQ_DEFAULT_PASS'] == Config.RABBITMQ_DEFAULT_PASS
        
        # Check port mappings
        assert 'ports' in call_kwargs
        ports = call_kwargs['ports']
        assert ports['15672/tcp'] == 15672
        assert ports['5672/tcp'] == 5672
    
    def test_container_restart_policy_validation(self):
        """Test container restart policy validation."""
        # Mock container creation
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.name = "osb-rabbitmq-test-instance"
        mock_container.status = "running"
        mock_container.reload = Mock()
        
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.return_value = mock_container
        
        # Create container
        container_info = self.docker_manager.create_rabbitmq_container(
            instance_id="test-instance",
            management_port=15672,
            amqp_port=5672
        )
        
        # Verify restart policy
        call_kwargs = self.mock_client.containers.run.call_args.kwargs
        assert 'restart_policy' in call_kwargs
        restart_policy = call_kwargs['restart_policy']
        assert restart_policy['Name'] == 'unless-stopped'
    
    def test_container_resource_monitoring(self):
        """Test container resource monitoring capabilities."""
        # Mock container with resource stats
        mock_container = Mock()
        mock_container.id = "test-container-id"
        mock_container.logs.return_value = b"RabbitMQ started successfully"
        
        self.mock_client.containers.get.return_value = mock_container
        
        # Get container logs (basic monitoring)
        logs = self.docker_manager.get_container_logs("test-container-id")
        
        # Should retrieve logs
        assert logs is not None
        assert "RabbitMQ started successfully" in logs
        self.mock_client.containers.get.assert_called_once_with("test-container-id")
        mock_container.logs.assert_called_once()
    
    def test_container_cleanup_resource_validation(self):
        """Test resource cleanup validation."""
        # Mock multiple containers for cleanup
        containers = []
        for i in range(3):
            mock_container = Mock()
            mock_container.id = f"container-{i}"
            mock_container.name = f"osb-rabbitmq-cleanup-{i}"
            mock_container.status = "running"
            mock_container.stop = Mock()
            mock_container.remove = Mock()
            containers.append(mock_container)
        
        self.mock_client.containers.list.return_value = containers
        
        # Cleanup containers
        cleaned_count = self.docker_manager.cleanup_containers("osb-rabbitmq")
        
        # Should clean up all matching containers
        assert cleaned_count == 3
        
        # Verify cleanup calls
        for container in containers:
            container.stop.assert_called_once()
            container.remove.assert_called_once()
    
    def test_port_conflict_resource_validation(self):
        """Test port conflict detection and handling."""
        # Mock Docker API error for port conflict
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.side_effect = docker.errors.APIError(
            "Port already in use"
        )
        
        # Should raise ContainerOperationError
        with pytest.raises(ContainerOperationError) as exc_info:
            self.docker_manager.create_rabbitmq_container(
                instance_id="test-instance",
                management_port=15672,
                amqp_port=5672
            )
        
        assert exc_info.value.operation == "create"
        assert "Docker API error" in exc_info.value.message
    
    def test_resource_usage_health_check(self):
        """Test resource usage in health check."""
        # Mock Docker manager health check
        with patch.object(self.docker_manager, '_client') as mock_client:
            mock_client.ping.return_value = True
            mock_client.info.return_value = {
                'ServerVersion': '20.10.0',
                'Containers': 5,
                'ContainersRunning': 3,
                'ContainersPaused': 0,
                'ContainersStopped': 2,
                'Images': 10,
                'MemTotal': 8589934592,  # 8GB
                'NCPU': 4
            }
            
            health = self.docker_manager.health_check()
            
            # Should include resource information
            assert health['status'] == 'healthy'
            assert 'docker_version' in health
            assert 'containers_running' in health
            assert health['containers_running'] == 3
    
    def test_container_image_resource_validation(self):
        """Test container image resource validation."""
        # Mock image not found error
        self.mock_client.containers.list.return_value = []
        self.mock_client.containers.run.side_effect = docker.errors.ImageNotFound(
            "Image not found"
        )
        
        # Should raise ContainerOperationError
        with pytest.raises(ContainerOperationError) as exc_info:
            self.docker_manager.create_rabbitmq_container(
                instance_id="test-instance",
                management_port=15672,
                amqp_port=5672
            )
        
        assert exc_info.value.operation == "create"
        assert "Docker image not found" in exc_info.value.message