"""OSB Handler implementation for coordinating Docker and State managers."""

import logging
from typing import Dict, Any, Optional
from datetime import datetime

from app.models import (
    OSBHandlerInterface,
    StateManagerInterface,
    DockerManagerInterface,
    ContainerInfo,
    OSBError,
    InstanceNotFoundError,
    InstanceAlreadyExistsError,
    ValidationError,
    ContainerOperationError,
    ServiceUnavailableError,
    OSBResponse,
    OSBParameters
)
from app.config import Config
from app.utils import log_api_request, log_performance_metrics


logger = logging.getLogger(__name__)


class OSBHandler(OSBHandlerInterface):
    """OSB Handler for coordinating business logic between Docker and State managers."""
    
    def __init__(
        self,
        state_manager: StateManagerInterface,
        docker_manager: DockerManagerInterface
    ):
        """
        Initialize the OSB handler.
        
        Args:
            state_manager: State manager instance for tracking instances
            docker_manager: Docker manager instance for container operations
        """
        self.state_manager = state_manager
        self.docker_manager = docker_manager
        
        # Validate managers
        if not state_manager:
            raise OSBError(
                message="State manager is required",
                error_code="InvalidConfiguration",
                http_status=500
            )
        if not docker_manager:
            raise OSBError(
                message="Docker manager is required",
                error_code="InvalidConfiguration",
                http_status=500
            )
    
    @log_api_request
    def get_catalog(self) -> Dict[str, Any]:
        """
        Get the OSB service catalog.
        
        Returns:
            OSB-compliant catalog dictionary
        """
        logger.info("Generating OSB service catalog")
        
        catalog = {
            "services": [
                {
                    "id": Config.SERVICE_ID,
                    "name": "RabbitMQ",
                    "description": "RabbitMQ message broker service",
                    "bindable": False,
                    "instances_retrievable": True,
                    "bindings_retrievable": False,
                    "allow_context_updates": False,
                    "plan_updateable": False,
                    "tags": ["rabbitmq", "messaging", "amqp"],
                    "metadata": {
                        "displayName": "RabbitMQ Message Broker",
                        "imageUrl": "https://www.rabbitmq.com/img/logo-rabbitmq.svg",
                        "longDescription": "RabbitMQ is a reliable and mature messaging and streaming broker",
                        "providerDisplayName": "OSB RabbitMQ Service",
                        "documentationUrl": "https://www.rabbitmq.com/documentation.html",
                        "supportUrl": "https://www.rabbitmq.com/contact.html"
                    },
                    "plans": [
                        {
                            "id": Config.PLAN_ID,
                            "name": "small",
                            "description": "Small RabbitMQ instance suitable for development and testing",
                            "free": True,
                            "bindable": False,
                            "plan_updateable": False,
                            "metadata": {
                                "displayName": "Small Plan",
                                "bullets": [
                                    "Single RabbitMQ container",
                                    "Management interface included",
                                    "Suitable for development and testing",
                                    "Default user credentials"
                                ],
                                "costs": [
                                    {
                                        "amount": {"usd": 0.0},
                                        "unit": "MONTHLY"
                                    }
                                ]
                            },
                            "schemas": {
                                "service_instance": {
                                    "create": {
                                        "parameters": {
                                            "$schema": "http://json-schema.org/draft-04/schema#",
                                            "type": "object",
                                            "properties": {
                                                "management_port": {
                                                    "type": "integer",
                                                    "minimum": 1024,
                                                    "maximum": 65535,
                                                    "default": Config.MANAGEMENT_PORT,
                                                    "description": "Port for RabbitMQ management interface"
                                                },
                                                "amqp_port": {
                                                    "type": "integer",
                                                    "minimum": 1024,
                                                    "maximum": 65535,
                                                    "default": Config.AMQP_PORT,
                                                    "description": "Port for AMQP protocol"
                                                }
                                            },
                                            "additionalProperties": False
                                        }
                                    }
                                }
                            }
                        }
                    ]
                }
            ]
        }
        
        logger.info(f"Generated catalog with {len(catalog['services'])} services")
        return catalog
    
    @log_api_request
    def provision_instance(
        self,
        instance_id: str,
        service_id: str,
        plan_id: str,
        parameters: OSBParameters = None
    ) -> OSBResponse:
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
        logger.info(f"Provisioning instance '{instance_id}' with service '{service_id}' and plan '{plan_id}'")
        
        # Validate request
        self.validate_provision_request(service_id, plan_id, parameters)
        
        # Check if instance already exists
        if self.state_manager.instance_exists(instance_id):
            logger.warning(f"Instance '{instance_id}' already exists")
            raise InstanceAlreadyExistsError(instance_id)
        
        try:
            # Extract parameters
            params = parameters or {}
            management_port = params.get('management_port', Config.MANAGEMENT_PORT)
            amqp_port = params.get('amqp_port', Config.AMQP_PORT)
            
            # Validate port parameters
            if not (1024 <= management_port <= 65535):
                raise ValidationError('management_port', f'Port must be between 1024 and 65535, got {management_port}')
            if not (1024 <= amqp_port <= 65535):
                raise ValidationError('amqp_port', f'Port must be between 1024 and 65535, got {amqp_port}')
            if management_port == amqp_port:
                raise ValidationError('ports', 'Management port and AMQP port cannot be the same')
            
            # Create RabbitMQ container
            logger.info(f"Creating RabbitMQ container for instance '{instance_id}'")
            container_info = self.docker_manager.create_rabbitmq_container(
                instance_id=instance_id,
                management_port=management_port,
                amqp_port=amqp_port
            )
            
            # Store instance state
            logger.info(f"Storing instance state for '{instance_id}'")
            self.state_manager.store_instance(instance_id, container_info)
            
            # Prepare OSB response
            response = {
                "dashboard_url": container_info.dashboard_url,
                "operation": f"provision-{instance_id}",
                "metadata": {
                    "instance_id": instance_id,
                    "container_id": container_info.container_id,
                    "container_name": container_info.container_name,
                    "management_port": management_port,
                    "amqp_port": amqp_port,
                    "status": container_info.status,
                    "created_at": container_info.created_at.isoformat(),
                    "credentials": {
                        "username": Config.RABBITMQ_DEFAULT_USER,
                        "password": Config.RABBITMQ_DEFAULT_PASS,
                        "management_url": container_info.dashboard_url,
                        "amqp_url": f"amqp://{Config.RABBITMQ_DEFAULT_USER}:{Config.RABBITMQ_DEFAULT_PASS}@localhost:{amqp_port}/"
                    }
                }
            }
            
            logger.info(f"Successfully provisioned instance '{instance_id}' with container '{container_info.container_id}'")
            return response
            
        except ContainerOperationError as e:
            logger.error(f"Container operation failed during provisioning of '{instance_id}': {e}")
            # Clean up any partial state
            self.state_manager.remove_instance(instance_id)
            raise e
        except ValidationError as e:
            # Re-raise validation errors as-is
            raise e
        except Exception as e:
            logger.error(f"Unexpected error during provisioning of '{instance_id}': {e}")
            # Clean up any partial state
            self.state_manager.remove_instance(instance_id)
            raise OSBError(
                message=f"Failed to provision instance '{instance_id}': {str(e)}",
                error_code="ProvisioningFailed",
                http_status=500
            )
    
    @log_api_request
    def deprovision_instance(self, instance_id: str) -> OSBResponse:
        """
        Deprovision an existing service instance.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            OSB-compliant deprovisioning response
            
        Raises:
            OSBError: If deprovisioning fails
        """
        logger.info(f"Deprovisioning instance '{instance_id}'")
        
        # Get instance information
        container_info = self.state_manager.get_instance(instance_id)
        if not container_info:
            logger.warning(f"Instance '{instance_id}' not found for deprovisioning")
            raise InstanceNotFoundError(instance_id)
        
        try:
            # Remove Docker container
            logger.info(f"Removing container '{container_info.container_id}' for instance '{instance_id}'")
            container_removed = self.docker_manager.remove_container(container_info.container_id)
            
            if not container_removed:
                logger.warning(f"Container '{container_info.container_id}' was not found during removal")
            
            # Remove instance state
            logger.info(f"Removing instance state for '{instance_id}'")
            state_removed = self.state_manager.remove_instance(instance_id)
            
            if not state_removed:
                logger.warning(f"Instance state for '{instance_id}' was not found during removal")
            
            # Prepare OSB response
            response = {
                "operation": f"deprovision-{instance_id}",
                "metadata": {
                    "instance_id": instance_id,
                    "container_id": container_info.container_id,
                    "container_name": container_info.container_name,
                    "deprovisioned_at": datetime.now().isoformat(),
                    "container_removed": container_removed,
                    "state_removed": state_removed
                }
            }
            
            logger.info(f"Successfully deprovisioned instance '{instance_id}'")
            return response
            
        except ContainerOperationError as e:
            logger.error(f"Container operation failed during deprovisioning of '{instance_id}': {e}")
            # Still try to clean up state even if container removal failed
            self.state_manager.remove_instance(instance_id)
            raise e
        except Exception as e:
            logger.error(f"Unexpected error during deprovisioning of '{instance_id}': {e}")
            raise OSBError(
                message=f"Failed to deprovision instance '{instance_id}': {str(e)}",
                error_code="DeprovisioningFailed",
                http_status=500
            )
    
    def validate_provision_request(
        self,
        service_id: str,
        plan_id: str,
        parameters: OSBParameters = None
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
        # Validate service ID
        if not service_id:
            raise ValidationError('service_id', 'Service ID is required')
        if service_id != Config.SERVICE_ID:
            raise ValidationError('service_id', f'Invalid service ID. Expected: {Config.SERVICE_ID}, got: {service_id}')
        
        # Validate plan ID
        if not plan_id:
            raise ValidationError('plan_id', 'Plan ID is required')
        if plan_id != Config.PLAN_ID:
            raise ValidationError('plan_id', f'Invalid plan ID. Expected: {Config.PLAN_ID}, got: {plan_id}')
        
        # Validate parameters if provided
        if parameters:
            if not isinstance(parameters, dict):
                raise ValidationError('parameters', 'Parameters must be a dictionary')
            
            # Validate management_port if provided
            if 'management_port' in parameters:
                management_port = parameters['management_port']
                if not isinstance(management_port, int):
                    raise ValidationError('management_port', 'Management port must be an integer')
                if not (1024 <= management_port <= 65535):
                    raise ValidationError('management_port', 'Management port must be between 1024 and 65535')
            
            # Validate amqp_port if provided
            if 'amqp_port' in parameters:
                amqp_port = parameters['amqp_port']
                if not isinstance(amqp_port, int):
                    raise ValidationError('amqp_port', 'AMQP port must be an integer')
                if not (1024 <= amqp_port <= 65535):
                    raise ValidationError('amqp_port', 'AMQP port must be between 1024 and 65535')
            
            # Check for unknown parameters
            allowed_params = {'management_port', 'amqp_port'}
            unknown_params = set(parameters.keys()) - allowed_params
            if unknown_params:
                raise ValidationError('parameters', f'Unknown parameters: {", ".join(unknown_params)}')
    
    def get_instance_info(self, instance_id: str) -> Dict[str, Any]:
        """
        Get detailed information about a service instance.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            Dictionary with instance information
            
        Raises:
            InstanceNotFoundError: If instance is not found
        """
        logger.info(f"Getting instance info for '{instance_id}'")
        
        container_info = self.state_manager.get_instance_or_raise(instance_id)
        
        # Get current container status from Docker
        is_running = self.docker_manager.is_container_running(container_info.container_id)
        current_status = "running" if is_running else "stopped"
        
        # Update status if it has changed
        if current_status != container_info.status:
            logger.info(f"Updating status for instance '{instance_id}' from '{container_info.status}' to '{current_status}'")
            self.state_manager.update_instance_status(instance_id, current_status)
            container_info.status = current_status
        
        return {
            "instance_id": instance_id,
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "container_id": container_info.container_id,
            "container_name": container_info.container_name,
            "status": container_info.status,
            "dashboard_url": container_info.dashboard_url,
            "management_port": container_info.management_port,
            "amqp_port": container_info.amqp_port,
            "created_at": container_info.created_at.isoformat(),
            "updated_at": container_info.updated_at.isoformat(),
            "is_healthy": container_info.is_healthy(),
            "credentials": {
                "username": Config.RABBITMQ_DEFAULT_USER,
                "password": Config.RABBITMQ_DEFAULT_PASS,
                "management_url": container_info.dashboard_url,
                "amqp_url": f"amqp://{Config.RABBITMQ_DEFAULT_USER}:{Config.RABBITMQ_DEFAULT_PASS}@localhost:{container_info.amqp_port}/"
            },
            "metadata": container_info.metadata or {}
        }
    
    def list_instances(self) -> Dict[str, Any]:
        """
        List all service instances.
        
        Returns:
            Dictionary with instances information
        """
        logger.info("Listing all service instances")
        
        instance_ids = self.state_manager.list_instances()
        instances = []
        
        for instance_id in instance_ids:
            try:
                instance_info = self.get_instance_info(instance_id)
                instances.append(instance_info)
            except Exception as e:
                logger.error(f"Error getting info for instance '{instance_id}': {e}")
                # Include basic info even if detailed info fails
                instances.append({
                    "instance_id": instance_id,
                    "status": "error",
                    "error": str(e)
                })
        
        storage_info = self.state_manager.get_storage_info()
        
        return {
            "instances": instances,
            "total_count": len(instances),
            "storage_info": storage_info
        }
    
    def health_check(self) -> Dict[str, Any]:
        """
        Perform comprehensive health check.
        
        Returns:
            Dictionary with health check results
        """
        logger.info("Performing OSB handler health check")
        
        health_status = {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "components": {}
        }
        
        try:
            # Check Docker manager health
            docker_health = self.docker_manager.health_check()
            health_status["components"]["docker"] = docker_health
            
            # Check state manager health
            storage_info = self.state_manager.get_storage_info()
            health_status["components"]["state_manager"] = {
                "status": "healthy",
                "storage_info": storage_info
            }
            
            # Overall health determination
            if docker_health.get("status") != "healthy":
                health_status["status"] = "unhealthy"
                health_status["message"] = "Docker daemon is unhealthy"
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            health_status["status"] = "unhealthy"
            health_status["error"] = str(e)
        
        return health_status