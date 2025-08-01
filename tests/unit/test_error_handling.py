"""Unit tests for error handling utilities."""

import pytest
from unittest.mock import Mock, patch, MagicMock
import docker
import json

from app.utils.error_handling import (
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
from app.models import (
    OSBError,
    ContainerOperationError,
    ServiceUnavailableError,
    ValidationError
)


class TestHandleDockerExceptions:
    """Test cases for handle_docker_exceptions decorator."""
    
    def test_successful_operation(self):
        """Test decorator with successful operation."""
        @handle_docker_exceptions("test", "test-container")
        def successful_func():
            return "success"
        
        result = successful_func()
        assert result == "success"
    
    def test_image_not_found_error(self):
        """Test handling of ImageNotFound exception."""
        @handle_docker_exceptions("create", "test-container")
        def failing_func():
            raise docker.errors.ImageNotFound("Image not found")
        
        with pytest.raises(ContainerOperationError) as exc_info:
            failing_func()
        
        assert exc_info.value.operation == "create"
        assert exc_info.value.container_name == "test-container"
        assert "Docker image not found" in exc_info.value.message
    
    def test_container_error(self):
        """Test handling of ContainerError exception."""
        @handle_docker_exceptions("start", "test-container")
        def failing_func():
            raise docker.errors.ContainerError("container", 1, "command", "image", "stderr")
        
        with pytest.raises(ContainerOperationError) as exc_info:
            failing_func()
        
        assert exc_info.value.operation == "start"
        assert "Container error" in exc_info.value.message
    
    def test_api_error_conflict(self):
        """Test handling of APIError with 409 status."""
        mock_response = Mock()
        mock_response.status_code = 409
        
        @handle_docker_exceptions("create", "test-container")
        def failing_func():
            raise docker.errors.APIError("Conflict", response=mock_response)
        
        with pytest.raises(ContainerOperationError) as exc_info:
            failing_func()
        
        assert "Resource conflict" in exc_info.value.message
    
    def test_api_error_not_found(self):
        """Test handling of APIError with 404 status."""
        mock_response = Mock()
        mock_response.status_code = 404
        
        @handle_docker_exceptions("remove", "test-container")
        def failing_func():
            raise docker.errors.APIError("Not found", response=mock_response)
        
        with pytest.raises(ContainerOperationError) as exc_info:
            failing_func()
        
        assert "Resource not found" in exc_info.value.message
    
    def test_api_error_server_error(self):
        """Test handling of APIError with 500+ status."""
        mock_response = Mock()
        mock_response.status_code = 500
        
        @handle_docker_exceptions("create", "test-container")
        def failing_func():
            raise docker.errors.APIError("Server error", response=mock_response)
        
        with pytest.raises(ServiceUnavailableError):
            failing_func()
    
    def test_not_found_error(self):
        """Test handling of NotFound exception."""
        @handle_docker_exceptions("get", "test-container")
        def failing_func():
            raise docker.errors.NotFound("Container not found")
        
        with pytest.raises(ContainerOperationError) as exc_info:
            failing_func()
        
        assert "Resource not found" in exc_info.value.message
    
    def test_docker_exception(self):
        """Test handling of generic DockerException."""
        @handle_docker_exceptions("connect", "")
        def failing_func():
            raise docker.errors.DockerException("Docker daemon not available")
        
        with pytest.raises(ServiceUnavailableError):
            failing_func()
    
    def test_connection_error(self):
        """Test handling of ConnectionError."""
        @handle_docker_exceptions("connect", "")
        def failing_func():
            raise ConnectionError("Connection refused")
        
        with pytest.raises(ServiceUnavailableError):
            failing_func()
    
    def test_unexpected_error(self):
        """Test handling of unexpected exceptions."""
        @handle_docker_exceptions("test", "test-container")
        def failing_func():
            raise RuntimeError("Unexpected error")
        
        with pytest.raises(OSBError) as exc_info:
            failing_func()
        
        assert exc_info.value.error_code == "UnexpectedError"
        assert exc_info.value.http_status == 500


class TestCreateOSBErrorResponse:
    """Test cases for create_osb_error_response function."""
    
    def test_osb_error_response(self):
        """Test creating response from OSBError."""
        error = OSBError("Test error", "TestError", 400)
        response = create_osb_error_response(error)
        
        assert response["error"] == "TestError"
        assert response["description"] == "Test error"
    
    def test_value_error_response(self):
        """Test creating response from ValueError."""
        error = ValueError("Invalid value")
        response = create_osb_error_response(error)
        
        assert response["error"] == "ValidationFailed"
        assert response["description"] == "Invalid value"
    
    def test_key_error_response(self):
        """Test creating response from KeyError."""
        error = KeyError("missing_key")
        response = create_osb_error_response(error)
        
        assert response["error"] == "MissingParameter"
        assert "Missing required parameter" in response["description"]
    
    def test_type_error_response(self):
        """Test creating response from TypeError."""
        error = TypeError("Invalid type")
        response = create_osb_error_response(error)
        
        assert response["error"] == "InvalidParameterType"
        assert "Invalid parameter type" in response["description"]
    
    def test_connection_error_response(self):
        """Test creating response from ConnectionError."""
        error = ConnectionError("Connection failed")
        response = create_osb_error_response(error)
        
        assert response["error"] == "ServiceUnavailable"
        assert "Service connection failed" in response["description"]
    
    def test_timeout_error_response(self):
        """Test creating response from TimeoutError."""
        error = TimeoutError("Request timed out")
        response = create_osb_error_response(error)
        
        assert response["error"] == "RequestTimeout"
        assert "Request timed out" in response["description"]
    
    def test_generic_error_response(self):
        """Test creating response from generic exception."""
        error = RuntimeError("Generic error")
        response = create_osb_error_response(error, "CustomError", 503)
        
        assert response["error"] == "CustomError"
        assert response["description"] == "Generic error"


class TestLogErrorWithContext:
    """Test cases for log_error_with_context function."""
    
    @patch('app.utils.error_handling.logger')
    def test_log_error_with_context(self, mock_logger):
        """Test logging error with context."""
        error = ValueError("Test error")
        context = {"instance_id": "test-123", "operation": "create"}
        
        log_error_with_context(error, context, "test_operation")
        
        # Verify logging calls
        assert mock_logger.error.call_count >= 3
        mock_logger.error.assert_any_call("Error during test_operation: Test error")
        mock_logger.error.assert_any_call("Error type: ValueError")
        mock_logger.error.assert_any_call("Context: {'instance_id': 'test-123', 'operation': 'create'}")


class TestValidateOSBRequest:
    """Test cases for validate_osb_request function."""
    
    def test_valid_request(self):
        """Test validation of valid request."""
        request_data = {
            "service_id": "test-service",
            "plan_id": "test-plan",
            "optional_field": "value"
        }
        
        # Should not raise any exception
        validate_osb_request(
            request_data,
            required_fields=["service_id", "plan_id"],
            optional_fields=["optional_field"]
        )
    
    def test_invalid_request_type(self):
        """Test validation fails for non-dict request."""
        with pytest.raises(ValidationError) as exc_info:
            validate_osb_request("invalid", ["service_id"])
        
        assert exc_info.value.field == "request"
        assert "must be a dictionary" in exc_info.value.message
    
    def test_missing_required_field(self):
        """Test validation fails for missing required field."""
        request_data = {"plan_id": "test-plan"}
        
        with pytest.raises(ValidationError) as exc_info:
            validate_osb_request(request_data, ["service_id", "plan_id"])
        
        assert exc_info.value.field == "service_id"
        assert "is missing" in exc_info.value.message
    
    def test_empty_required_field(self):
        """Test validation fails for empty required field."""
        request_data = {"service_id": "", "plan_id": "test-plan"}
        
        with pytest.raises(ValidationError) as exc_info:
            validate_osb_request(request_data, ["service_id", "plan_id"])
        
        assert exc_info.value.field == "service_id"
        assert "cannot be empty" in exc_info.value.message
    
    def test_unknown_fields(self):
        """Test validation fails for unknown fields."""
        request_data = {
            "service_id": "test-service",
            "plan_id": "test-plan",
            "unknown_field": "value"
        }
        
        with pytest.raises(ValidationError) as exc_info:
            validate_osb_request(request_data, ["service_id", "plan_id"])
        
        assert exc_info.value.field == "request"
        assert "Unknown fields" in exc_info.value.message


class TestValidateInstanceId:
    """Test cases for validate_instance_id function."""
    
    def test_valid_instance_id(self):
        """Test validation of valid instance ID."""
        # Should not raise any exception
        validate_instance_id("valid-instance-123")
    
    def test_empty_instance_id(self):
        """Test validation fails for empty instance ID."""
        with pytest.raises(ValidationError) as exc_info:
            validate_instance_id("")
        
        assert exc_info.value.field == "instance_id"
        assert "cannot be empty" in exc_info.value.message
    
    def test_non_string_instance_id(self):
        """Test validation fails for non-string instance ID."""
        with pytest.raises(ValidationError) as exc_info:
            validate_instance_id(123)
        
        assert exc_info.value.field == "instance_id"
        assert "must be a string" in exc_info.value.message
    
    def test_too_long_instance_id(self):
        """Test validation fails for too long instance ID."""
        long_id = "a" * 201
        
        with pytest.raises(ValidationError) as exc_info:
            validate_instance_id(long_id)
        
        assert exc_info.value.field == "instance_id"
        assert "cannot exceed 200 characters" in exc_info.value.message
    
    def test_invalid_characters(self):
        """Test validation fails for invalid characters."""
        invalid_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
        
        for char in invalid_chars:
            with pytest.raises(ValidationError) as exc_info:
                validate_instance_id(f"invalid{char}id")
            
            assert exc_info.value.field == "instance_id"
            assert f'cannot contain "{char}"' in exc_info.value.message


class TestValidatePortRange:
    """Test cases for validate_port_range function."""
    
    def test_valid_port(self):
        """Test validation of valid port."""
        # Should not raise any exception
        validate_port_range(8080, "test_port")
    
    def test_non_integer_port(self):
        """Test validation fails for non-integer port."""
        with pytest.raises(ValidationError) as exc_info:
            validate_port_range("8080", "test_port")
        
        assert exc_info.value.field == "test_port"
        assert "must be an integer" in exc_info.value.message
    
    def test_port_too_low(self):
        """Test validation fails for port below 1024."""
        with pytest.raises(ValidationError) as exc_info:
            validate_port_range(80, "test_port")
        
        assert exc_info.value.field == "test_port"
        assert "must be between 1024 and 65535" in exc_info.value.message
    
    def test_port_too_high(self):
        """Test validation fails for port above 65535."""
        with pytest.raises(ValidationError) as exc_info:
            validate_port_range(70000, "test_port")
        
        assert exc_info.value.field == "test_port"
        assert "must be between 1024 and 65535" in exc_info.value.message


class TestSafeJsonResponse:
    """Test cases for safe_json_response function."""
    
    def test_dict_response(self):
        """Test safe JSON response with dictionary."""
        data = {"key": "value"}
        response_data, status = safe_json_response(data, 200)
        
        assert response_data == data
        assert status == 200
    
    def test_object_with_to_dict(self):
        """Test safe JSON response with object having to_dict method."""
        mock_obj = Mock()
        mock_obj.to_dict.return_value = {"converted": "data"}
        
        response_data, status = safe_json_response(mock_obj)
        
        assert response_data == {"converted": "data"}
        assert status == 200
    
    def test_string_response(self):
        """Test safe JSON response with string."""
        data = "test string"
        response_data, status = safe_json_response(data)
        
        assert response_data == {"data": "test string"}
        assert status == 200
    
    @patch('app.utils.error_handling.logger')
    def test_serialization_error(self, mock_logger):
        """Test safe JSON response with serialization error."""
        # Create an object that will cause serialization issues
        mock_obj = Mock()
        mock_obj.to_dict.side_effect = Exception("Serialization failed")
        
        response_data, status = safe_json_response(mock_obj)
        
        assert response_data["error"] == "SerializationError"
        assert status == 500
        mock_logger.error.assert_called_once()


class TestErrorContext:
    """Test cases for ErrorContext context manager."""
    
    @patch('app.utils.error_handling.log_error_with_context')
    def test_successful_operation(self, mock_log_error):
        """Test ErrorContext with successful operation."""
        with ErrorContext("test_operation", instance_id="test-123"):
            pass  # Successful operation
        
        # Should not log any errors
        mock_log_error.assert_not_called()
    
    @patch('app.utils.error_handling.log_error_with_context')
    def test_failed_operation(self, mock_log_error):
        """Test ErrorContext with failed operation."""
        test_error = ValueError("Test error")
        
        with pytest.raises(ValueError):
            with ErrorContext("test_operation", instance_id="test-123") as ctx:
                raise test_error
        
        # Should log the error
        mock_log_error.assert_called_once_with(
            test_error,
            {"instance_id": "test-123"},
            "test_operation"
        )


class TestRetryOnFailure:
    """Test cases for retry_on_failure decorator."""
    
    def test_successful_operation(self):
        """Test retry decorator with successful operation."""
        @retry_on_failure(max_retries=3)
        def successful_func():
            return "success"
        
        result = successful_func()
        assert result == "success"
    
    @patch('app.utils.error_handling.logger')
    def test_retry_then_success(self, mock_logger):
        """Test retry decorator with failure then success."""
        call_count = 0
        
        @retry_on_failure(max_retries=3)
        def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary failure")
            return "success"
        
        result = flaky_func()
        assert result == "success"
        assert call_count == 3
        
        # Should log warnings for failed attempts
        assert mock_logger.warning.call_count == 2
    
    @patch('app.utils.error_handling.logger')
    def test_max_retries_exceeded(self, mock_logger):
        """Test retry decorator when max retries exceeded."""
        @retry_on_failure(max_retries=2)
        def always_failing_func():
            raise ValueError("Always fails")
        
        with pytest.raises(ValueError, match="Always fails"):
            always_failing_func()
        
        # Should log warnings for failed attempts and final error
        assert mock_logger.warning.call_count == 2
        assert mock_logger.error.call_count == 1