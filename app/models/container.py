"""Container data models for RabbitMQ instances."""

from dataclasses import dataclass
from typing import Optional, Dict, Any
from datetime import datetime


@dataclass
class ContainerInfo:
    """Data class representing the state of a RabbitMQ container instance."""
    
    instance_id: str
    container_id: str
    container_name: str
    status: str
    management_port: int
    amqp_port: int
    dashboard_url: str
    created_at: datetime
    updated_at: datetime
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Validate container info after initialization."""
        if not self.instance_id:
            raise ValueError("instance_id cannot be empty")
        if not self.container_id:
            raise ValueError("container_id cannot be empty")
        if not self.container_name:
            raise ValueError("container_name cannot be empty")
        if not (1 <= self.management_port <= 65535):
            raise ValueError(f"Invalid management_port: {self.management_port}")
        if not (1 <= self.amqp_port <= 65535):
            raise ValueError(f"Invalid amqp_port: {self.amqp_port}")
    
    def is_running(self) -> bool:
        """Check if the container is in running state."""
        return self.status.lower() == 'running'
    
    def is_healthy(self) -> bool:
        """Check if the container is healthy (running and accessible)."""
        return self.is_running()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert container info to dictionary representation."""
        return {
            'instance_id': self.instance_id,
            'container_id': self.container_id,
            'container_name': self.container_name,
            'status': self.status,
            'management_port': self.management_port,
            'amqp_port': self.amqp_port,
            'dashboard_url': self.dashboard_url,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'metadata': self.metadata or {}
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ContainerInfo':
        """Create ContainerInfo instance from dictionary representation."""
        return cls(
            instance_id=data['instance_id'],
            container_id=data['container_id'],
            container_name=data['container_name'],
            status=data['status'],
            management_port=data['management_port'],
            amqp_port=data['amqp_port'],
            dashboard_url=data['dashboard_url'],
            created_at=datetime.fromisoformat(data['created_at']),
            updated_at=datetime.fromisoformat(data['updated_at']),
            metadata=data.get('metadata')
        )
    
    def update_status(self, new_status: str) -> None:
        """Update container status and timestamp."""
        self.status = new_status
        self.updated_at = datetime.now()