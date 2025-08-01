"""Docker Manager implementation for RabbitMQ container operations."""

import docker
from typing import Optional, Dict, Any, List
from datetime import datetime
import logging

from app.models import (
    ContainerInfo,
    DockerManagerInterface,
    ContainerOperationError,
    OSBError
)
from app.config import Config
from app.utils import (
    handle_docker_exceptions,
    log_docker_operation,
    log_performance_metrics
)


logger = logging.getLogger(__name__)


class DockerManager(DockerManagerInterface):
    """Docker manager for RabbitMQ container operations using Docker SDK."""
    
    def __init__(self, docker_client: Optional[docker.DockerClient] = None):
        """
        Initialize the Docker manager.
        
        Args:
            docker_client: Optional Docker client instance. If None, creates a new client.
        """
        try:
            self._client = docker_client or docker.from_env()
            # Test connection
            self._client.ping()
        except Exception as e:
            raise OSBError(
                message=f"Failed to connect to Docker daemon: {str(e)}",
                error_code="DockerConnectionFailed",
                http_status=503
            )
    
    @handle_docker_exceptions("create", "")
    @log_docker_operation("create", "")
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
        if not instance_id:
            raise ContainerOperationError("create", "", "Instance ID cannot be empty")
        
        container_name = Config.get_container_name(instance_id)
        start_time = datetime.now()
        
        try:
            # Check if container with this name already exists
            existing_containers = self._client.containers.list(
                all=True,
                filters={'name': container_name}
            )
            
            if existing_containers:
                raise ContainerOperationError(
                    "create",
                    container_name,
                    f"Container with name '{container_name}' already exists"
                )
            
            # Prepare container configuration
            environment = {
                'RABBITMQ_DEFAULT_USER': Config.RABBITMQ_DEFAULT_USER,
                'RABBITMQ_DEFAULT_PASS': Config.RABBITMQ_DEFAULT_PASS
            }
            
            ports = {
                '15672/tcp': management_port,  # Management interface
                '5672/tcp': amqp_port          # AMQP protocol
            }
            
            # Create and start the container
            logger.info(f"Creating RabbitMQ container '{container_name}' for instance '{instance_id}'")
            
            container = self._client.containers.run(
                image=Config.RABBITMQ_IMAGE,
                name=container_name,
                environment=environment,
                ports=ports,
                detach=True,
                remove=False,
                restart_policy={'Name': 'unless-stopped'}
            )
            
            # Wait a moment for container to initialize
            container.reload()
            
            now = datetime.now()
            dashboard_url = Config.get_dashboard_url(management_port)
            
            container_info = ContainerInfo(
                instance_id=instance_id,
                container_id=container.id,
                container_name=container_name,
                status=container.status,
                management_port=management_port,
                amqp_port=amqp_port,
                dashboard_url=dashboard_url,
                created_at=now,
                updated_at=now,
                metadata={
                    'image': Config.RABBITMQ_IMAGE,
                    'environment': environment,
                    'ports': ports
                }
            )
            
            # Log performance metrics
            duration = (datetime.now() - start_time).total_seconds()
            log_performance_metrics(
                operation="create_container",
                duration=duration,
                success=True,
                instance_id=instance_id,
                container_name=container_name,
                management_port=management_port,
                amqp_port=amqp_port
            )
            
            logger.info(f"Successfully created RabbitMQ container '{container_name}' with ID '{container.id}'")
            return container_info
            
        except Exception as e:
            # Log performance metrics for failed operation
            duration = (datetime.now() - start_time).total_seconds()
            log_performance_metrics(
                operation="create_container",
                duration=duration,
                success=False,
                instance_id=instance_id,
                container_name=container_name,
                error_type=type(e).__name__,
                error_message=str(e)
            )
            raise
    
    @log_docker_operation("remove", "")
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
        if not container_id:
            return False
        
        try:
            container = self._client.containers.get(container_id)
            container_name = container.name
            
            logger.info(f"Removing container '{container_name}' with ID '{container_id}'")
            
            # Stop the container if it's running
            if container.status == 'running':
                container.stop(timeout=10)
            
            # Remove the container
            container.remove(force=True)
            
            logger.info(f"Successfully removed container '{container_name}'")
            return True
            
        except docker.errors.NotFound:
            logger.warning(f"Container with ID '{container_id}' not found")
            return False
        except docker.errors.APIError as e:
            raise ContainerOperationError(
                "remove",
                container_id,
                f"Docker API error: {str(e)}"
            )
        except Exception as e:
            raise ContainerOperationError(
                "remove",
                container_id,
                f"Unexpected error during container removal: {str(e)}"
            )
    
    def get_container_info(self, container_id: str) -> Optional[ContainerInfo]:
        """
        Get container information by ID.
        
        Args:
            container_id: Docker container ID
            
        Returns:
            ContainerInfo if found, None otherwise
        """
        if not container_id:
            return None
        
        try:
            container = self._client.containers.get(container_id)
            
            # Extract port mappings
            port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
            management_port = None
            amqp_port = None
            
            # Parse port mappings
            if '15672/tcp' in port_bindings and port_bindings['15672/tcp']:
                management_port = int(port_bindings['15672/tcp'][0]['HostPort'])
            if '5672/tcp' in port_bindings and port_bindings['5672/tcp']:
                amqp_port = int(port_bindings['5672/tcp'][0]['HostPort'])
            
            # Extract instance ID from container name
            container_name = container.name
            instance_id = container_name.replace(f"{Config.CONTAINER_NAME_PREFIX}-", "")
            
            # Get container timestamps
            created_str = container.attrs.get('Created', '')
            created_at = datetime.now()
            if created_str:
                try:
                    # Handle Docker's timestamp format (remove nanoseconds and replace Z with +00:00)
                    if '.' in created_str:
                        # Remove nanoseconds (keep only microseconds)
                        timestamp_parts = created_str.split('.')
                        microseconds = timestamp_parts[1][:6]  # Keep only first 6 digits (microseconds)
                        created_str = f"{timestamp_parts[0]}.{microseconds}Z"
                    created_at = datetime.fromisoformat(created_str.replace('Z', '+00:00'))
                except (ValueError, IndexError) as e:
                    logger.warning(f"Failed to parse container creation timestamp '{created_str}': {e}")
                    created_at = datetime.now()
            
            dashboard_url = Config.get_dashboard_url(management_port) if management_port else ""
            
            container_info = ContainerInfo(
                instance_id=instance_id,
                container_id=container.id,
                container_name=container_name,
                status=container.status,
                management_port=management_port or 0,
                amqp_port=amqp_port or 0,
                dashboard_url=dashboard_url,
                created_at=created_at,
                updated_at=datetime.now(),
                metadata={
                    'image': container.image.tags[0] if container.image.tags else 'unknown',
                    'state': container.attrs.get('State', {}),
                    'ports': port_bindings
                }
            )
            
            return container_info
            
        except docker.errors.NotFound:
            return None
        except Exception as e:
            logger.error(f"Error getting container info for '{container_id}': {str(e)}")
            return None
    
    def is_container_running(self, container_id: str) -> bool:
        """
        Check if a container is running.
        
        Args:
            container_id: Docker container ID
            
        Returns:
            True if container is running, False otherwise
        """
        if not container_id:
            return False
        
        try:
            container = self._client.containers.get(container_id)
            return container.status == 'running'
        except docker.errors.NotFound:
            return False
        except Exception as e:
            logger.error(f"Error checking container status for '{container_id}': {str(e)}")
            return False
    
    def cleanup_containers(self, name_prefix: str) -> int:
        """
        Clean up containers with a specific name prefix.
        
        Args:
            name_prefix: Container name prefix to match
            
        Returns:
            Number of containers cleaned up
        """
        if not name_prefix:
            return 0
        
        cleaned_count = 0
        
        try:
            # Get all containers (including stopped ones) with the name prefix
            containers = self._client.containers.list(
                all=True,
                filters={'name': name_prefix}
            )
            
            logger.info(f"Found {len(containers)} containers with prefix '{name_prefix}' to clean up")
            
            for container in containers:
                try:
                    container_name = container.name
                    logger.info(f"Cleaning up container '{container_name}'")
                    
                    # Stop if running
                    if container.status == 'running':
                        container.stop(timeout=10)
                    
                    # Remove the container
                    container.remove(force=True)
                    cleaned_count += 1
                    
                    logger.info(f"Successfully cleaned up container '{container_name}'")
                    
                except Exception as e:
                    logger.error(f"Failed to clean up container '{container.name}': {str(e)}")
                    continue
            
            logger.info(f"Cleaned up {cleaned_count} containers")
            return cleaned_count
            
        except Exception as e:
            logger.error(f"Error during container cleanup: {str(e)}")
            return cleaned_count
    
    def get_container_logs(self, container_id: str, tail: int = 100) -> str:
        """
        Get container logs.
        
        Args:
            container_id: Docker container ID
            tail: Number of lines to retrieve from the end
            
        Returns:
            Container logs as string
        """
        if not container_id:
            return ""
        
        try:
            container = self._client.containers.get(container_id)
            logs = container.logs(tail=tail, timestamps=True)
            return logs.decode('utf-8') if isinstance(logs, bytes) else str(logs)
        except docker.errors.NotFound:
            return f"Container '{container_id}' not found"
        except Exception as e:
            return f"Error retrieving logs: {str(e)}"
    
    def list_rabbitmq_containers(self) -> List[ContainerInfo]:
        """
        List all RabbitMQ containers managed by this service.
        
        Returns:
            List of ContainerInfo objects for RabbitMQ containers
        """
        containers_info = []
        
        try:
            containers = self._client.containers.list(
                all=True,
                filters={'name': Config.CONTAINER_NAME_PREFIX}
            )
            
            for container in containers:
                container_info = self.get_container_info(container.id)
                if container_info:
                    containers_info.append(container_info)
            
        except Exception as e:
            logger.error(f"Error listing RabbitMQ containers: {str(e)}")
        
        return containers_info
    
    def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on Docker daemon.
        
        Returns:
            Dictionary with health check results
        """
        try:
            info = self._client.info()
            version = self._client.version()
            
            return {
                'status': 'healthy',
                'docker_version': version.get('Version', 'unknown'),
                'api_version': version.get('ApiVersion', 'unknown'),
                'containers_running': info.get('ContainersRunning', 0),
                'containers_total': info.get('Containers', 0),
                'images_count': info.get('Images', 0)
            }
        except Exception as e:
            return {
                'status': 'unhealthy',
                'error': str(e)
            }