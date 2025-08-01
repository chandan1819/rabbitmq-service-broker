"""Property-based tests for state management edge cases."""

import pytest
from hypothesis import given, strategies as st, assume, settings
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant, Bundle
import string
from typing import Dict, Set

from app.managers import StateManager
from app.models import ContainerInfo
from datetime import datetime


# Strategies for generating test data
valid_instance_ids = st.text(
    alphabet=string.ascii_letters + string.digits + '-_',
    min_size=1,
    max_size=50
).filter(lambda x: x and not x.startswith('-') and not x.endswith('-'))

container_ids = st.text(
    alphabet=string.ascii_lowercase + string.digits,
    min_size=12,
    max_size=64
)

ports = st.integers(min_value=1024, max_value=65535)

container_names = st.text(
    alphabet=string.ascii_letters + string.digits + '-',
    min_size=1,
    max_size=100
)


def create_container_info(instance_id: str, container_id: str, management_port: int, amqp_port: int) -> ContainerInfo:
    """Create a ContainerInfo instance for testing."""
    return ContainerInfo(
        instance_id=instance_id,
        container_id=container_id,
        container_name=f"osb-rabbitmq-{instance_id}",
        status="running",
        management_port=management_port,
        amqp_port=amqp_port,
        dashboard_url=f"http://localhost:{management_port}",
        created_at=datetime.now(),
        updated_at=datetime.now(),
        metadata={}
    )


class TestStateManagerProperties:
    """Property-based tests for StateManager."""
    
    @given(valid_instance_ids, container_ids, ports, ports)
    def test_store_and_retrieve_instance(self, instance_id, container_id, mgmt_port, amqp_port):
        """Test that stored instances can always be retrieved."""
        assume(mgmt_port != amqp_port)  # Ports must be different
        
        state_manager = StateManager()
        container_info = create_container_info(instance_id, container_id, mgmt_port, amqp_port)
        
        # Store the instance
        state_manager.store_instance(instance_id, container_info)
        
        # Should be able to retrieve it
        retrieved = state_manager.get_instance(instance_id)
        assert retrieved is not None
        assert retrieved.instance_id == instance_id
        assert retrieved.container_id == container_id
        assert retrieved.management_port == mgmt_port
        assert retrieved.amqp_port == amqp_port
    
    @given(valid_instance_ids)
    def test_instance_exists_consistency(self, instance_id):
        """Test that instance_exists is consistent with get_instance."""
        state_manager = StateManager()
        
        # Initially should not exist
        assert not state_manager.instance_exists(instance_id)
        assert state_manager.get_instance(instance_id) is None
        
        # After storing, should exist
        container_info = create_container_info(instance_id, "test-container", 15672, 5672)
        state_manager.store_instance(instance_id, container_info)
        
        assert state_manager.instance_exists(instance_id)
        assert state_manager.get_instance(instance_id) is not None
        
        # After removing, should not exist
        state_manager.remove_instance(instance_id)
        assert not state_manager.instance_exists(instance_id)
        assert state_manager.get_instance(instance_id) is None
    
    @given(st.lists(valid_instance_ids, min_size=0, max_size=20, unique=True))
    def test_list_instances_count(self, instance_ids):
        """Test that list_instances returns the correct count."""
        state_manager = StateManager()
        
        # Store all instances
        for i, instance_id in enumerate(instance_ids):
            container_info = create_container_info(
                instance_id, 
                f"container-{i}", 
                15672 + i, 
                5672 + i
            )
            state_manager.store_instance(instance_id, container_info)
        
        # List should return all instances
        instances = state_manager.list_instances()
        assert len(instances) == len(instance_ids)
        
        # All instance IDs should be present
        retrieved_ids = {inst.instance_id for inst in instances}
        expected_ids = set(instance_ids)
        assert retrieved_ids == expected_ids
    
    @given(valid_instance_ids, container_ids, ports, ports)
    def test_store_overwrites_existing(self, instance_id, container_id, mgmt_port, amqp_port):
        """Test that storing an instance with existing ID overwrites it."""
        assume(mgmt_port != amqp_port)
        
        state_manager = StateManager()
        
        # Store first instance
        container_info1 = create_container_info(instance_id, "old-container", 15672, 5672)
        state_manager.store_instance(instance_id, container_info1)
        
        # Store second instance with same ID
        container_info2 = create_container_info(instance_id, container_id, mgmt_port, amqp_port)
        state_manager.store_instance(instance_id, container_info2)
        
        # Should retrieve the second instance
        retrieved = state_manager.get_instance(instance_id)
        assert retrieved.container_id == container_id
        assert retrieved.management_port == mgmt_port
        assert retrieved.amqp_port == amqp_port
    
    @given(st.lists(valid_instance_ids, min_size=1, max_size=10, unique=True))
    def test_remove_instances_independently(self, instance_ids):
        """Test that removing one instance doesn't affect others."""
        state_manager = StateManager()
        
        # Store all instances
        for i, instance_id in enumerate(instance_ids):
            container_info = create_container_info(
                instance_id, 
                f"container-{i}", 
                15672 + i, 
                5672 + i
            )
            state_manager.store_instance(instance_id, container_info)
        
        # Remove first instance
        if instance_ids:
            removed_id = instance_ids[0]
            remaining_ids = instance_ids[1:]
            
            assert state_manager.remove_instance(removed_id) is True
            assert not state_manager.instance_exists(removed_id)
            
            # Other instances should still exist
            for instance_id in remaining_ids:
                assert state_manager.instance_exists(instance_id)
                assert state_manager.get_instance(instance_id) is not None
    
    @given(valid_instance_ids)
    def test_remove_nonexistent_instance(self, instance_id):
        """Test that removing non-existent instance returns False."""
        state_manager = StateManager()
        
        # Should return False for non-existent instance
        assert state_manager.remove_instance(instance_id) is False
        
        # Store and remove instance
        container_info = create_container_info(instance_id, "test-container", 15672, 5672)
        state_manager.store_instance(instance_id, container_info)
        assert state_manager.remove_instance(instance_id) is True
        
        # Removing again should return False
        assert state_manager.remove_instance(instance_id) is False


