"""Unit tests for monitoring utilities."""

import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timedelta
import time

from app.utils.monitoring import (
    MetricsCollector,
    HealthChecker,
    ApplicationMonitor,
    record_operation_metrics,
    record_api_metrics,
    record_docker_metrics,
    set_instance_count,
    set_running_instance_count
)


class TestMetricsCollector:
    """Test cases for MetricsCollector class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.collector = MetricsCollector(max_history=100)
    
    def test_record_timing(self):
        """Test recording timing metrics."""
        self.collector.record_timing("test_operation", 1.5, service="test")
        
        summary = self.collector.get_metrics_summary()
        assert "test_operation.timing" in summary["timings"]
        
        timing_data = summary["timings"]["test_operation.timing"]
        assert timing_data["count"] == 1
        assert timing_data["avg"] == 1.5
        assert timing_data["min"] == 1.5
        assert timing_data["max"] == 1.5
    
    def test_increment_counter(self):
        """Test incrementing counter metrics."""
        self.collector.increment_counter("test_counter", 5, status="success")
        self.collector.increment_counter("test_counter", 3, status="success")
        
        summary = self.collector.get_metrics_summary()
        assert "test_counter.count.status_success" in summary["counters"]
        assert summary["counters"]["test_counter.count.status_success"] == 8
    
    def test_set_gauge(self):
        """Test setting gauge metrics."""
        self.collector.set_gauge("test_gauge", 42.5, type="memory")
        
        summary = self.collector.get_metrics_summary()
        assert "test_gauge.gauge.type_memory" in summary["gauges"]
        assert summary["gauges"]["test_gauge.gauge.type_memory"] == 42.5
    
    def test_multiple_timing_entries(self):
        """Test multiple timing entries aggregation."""
        durations = [1.0, 2.0, 3.0, 4.0, 5.0]
        for duration in durations:
            self.collector.record_timing("multi_test", duration)
        
        summary = self.collector.get_metrics_summary()
        timing_data = summary["timings"]["multi_test.timing"]
        
        assert timing_data["count"] == 5
        assert timing_data["min"] == 1.0
        assert timing_data["max"] == 5.0
        assert timing_data["avg"] == 3.0
        assert timing_data["total"] == 15.0
    
    def test_metrics_summary_with_since_filter(self):
        """Test metrics summary with timestamp filtering."""
        # Record some metrics
        self.collector.record_timing("old_metric", 1.0)
        
        # Wait a bit and record more metrics
        time.sleep(0.01)
        cutoff_time = datetime.now()
        time.sleep(0.01)
        
        self.collector.record_timing("new_metric", 2.0)
        
        # Get summary since cutoff time
        summary = self.collector.get_metrics_summary(since=cutoff_time)
        
        # Should only include new_metric
        assert "new_metric.timing" in summary["timings"]
        assert "old_metric.timing" not in summary["timings"]
    
    def test_clear_metrics(self):
        """Test clearing all metrics."""
        self.collector.record_timing("test", 1.0)
        self.collector.increment_counter("test")
        self.collector.set_gauge("test", 1.0)
        
        # Verify metrics exist
        summary = self.collector.get_metrics_summary()
        assert len(summary["timings"]) > 0
        assert len(summary["counters"]) > 0
        assert len(summary["gauges"]) > 0
        
        # Clear and verify empty
        self.collector.clear_metrics()
        summary = self.collector.get_metrics_summary()
        assert len(summary["timings"]) == 0
        assert len(summary["counters"]) == 0
        assert len(summary["gauges"]) == 0
    
    def test_max_history_limit(self):
        """Test that metrics history is limited to max_history."""
        collector = MetricsCollector(max_history=3)
        
        # Record more entries than max_history
        for i in range(5):
            collector.record_timing("test", float(i))
        
        summary = collector.get_metrics_summary()
        timing_data = summary["timings"]["test.timing"]
        
        # Should only keep the last 3 entries
        assert timing_data["count"] == 3
        assert timing_data["min"] == 2.0  # Should be entries 2, 3, 4
        assert timing_data["max"] == 4.0


class TestHealthChecker:
    """Test cases for HealthChecker class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.checker = HealthChecker()
    
    def test_register_and_run_healthy_check(self):
        """Test registering and running a healthy check."""
        def healthy_check():
            return {"status": "healthy", "message": "All good"}
        
        self.checker.register_check("test_check", healthy_check)
        result = self.checker.run_check("test_check")
        
        assert result["status"] == "healthy"
        assert result["message"] == "All good"
        assert "duration" in result
    
    def test_register_and_run_unhealthy_check(self):
        """Test registering and running an unhealthy check."""
        def unhealthy_check():
            return {"status": "unhealthy", "error": "Something wrong"}
        
        self.checker.register_check("test_check", unhealthy_check)
        result = self.checker.run_check("test_check")
        
        assert result["status"] == "unhealthy"
        assert result["error"] == "Something wrong"
    
    def test_run_check_with_boolean_return(self):
        """Test check function that returns boolean."""
        def boolean_check():
            return True
        
        self.checker.register_check("bool_check", boolean_check)
        result = self.checker.run_check("bool_check")
        
        assert result["status"] == "healthy"
        assert "duration" in result
    
    def test_run_check_with_exception(self):
        """Test check function that raises exception."""
        def failing_check():
            raise Exception("Check failed")
        
        self.checker.register_check("fail_check", failing_check)
        result = self.checker.run_check("fail_check")
        
        assert result["status"] == "unhealthy"
        assert result["error"] == "Check failed"
        assert "duration" in result
    
    def test_run_nonexistent_check(self):
        """Test running a check that doesn't exist."""
        result = self.checker.run_check("nonexistent")
        
        assert result["status"] == "unknown"
        assert "not found" in result["error"]
    
    def test_run_all_checks(self):
        """Test running all registered checks."""
        def healthy_check():
            return {"status": "healthy"}
        
        def unhealthy_check():
            return {"status": "unhealthy"}
        
        self.checker.register_check("healthy", healthy_check)
        self.checker.register_check("unhealthy", unhealthy_check)
        
        results = self.checker.run_all_checks()
        
        assert results["status"] == "unhealthy"  # Overall status should be unhealthy
        assert "timestamp" in results
        assert "checks" in results
        assert len(results["checks"]) == 2
        assert results["checks"]["healthy"]["status"] == "healthy"
        assert results["checks"]["unhealthy"]["status"] == "unhealthy"
    
    def test_run_all_checks_all_healthy(self):
        """Test running all checks when all are healthy."""
        def healthy_check1():
            return {"status": "healthy"}
        
        def healthy_check2():
            return {"status": "healthy"}
        
        self.checker.register_check("check1", healthy_check1)
        self.checker.register_check("check2", healthy_check2)
        
        results = self.checker.run_all_checks()
        
        assert results["status"] == "healthy"  # Overall status should be healthy


