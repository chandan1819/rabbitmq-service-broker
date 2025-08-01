"""Utilities package for error handling and logging."""

from .error_handling import (
    handle_docker_exceptions,
    create_osb_error_response,
    log_error_with_context,
    validate_osb_request,
    validate_instance_id,
    validate_port_range,
    safe_json_response,
    ErrorContext,
    retry_on_failure
)
from .logging import (
    StructuredFormatter,
    setup_logging,
    log_api_request,
    log_docker_operation,
    log_state_operation,
    RequestLogger,
    get_logger,
    log_performance_metrics,
    log_security_event
)
from .monitoring import (
    MetricsCollector,
    HealthChecker,
    ApplicationMonitor,
    monitor,
    record_operation_metrics,
    record_api_metrics,
    record_docker_metrics,
    set_instance_count,
    set_running_instance_count
)

__all__ = [
    # Error handling
    'handle_docker_exceptions',
    'create_osb_error_response',
    'log_error_with_context',
    'validate_osb_request',
    'validate_instance_id',
    'validate_port_range',
    'safe_json_response',
    'ErrorContext',
    'retry_on_failure',
    
    # Logging
    'StructuredFormatter',
    'setup_logging',
    'log_api_request',
    'log_docker_operation',
    'log_state_operation',
    'RequestLogger',
    'get_logger',
    'log_performance_metrics',
    'log_security_event',
    
    # Monitoring
    'MetricsCollector',
    'HealthChecker',
    'ApplicationMonitor',
    'monitor',
    'record_operation_metrics',
    'record_api_metrics',
    'record_docker_metrics',
    'set_instance_count',
    'set_running_instance_count'
]