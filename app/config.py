"""Configuration management for the OSB API application."""

import os
from typing import Optional


class Config:
    """Configuration class with environment variable support."""
    
    # RabbitMQ Configuration
    RABBITMQ_IMAGE: str = os.getenv('RABBITMQ_IMAGE', 'rabbitmq:3-management')
    RABBITMQ_DEFAULT_USER: str = os.getenv('RABBITMQ_DEFAULT_USER', 'guest')
    RABBITMQ_DEFAULT_PASS: str = os.getenv('RABBITMQ_DEFAULT_PASS', 'guest')
    
    # Port Configuration
    MANAGEMENT_PORT: int = int(os.getenv('MANAGEMENT_PORT', '15672'))
    AMQP_PORT: int = int(os.getenv('AMQP_PORT', '5672'))
    
    # Container Configuration
    CONTAINER_NAME_PREFIX: str = os.getenv('CONTAINER_NAME_PREFIX', 'osb-rabbitmq')
    
    # Flask Configuration
    FLASK_HOST: str = os.getenv('FLASK_HOST', '0.0.0.0')
    FLASK_PORT: int = int(os.getenv('FLASK_PORT', '5000'))
    FLASK_DEBUG: bool = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    
    # OSB API Configuration
    OSB_API_VERSION: str = '2.16'
    SERVICE_ID: str = 'rabbitmq-service'
    PLAN_ID: str = 'small-plan'
    
    @classmethod
    def get_container_name(cls, instance_id: str) -> str:
        """Generate container name for a given instance ID."""
        return f"{cls.CONTAINER_NAME_PREFIX}-{instance_id}"
    
    @classmethod
    def get_dashboard_url(cls, port: Optional[int] = None) -> str:
        """Generate dashboard URL for RabbitMQ management interface."""
        management_port = port or cls.MANAGEMENT_PORT
        return f"http://localhost:{management_port}"
    
    @classmethod
    def validate_config(cls) -> bool:
        """Validate configuration values."""
        try:
            # Validate port ranges
            if not (1 <= cls.MANAGEMENT_PORT <= 65535):
                raise ValueError(f"Invalid MANAGEMENT_PORT: {cls.MANAGEMENT_PORT}")
            if not (1 <= cls.AMQP_PORT <= 65535):
                raise ValueError(f"Invalid AMQP_PORT: {cls.AMQP_PORT}")
            if not (1 <= cls.FLASK_PORT <= 65535):
                raise ValueError(f"Invalid FLASK_PORT: {cls.FLASK_PORT}")
            
            # Validate required string values
            if not cls.RABBITMQ_IMAGE:
                raise ValueError("RABBITMQ_IMAGE cannot be empty")
            if not cls.CONTAINER_NAME_PREFIX:
                raise ValueError("CONTAINER_NAME_PREFIX cannot be empty")
            
            return True
        except ValueError as e:
            print(f"Configuration validation error: {e}")
            return False