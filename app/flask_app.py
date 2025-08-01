"""Flask application implementation for OSB API endpoints."""

import logging
import uuid
from flask import Flask, request, jsonify, g
from typing import Dict, Any, Tuple
import traceback
from datetime import datetime

from app.config import Config
from app.models import (
    OSBError,
    InstanceNotFoundError,
    InstanceAlreadyExistsError,
    ValidationError,
    ContainerOperationError,
    ServiceUnavailableError
)
from app.handlers import OSBHandler
from app.managers import StateManager, DockerManager
from app.utils import (
    setup_logging,
    RequestLogger,
    log_performance_metrics,
    log_security_event
)


# Setup structured logging
setup_logging(
    level="INFO",
    structured=True
)
logger = logging.getLogger(__name__)


def create_app(osb_handler: OSBHandler = None) -> Flask:
    """
    Create and configure Flask application.
    
    Args:
        osb_handler: Optional OSB handler instance for dependency injection
        
    Returns:
        Configured Flask application
    """
    app = Flask(__name__)
    
    # Initialize components if not provided
    if osb_handler is None:
        state_manager = StateManager()
        docker_manager = DockerManager()
        osb_handler = OSBHandler(state_manager, docker_manager)
    
    # Store handler in app context
    app.osb_handler = osb_handler
    
    # Configure Flask settings
    app.config['JSON_SORT_KEYS'] = False
    app.config['JSONIFY_PRETTYPRINT_REGULAR'] = True
    
    @app.before_request
    def before_request():
        """Log incoming requests and set up request context."""
        g.request_id = str(uuid.uuid4())
        g.start_time = datetime.now()
        
        # Log request with structured data
        logger.info(
            "HTTP request started",
            extra={
                'request_id': g.request_id,
                'method': request.method,
                'path': request.path,
                'remote_addr': request.remote_addr,
                'user_agent': request.headers.get('User-Agent', ''),
                'content_type': request.content_type,
                'content_length': request.content_length
            }
        )
        
        # Log request body for non-GET requests (excluding sensitive data)
        if request.method != 'GET' and request.is_json:
            request_data = request.get_json()
            if request_data:
                # Remove sensitive fields from logging
                safe_data = {k: v for k, v in request_data.items() 
                           if k not in ['password', 'secret', 'token']}
                logger.info(
                    "Request body received",
                    extra={
                        'request_id': g.request_id,
                        'body': safe_data
                    }
                )
    
    @app.after_request
    def after_request(response):
        """Log response and add CORS headers."""
        duration = (datetime.now() - g.start_time).total_seconds()
        
        # Log response with structured data
        logger.info(
            "HTTP request completed",
            extra={
                'request_id': g.request_id,
                'method': request.method,
                'path': request.path,
                'status_code': response.status_code,
                'duration_seconds': duration,
                'response_size': len(response.get_data()) if response.get_data() else 0
            }
        )
        
        # Log performance metrics
        log_performance_metrics(
            operation=f"{request.method} {request.path}",
            duration=duration,
            success=response.status_code < 400,
            status_code=response.status_code,
            request_id=g.request_id
        )
        
        # Log security events for suspicious requests
        if response.status_code == 401:
            log_security_event(
                event_type="unauthorized_access",
                severity="medium",
                description=f"Unauthorized access attempt to {request.path}",
                remote_addr=request.remote_addr,
                user_agent=request.headers.get('User-Agent', ''),
                request_id=g.request_id
            )
        elif response.status_code == 403:
            log_security_event(
                event_type="forbidden_access",
                severity="medium",
                description=f"Forbidden access attempt to {request.path}",
                remote_addr=request.remote_addr,
                user_agent=request.headers.get('User-Agent', ''),
                request_id=g.request_id
            )
        
        # Add comprehensive CORS headers for online Postman compatibility
        origin = request.headers.get('Origin')
        if origin:
            response.headers['Access-Control-Allow-Origin'] = origin
        else:
            response.headers['Access-Control-Allow-Origin'] = '*'
        
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS, PATCH'
        response.headers['Access-Control-Allow-Headers'] = (
            'Content-Type, Authorization, X-Broker-API-Version, '
            'ngrok-skip-browser-warning, X-Requested-With, Accept, '
            'Origin, User-Agent, DNT, Cache-Control, X-Mx-ReqToken, '
            'Keep-Alive, X-Requested-With, If-Modified-Since'
        )
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        response.headers['Access-Control-Max-Age'] = '86400'  # 24 hours
        response.headers['Access-Control-Expose-Headers'] = (
            'X-Broker-API-Version, X-Request-ID, Content-Length, '
            'Content-Type, Date, Server'
        )
        
        # Add OSB API version header
        response.headers['X-Broker-API-Version'] = Config.OSB_API_VERSION
        
        # Add request ID header for tracing
        response.headers['X-Request-ID'] = g.request_id
        
        return response
    
    @app.errorhandler(OSBError)
    def handle_osb_error(error: OSBError) -> Tuple[Dict[str, Any], int]:
        """Handle OSB-specific errors."""
        logger.error(f"OSB Error: {error}")
        return jsonify(error.to_dict()), error.http_status
    
    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError) -> Tuple[Dict[str, Any], int]:
        """Handle validation errors."""
        logger.error(f"Validation Error: {error}")
        return jsonify(error.to_dict()), error.http_status
    
    @app.errorhandler(InstanceNotFoundError)
    def handle_instance_not_found(error: InstanceNotFoundError) -> Tuple[Dict[str, Any], int]:
        """Handle instance not found errors."""
        logger.error(f"Instance Not Found: {error}")
        return jsonify(error.to_dict()), error.http_status
    
    @app.errorhandler(InstanceAlreadyExistsError)
    def handle_instance_already_exists(error: InstanceAlreadyExistsError) -> Tuple[Dict[str, Any], int]:
        """Handle instance already exists errors."""
        logger.error(f"Instance Already Exists: {error}")
        return jsonify(error.to_dict()), error.http_status
    
    @app.errorhandler(ContainerOperationError)
    def handle_container_operation_error(error: ContainerOperationError) -> Tuple[Dict[str, Any], int]:
        """Handle container operation errors."""
        logger.error(f"Container Operation Error: {error}")
        return jsonify(error.to_dict()), error.http_status
    
    @app.errorhandler(ServiceUnavailableError)
    def handle_service_unavailable(error: ServiceUnavailableError) -> Tuple[Dict[str, Any], int]:
        """Handle service unavailable errors."""
        logger.error(f"Service Unavailable: {error}")
        return jsonify(error.to_dict()), error.http_status
    
    @app.errorhandler(400)
    def handle_bad_request(error) -> Tuple[Dict[str, Any], int]:
        """Handle bad request errors."""
        logger.error(f"Bad Request: {error}")
        return jsonify({
            "error": "BadRequest",
            "description": "Invalid request format or missing required fields"
        }), 400
    
    @app.errorhandler(404)
    def handle_not_found(error) -> Tuple[Dict[str, Any], int]:
        """Handle not found errors."""
        logger.error(f"Not Found: {error}")
        return jsonify({
            "error": "NotFound",
            "description": "The requested resource was not found"
        }), 404
    
    @app.errorhandler(405)
    def handle_method_not_allowed(error) -> Tuple[Dict[str, Any], int]:
        """Handle method not allowed errors."""
        logger.error(f"Method Not Allowed: {error}")
        return jsonify({
            "error": "MethodNotAllowed",
            "description": "The requested method is not allowed for this resource"
        }), 405
    
    @app.errorhandler(500)
    def handle_internal_error(error) -> Tuple[Dict[str, Any], int]:
        """Handle internal server errors."""
        logger.error(f"Internal Server Error: {error}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        return jsonify({
            "error": "InternalServerError",
            "description": "An internal server error occurred"
        }), 500
    
    # OSB API Endpoints
    
    @app.route('/v2/catalog', methods=['GET'])
    def get_catalog() -> Dict[str, Any]:
        """
        Get the OSB service catalog.
        
        Returns:
            OSB-compliant catalog response
        """
        try:
            catalog = app.osb_handler.get_catalog()
            logger.info("Successfully retrieved service catalog")
            return jsonify(catalog)
        except Exception as e:
            logger.error(f"Failed to get catalog: {e}")
            raise OSBError(
                message=f"Failed to retrieve service catalog: {str(e)}",
                error_code="CatalogRetrievalFailed",
                http_status=500
            )
    
    @app.route('/v2/service_instances/<instance_id>', methods=['PUT'])
    def provision_instance(instance_id: str) -> Tuple[Dict[str, Any], int]:
        """
        Provision a service instance.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            OSB-compliant provisioning response
        """
        try:
            # Validate request content type
            if not request.is_json:
                raise ValidationError('content_type', 'Request must be JSON')
            
            # Get request data
            data = request.get_json()
            if data is None:
                raise ValidationError('body', 'Request body is required')
            
            # Extract required fields
            service_id = data.get('service_id')
            plan_id = data.get('plan_id')
            parameters = data.get('parameters')
            
            # Validate required fields
            if not service_id:
                raise ValidationError('service_id', 'service_id is required')
            if not plan_id:
                raise ValidationError('plan_id', 'plan_id is required')
            
            # Provision the instance
            result = app.osb_handler.provision_instance(
                instance_id=instance_id,
                service_id=service_id,
                plan_id=plan_id,
                parameters=parameters
            )
            
            logger.info(f"Successfully provisioned instance '{instance_id}'")
            return jsonify(result), 201
            
        except (OSBError, ValidationError, InstanceAlreadyExistsError, ContainerOperationError):
            # Re-raise known exceptions
            raise
        except Exception as e:
            logger.error(f"Unexpected error during provisioning: {e}")
            raise OSBError(
                message=f"Failed to provision instance: {str(e)}",
                error_code="ProvisioningFailed",
                http_status=500
            )
    
    @app.route('/v2/service_instances/<instance_id>', methods=['DELETE'])
    def deprovision_instance(instance_id: str) -> Tuple[Dict[str, Any], int]:
        """
        Deprovision a service instance.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            OSB-compliant deprovisioning response
        """
        try:
            # Get query parameters (OSB spec allows service_id and plan_id in query)
            service_id = request.args.get('service_id')
            plan_id = request.args.get('plan_id')
            
            # Validate required query parameters
            if not service_id:
                raise ValidationError('service_id', 'service_id query parameter is required')
            if not plan_id:
                raise ValidationError('plan_id', 'plan_id query parameter is required')
            
            # Validate service and plan IDs
            if service_id != Config.SERVICE_ID:
                raise ValidationError('service_id', f'Invalid service ID: {service_id}')
            if plan_id != Config.PLAN_ID:
                raise ValidationError('plan_id', f'Invalid plan ID: {plan_id}')
            
            # Deprovision the instance
            result = app.osb_handler.deprovision_instance(instance_id)
            
            logger.info(f"Successfully deprovisioned instance '{instance_id}'")
            return jsonify(result), 200
            
        except (OSBError, ValidationError, InstanceNotFoundError, ContainerOperationError):
            # Re-raise known exceptions
            raise
        except Exception as e:
            logger.error(f"Unexpected error during deprovisioning: {e}")
            raise OSBError(
                message=f"Failed to deprovision instance: {str(e)}",
                error_code="DeprovisioningFailed",
                http_status=500
            )
    
    @app.route('/v2/service_instances/<instance_id>', methods=['GET'])
    def get_instance(instance_id: str) -> Dict[str, Any]:
        """
        Get service instance information.
        
        Args:
            instance_id: Unique identifier for the service instance
            
        Returns:
            Instance information response
        """
        try:
            result = app.osb_handler.get_instance_info(instance_id)
            logger.info(f"Successfully retrieved info for instance '{instance_id}'")
            return jsonify(result)
            
        except (InstanceNotFoundError, OSBError):
            # Re-raise known exceptions
            raise
        except Exception as e:
            logger.error(f"Unexpected error getting instance info: {e}")
            raise OSBError(
                message=f"Failed to get instance info: {str(e)}",
                error_code="InstanceInfoFailed",
                http_status=500
            )
    
    # Additional management endpoints
    
    @app.route('/health', methods=['GET'])
    def health_check() -> Dict[str, Any]:
        """
        Health check endpoint.
        
        Returns:
            Health status information
        """
        try:
            health_status = app.osb_handler.health_check()
            status_code = 200 if health_status.get('status') == 'healthy' else 503
            return jsonify(health_status), status_code
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return jsonify({
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }), 503
    
    @app.route('/instances', methods=['GET'])
    def list_instances() -> Dict[str, Any]:
        """
        List all service instances.
        
        Returns:
            List of all instances
        """
        try:
            result = app.osb_handler.list_instances()
            logger.info(f"Successfully listed {result.get('total_count', 0)} instances")
            return jsonify(result)
        except Exception as e:
            logger.error(f"Failed to list instances: {e}")
            raise OSBError(
                message=f"Failed to list instances: {str(e)}",
                error_code="InstanceListFailed",
                http_status=500
            )
    
    @app.route('/', methods=['GET'])
    def root() -> Dict[str, Any]:
        """
        Root endpoint with API information.
        
        Returns:
            API information
        """
        return jsonify({
            "name": "RabbitMQ OSB API",
            "version": Config.OSB_API_VERSION,
            "description": "Open Service Broker API for RabbitMQ",
            "endpoints": {
                "catalog": "/v2/catalog",
                "provision": "/v2/service_instances/{instance_id}",
                "deprovision": "/v2/service_instances/{instance_id}",
                "get_instance": "/v2/service_instances/{instance_id}",
                "health": "/health",
                "list_instances": "/instances"
            },
            "timestamp": datetime.now().isoformat()
        })
    
    @app.route('/v2/service_instances/<instance_id>', methods=['OPTIONS'])
    @app.route('/v2/service_instances/<instance_id>/service_bindings/<binding_id>', methods=['OPTIONS'])
    @app.route('/v2/catalog', methods=['OPTIONS'])
    @app.route('/health', methods=['OPTIONS'])
    @app.route('/instances', methods=['OPTIONS'])
    @app.route('/', methods=['OPTIONS'])
    def handle_options(instance_id: str = None, binding_id: str = None) -> Tuple[str, int]:
        """Handle CORS preflight requests for online Postman compatibility."""
        logger.info(f"CORS preflight request for {request.path}")
        return '', 200
    
    return app


def run_app():
    """Run the Flask application."""
    try:
        # Validate configuration
        if not Config.validate_config():
            logger.error("Configuration validation failed")
            return 1
        
        # Create application
        app = create_app()
        
        logger.info(f"Starting OSB API server on {Config.FLASK_HOST}:{Config.FLASK_PORT}")
        logger.info(f"Debug mode: {Config.FLASK_DEBUG}")
        
        # Run the application
        app.run(
            host=Config.FLASK_HOST,
            port=Config.FLASK_PORT,
            debug=Config.FLASK_DEBUG
        )
        
        return 0
        
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        return 1


if __name__ == '__main__':
    exit(run_app())