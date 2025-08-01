"""Monitoring utilities for health checks and metrics collection."""

import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque
import threading

from app.utils.logging import get_logger


logger = get_logger(__name__)


class MetricsCollector:
    """Collects and aggregates application metrics."""
    
    def __init__(self, max_history: int = 1000):
        """
        Initialize metrics collector.
        
        Args:
            max_history: Maximum number of metric entries to keep in memory
        """
        self.max_history = max_history
        self._metrics = defaultdict(lambda: deque(maxlen=max_history))
        self._counters = defaultdict(int)
        self._gauges = defaultdict(float)
        self._lock = threading.RLock()
    
    def record_timing(self, metric_name: str, duration: float, **tags) -> None:
        """
        Record a timing metric.
        
        Args:
            metric_name: Name of the metric
            duration: Duration in seconds
            **tags: Additional tags for the metric
        """
        with self._lock:
            entry = {
                'timestamp': datetime.now(),
                'value': duration,
                'tags': tags
            }
            self._metrics[f"{metric_name}.timing"].append(entry)
    
    def increment_counter(self, metric_name: str, value: int = 1, **tags) -> None:
        """
        Increment a counter metric.
        
        Args:
            metric_name: Name of the metric
            value: Value to increment by
            **tags: Additional tags for the metric
        """
        with self._lock:
            key = f"{metric_name}.count"
            if tags:
                key += f".{'.'.join(f'{k}_{v}' for k, v in tags.items())}"
            self._counters[key] += value
    
    def set_gauge(self, metric_name: str, value: float, **tags) -> None:
        """
        Set a gauge metric.
        
        Args:
            metric_name: Name of the metric
            value: Value to set
            **tags: Additional tags for the metric
        """
        with self._lock:
            key = f"{metric_name}.gauge"
            if tags:
                key += f".{'.'.join(f'{k}_{v}' for k, v in tags.items())}"
            self._gauges[key] = value
    
    def get_metrics_summary(self, since: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Get summary of collected metrics.
        
        Args:
            since: Only include metrics since this timestamp
            
        Returns:
            Dictionary with metrics summary
        """
        with self._lock:
            summary = {
                'timestamp': datetime.now().isoformat(),
                'counters': dict(self._counters),
                'gauges': dict(self._gauges),
                'timings': {}
            }
            
            # Process timing metrics
            for metric_name, entries in self._metrics.items():
                if not metric_name.endswith('.timing'):
                    continue
                
                # Filter by timestamp if specified
                filtered_entries = entries
                if since:
                    filtered_entries = [e for e in entries if e['timestamp'] >= since]
                
                if not filtered_entries:
                    continue
                
                values = [e['value'] for e in filtered_entries]
                if values:
                    summary['timings'][metric_name] = {
                        'count': len(values),
                        'min': min(values),
                        'max': max(values),
                        'avg': sum(values) / len(values),
                        'total': sum(values)
                    }
            
            return summary
    
    def clear_metrics(self) -> None:
        """Clear all collected metrics."""
        with self._lock:
            self._metrics.clear()
            self._counters.clear()
            self._gauges.clear()


class HealthChecker:
    """Performs health checks on application components."""
    
    def __init__(self):
        """Initialize health checker."""
        self._checks = {}
        self._lock = threading.RLock()
    
    def register_check(self, name: str, check_func, timeout: float = 5.0) -> None:
        """
        Register a health check function.
        
        Args:
            name: Name of the health check
            check_func: Function that returns health status
            timeout: Timeout for the check in seconds
        """
        with self._lock:
            self._checks[name] = {
                'func': check_func,
                'timeout': timeout
            }
    
    def run_check(self, name: str) -> Dict[str, Any]:
        """
        Run a specific health check.
        
        Args:
            name: Name of the health check to run
            
        Returns:
            Health check result
        """
        if name not in self._checks:
            return {
                'status': 'unknown',
                'error': f'Health check "{name}" not found'
            }
        
        check_info = self._checks[name]
        start_time = time.time()
        
        try:
            # Run the check with timeout
            result = check_info['func']()
            duration = time.time() - start_time
            
            if isinstance(result, dict):
                result['duration'] = duration
                return result
            else:
                return {
                    'status': 'healthy' if result else 'unhealthy',
                    'duration': duration
                }
        
        except Exception as e:
            duration = time.time() - start_time
            logger.error(f"Health check '{name}' failed: {e}")
            return {
                'status': 'unhealthy',
                'error': str(e),
                'duration': duration
            }
    
    def run_all_checks(self) -> Dict[str, Any]:
        """
        Run all registered health checks.
        
        Returns:
            Dictionary with all health check results
        """
        results = {}
        overall_status = 'healthy'
        
        with self._lock:
            for name in self._checks.keys():
                result = self.run_check(name)
                results[name] = result
                
                if result.get('status') != 'healthy':
                    overall_status = 'unhealthy'
        
        return {
            'status': overall_status,
            'timestamp': datetime.now().isoformat(),
            'checks': results
        }


class ApplicationMonitor:
    """Main application monitoring class."""
    
    def __init__(self):
        """Initialize application monitor."""
        self.metrics = MetricsCollector()
        self.health = HealthChecker()
        self._start_time = datetime.now()
    
    def get_system_info(self) -> Dict[str, Any]:
        """
        Get system information.
        
        Returns:
            Dictionary with system information
        """
        uptime = datetime.now() - self._start_time
        
        return {
            'uptime_seconds': uptime.total_seconds(),
            'start_time': self._start_time.isoformat(),
            'current_time': datetime.now().isoformat()
        }
    
    def get_full_status(self) -> Dict[str, Any]:
        """
        Get full application status including health and metrics.
        
        Returns:
            Complete status dictionary
        """
        health_status = self.health.run_all_checks()
        metrics_summary = self.metrics.get_metrics_summary(
            since=datetime.now() - timedelta(hours=1)
        )
        system_info = self.get_system_info()
        
        return {
            'status': health_status['status'],
            'timestamp': datetime.now().isoformat(),
            'health': health_status,
            'metrics': metrics_summary,
            'system': system_info
        }


# Global monitor instance
monitor = ApplicationMonitor()


def record_operation_metrics(operation: str, duration: float, success: bool, **tags) -> None:
    """
    Record metrics for an operation.
    
    Args:
        operation: Name of the operation
        duration: Duration in seconds
        success: Whether the operation was successful
        **tags: Additional tags
    """
    monitor.metrics.record_timing(f"operation.{operation}", duration, success=success, **tags)
    monitor.metrics.increment_counter(f"operation.{operation}", success=success, **tags)


def record_api_metrics(endpoint: str, method: str, status_code: int, duration: float) -> None:
    """
    Record metrics for API requests.
    
    Args:
        endpoint: API endpoint
        method: HTTP method
        status_code: HTTP status code
        duration: Request duration in seconds
    """
    success = status_code < 400
    monitor.metrics.record_timing("api.request", duration, 
                                 endpoint=endpoint, method=method, 
                                 status_code=status_code, success=success)
    monitor.metrics.increment_counter("api.request", 
                                     endpoint=endpoint, method=method, 
                                     status_code=status_code, success=success)


def record_docker_metrics(operation: str, duration: float, success: bool, **tags) -> None:
    """
    Record metrics for Docker operations.
    
    Args:
        operation: Docker operation name
        duration: Operation duration in seconds
        success: Whether the operation was successful
        **tags: Additional tags
    """
    monitor.metrics.record_timing(f"docker.{operation}", duration, success=success, **tags)
    monitor.metrics.increment_counter(f"docker.{operation}", success=success, **tags)


def set_instance_count(count: int) -> None:
    """
    Set the current instance count gauge.
    
    Args:
        count: Number of instances
    """
    monitor.metrics.set_gauge("instances.total", count)


def set_running_instance_count(count: int) -> None:
    """
    Set the running instance count gauge.
    
    Args:
        count: Number of running instances
    """
    monitor.metrics.set_gauge("instances.running", count)