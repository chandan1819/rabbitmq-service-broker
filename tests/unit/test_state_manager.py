"""Unit tests for StateManager class."""

import pytest
from datetime import datetime
import threading
import time
from unittest.mock import patch

from app.managers import StateManager
from app.models import (
    ContainerInfo,
    OSBError,
    InstanceNotFoundError
)


class TestStateManager:
    """Test cases for StateManager class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.state_manager = StateManager()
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
    
    def test_store_instance_success(self):
        """Test successfully storing an instance."""
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        
        assert self.state_manager.instance_exists("test-instance")
        assert self.state_manager.get_instance_count() == 1
        
        retrieved = self.state_manager.get_instance("test-instance")
        assert retrieved is not None
        assert retrieved.instance_id == "test-instance"
        assert retrieved.container_id == "container-123"
    
    def test_store_instance_empty_id(self):
        """Test storing instance with empty ID raises error."""
        with pytest.raises(OSBError) as exc_info:
            self.state_manager.store_instance("", self.sample_container_info)
        
        assert exc_info.value.error_code == "InvalidInstanceId"
        assert exc_info.value.http_status == 400
    
    def test_store_instance_invalid_container_info(self):
        """Test storing instance with invalid container info raises error."""
        with pytest.raises(OSBError) as exc_info:
            self.state_manager.store_instance("test-instance", "invalid")
        
        assert exc_info.value.error_code == "InvalidContainerInfo"
        assert exc_info.value.http_status == 400
    
    def test_store_instance_id_mismatch(self):
        """Test storing instance with mismatched instance IDs raises error."""
        container_info = ContainerInfo(
            instance_id="different-instance",
            container_id="container-123",
            container_name="test-container",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        with pytest.raises(OSBError) as exc_info:
            self.state_manager.store_instance("test-instance", container_info)
        
        assert exc_info.value.error_code == "InstanceIdMismatch"
        assert exc_info.value.http_status == 400
    
    def test_get_instance_existing(self):
        """Test retrieving an existing instance."""
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        
        retrieved = self.state_manager.get_instance("test-instance")
        assert retrieved is not None
        assert retrieved.instance_id == "test-instance"
    
    def test_get_instance_nonexistent(self):
        """Test retrieving a non-existent instance returns None."""
        retrieved = self.state_manager.get_instance("nonexistent")
        assert retrieved is None
    
    def test_get_instance_empty_id(self):
        """Test retrieving instance with empty ID returns None."""
        retrieved = self.state_manager.get_instance("")
        assert retrieved is None
    
    def test_remove_instance_existing(self):
        """Test removing an existing instance."""
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        assert self.state_manager.instance_exists("test-instance")
        
        result = self.state_manager.remove_instance("test-instance")
        assert result is True
        assert not self.state_manager.instance_exists("test-instance")
        assert self.state_manager.get_instance_count() == 0
    
    def test_remove_instance_nonexistent(self):
        """Test removing a non-existent instance returns False."""
        result = self.state_manager.remove_instance("nonexistent")
        assert result is False
    
    def test_remove_instance_empty_id(self):
        """Test removing instance with empty ID returns False."""
        result = self.state_manager.remove_instance("")
        assert result is False
    
    def test_instance_exists_true(self):
        """Test instance_exists returns True for existing instance."""
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        assert self.state_manager.instance_exists("test-instance") is True
    
    def test_instance_exists_false(self):
        """Test instance_exists returns False for non-existent instance."""
        assert self.state_manager.instance_exists("nonexistent") is False
    
    def test_instance_exists_empty_id(self):
        """Test instance_exists returns False for empty ID."""
        assert self.state_manager.instance_exists("") is False
    
    def test_list_instances_empty(self):
        """Test listing instances when storage is empty."""
        instances = self.state_manager.list_instances()
        assert instances == []
    
    def test_list_instances_multiple(self):
        """Test listing multiple instances."""
        # Create multiple container infos
        container_info_1 = ContainerInfo(
            instance_id="instance-1",
            container_id="container-1",
            container_name="container-1",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        container_info_2 = ContainerInfo(
            instance_id="instance-2",
            container_id="container-2",
            container_name="container-2",
            status="stopped",
            management_port=15673,
            amqp_port=5673,
            dashboard_url="http://localhost:15673",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        self.state_manager.store_instance("instance-1", container_info_1)
        self.state_manager.store_instance("instance-2", container_info_2)
        
        instances = self.state_manager.list_instances()
        assert len(instances) == 2
        assert "instance-1" in instances
        assert "instance-2" in instances
    
    def test_get_instance_count(self):
        """Test getting instance count."""
        assert self.state_manager.get_instance_count() == 0
        
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        assert self.state_manager.get_instance_count() == 1
        
        # Add another instance
        container_info_2 = ContainerInfo(
            instance_id="instance-2",
            container_id="container-2",
            container_name="container-2",
            status="running",
            management_port=15673,
            amqp_port=5673,
            dashboard_url="http://localhost:15673",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        self.state_manager.store_instance("instance-2", container_info_2)
        assert self.state_manager.get_instance_count() == 2
    
    def test_clear_all_instances(self):
        """Test clearing all instances."""
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        assert self.state_manager.get_instance_count() == 1
        
        cleared_count = self.state_manager.clear_all_instances()
        assert cleared_count == 1
        assert self.state_manager.get_instance_count() == 0
        assert self.state_manager.list_instances() == []
    
    def test_get_instances_by_status(self):
        """Test getting instances by status."""
        # Create containers with different statuses
        running_container = ContainerInfo(
            instance_id="running-instance",
            container_id="container-1",
            container_name="container-1",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        stopped_container = ContainerInfo(
            instance_id="stopped-instance",
            container_id="container-2",
            container_name="container-2",
            status="stopped",
            management_port=15673,
            amqp_port=5673,
            dashboard_url="http://localhost:15673",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        self.state_manager.store_instance("running-instance", running_container)
        self.state_manager.store_instance("stopped-instance", stopped_container)
        
        running_instances = self.state_manager.get_instances_by_status("running")
        assert len(running_instances) == 1
        assert running_instances[0].instance_id == "running-instance"
        
        stopped_instances = self.state_manager.get_instances_by_status("stopped")
        assert len(stopped_instances) == 1
        assert stopped_instances[0].instance_id == "stopped-instance"
        
        # Test case insensitive
        running_instances_upper = self.state_manager.get_instances_by_status("RUNNING")
        assert len(running_instances_upper) == 1
    
    def test_get_running_instances(self):
        """Test getting only running instances."""
        # Create containers with different statuses
        running_container = ContainerInfo(
            instance_id="running-instance",
            container_id="container-1",
            container_name="container-1",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        stopped_container = ContainerInfo(
            instance_id="stopped-instance",
            container_id="container-2",
            container_name="container-2",
            status="stopped",
            management_port=15673,
            amqp_port=5673,
            dashboard_url="http://localhost:15673",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        self.state_manager.store_instance("running-instance", running_container)
        self.state_manager.store_instance("stopped-instance", stopped_container)
        
        running_instances = self.state_manager.get_running_instances()
        assert len(running_instances) == 1
        assert running_instances[0].instance_id == "running-instance"
    
    def test_update_instance_status(self):
        """Test updating instance status."""
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        
        # Update status
        result = self.state_manager.update_instance_status("test-instance", "stopped")
        assert result is True
        
        # Verify status was updated
        updated_instance = self.state_manager.get_instance("test-instance")
        assert updated_instance.status == "stopped"
        
        # Test updating non-existent instance
        result = self.state_manager.update_instance_status("nonexistent", "stopped")
        assert result is False
    
    def test_get_instance_or_raise_success(self):
        """Test get_instance_or_raise with existing instance."""
        self.state_manager.store_instance("test-instance", self.sample_container_info)
        
        retrieved = self.state_manager.get_instance_or_raise("test-instance")
        assert retrieved.instance_id == "test-instance"
    
    def test_get_instance_or_raise_not_found(self):
        """Test get_instance_or_raise raises exception for non-existent instance."""
        with pytest.raises(InstanceNotFoundError) as exc_info:
            self.state_manager.get_instance_or_raise("nonexistent")
        
        assert exc_info.value.instance_id == "nonexistent"
    
    def test_get_storage_info(self):
        """Test getting storage information."""
        # Initially empty
        info = self.state_manager.get_storage_info()
        assert info['total_instances'] == 0
        assert info['running_instances'] == 0
        assert info['stopped_instances'] == 0
        
        # Add running instance
        running_container = ContainerInfo(
            instance_id="running-instance",
            container_id="container-1",
            container_name="container-1",
            status="running",
            management_port=15672,
            amqp_port=5672,
            dashboard_url="http://localhost:15672",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        self.state_manager.store_instance("running-instance", running_container)
        
        # Add stopped instance
        stopped_container = ContainerInfo(
            instance_id="stopped-instance",
            container_id="container-2",
            container_name="container-2",
            status="stopped",
            management_port=15673,
            amqp_port=5673,
            dashboard_url="http://localhost:15673",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        self.state_manager.store_instance("stopped-instance", stopped_container)
        
        info = self.state_manager.get_storage_info()
        assert info['total_instances'] == 2
        assert info['running_instances'] == 1
        assert info['stopped_instances'] == 1
    
    def test_thread_safety(self):
        """Test thread safety of state manager operations."""
        def store_instances(start_id: int, count: int):
            for i in range(start_id, start_id + count):
                container_info = ContainerInfo(
                    instance_id=f"instance-{i}",
                    container_id=f"container-{i}",
                    container_name=f"container-{i}",
                    status="running",
                    management_port=15672 + i,
                    amqp_port=5672 + i,
                    dashboard_url=f"http://localhost:{15672 + i}",
                    created_at=datetime.now(),
                    updated_at=datetime.now()
                )
                self.state_manager.store_instance(f"instance-{i}", container_info)
        
        # Create multiple threads that store instances concurrently
        threads = []
        for i in range(5):
            thread = threading.Thread(target=store_instances, args=(i * 10, 10))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Verify all instances were stored correctly
        assert self.state_manager.get_instance_count() == 50
        instances = self.state_manager.list_instances()
        assert len(instances) == 50
        
        # Verify we can retrieve all instances
        for i in range(50):
            instance = self.state_manager.get_instance(f"instance-{i}")
            assert instance is not None
            assert instance.instance_id == f"instance-{i}"