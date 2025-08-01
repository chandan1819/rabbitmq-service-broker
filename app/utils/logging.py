"""Logging utilities for structured logging and monitoring."""

import logging
import json
import sys
from typing import Dict, Any, Optional
from datetime import datetime
from functools import wraps

from app.config import Config


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured JSON logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON."""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add exception information if present
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': self.formatException(record.exc_info)
            }
        
        # Add extra fields from the log record
        extra_fields = {}
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                          'filename', 'module', 'lineno', 'funcName', 'created',
                          'msecs', 'relativeCreated', 'thread', 'threadName',
                          'processName', 'process', 'getMessage', 'exc_info',
                          'exc_text', 'stack_info']:
                extra_fields[key] = value
        
        if extra_fields:
            log_entry['extra'] = extra_fields
        
        return json.dumps(log_entry, default=str)


def setup_logging(
    level: str = "INFO",
    structured: bool = False,
    log_file: Optional[str] = None
) -> None:
    """
    Set up application logging configuration.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        structured: Whether to use structured JSON logging
        log_file: Optional log file path
    """
    # Convert string level to logging constant
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    
    # Create formatter
    if structured:
        formatter = StructuredFormatter()
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # File handler if specified
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Set specific logger levels
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('docker').setLevel(logging.WARNING)
    logging.getLogger('werkzeug').setLevel(logging.WARNING)


def log_api_request(func):
    """Decorator to log API requests and responses."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        
        # Log request start
        logger.info(
            "API request started",
            extra={
                'endpoint': func.__name__,
                'function_args': str(args),
                'function_kwargs': {k: v for k, v in kwargs.items() if k != 'password'}
            }
        )
        
        start_time = datetime.now()
        
        try:
            result = func(*args, **kwargs)
            
            # Log successful response
            duration = (datetime.now() - start_time).total_seconds()
            logger.info(
                "API request completed successfully",
                extra={
                    'endpoint': func.__name__,
                    'duration_seconds': duration,
                    'response_type': type(result).__name__
                }
            )
            
            return result
            
        except Exception as e:
            # Log error response
            duration = (datetime.now() - start_time).total_seconds()
            logger.error(
                "API request failed",
                extra={
                    'endpoint': func.__name__,
                    'duration_seconds': duration,
                    'error_type': type(e).__name__,
                    'error_message': str(e)
                },
                exc_info=True
            )
            raise
    
    return wrapper


def log_docker_operation(operation: str, container_name: str = ""):
    """Decorator to log Docker operations."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger = logging.getLogger(func.__module__)
            
            # Log operation start
            logger.info(
                f"Docker {operation} operation started",
                extra={
                    'operation': operation,
                    'container_name': container_name,
                    'function': func.__name__
                }
            )
            
            start_time = datetime.now()
            
            try:
                result = func(*args, **kwargs)
                
                # Log successful operation
                duration = (datetime.now() - start_time).total_seconds()
                logger.info(
                    f"Docker {operation} operation completed successfully",
                    extra={
                        'operation': operation,
                        'container_name': container_name,
                        'duration_seconds': duration,
                        'function': func.__name__
                    }
                )
                
                return result
                
            except Exception as e:
                # Log failed operation
                duration = (datetime.now() - start_time).total_seconds()
                logger.error(
                    f"Docker {operation} operation failed",
                    extra={
                        'operation': operation,
                        'container_name': container_name,
                        'duration_seconds': duration,
                        'error_type': type(e).__name__,
                        'error_message': str(e),
                        'function': func.__name__
                    },
                    exc_info=True
                )
                raise
        
        return wrapper
    return decorator


def log_state_operation(operation: str):
    """Decorator to log state management operations."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger = logging.getLogger(func.__module__)
            
            # Extract instance_id if available
            instance_id = None
            if args and len(args) > 1:
                instance_id = args[1] if isinstance(args[1], str) else None
            
            # Log operation start
            logger.debug(
                f"State {operation} operation started",
                extra={
                    'operation': operation,
                    'instance_id': instance_id,
                    'function': func.__name__
                }
            )
            
            try:
                result = func(*args, **kwargs)
                
                # Log successful operation
                logger.debug(
                    f"State {operation} operation completed successfully",
                    extra={
                        'operation': operation,
                        'instance_id': instance_id,
                        'function': func.__name__,
                        'result_type': type(result).__name__
                    }
                )
                
                return result
                
            except Exception as e:
                # Log failed operation
                logger.error(
                    f"State {operation} operation failed",
                    extra={
                        'operation': operation,
                        'instance_id': instance_id,
                        'error_type': type(e).__name__,
                        'error_message': str(e),
                        'function': func.__name__
                    },
                    exc_info=True
                )
                raise
        
        return wrapper
    return decorator


class RequestLogger:
    """Context manager for logging request processing."""
    
    def __init__(self, request_id: str, operation: str, **context):
        """
        Initialize request logger.
        
        Args:
            request_id: Unique identifier for the request
            operation: Description of the operation
            **context: Additional context information
        """
        self.request_id = request_id
        self.operation = operation
        self.context = context
        self.logger = logging.getLogger(self.__class__.__module__)
        self.start_time = None
    
    def __enter__(self):
        """Enter the context and log request start."""
        self.start_time = datetime.now()
        self.logger.info(
            f"Request {self.request_id} started: {self.operation}",
            extra={
                'request_id': self.request_id,
                'operation': self.operation,
                **self.context
            }
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit the context and log request completion."""
        duration = (datetime.now() - self.start_time).total_seconds()
        
        if exc_type is None:
            self.logger.info(
                f"Request {self.request_id} completed successfully: {self.operation}",
                extra={
                    'request_id': self.request_id,
                    'operation': self.operation,
                    'duration_seconds': duration,
                    **self.context
                }
            )
        else:
            self.logger.error(
                f"Request {self.request_id} failed: {self.operation}",
                extra={
                    'request_id': self.request_id,
                    'operation': self.operation,
                    'duration_seconds': duration,
                    'error_type': exc_type.__name__,
                    'error_message': str(exc_val),
                    **self.context
                },
                exc_info=True
            )
        
        return False  # Don't suppress exceptions


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger with the specified name.
    
    Args:
        name: Logger name
        
    Returns:
        Configured logger instance
    """
    return logging.getLogger(name)


def log_performance_metrics(
    operation: str,
    duration: float,
    success: bool,
    **metrics
) -> None:
    """
    Log performance metrics for monitoring.
    
    Args:
        operation: Name of the operation
        duration: Duration in seconds
        success: Whether the operation was successful
        **metrics: Additional metrics to log
    """
    logger = logging.getLogger('performance')
    
    log_data = {
        'operation': operation,
        'duration_seconds': duration,
        'success': success,
        **metrics
    }
    
    if success:
        logger.info(f"Performance metrics for {operation}", extra=log_data)
    else:
        logger.warning(f"Performance metrics for failed {operation}", extra=log_data)


def log_security_event(
    event_type: str,
    severity: str,
    description: str,
    **context
) -> None:
    """
    Log security-related events.
    
    Args:
        event_type: Type of security event
        severity: Severity level (low, medium, high, critical)
        description: Description of the event
        **context: Additional context information
    """
    logger = logging.getLogger('security')
    
    log_data = {
        'event_type': event_type,
        'severity': severity,
        'description': description,
        **context
    }
    
    if severity in ['high', 'critical']:
        logger.error(f"Security event: {event_type}", extra=log_data)
    elif severity == 'medium':
        logger.warning(f"Security event: {event_type}", extra=log_data)
    else:
        logger.info(f"Security event: {event_type}", extra=log_data)