"""Tests for application startup and shutdown functionality."""

import pytest
import os
import sys
from unittest.mock import Mock, patch

# Add project root to path for imports
project_root = os.path.join(os.path.dirname(__file__), '..', '..')
sys.path.insert(0, project_root)

from app.config import Config


class TestConfigurationProfiles:
    """Tests for configuration profile functionality."""
    
    def test_config_validation(self):
        """Test configuration validation."""
        # Test that Config.validate_config() works
        result = Config.validate_config()
        assert isinstance(result, bool)
    
    def test_config_values(self):
        """Test configuration values are accessible."""
        assert hasattr(Config, 'FLASK_HOST')
        assert hasattr(Config, 'FLASK_PORT')
        assert hasattr(Config, 'RABBITMQ_IMAGE')
        assert hasattr(Config, 'OSB_API_VERSION')
    
    def test_container_name_generation(self):
        """Test container name generation."""
        instance_id = "test-instance"
        container_name = Config.get_container_name(instance_id)
        
        assert container_name == f"{Config.CONTAINER_NAME_PREFIX}-{instance_id}"
    
    def test_dashboard_url_generation(self):
        """Test dashboard URL generation."""
        # Test with default port
        url = Config.get_dashboard_url()
        assert url == f"http://localhost:{Config.MANAGEMENT_PORT}"
        
        # Test with custom port
        custom_port = 15673
        url = Config.get_dashboard_url(custom_port)
        assert url == f"http://localhost:{custom_port}"


class TestApplicationEntryPoint:
    """Tests for application entry point functionality."""
    
    def test_app_py_exists(self):
        """Test that app.py exists and is executable."""
        app_py_path = os.path.join(project_root, 'app.py')
        assert os.path.exists(app_py_path)
        assert os.access(app_py_path, os.R_OK)
    
    def test_deploy_py_exists(self):
        """Test that deploy.py exists and is executable."""
        deploy_py_path = os.path.join(project_root, 'deploy.py')
        assert os.path.exists(deploy_py_path)
        assert os.access(deploy_py_path, os.R_OK)
    
    def test_configuration_files_exist(self):
        """Test that configuration files exist."""
        config_dir = os.path.join(project_root, 'config')
        assert os.path.exists(config_dir)
        
        # Check for profile files
        profiles = ['development.env', 'production.env', 'testing.env']
        for profile in profiles:
            profile_path = os.path.join(config_dir, profile)
            assert os.path.exists(profile_path), f"Profile file {profile} not found"
    
    def test_deployment_files_exist(self):
        """Test that deployment files exist."""
        deployment_dir = os.path.join(project_root, 'deployment')
        assert os.path.exists(deployment_dir)
        
        # Check for systemd service file
        systemd_file = os.path.join(deployment_dir, 'systemd', 'rabbitmq-osb-api.service')
        assert os.path.exists(systemd_file)
        
        # Check for Docker files
        docker_compose = os.path.join(deployment_dir, 'docker', 'docker-compose.yml')
        dockerfile = os.path.join(deployment_dir, 'docker', 'Dockerfile')
        assert os.path.exists(docker_compose)
        assert os.path.exists(dockerfile)
        
        # Check for Kubernetes files
        k8s_deployment = os.path.join(deployment_dir, 'kubernetes', 'deployment.yaml')
        k8s_namespace = os.path.join(deployment_dir, 'kubernetes', 'namespace.yaml')
        assert os.path.exists(k8s_deployment)
        assert os.path.exists(k8s_namespace)


class TestConfigurationLoader:
    """Tests for configuration loader functionality."""
    
    def test_config_loader_import(self):
        """Test that config loader can be imported."""
        try:
            from config import ConfigLoader
            assert ConfigLoader is not None
        except ImportError:
            pytest.skip("Config loader not available")
    
    def test_load_env_file(self):
        """Test loading environment file."""
        try:
            from config import ConfigLoader
            
            # Test with non-existent file
            env_vars = ConfigLoader.load_env_file('nonexistent.env')
            assert env_vars == {}
            
            # Test with development profile
            config_dir = os.path.join(project_root, 'config')
            dev_file = os.path.join(config_dir, 'development.env')
            
            if os.path.exists(dev_file):
                env_vars = ConfigLoader.load_env_file(dev_file)
                assert isinstance(env_vars, dict)
                assert 'FLASK_DEBUG' in env_vars
                assert env_vars['FLASK_DEBUG'] == 'true'
        
        except ImportError:
            pytest.skip("Config loader not available")
    
    def test_get_available_profiles(self):
        """Test getting available configuration profiles."""
        try:
            from config import ConfigLoader
            
            config_dir = os.path.join(project_root, 'config')
            profiles = ConfigLoader.get_available_profiles(config_dir)
            
            assert isinstance(profiles, list)
            assert 'development' in profiles
            assert 'production' in profiles
            assert 'testing' in profiles
        
        except ImportError:
            pytest.skip("Config loader not available")
    
    def test_validate_profile(self):
        """Test profile validation."""
        try:
            from config import ConfigLoader
            
            config_dir = os.path.join(project_root, 'config')
            
            # Test valid profiles
            assert ConfigLoader.validate_profile('development', config_dir) is True
            assert ConfigLoader.validate_profile('production', config_dir) is True
            assert ConfigLoader.validate_profile('testing', config_dir) is True
            
            # Test invalid profile
            assert ConfigLoader.validate_profile('nonexistent', config_dir) is False
        
        except ImportError:
            pytest.skip("Config loader not available")


