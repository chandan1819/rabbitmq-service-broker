"""State Manager implementation with in-memory storage for service instances."""

from typing import Dict, List, Optional
import threading
from datetime import datetime

from app.models import (
    ContainerInfo,
    StateManagerInterface,
    OSBError,
    InstanceNotFoundError
)
from app.utils import log_state_operation, log_performance_metrics


class StateManager(StateManagerInterface):
    """In-memory state manager for tracking service instance information."""
    
    def __init__(self):
        """Initialize the state manager with empty storage."""
        self._instances: Dict[str, ContainerInfo] = {}
        self._lock = threading.RLock()  # Reentrant lock for thread safety
    
    @log_state_operation("store")
    def store_instance(self, instance_id: str, container_info: ContainerInfo) -> None:
        """
        Store instance state information.
        
        Args:
            instance_id: Unique identifier for the service instance
            container_info: Container information to store
            
        Raises:
            OSBError: If storage operation fails
        """
        if not instance_id:
            raise OSBError(
                message="Instance ID cannot be empty",
                error_code="InvalidInstanceId",
                http_status=400
            )
        
        if not isinstance(container_info, ContainerInfo):
            raise OSBError(
                message="Container info must be a ContainerInfo instance",
                error_code="InvalidContainerInfo",
                http_status=400
            )
        
        # Ensure the container_info instance_id matches the provided instance_id
        if container_info.instance_id != instance_id:
            raise OSBError(
                message=f"Container info instance_id '{container_info.instance_id}' does not match provided instance_id '{instance_id}'",
                error_code="InstanceIdMismatch",
                http_status=400
            )
        
        with self._lock:
            try:
                # Update the timestamp when storing
                container_info.updated_at = datetime.now()
                self._instances[instance_id] = container_info
            except Exception as e:
                raise OSBError(
                    message=f"Failed to store instance '{instance_id}': {str(e)}",
                    error_code="StorageError",
                    http_status=500
                )
    
    @log_state_operation("get")
    def get_instance(self, instance_id: str) -> Optional[ContainerInfo]:
        """
        Retrieve instance state information.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            ContainerInfo if found, None otherwise
        """
        if not instance_id:
            return None
        
        with self._lock:
            return self._instances.get(instance_id)
    
    @log_state_operation("remove")
    def remove_instance(self, instance_id: str) -> bool:
        """
        Remove instance state information.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            True if instance was removed, False if not found
        """
        if not instance_id:
            return False
        
        with self._lock:
            if instance_id in self._instances:
                del self._instances[instance_id]
                return True
            return False
    
    def instance_exists(self, instance_id: str) -> bool:
        """
        Check if an instance exists in storage.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            True if instance exists, False otherwise
        """
        if not instance_id:
            return False
        
        with self._lock:
            return instance_id in self._instances
    
    def list_instances(self) -> List[str]:
        """
        List all stored instance IDs.
        
        Returns:
            List of instance IDs
        """
        with self._lock:
            return list(self._instances.keys())
    
    def get_instance_count(self) -> int:
        """
        Get the total number of stored instances.
        
        Returns:
            Number of instances
        """
        with self._lock:
            return len(self._instances)
    
    def clear_all_instances(self) -> int:
        """
        Clear all stored instances (useful for testing and cleanup).
        
        Returns:
            Number of instances that were cleared
        """
        with self._lock:
            count = len(self._instances)
            self._instances.clear()
            return count
    
    def get_instances_by_status(self, status: str) -> List[ContainerInfo]:
        """
        Get all instances with a specific status.
        
        Args:
            status: Container status to filter by
            
        Returns:
            List of ContainerInfo objects with matching status
        """
        if not status:
            return []
        
        with self._lock:
            return [
                container_info for container_info in self._instances.values()
                if container_info.status.lower() == status.lower()
            ]
    
    def get_running_instances(self) -> List[ContainerInfo]:
        """
        Get all running instances.
        
        Returns:
            List of ContainerInfo objects for running containers
        """
        with self._lock:
            return [
                container_info for container_info in self._instances.values()
                if container_info.is_running()
            ]
    
    def update_instance_status(self, instance_id: str, new_status: str) -> bool:
        """
        Update the status of an existing instance.
        
        Args:
            instance_id: Unique identifier for the service instance
            new_status: New status to set
            
        Returns:
            True if instance was updated, False if not found
        """
        if not instance_id or not new_status:
            return False
        
        with self._lock:
            if instance_id in self._instances:
                self._instances[instance_id].update_status(new_status)
                return True
            return False
    
    def get_instance_or_raise(self, instance_id: str) -> ContainerInfo:
        """
        Get instance or raise InstanceNotFoundError if not found.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            ContainerInfo for the instance
            
        Raises:
            InstanceNotFoundError: If instance is not found
        """
        container_info = self.get_instance(instance_id)
        if container_info is None:
            raise InstanceNotFoundError(instance_id)
        return container_info
    
    def get_storage_info(self) -> Dict[str, int]:
        """
        Get information about the current storage state.
        
        Returns:
            Dictionary with storage statistics
        """
        with self._lock:
            running_count = len(self.get_running_instances())
            return {
                'total_instances': len(self._instances),
                'running_instances': running_count,
                'stopped_instances': len(self._instances) - running_count
            }