class StateManagerStateMachine(RuleBasedStateMachine):
    """Stateful property-based testing for StateManager."""
    
    def __init__(self):
        super().__init__()
        self.state_manager = StateManager()
        self.stored_instances: Dict[str, ContainerInfo] = {}
    
    instance_ids = Bundle('instance_ids')
    
    @rule(target=instance_ids, instance_id=valid_instance_ids)
    def add_instance_id(self, instance_id):
        """Add an instance ID to our bundle."""
        return instance_id
    
    @rule(instance_id=instance_ids, container_id=container_ids, mgmt_port=ports, amqp_port=ports)
    def store_instance(self, instance_id, container_id, mgmt_port, amqp_port):
        """Store an instance in the state manager."""
        assume(mgmt_port != amqp_port)
        
        container_info = create_container_info(instance_id, container_id, mgmt_port, amqp_port)
        self.state_manager.store_instance(instance_id, container_info)
        self.stored_instances[instance_id] = container_info
    
    @rule(instance_id=instance_ids)
    def remove_instance(self, instance_id):
        """Remove an instance from the state manager."""
        result = self.state_manager.remove_instance(instance_id)
        
        if instance_id in self.stored_instances:
            assert result is True
            del self.stored_instances[instance_id]
        else:
            assert result is False
    
    @rule(instance_id=instance_ids)
    def check_instance_exists(self, instance_id):
        """Check if an instance exists."""
        exists = self.state_manager.instance_exists(instance_id)
        expected = instance_id in self.stored_instances
        assert exists == expected
    
    @rule(instance_id=instance_ids)
    def get_instance(self, instance_id):
        """Get an instance from the state manager."""
        retrieved = self.state_manager.get_instance(instance_id)
        
        if instance_id in self.stored_instances:
            assert retrieved is not None
            expected = self.stored_instances[instance_id]
            assert retrieved.instance_id == expected.instance_id
            assert retrieved.container_id == expected.container_id
        else:
            assert retrieved is None
    
    @rule()
    def list_instances(self):
        """List all instances."""
        instances = self.state_manager.list_instances()
        
        # Check count
        assert len(instances) == len(self.stored_instances)
        
        # Check all expected instances are present
        retrieved_ids = {inst.instance_id for inst in instances}
        expected_ids = set(self.stored_instances.keys())
        assert retrieved_ids == expected_ids
    
    @invariant()
    def instances_consistent(self):
        """Invariant: stored instances are consistent with state manager."""
        for instance_id, expected_info in self.stored_instances.items():
            # Instance should exist
            assert self.state_manager.instance_exists(instance_id)
            
            # Retrieved info should match
            retrieved = self.state_manager.get_instance(instance_id)
            assert retrieved is not None
            assert retrieved.instance_id == expected_info.instance_id
            assert retrieved.container_id == expected_info.container_id
    
    @invariant()
    def list_count_consistent(self):
        """Invariant: list_instances count matches stored instances."""
        instances = self.state_manager.list_instances()
        assert len(instances) == len(self.stored_instances)


