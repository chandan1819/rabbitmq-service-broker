#!/usr/bin/env python3
"""
Main application entry point for the OSB API.

This module provides the main entry point for the RabbitMQ OSB API service,
including command-line argument parsing, configuration management, graceful
shutdown handling, and application lifecycle management.
"""

import sys
import os
import signal
import argparse
import logging
import threading
import time
from typing import Optional, Dict, Any
import docker

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import Config
from app.flask_app import create_app
from app.managers import StateManager, DockerManager
from app.handlers import OSBHandler
from app.utils import setup_logging


class OSBApplication:
    """Main OSB API application class with lifecycle management."""
    
    def __init__(self):
        self.app = None
        self.osb_handler = None
        self.state_manager = None
        self.docker_manager = None
        self.shutdown_event = threading.Event()
        self.logger = None
        
    def setup_logging(self, log_level: str = "INFO", structured: bool = True):
        """Setup application logging."""
        setup_logging(level=log_level, structured=structured)
        self.logger = logging.getLogger(__name__)
        
    def validate_environment(self) -> bool:
        """Validate the application environment and dependencies."""
        self.logger.info("Validating application environment...")
        
        # Validate configuration
        if not Config.validate_config():
            self.logger.error("Configuration validation failed")
            return False
        
        # Check Docker connectivity
        try:
            docker_client = docker.from_env()
            docker_client.ping()
            self.logger.info("Docker connectivity verified")
        except Exception as e:
            self.logger.error(f"Docker connectivity check failed: {e}")
            return False
        
        # Check required environment
        python_version = sys.version_info
        if python_version < (3, 7):
            self.logger.error(f"Python 3.7+ required, found {python_version.major}.{python_version.minor}")
            return False
        
        self.logger.info("Environment validation completed successfully")
        return True
    
    def initialize_components(self):
        """Initialize application components."""
        self.logger.info("Initializing application components...")
        
        try:
            # Initialize managers
            self.state_manager = StateManager()
            self.docker_manager = DockerManager()
            self.osb_handler = OSBHandler(self.state_manager, self.docker_manager)
            
            # Create Flask application
            self.app = create_app(self.osb_handler)
            
            self.logger.info("Application components initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Component initialization failed: {e}")
            raise
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            signal_name = signal.Signals(signum).name
            self.logger.info(f"Received {signal_name} signal, initiating graceful shutdown...")
            self.shutdown_event.set()
        
        # Register signal handlers
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # On Unix systems, also handle SIGHUP
        if hasattr(signal, 'SIGHUP'):
            signal.signal(signal.SIGHUP, signal_handler)
    
    def cleanup_containers(self):
        """Clean up any orphaned containers on startup/shutdown."""
        if not self.docker_manager:
            return
        
        try:
            self.logger.info("Cleaning up orphaned containers...")
            cleaned_count = self.docker_manager.cleanup_containers(Config.CONTAINER_NAME_PREFIX)
            if cleaned_count > 0:
                self.logger.info(f"Cleaned up {cleaned_count} orphaned containers")
            else:
                self.logger.info("No orphaned containers found")
        except Exception as e:
            self.logger.warning(f"Container cleanup failed: {e}")
    
    def graceful_shutdown(self):
        """Perform graceful shutdown of the application."""
        self.logger.info("Starting graceful shutdown...")
        
        try:
            # Stop accepting new requests (Flask will handle this)
            self.logger.info("Stopping request processing...")
            
            # Clean up active containers
            if self.state_manager:
                active_instances = self.state_manager.list_instances()
                if active_instances:
                    self.logger.info(f"Cleaning up {len(active_instances)} active instances...")
                    for instance in active_instances:
                        try:
                            if self.docker_manager:
                                self.docker_manager.remove_container(instance.container_id)
                            self.state_manager.remove_instance(instance.instance_id)
                            self.logger.info(f"Cleaned up instance {instance.instance_id}")
                        except Exception as e:
                            self.logger.warning(f"Failed to cleanup instance {instance.instance_id}: {e}")
            
            # Final container cleanup
            self.cleanup_containers()
            
            self.logger.info("Graceful shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during graceful shutdown: {e}")
    
    def run(self, host: str = None, port: int = None, debug: bool = False):
        """Run the Flask application."""
        host = host or Config.FLASK_HOST
        port = port or Config.FLASK_PORT
        
        self.logger.info(f"Starting OSB API server on {host}:{port}")
        self.logger.info(f"Debug mode: {debug}")
        
        # Setup signal handlers
        self.setup_signal_handlers()
        
        # Initial container cleanup
        self.cleanup_containers()
        
        try:
            # Run Flask app in a separate thread to allow signal handling
            flask_thread = threading.Thread(
                target=lambda: self.app.run(
                    host=host,
                    port=port,
                    debug=debug,
                    use_reloader=False,  # Disable reloader to avoid signal conflicts
                    threaded=True
                ),
                daemon=True
            )
            flask_thread.start()
            
            self.logger.info("OSB API server started successfully")
            self.logger.info(f"Service catalog available at: http://{host}:{port}/v2/catalog")
            
            # Wait for shutdown signal
            while not self.shutdown_event.is_set():
                time.sleep(1)
            
            # Graceful shutdown
            self.graceful_shutdown()
            
        except Exception as e:
            self.logger.error(f"Application error: {e}")
            raise
    
    def health_check(self) -> Dict[str, Any]:
        """Perform application health check."""
        health_status = {
            'status': 'healthy',
            'timestamp': time.time(),
            'components': {}
        }
        
        try:
            # Check Docker manager
            if self.docker_manager:
                docker_health = self.docker_manager.health_check()
                health_status['components']['docker'] = docker_health
            
            # Check state manager
            if self.state_manager:
                instance_count = len(self.state_manager.list_instances())
                health_status['components']['state_manager'] = {
                    'status': 'healthy',
                    'active_instances': instance_count
                }
            
            # Overall status
            component_statuses = [comp.get('status') for comp in health_status['components'].values()]
            if any(status != 'healthy' for status in component_statuses):
                health_status['status'] = 'unhealthy'
                
        except Exception as e:
            health_status['status'] = 'unhealthy'
            health_status['error'] = str(e)
        
        return health_status


