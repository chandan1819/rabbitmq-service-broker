"""Interface definitions and type hints for manager classes."""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, Protocol
from .container import ContainerInfo
from .exceptions import OSBError


class StateManagerInterface(ABC):
    """Abstract interface for state management operations."""
    
    @abstractmethod
    def store_instance(self, instance_id: str, container_info: ContainerInfo) -> None:
        """
        Store instance state information.
        
        Args:
            instance_id: Unique identifier for the service instance
            container_info: Container information to store
            
        Raises:
            OSBError: If storage operation fails
        """
        pass
    
    @abstractmethod
    def get_instance(self, instance_id: str) -> Optional[ContainerInfo]:
        """
        Retrieve instance state information.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            ContainerInfo if found, None otherwise
        """
        pass
    
    @abstractmethod
    def remove_instance(self, instance_id: str) -> bool:
        """
        Remove instance state information.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            True if instance was removed, False if not found
        """
        pass
    
    @abstractmethod
    def instance_exists(self, instance_id: str) -> bool:
        """
        Check if an instance exists in storage.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            True if instance exists, False otherwise
        """
        pass
    
    @abstractmethod
    def list_instances(self) -> List[str]:
        """
        List all stored instance IDs.
        
        Returns:
            List of instance IDs
        """
        pass
    
    @abstractmethod
    def get_instance_count(self) -> int:
        """
        Get the total number of stored instances.
        
        Returns:
            Number of instances
        """
        pass


class DockerManagerInterface(ABC):
    """Abstract interface for Docker container operations."""
    
    @abstractmethod
    def create_rabbitmq_container(
        self,
        instance_id: str,
        management_port: int,
        amqp_port: int
    ) -> ContainerInfo:
        """
        Create a new RabbitMQ container.
        
        Args:
            instance_id: Unique identifier for the service instance
            management_port: Port for RabbitMQ management interface
            amqp_port: Port for AMQP protocol
            
        Returns:
            ContainerInfo with container details
            
        Raises:
            ContainerOperationError: If container creation fails
        """
        pass
    
    @abstractmethod
    def remove_container(self, container_id: str) -> bool:
        """
        Remove a container by ID.
        
        Args:
            container_id: Docker container ID
            
        Returns:
            True if container was removed, False if not found
            
        Raises:
            ContainerOperationError: If container removal fails
        """
        pass
    
    @abstractmethod
    def get_container_info(self, container_id: str) -> Optional[ContainerInfo]:
        """
        Get container information by ID.
        
        Args:
            container_id: Docker container ID
            
        Returns:
            ContainerInfo if found, None otherwise
        """
        pass
    
    @abstractmethod
    def is_container_running(self, container_id: str) -> bool:
        """
        Check if a container is running.
        
        Args:
            container_id: Docker container ID
            
        Returns:
            True if container is running, False otherwise
        """
        pass
    
    @abstractmethod
    def cleanup_containers(self, name_prefix: str) -> int:
        """
        Clean up containers with a specific name prefix.
        
        Args:
            name_prefix: Container name prefix to match
            
        Returns:
            Number of containers cleaned up
        """
        pass


class OSBHandlerInterface(ABC):
    """Abstract interface for OSB business logic operations."""
    
    @abstractmethod
    def get_catalog(self) -> Dict[str, Any]:
        """
        Get the OSB service catalog.
        
        Returns:
            OSB-compliant catalog dictionary
        """
        pass
    
    @abstractmethod
    def provision_instance(
        self,
        instance_id: str,
        service_id: str,
        plan_id: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Provision a new service instance.
        
        Args:
            instance_id: Unique identifier for the service instance
            service_id: Service ID from catalog
            plan_id: Plan ID from catalog
            parameters: Optional provisioning parameters
            
        Returns:
            OSB-compliant provisioning response
            
        Raises:
            OSBError: If provisioning fails
        """
        pass
    
    @abstractmethod
    def deprovision_instance(self, instance_id: str) -> Dict[str, Any]:
        """
        Deprovision an existing service instance.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            OSB-compliant deprovisioning response
            
        Raises:
            OSBError: If deprovisioning fails
        """
        pass
    
    @abstractmethod
    def validate_provision_request(
        self,
        service_id: str,
        plan_id: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Validate a provision request.
        
        Args:
            service_id: Service ID from request
            plan_id: Plan ID from request
            parameters: Optional parameters from request
            
        Raises:
            ValidationError: If validation fails
        """
        pass


# Type aliases for better code readability
InstanceID = str
ContainerID = str
ServiceID = str
PlanID = str
OSBResponse = Dict[str, Any]
OSBParameters = Optional[Dict[str, Any]]


# Protocol for dependency injection
class ManagerDependencies(Protocol):
    """Protocol defining the dependencies required by managers."""
    
    state_manager: StateManagerInterface
    docker_manager: DockerManagerInterface