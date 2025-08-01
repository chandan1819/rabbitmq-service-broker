#!/usr/bin/env python3
"""
RabbitMQ Setup and Troubleshooting Script

This script automatically sets up and troubleshoots RabbitMQ instances
created through the OSB API, ensuring the management interface is accessible.
"""

import sys
import os
import time
import json
import subprocess
import requests
from typing import Dict, Any, Optional, List
import docker
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from app.config import Config
except ImportError:
    # Fallback configuration if app module not available
    class Config:
        RABBITMQ_IMAGE = 'rabbitmq:3-management'
        RABBITMQ_DEFAULT_USER = 'guest'
        RABBITMQ_DEFAULT_PASS = 'guest'
        CONTAINER_NAME_PREFIX = 'osb-rabbitmq'
        FLASK_HOST = '127.0.0.1'
        FLASK_PORT = 5000


class RabbitMQSetup:
    """Automated RabbitMQ setup and troubleshooting."""
    
    def __init__(self):
        self.osb_api_url = f"http://{Config.FLASK_HOST}:{Config.FLASK_PORT}"
        self.docker_client = None
        self.setup_docker_client()
    
    def setup_docker_client(self):
        """Initialize Docker client."""
        try:
            self.docker_client = docker.from_env()
            self.docker_client.ping()
            print("✓ Docker client connected successfully")
        except Exception as e:
            print(f"✗ Docker connection failed: {e}")
            print("Please ensure Docker Desktop is running")
            sys.exit(1)
    
    def check_osb_api(self) -> bool:
        """Check if OSB API is running."""
        try:
            response = requests.get(f"{self.osb_api_url}/v2/catalog", timeout=5)
            if response.status_code == 200:
                print("✓ OSB API is running")
                return True
            else:
                print(f"✗ OSB API returned status {response.status_code}")
                return False
        except requests.exceptions.RequestException as e:
            print(f"✗ OSB API is not accessible: {e}")
            return False
    
    def start_osb_api(self):
        """Start the OSB API if not running."""
        print("Starting OSB API...")
        try:
            # Check if app.py exists
            if not os.path.exists('app.py'):
                print("✗ app.py not found in current directory")
                return False
            
            # Start the OSB API in background
            process = subprocess.Popen(
                [sys.executable, 'app.py'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            # Wait a few seconds for startup
            print("Waiting for OSB API to start...")
            time.sleep(5)
            
            # Check if it's running
            if self.check_osb_api():
                print("✓ OSB API started successfully")
                return True
            else:
                print("✗ Failed to start OSB API")
                # Print any error output
                stdout, stderr = process.communicate(timeout=1)
                if stderr:
                    print(f"Error output: {stderr}")
                return False
                
        except Exception as e:
            print(f"✗ Error starting OSB API: {e}")
            return False
    
    def list_rabbitmq_containers(self) -> List[Dict[str, Any]]:
        """List all RabbitMQ containers."""
        containers = []
        try:
            docker_containers = self.docker_client.containers.list(
                all=True,
                filters={'name': Config.CONTAINER_NAME_PREFIX}
            )
            
            for container in docker_containers:
                # Get port mappings
                port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {})
                management_port = None
                amqp_port = None
                
                if '15672/tcp' in port_bindings and port_bindings['15672/tcp']:
                    management_port = int(port_bindings['15672/tcp'][0]['HostPort'])
                if '5672/tcp' in port_bindings and port_bindings['5672/tcp']:
                    amqp_port = int(port_bindings['5672/tcp'][0]['HostPort'])
                
                containers.append({
                    'name': container.name,
                    'id': container.id[:12],
                    'status': container.status,
                    'management_port': management_port,
                    'amqp_port': amqp_port,
                    'management_url': f"http://localhost:{management_port}" if management_port else None
                })
        
        except Exception as e:
            print(f"Error listing containers: {e}")
        
        return containers
    
    def create_rabbitmq_instance(self, instance_id: str = "demo-rabbitmq") -> Optional[Dict[str, Any]]:
        """Create a new RabbitMQ instance."""
        print(f"Creating RabbitMQ instance '{instance_id}'...")
        
        try:
            payload = {
                "service_id": "rabbitmq-service",
                "plan_id": "small-plan",
                "organization_guid": "org-demo",
                "space_guid": "space-demo"
            }
            
            response = requests.put(
                f"{self.osb_api_url}/v2/service_instances/{instance_id}",
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                print(f"✓ RabbitMQ instance '{instance_id}' created successfully")
                if 'dashboard_url' in result:
                    print(f"  Management URL: {result['dashboard_url']}")
                return result
            else:
                print(f"✗ Failed to create instance: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"✗ Error creating RabbitMQ instance: {e}")
            return None
    
    def wait_for_rabbitmq_ready(self, management_url: str, timeout: int = 120) -> bool:
        """Wait for RabbitMQ management interface to be ready."""
        print(f"Waiting for RabbitMQ to be ready at {management_url}...")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                response = requests.get(
                    management_url,
                    auth=(Config.RABBITMQ_DEFAULT_USER, Config.RABBITMQ_DEFAULT_PASS),
                    timeout=5
                )
                if response.status_code == 200:
                    print("✓ RabbitMQ management interface is ready")
                    return True
            except requests.exceptions.RequestException:
                pass
            
            print(".", end="", flush=True)
            time.sleep(2)
        
        print(f"\n✗ RabbitMQ did not become ready within {timeout} seconds")
        return False
    
    def create_service_binding(self, instance_id: str, binding_id: str = "demo-binding") -> Optional[Dict[str, Any]]:
        """Create a service binding to get connection credentials."""
        print(f"Creating service binding '{binding_id}' for instance '{instance_id}'...")
        
        try:
            payload = {
                "service_id": "rabbitmq-service",
                "plan_id": "small-plan"
            }
            
            response = requests.put(
                f"{self.osb_api_url}/v2/service_instances/{instance_id}/service_bindings/{binding_id}",
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                print(f"✓ Service binding '{binding_id}' created successfully")
                return result
            else:
                print(f"✗ Failed to create binding: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"✗ Error creating service binding: {e}")
            return None
    
    def display_access_info(self, containers: List[Dict[str, Any]]):
        """Display access information for RabbitMQ instances."""
        if not containers:
            print("\n📋 No RabbitMQ instances found")
            return
        
        print(f"\n📋 RabbitMQ Instances ({len(containers)} found):")
        print("=" * 80)
        
        for container in containers:
            print(f"\n🐰 Instance: {container['name']}")
            print(f"   Container ID: {container['id']}")
            print(f"   Status: {container['status']}")
            
            if container['management_url']:
                print(f"   🌐 Management Interface: {container['management_url']}")
                print(f"   👤 Username: {Config.RABBITMQ_DEFAULT_USER}")
                print(f"   🔑 Password: {Config.RABBITMQ_DEFAULT_PASS}")
            else:
                print("   ⚠️  Management interface not available")
            
            if container['amqp_port']:
                print(f"   🔌 AMQP Port: {container['amqp_port']}")
                print(f"   📡 AMQP URI: amqp://{Config.RABBITMQ_DEFAULT_USER}:{Config.RABBITMQ_DEFAULT_PASS}@localhost:{container['amqp_port']}")
            
            print(f"   🐳 Docker Command: docker exec -it {container['name']} bash")
    
    def run_diagnostics(self):
        """Run comprehensive diagnostics."""
        print("🔍 Running RabbitMQ Diagnostics...")
        print("=" * 50)
        
        # Check Docker
        print("\n1. Checking Docker...")
        try:
            self.docker_client.ping()
            info = self.docker_client.info()
            print(f"   ✓ Docker is running")
            print(f"   ✓ Containers running: {info.get('ContainersRunning', 0)}")
        except Exception as e:
            print(f"   ✗ Docker issue: {e}")
            return False
        
        # Check OSB API
        print("\n2. Checking OSB API...")
        if not self.check_osb_api():
            print("   Attempting to start OSB API...")
            if not self.start_osb_api():
                print("   ✗ Could not start OSB API")
                return False
        
        # List existing containers
        print("\n3. Checking existing RabbitMQ instances...")
        containers = self.list_rabbitmq_containers()
        
        if containers:
            print(f"   ✓ Found {len(containers)} existing instances")
            self.display_access_info(containers)
            
            # Check if any are accessible
            accessible_count = 0
            for container in containers:
                if container['management_url'] and container['status'] == 'running':
                    if self.wait_for_rabbitmq_ready(container['management_url'], timeout=10):
                        accessible_count += 1
            
            if accessible_count > 0:
                print(f"\n✅ {accessible_count} RabbitMQ instance(s) are ready and accessible!")
                return True
            else:
                print("\n⚠️  Found instances but none are accessible")
        else:
            print("   No existing instances found")
        
        # Create a new instance if none exist or none are accessible
        print("\n4. Creating a new RabbitMQ instance...")
        instance_result = self.create_rabbitmq_instance("auto-demo-rabbitmq")
        
        if not instance_result:
            print("   ✗ Failed to create RabbitMQ instance")
            return False
        
        # Wait for the new instance to be ready
        if 'dashboard_url' in instance_result:
            if self.wait_for_rabbitmq_ready(instance_result['dashboard_url']):
                print(f"\n✅ RabbitMQ is ready at: {instance_result['dashboard_url']}")
                print(f"   Username: {Config.RABBITMQ_DEFAULT_USER}")
                print(f"   Password: {Config.RABBITMQ_DEFAULT_PASS}")
                
                # Create a service binding for connection details
                binding_result = self.create_service_binding("auto-demo-rabbitmq")
                if binding_result and 'credentials' in binding_result:
                    creds = binding_result['credentials']
                    print(f"\n📡 Connection Details:")
                    print(f"   AMQP URI: {creds.get('uri', 'N/A')}")
                    print(f"   Management URL: {creds.get('management_url', 'N/A')}")
                
                return True
        
        print("   ✗ RabbitMQ instance created but not accessible")
        return False
    
    def cleanup_failed_containers(self):
        """Clean up any failed or exited containers."""
        print("🧹 Cleaning up failed containers...")
        
        try:
            containers = self.docker_client.containers.list(
                all=True,
                filters={
                    'name': Config.CONTAINER_NAME_PREFIX,
                    'status': 'exited'
                }
            )
            
            cleaned = 0
            for container in containers:
                try:
                    print(f"   Removing failed container: {container.name}")
                    container.remove(force=True)
                    cleaned += 1
                except Exception as e:
                    print(f"   Failed to remove {container.name}: {e}")
            
            if cleaned > 0:
                print(f"✓ Cleaned up {cleaned} failed containers")
            else:
                print("✓ No failed containers to clean up")
                
        except Exception as e:
            print(f"Error during cleanup: {e}")


def main():
    """Main function."""
    print("🐰 RabbitMQ Setup and Troubleshooting Tool")
    print("=" * 50)
    
    setup = RabbitMQSetup()
    
    # Run diagnostics and setup
    if setup.run_diagnostics():
        print("\n🎉 Success! RabbitMQ is now accessible.")
        print("\nNext steps:")
        print("1. Open the management URL in your browser")
        print("2. Login with the provided credentials")
        print("3. Start creating queues and exchanges!")
    else:
        print("\n❌ Setup failed. Please check the error messages above.")
        print("\nTroubleshooting tips:")
        print("1. Ensure Docker Desktop is running")
        print("2. Check if ports are available (not used by other services)")
        print("3. Try running: docker system prune -f")
        print("4. Restart Docker Desktop and try again")
        
        # Offer to clean up
        response = input("\nWould you like to clean up failed containers? (y/n): ")
        if response.lower().startswith('y'):
            setup.cleanup_failed_containers()


if __name__ == '__main__':
    main()