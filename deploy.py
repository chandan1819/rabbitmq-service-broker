#!/usr/bin/env python3
"""
Deployment script for RabbitMQ OSB API.

This script provides utilities for deploying the OSB API service
in different environments with proper configuration and health checks.
"""

import sys
import os
import subprocess
import time
import requests
import argparse
from typing import Dict, Any, Optional

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import Config


class OSBDeployer:
    """Deployment utility for OSB API service."""
    
    def __init__(self):
        self.service_name = "rabbitmq-osb-api"
        self.health_check_timeout = 60
        self.health_check_interval = 5
    
    def check_prerequisites(self) -> bool:
        """Check deployment prerequisites."""
        print("Checking deployment prerequisites...")
        
        # Check Python version
        python_version = sys.version_info
        if python_version < (3, 7):
            print(f"✗ Python 3.7+ required, found {python_version.major}.{python_version.minor}")
            return False
        print(f"✓ Python {python_version.major}.{python_version.minor}.{python_version.micro}")
        
        # Check Docker
        try:
            result = subprocess.run(['docker', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                print(f"✓ Docker: {result.stdout.strip()}")
            else:
                print("✗ Docker not available")
                return False
        except FileNotFoundError:
            print("✗ Docker not installed")
            return False
        
        # Check Docker daemon
        try:
            result = subprocess.run(['docker', 'info'], capture_output=True, text=True)
            if result.returncode == 0:
                print("✓ Docker daemon is running")
            else:
                print("✗ Docker daemon not running")
                return False
        except Exception:
            print("✗ Cannot connect to Docker daemon")
            return False
        
        # Check required Python packages
        required_packages = ['flask', 'docker', 'requests']
        for package in required_packages:
            try:
                __import__(package)
                print(f"✓ Python package: {package}")
            except ImportError:
                print(f"✗ Missing Python package: {package}")
                return False
        
        print("✓ All prerequisites satisfied")
        return True
    
    def install_dependencies(self) -> bool:
        """Install Python dependencies."""
        print("Installing Python dependencies...")
        
        try:
            result = subprocess.run([
                sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✓ Dependencies installed successfully")
                return True
            else:
                print(f"✗ Dependency installation failed: {result.stderr}")
                return False
        
        except Exception as e:
            print(f"✗ Dependency installation error: {e}")
            return False
    
    def validate_configuration(self, profile: str = 'production') -> bool:
        """Validate configuration for deployment."""
        print(f"Validating configuration for {profile} profile...")
        
        try:
            # Apply configuration profile
            from app import apply_configuration_profile
            apply_configuration_profile(profile)
            
            # Validate configuration
            if not Config.validate_config():
                print("✗ Configuration validation failed")
                return False
            
            print("✓ Configuration is valid")
            
            # Print key configuration values
            print(f"  - Service will bind to: {Config.FLASK_HOST}:{Config.FLASK_PORT}")
            print(f"  - RabbitMQ image: {Config.RABBITMQ_IMAGE}")
            print(f"  - Container prefix: {Config.CONTAINER_NAME_PREFIX}")
            
            return True
        
        except Exception as e:
            print(f"✗ Configuration validation error: {e}")
            return False
    
    def start_service(self, profile: str = 'production', background: bool = False) -> bool:
        """Start the OSB API service."""
        print(f"Starting OSB API service with {profile} profile...")
        
        cmd = [sys.executable, 'app.py', '--profile', profile]
        
        if background:
            # Start in background
            try:
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    start_new_session=True
                )
                
                # Write PID file
                with open(f'{self.service_name}.pid', 'w') as f:
                    f.write(str(process.pid))
                
                print(f"✓ Service started in background (PID: {process.pid})")
                return True
            
            except Exception as e:
                print(f"✗ Failed to start service in background: {e}")
                return False
        else:
            # Start in foreground
            try:
                result = subprocess.run(cmd)
                return result.returncode == 0
            
            except KeyboardInterrupt:
                print("\n✓ Service stopped by user")
                return True
            except Exception as e:
                print(f"✗ Service failed: {e}")
                return False
    
    def stop_service(self) -> bool:
        """Stop the OSB API service."""
        print("Stopping OSB API service...")
        
        pid_file = f'{self.service_name}.pid'
        
        if not os.path.exists(pid_file):
            print("✗ PID file not found, service may not be running")
            return False
        
        try:
            with open(pid_file, 'r') as f:
                pid = int(f.read().strip())
            
            # Try to terminate the process
            os.kill(pid, 15)  # SIGTERM
            
            # Wait for process to terminate
            for _ in range(10):
                try:
                    os.kill(pid, 0)  # Check if process exists
                    time.sleep(1)
                except OSError:
                    break
            else:
                # Force kill if still running
                try:
                    os.kill(pid, 9)  # SIGKILL
                except OSError:
                    pass
            
            # Remove PID file
            os.remove(pid_file)
            
            print(f"✓ Service stopped (PID: {pid})")
            return True
        
        except Exception as e:
            print(f"✗ Failed to stop service: {e}")
            return False
    
    def health_check(self, host: str = None, port: int = None) -> bool:
        """Perform health check on running service."""
        host = host or Config.FLASK_HOST
        port = port or Config.FLASK_PORT
        
        if host == '0.0.0.0':
            host = '127.0.0.1'  # Use localhost for health check
        
        health_url = f"http://{host}:{port}/health"
        catalog_url = f"http://{host}:{port}/v2/catalog"
        
        print(f"Performing health check on {host}:{port}...")
        
        start_time = time.time()
        
        while time.time() - start_time < self.health_check_timeout:
            try:
                # Check health endpoint
                health_response = requests.get(health_url, timeout=5)
                if health_response.status_code in [200, 503]:
                    health_data = health_response.json()
                    print(f"✓ Health endpoint: {health_data.get('status', 'unknown')}")
                    
                    # Check catalog endpoint
                    catalog_response = requests.get(catalog_url, timeout=5)
                    if catalog_response.status_code == 200:
                        catalog_data = catalog_response.json()
                        service_count = len(catalog_data.get('services', []))
                        print(f"✓ Catalog endpoint: {service_count} services available")
                        
                        print("✓ Service is healthy and responding")
                        return True
                    else:
                        print(f"✗ Catalog endpoint returned {catalog_response.status_code}")
                else:
                    print(f"✗ Health endpoint returned {health_response.status_code}")
            
            except requests.exceptions.ConnectionError:
                print("⏳ Waiting for service to start...")
            except requests.exceptions.Timeout:
                print("⏳ Service response timeout, retrying...")
            except Exception as e:
                print(f"⏳ Health check error: {e}")
            
            time.sleep(self.health_check_interval)
        
        print("✗ Health check failed - service not responding")
        return False
    
    def cleanup_containers(self) -> bool:
        """Clean up any orphaned containers."""
        print("Cleaning up orphaned containers...")
        
        try:
            result = subprocess.run([
                sys.executable, 'app.py', '--cleanup-containers'
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✓ Container cleanup completed")
                return True
            else:
                print(f"✗ Container cleanup failed: {result.stderr}")
                return False
        
        except Exception as e:
            print(f"✗ Container cleanup error: {e}")
            return False
    
    def deploy(self, profile: str = 'production', install_deps: bool = True, 
               background: bool = False, skip_health_check: bool = False) -> bool:
        """Full deployment process."""
        print(f"Starting deployment of {self.service_name}...")
        print(f"Profile: {profile}")
        print(f"Background: {background}")
        print("-" * 50)
        
        # Check prerequisites
        if not self.check_prerequisites():
            return False
        
        # Install dependencies if requested
        if install_deps:
            if not self.install_dependencies():
                return False
        
        # Validate configuration
        if not self.validate_configuration(profile):
            return False
        
        # Clean up any existing containers
        self.cleanup_containers()
        
        # Start service
        if not self.start_service(profile, background):
            return False
        
        # Perform health check if running in background
        if background and not skip_health_check:
            if not self.health_check():
                print("✗ Deployment failed - service not healthy")
                self.stop_service()
                return False
        
        print("-" * 50)
        print("✓ Deployment completed successfully!")
        
        if background:
            print(f"Service is running in background")
            print(f"Health check: http://127.0.0.1:{Config.FLASK_PORT}/health")
            print(f"Catalog: http://127.0.0.1:{Config.FLASK_PORT}/v2/catalog")
            print(f"Stop with: python deploy.py --stop")
        
        return True
    
    def status(self) -> Dict[str, Any]:
        """Get service status."""
        status_info = {
            'running': False,
            'pid': None,
            'healthy': False,
            'uptime': None
        }
        
        pid_file = f'{self.service_name}.pid'
        
        if os.path.exists(pid_file):
            try:
                with open(pid_file, 'r') as f:
                    pid = int(f.read().strip())
                
                # Check if process is running
                try:
                    os.kill(pid, 0)
                    status_info['running'] = True
                    status_info['pid'] = pid
                    
                    # Get process start time for uptime
                    import psutil
                    process = psutil.Process(pid)
                    start_time = process.create_time()
                    status_info['uptime'] = time.time() - start_time
                    
                except (OSError, ImportError):
                    # Process not running or psutil not available
                    os.remove(pid_file)  # Clean up stale PID file
            
            except Exception:
                pass
        
        # Check health if running
        if status_info['running']:
            try:
                health_url = f"http://127.0.0.1:{Config.FLASK_PORT}/health"
                response = requests.get(health_url, timeout=5)
                if response.status_code in [200, 503]:
                    health_data = response.json()
                    status_info['healthy'] = health_data.get('status') == 'healthy'
            except Exception:
                pass
        
        return status_info


def main():
    """Main entry point for deployment script."""
    parser = argparse.ArgumentParser(
        description='RabbitMQ OSB API Deployment Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --deploy                    # Deploy with production profile
  %(prog)s --deploy --profile dev      # Deploy with development profile
  %(prog)s --deploy --background       # Deploy in background
  %(prog)s --start --background        # Start service in background
  %(prog)s --stop                      # Stop background service
  %(prog)s --status                    # Check service status
  %(prog)s --health-check              # Perform health check
        """
    )
    
    # Deployment actions
    parser.add_argument('--deploy', action='store_true', help='Full deployment')
    parser.add_argument('--start', action='store_true', help='Start service')
    parser.add_argument('--stop', action='store_true', help='Stop service')
    parser.add_argument('--restart', action='store_true', help='Restart service')
    parser.add_argument('--status', action='store_true', help='Show service status')
    
    # Configuration options
    parser.add_argument('--profile', choices=['development', 'production', 'testing'], 
                       default='production', help='Configuration profile')
    parser.add_argument('--background', action='store_true', help='Run in background')
    parser.add_argument('--no-deps', action='store_true', help='Skip dependency installation')
    
    # Utility actions
    parser.add_argument('--health-check', action='store_true', help='Perform health check')
    parser.add_argument('--cleanup', action='store_true', help='Clean up containers')
    parser.add_argument('--check-prereqs', action='store_true', help='Check prerequisites')
    
    args = parser.parse_args()
    
    deployer = OSBDeployer()
    
    try:
        if args.deploy:
            success = deployer.deploy(
                profile=args.profile,
                install_deps=not args.no_deps,
                background=args.background
            )
            return 0 if success else 1
        
        elif args.start:
            success = deployer.start_service(args.profile, args.background)
            return 0 if success else 1
        
        elif args.stop:
            success = deployer.stop_service()
            return 0 if success else 1
        
        elif args.restart:
            print("Restarting service...")
            deployer.stop_service()
            time.sleep(2)
            success = deployer.start_service(args.profile, args.background)
            return 0 if success else 1
        
        elif args.status:
            status = deployer.status()
            print(f"Service Status:")
            print(f"  Running: {'Yes' if status['running'] else 'No'}")
            if status['pid']:
                print(f"  PID: {status['pid']}")
            if status['uptime']:
                uptime_hours = status['uptime'] / 3600
                print(f"  Uptime: {uptime_hours:.1f} hours")
            print(f"  Healthy: {'Yes' if status['healthy'] else 'No'}")
            return 0
        
        elif args.health_check:
            success = deployer.health_check()
            return 0 if success else 1
        
        elif args.cleanup:
            success = deployer.cleanup_containers()
            return 0 if success else 1
        
        elif args.check_prereqs:
            success = deployer.check_prerequisites()
            return 0 if success else 1
        
        else:
            parser.print_help()
            return 0
    
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        return 0
    except Exception as e:
        print(f"Deployment error: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())