class TestApplicationMonitor:
    """Test cases for ApplicationMonitor class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.monitor = ApplicationMonitor()
    
    def test_get_system_info(self):
        """Test getting system information."""
        info = self.monitor.get_system_info()
        
        assert "uptime_seconds" in info
        assert "start_time" in info
        assert "current_time" in info
        assert info["uptime_seconds"] >= 0
    
    def test_get_full_status(self):
        """Test getting full application status."""
        # Register a test health check
        def test_check():
            return {"status": "healthy"}
        
        self.monitor.health.register_check("test", test_check)
        
        # Record some metrics
        self.monitor.metrics.record_timing("test_op", 1.0)
        
        status = self.monitor.get_full_status()
        
        assert "status" in status
        assert "timestamp" in status
        assert "health" in status
        assert "metrics" in status
        assert "system" in status
        
        # Verify health section
        assert "checks" in status["health"]
        assert "test" in status["health"]["checks"]
        
        # Verify metrics section
        assert "timings" in status["metrics"]
        assert "counters" in status["metrics"]
        assert "gauges" in status["metrics"]


class TestMonitoringFunctions:
    """Test cases for monitoring utility functions."""
    
    @patch('app.utils.monitoring.monitor')
    def test_record_operation_metrics(self, mock_monitor):
        """Test recording operation metrics."""
        record_operation_metrics("test_op", 1.5, True, service="test")
        
        # Verify timing was recorded
        mock_monitor.metrics.record_timing.assert_called_once_with(
            "operation.test_op", 1.5, success=True, service="test"
        )
        
        # Verify counter was incremented
        mock_monitor.metrics.increment_counter.assert_called_once_with(
            "operation.test_op", success=True, service="test"
        )
    
    @patch('app.utils.monitoring.monitor')
    def test_record_api_metrics(self, mock_monitor):
        """Test recording API metrics."""
        record_api_metrics("/test", "GET", 200, 0.5)
        
        # Verify timing was recorded
        mock_monitor.metrics.record_timing.assert_called_once_with(
            "api.request", 0.5, 
            endpoint="/test", method="GET", status_code=200, success=True
        )
        
        # Verify counter was incremented
        mock_monitor.metrics.increment_counter.assert_called_once_with(
            "api.request",
            endpoint="/test", method="GET", status_code=200, success=True
        )
    
    @patch('app.utils.monitoring.monitor')
    def test_record_docker_metrics(self, mock_monitor):
        """Test recording Docker metrics."""
        record_docker_metrics("create", 2.0, True, container="test")
        
        # Verify timing was recorded
        mock_monitor.metrics.record_timing.assert_called_once_with(
            "docker.create", 2.0, success=True, container="test"
        )
        
        # Verify counter was incremented
        mock_monitor.metrics.increment_counter.assert_called_once_with(
            "docker.create", success=True, container="test"
        )
    
    @patch('app.utils.monitoring.monitor')
    def test_set_instance_count(self, mock_monitor):
        """Test setting instance count gauge."""
        set_instance_count(5)
        
        mock_monitor.metrics.set_gauge.assert_called_once_with("instances.total", 5)
    
    @patch('app.utils.monitoring.monitor')
    def test_set_running_instance_count(self, mock_monitor):
        """Test setting running instance count gauge."""
        set_running_instance_count(3)
        
        mock_monitor.metrics.set_gauge.assert_called_once_with("instances.running", 3)