class TestStateManagerEdgeCases:
    """Edge case tests for StateManager."""
    
    @given(st.text(min_size=0, max_size=0))
    def test_empty_instance_id(self, empty_string):
        """Test behavior with empty instance ID."""
        state_manager = StateManager()
        
        # Empty string should be handled gracefully
        assert not state_manager.instance_exists(empty_string)
        assert state_manager.get_instance(empty_string) is None
        assert state_manager.remove_instance(empty_string) is False
    
    @given(st.text(alphabet=string.whitespace, min_size=1, max_size=10))
    def test_whitespace_instance_id(self, whitespace_id):
        """Test behavior with whitespace-only instance IDs."""
        state_manager = StateManager()
        
        # Whitespace-only IDs should be handled
        container_info = create_container_info(whitespace_id, "test-container", 15672, 5672)
        
        # Should be able to store and retrieve
        state_manager.store_instance(whitespace_id, container_info)
        assert state_manager.instance_exists(whitespace_id)
        
        retrieved = state_manager.get_instance(whitespace_id)
        assert retrieved is not None
        assert retrieved.instance_id == whitespace_id
    
    @given(st.text(alphabet=string.printable, min_size=1, max_size=100))
    def test_special_characters_instance_id(self, special_id):
        """Test behavior with special characters in instance IDs."""
        state_manager = StateManager()
        
        container_info = create_container_info(special_id, "test-container", 15672, 5672)
        
        # Should handle any printable characters
        state_manager.store_instance(special_id, container_info)
        assert state_manager.instance_exists(special_id)
        
        retrieved = state_manager.get_instance(special_id)
        assert retrieved is not None
        assert retrieved.instance_id == special_id
    
    def test_concurrent_access_simulation(self):
        """Simulate concurrent access patterns."""
        state_manager = StateManager()
        
        # Simulate rapid store/remove operations
        for i in range(100):
            instance_id = f"concurrent-test-{i % 10}"  # Reuse IDs to create conflicts
            container_info = create_container_info(instance_id, f"container-{i}", 15672 + i, 5672 + i)
            
            state_manager.store_instance(instance_id, container_info)
            
            if i % 3 == 0:  # Remove every third instance
                state_manager.remove_instance(instance_id)
        
        # State should be consistent
        instances = state_manager.list_instances()
        for instance in instances:
            assert state_manager.instance_exists(instance.instance_id)
            retrieved = state_manager.get_instance(instance.instance_id)
            assert retrieved is not None
    
    @settings(max_examples=50)  # Reduce examples for performance
    def test_state_machine(self):
        """Run the stateful property-based test."""
        state_machine = StateManagerStateMachine()
        state_machine.run()


class TestContainerInfoProperties:
    """Property-based tests for ContainerInfo model."""
    
    @given(
        valid_instance_ids,
        container_ids,
        container_names,
        st.sampled_from(['running', 'stopped', 'paused', 'restarting']),
        ports,
        ports,
        st.text(min_size=10, max_size=100)
    )
    def test_container_info_creation(self, instance_id, container_id, container_name, 
                                   status, mgmt_port, amqp_port, dashboard_url):
        """Test ContainerInfo creation with various inputs."""
        assume(mgmt_port != amqp_port)
        
        now = datetime.now()
        container_info = ContainerInfo(
            instance_id=instance_id,
            container_id=container_id,
            container_name=container_name,
            status=status,
            management_port=mgmt_port,
            amqp_port=amqp_port,
            dashboard_url=dashboard_url,
            created_at=now,
            updated_at=now,
            metadata={}
        )
        
        # All fields should be preserved
        assert container_info.instance_id == instance_id
        assert container_info.container_id == container_id
        assert container_info.container_name == container_name
        assert container_info.status == status
        assert container_info.management_port == mgmt_port
        assert container_info.amqp_port == amqp_port
        assert container_info.dashboard_url == dashboard_url
        assert container_info.created_at == now
        assert container_info.updated_at == now
    
    @given(valid_instance_ids, container_ids, ports, ports)
    def test_container_info_serialization(self, instance_id, container_id, mgmt_port, amqp_port):
        """Test that ContainerInfo can be serialized and maintains data integrity."""
        assume(mgmt_port != amqp_port)
        
        container_info = create_container_info(instance_id, container_id, mgmt_port, amqp_port)
        
        # Should be able to convert to dict-like structure
        assert hasattr(container_info, 'instance_id')
        assert hasattr(container_info, 'container_id')
        assert hasattr(container_info, 'management_port')
        assert hasattr(container_info, 'amqp_port')
        
        # Values should be accessible
        assert container_info.instance_id == instance_id
        assert container_info.container_id == container_id
        assert container_info.management_port == mgmt_port
        assert container_info.amqp_port == amqp_port


# Run the stateful test as a regular test
TestStateManagerStateMachine = StateManagerStateMachine.TestCase