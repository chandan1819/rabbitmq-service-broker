"""Test fixtures for OSB API request/response validation."""

from typing import Dict, Any
from app.config import Config


class OSBFixtures:
    """Collection of OSB API test fixtures and validation data."""
    
    @staticmethod
    def get_valid_catalog_response() -> Dict[str, Any]:
        """Get expected valid catalog response structure."""
        return {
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
                    "tags": ["rabbitmq", "messaging", "broker"],
                    "metadata": {
                        "displayName": "RabbitMQ",
                        "imageUrl": "https://www.rabbitmq.com/img/logo-rabbitmq.svg",
                        "longDescription": "RabbitMQ is a reliable and mature messaging and streaming broker",
                        "providerDisplayName": "OSB RabbitMQ Provider",
                        "documentationUrl": "https://www.rabbitmq.com/documentation.html",
                        "supportUrl": "https://www.rabbitmq.com/contact.html"
                    },
                    "plans": [
                        {
                            "id": Config.PLAN_ID,
                            "name": "small",
                            "description": "Single RabbitMQ instance with basic configuration",
                            "free": True,
                            "bindable": False,
                            "plan_updateable": False,
                            "metadata": {
                                "displayName": "Small Plan",
                                "bullets": [
                                    "Single RabbitMQ instance",
                                    "Management interface included",
                                    "Suitable for development and testing"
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
                                                    "default": 15672,
                                                    "description": "Port for RabbitMQ management interface"
                                                },
                                                "amqp_port": {
                                                    "type": "integer",
                                                    "minimum": 1024,
                                                    "maximum": 65535,
                                                    "default": 5672,
                                                    "description": "Port for AMQP connections"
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
    
    @staticmethod
    def get_valid_provision_request() -> Dict[str, Any]:
        """Get valid provision request payload."""
        return {
            "service_id": Config.SERVICE_ID,
            "plan_id": Config.PLAN_ID,
            "context": {
                "platform": "kubernetes",
                "namespace": "default"
            },
            "organization_guid": "org-123-456",
            "space_guid": "space-789-012",
            "parameters": {
                "management_port": 15672,
                "amqp_port": 5672
            }
        }
    
    @staticmethod
    def get_valid_provision_response() -> Dict[str, Any]:
        """Get expected valid provision response structure."""
        return {
            "dashboard_url": "http://localhost:15672",
            "operation": "provision-test-instance",
            "metadata": {
                "instance_id": "test-instance",
                "container_id": "abc123def456",
                "container_name": "osb-rabbitmq-test-instance",
                "management_port": 15672,
                "amqp_port": 5672,
                "credentials": {
                    "username": Config.RABBITMQ_DEFAULT_USER,
                    "password": Config.RABBITMQ_DEFAULT_PASS,
                    "management_url": "http://localhost:15672",
                    "amqp_url": "amqp://guest:guest@localhost:5672/"
                }
            }
        }
    
    @staticmethod
    def get_valid_deprovision_response() -> Dict[str, Any]:
        """Get expected valid deprovision response structure."""
        return {
            "operation": "deprovision-test-instance",
            "metadata": {
                "instance_id": "test-instance",
                "removed_at": "2025-01-08T10:30:00Z"
            }
        }
    
    @staticmethod
    def get_invalid_provision_requests() -> Dict[str, Dict[str, Any]]:
        """Get collection of invalid provision requests for testing."""
        return {
            "missing_service_id": {
                "plan_id": Config.PLAN_ID,
                "organization_guid": "org-123",
                "space_guid": "space-456"
            },
            "missing_plan_id": {
                "service_id": Config.SERVICE_ID,
                "organization_guid": "org-123",
                "space_guid": "space-456"
            },
            "invalid_service_id": {
                "service_id": "invalid-service-id",
                "plan_id": Config.PLAN_ID,
                "organization_guid": "org-123",
                "space_guid": "space-456"
            },
            "invalid_plan_id": {
                "service_id": Config.SERVICE_ID,
                "plan_id": "invalid-plan-id",
                "organization_guid": "org-123",
                "space_guid": "space-456"
            },
            "invalid_port_range": {
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID,
                "parameters": {
                    "management_port": 70000,  # Invalid port
                    "amqp_port": 5672
                }
            },
            "same_ports": {
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID,
                "parameters": {
                    "management_port": 5672,
                    "amqp_port": 5672  # Same as management port
                }
            },
            "negative_port": {
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID,
                "parameters": {
                    "management_port": -1,
                    "amqp_port": 5672
                }
            }
        }
    
    @staticmethod
    def get_osb_error_responses() -> Dict[str, Dict[str, Any]]:
        """Get expected OSB error response structures."""
        return {
            "validation_failed": {
                "error": "ValidationFailed",
                "description": "Request validation failed"
            },
            "instance_already_exists": {
                "error": "InstanceAlreadyExists",
                "description": "Service instance already exists"
            },
            "instance_not_found": {
                "error": "InstanceNotFound",
                "description": "Service instance not found"
            },
            "container_operation_error": {
                "error": "ContainerOperationError",
                "description": "Docker container operation failed"
            },
            "internal_server_error": {
                "error": "InternalServerError",
                "description": "An internal server error occurred"
            }
        }
    
    @staticmethod
    def get_osb_headers() -> Dict[str, str]:
        """Get standard OSB API headers."""
        return {
            'Content-Type': 'application/json',
            'X-Broker-API-Version': Config.OSB_API_VERSION,
            'Accept': 'application/json'
        }
    
    @staticmethod
    def get_test_instance_configs() -> Dict[str, Dict[str, Any]]:
        """Get test instance configurations for different scenarios."""
        return {
            "basic": {
                "instance_id": "test-basic-instance",
                "management_port": 15680,
                "amqp_port": 5680
            },
            "custom_ports": {
                "instance_id": "test-custom-ports",
                "management_port": 15681,
                "amqp_port": 5681
            },
            "high_ports": {
                "instance_id": "test-high-ports",
                "management_port": 25672,
                "amqp_port": 15672
            }
        }
    
    @staticmethod
    def validate_catalog_response(response_data: Dict[str, Any]) -> bool:
        """Validate catalog response against OSB specification."""
        required_fields = ['services']
        if not all(field in response_data for field in required_fields):
            return False
        
        services = response_data['services']
        if not isinstance(services, list) or len(services) == 0:
            return False
        
        for service in services:
            service_required = ['id', 'name', 'description', 'bindable', 'plans']
            if not all(field in service for field in service_required):
                return False
            
            plans = service['plans']
            if not isinstance(plans, list) or len(plans) == 0:
                return False
            
            for plan in plans:
                plan_required = ['id', 'name', 'description']
                if not all(field in plan for field in plan_required):
                    return False
        
        return True
    
    @staticmethod
    def validate_provision_response(response_data: Dict[str, Any]) -> bool:
        """Validate provision response against OSB specification."""
        # dashboard_url is optional but commonly expected
        if 'dashboard_url' in response_data:
            if not isinstance(response_data['dashboard_url'], str):
                return False
        
        # operation field is optional
        if 'operation' in response_data:
            if not isinstance(response_data['operation'], str):
                return False
        
        return True
    
    @staticmethod
    def validate_error_response(response_data: Dict[str, Any]) -> bool:
        """Validate error response against OSB specification."""
        required_fields = ['error', 'description']
        if not all(field in response_data for field in required_fields):
            return False
        
        if not isinstance(response_data['error'], str):
            return False
        
        if not isinstance(response_data['description'], str):
            return False
        
        return True