class TestStartupShutdownIntegration:
    """Integration tests for startup and shutdown functionality."""
    
    def test_environment_variables_handling(self):
        """Test environment variable handling."""
        # Save original values
        original_debug = os.environ.get('FLASK_DEBUG')
        original_host = os.environ.get('FLASK_HOST')
        
        try:
            # Test setting environment variables
            os.environ['FLASK_DEBUG'] = 'true'
            os.environ['FLASK_HOST'] = '127.0.0.1'
            
            # Verify they are set
            assert os.environ.get('FLASK_DEBUG') == 'true'
            assert os.environ.get('FLASK_HOST') == '127.0.0.1'
        
        finally:
            # Restore original values
            if original_debug is not None:
                os.environ['FLASK_DEBUG'] = original_debug
            elif 'FLASK_DEBUG' in os.environ:
                del os.environ['FLASK_DEBUG']
            
            if original_host is not None:
                os.environ['FLASK_HOST'] = original_host
            elif 'FLASK_HOST' in os.environ:
                del os.environ['FLASK_HOST']
    
    def test_python_version_check(self):
        """Test Python version compatibility."""
        python_version = sys.version_info
        
        # Should be Python 3.7+
        assert python_version >= (3, 7), f"Python 3.7+ required, found {python_version.major}.{python_version.minor}"
    
    def test_required_modules_importable(self):
        """Test that required modules can be imported."""
        required_modules = [
            'flask',
            'docker',
            'requests',
            'pytest'
        ]
        
        for module_name in required_modules:
            try:
                __import__(module_name)
            except ImportError:
                pytest.fail(f"Required module {module_name} not available")
    
    def test_application_structure(self):
        """Test application directory structure."""
        # Check main directories exist
        directories = [
            'app',
            'tests',
            'config',
            'deployment'
        ]
        
        for directory in directories:
            dir_path = os.path.join(project_root, directory)
            assert os.path.exists(dir_path), f"Directory {directory} not found"
            assert os.path.isdir(dir_path), f"{directory} is not a directory"
    
    def test_requirements_file_exists(self):
        """Test that requirements.txt exists and is readable."""
        requirements_path = os.path.join(project_root, 'requirements.txt')
        assert os.path.exists(requirements_path)
        assert os.access(requirements_path, os.R_OK)
        
        # Check that it contains expected packages
        with open(requirements_path, 'r') as f:
            content = f.read()
            assert 'flask' in content.lower()
            assert 'docker' in content.lower()
            assert 'pytest' in content.lower()


class TestDeploymentConfiguration:
    """Tests for deployment configuration."""
    
    def test_systemd_service_file_format(self):
        """Test systemd service file format."""
        systemd_file = os.path.join(project_root, 'deployment', 'systemd', 'rabbitmq-osb-api.service')
        
        if os.path.exists(systemd_file):
            with open(systemd_file, 'r') as f:
                content = f.read()
                
                # Check for required sections
                assert '[Unit]' in content
                assert '[Service]' in content
                assert '[Install]' in content
                
                # Check for required fields
                assert 'Description=' in content
                assert 'ExecStart=' in content
                assert 'Type=' in content
    
    def test_docker_compose_file_format(self):
        """Test Docker Compose file format."""
        compose_file = os.path.join(project_root, 'deployment', 'docker', 'docker-compose.yml')
        
        if os.path.exists(compose_file):
            with open(compose_file, 'r') as f:
                content = f.read()
                
                # Check for required sections
                assert 'version:' in content
                assert 'services:' in content
                assert 'rabbitmq-osb-api:' in content
    
    def test_dockerfile_format(self):
        """Test Dockerfile format."""
        dockerfile = os.path.join(project_root, 'deployment', 'docker', 'Dockerfile')
        
        if os.path.exists(dockerfile):
            with open(dockerfile, 'r') as f:
                content = f.read()
                
                # Check for required instructions
                assert 'FROM' in content
                assert 'COPY' in content
                assert 'EXPOSE' in content
                assert 'CMD' in content or 'ENTRYPOINT' in content
    
    def test_kubernetes_deployment_format(self):
        """Test Kubernetes deployment file format."""
        k8s_file = os.path.join(project_root, 'deployment', 'kubernetes', 'deployment.yaml')
        
        if os.path.exists(k8s_file):
            with open(k8s_file, 'r') as f:
                content = f.read()
                
                # Check for required Kubernetes resources
                assert 'apiVersion:' in content
                assert 'kind: Deployment' in content
                assert 'kind: Service' in content
                assert 'metadata:' in content
                assert 'spec:' in content