def create_argument_parser() -> argparse.ArgumentParser:
    """Create command-line argument parser."""
    parser = argparse.ArgumentParser(
        description='RabbitMQ OSB API Service',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                          # Run with default settings
  %(prog)s --host 0.0.0.0 --port 8080  # Run on specific host/port
  %(prog)s --debug                  # Run in debug mode
  %(prog)s --profile production     # Use production configuration
  %(prog)s --health-check           # Perform health check and exit
        """
    )
    
    # Server configuration
    parser.add_argument(
        '--host',
        default=Config.FLASK_HOST,
        help=f'Host to bind to (default: {Config.FLASK_HOST})'
    )
    
    parser.add_argument(
        '--port',
        type=int,
        default=Config.FLASK_PORT,
        help=f'Port to bind to (default: {Config.FLASK_PORT})'
    )
    
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug mode'
    )
    
    # Configuration profiles
    parser.add_argument(
        '--profile',
        choices=['development', 'production', 'testing'],
        default='development',
        help='Configuration profile to use (default: development)'
    )
    
    # Logging configuration
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        default='INFO',
        help='Logging level (default: INFO)'
    )
    
    parser.add_argument(
        '--log-format',
        choices=['structured', 'simple'],
        default='structured',
        help='Log format (default: structured)'
    )
    
    # Utility commands
    parser.add_argument(
        '--health-check',
        action='store_true',
        help='Perform health check and exit'
    )
    
    parser.add_argument(
        '--validate-config',
        action='store_true',
        help='Validate configuration and exit'
    )
    
    parser.add_argument(
        '--cleanup-containers',
        action='store_true',
        help='Clean up orphaned containers and exit'
    )
    
    parser.add_argument(
        '--version',
        action='version',
        version='RabbitMQ OSB API v1.0.0'
    )
    
    return parser


def apply_configuration_profile(profile: str):
    """Apply configuration profile settings."""
    try:
        from config import ConfigLoader
        
        # Try to load from profile file first
        config_dir = os.path.join(os.path.dirname(__file__), 'config')
        if ConfigLoader.validate_profile(profile, config_dir):
            ConfigLoader.apply_profile(profile, config_dir, override=False)
            return
    except ImportError:
        pass
    
    # Fallback to hardcoded profiles if config files not available
    if profile == 'production':
        # Production settings
        os.environ.setdefault('FLASK_DEBUG', 'false')
        os.environ.setdefault('LOG_LEVEL', 'INFO')
        os.environ.setdefault('FLASK_HOST', '0.0.0.0')
        
    elif profile == 'development':
        # Development settings
        os.environ.setdefault('FLASK_DEBUG', 'true')
        os.environ.setdefault('LOG_LEVEL', 'DEBUG')
        os.environ.setdefault('FLASK_HOST', '127.0.0.1')
        
    elif profile == 'testing':
        # Testing settings
        os.environ.setdefault('FLASK_DEBUG', 'false')
        os.environ.setdefault('LOG_LEVEL', 'WARNING')
        os.environ.setdefault('FLASK_HOST', '127.0.0.1')
        os.environ.setdefault('FLASK_PORT', '5001')


def main():
    """Main application entry point."""
    parser = create_argument_parser()
    args = parser.parse_args()
    
    # Apply configuration profile
    apply_configuration_profile(args.profile)
    
    # Create application instance
    app = OSBApplication()
    
    # Setup logging
    structured_logging = args.log_format == 'structured'
    app.setup_logging(args.log_level, structured_logging)
    
    try:
        # Handle utility commands
        if args.validate_config:
            print("Validating configuration...")
            if Config.validate_config():
                print("✓ Configuration is valid")
                return 0
            else:
                print("✗ Configuration validation failed")
                return 1
        
        if args.cleanup_containers:
            print("Cleaning up orphaned containers...")
            app.initialize_components()
            app.cleanup_containers()
            print("✓ Container cleanup completed")
            return 0
        
        if args.health_check:
            print("Performing health check...")
            app.initialize_components()
            health = app.health_check()
            print(f"Health status: {health['status']}")
            if health['status'] == 'healthy':
                print("✓ All components are healthy")
                return 0
            else:
                print("✗ Some components are unhealthy")
                return 1
        
        # Validate environment
        if not app.validate_environment():
            return 1
        
        # Initialize application components
        app.initialize_components()
        
        # Run the application
        app.run(
            host=args.host,
            port=args.port,
            debug=args.debug
        )
        
        return 0
        
    except KeyboardInterrupt:
        app.logger.info("Application interrupted by user")
        return 0
    except Exception as e:
        if app.logger:
            app.logger.error(f"Application failed: {e}")
        else:
            print(f"Application failed: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())