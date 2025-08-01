"""Configuration profile loader utility."""

import os
from typing import Dict, Optional


class ConfigLoader:
    """Utility class for loading configuration profiles."""
    
    @staticmethod
    def load_env_file(filepath: str) -> Dict[str, str]:
        """
        Load environment variables from a .env file.
        
        Args:
            filepath: Path to the .env file
            
        Returns:
            Dictionary of environment variables
        """
        env_vars = {}
        
        if not os.path.exists(filepath):
            return env_vars
        
        try:
            with open(filepath, 'r') as f:
                for line in f:
                    line = line.strip()
                    
                    # Skip empty lines and comments
                    if not line or line.startswith('#'):
                        continue
                    
                    # Parse key=value pairs
                    if '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip()
                        
                        # Remove quotes if present
                        if value.startswith('"') and value.endswith('"'):
                            value = value[1:-1]
                        elif value.startswith("'") and value.endswith("'"):
                            value = value[1:-1]
                        
                        env_vars[key] = value
        
        except Exception as e:
            print(f"Warning: Could not load environment file {filepath}: {e}")
        
        return env_vars
    
    @staticmethod
    def load_profile(profile: str, config_dir: str = None) -> Dict[str, str]:
        """
        Load configuration profile from environment file.
        
        Args:
            profile: Profile name (development, production, testing)
            config_dir: Directory containing configuration files
            
        Returns:
            Dictionary of environment variables for the profile
        """
        if config_dir is None:
            config_dir = os.path.join(os.path.dirname(__file__))
        
        profile_file = os.path.join(config_dir, f"{profile}.env")
        return ConfigLoader.load_env_file(profile_file)
    
    @staticmethod
    def apply_profile(profile: str, config_dir: str = None, override: bool = False):
        """
        Apply configuration profile to current environment.
        
        Args:
            profile: Profile name to apply
            config_dir: Directory containing configuration files
            override: Whether to override existing environment variables
        """
        env_vars = ConfigLoader.load_profile(profile, config_dir)
        
        for key, value in env_vars.items():
            if override or key not in os.environ:
                os.environ[key] = value
    
    @staticmethod
    def get_available_profiles(config_dir: str = None) -> list:
        """
        Get list of available configuration profiles.
        
        Args:
            config_dir: Directory containing configuration files
            
        Returns:
            List of available profile names
        """
        if config_dir is None:
            config_dir = os.path.join(os.path.dirname(__file__))
        
        profiles = []
        
        if os.path.exists(config_dir):
            for filename in os.listdir(config_dir):
                if filename.endswith('.env') and not filename.startswith('.'):
                    profile_name = filename[:-4]  # Remove .env extension
                    profiles.append(profile_name)
        
        return sorted(profiles)
    
    @staticmethod
    def validate_profile(profile: str, config_dir: str = None) -> bool:
        """
        Validate that a configuration profile exists and is valid.
        
        Args:
            profile: Profile name to validate
            config_dir: Directory containing configuration files
            
        Returns:
            True if profile is valid, False otherwise
        """
        available_profiles = ConfigLoader.get_available_profiles(config_dir)
        return profile in available_profiles
    
    @staticmethod
    def print_profile_info(profile: str, config_dir: str = None):
        """
        Print information about a configuration profile.
        
        Args:
            profile: Profile name
            config_dir: Directory containing configuration files
        """
        if not ConfigLoader.validate_profile(profile, config_dir):
            print(f"Profile '{profile}' not found")
            return
        
        env_vars = ConfigLoader.load_profile(profile, config_dir)
        
        print(f"Configuration Profile: {profile}")
        print("-" * 40)
        
        if not env_vars:
            print("No configuration variables found")
            return
        
        # Group variables by category
        categories = {
            'Flask': ['FLASK_HOST', 'FLASK_PORT', 'FLASK_DEBUG'],
            'Logging': ['LOG_LEVEL', 'LOG_FORMAT'],
            'RabbitMQ': ['RABBITMQ_IMAGE', 'RABBITMQ_DEFAULT_USER', 'RABBITMQ_DEFAULT_PASS'],
            'Ports': ['MANAGEMENT_PORT', 'AMQP_PORT'],
            'Container': ['CONTAINER_NAME_PREFIX'],
            'OSB API': ['OSB_API_VERSION', 'SERVICE_ID', 'PLAN_ID'],
            'Features': ['ENABLE_CORS', 'ENABLE_REQUEST_LOGGING', 'ENABLE_PERFORMANCE_METRICS'],
            'Other': []
        }
        
        # Categorize variables
        categorized = {cat: [] for cat in categories}
        uncategorized = []
        
        for key, value in env_vars.items():
            found_category = False
            for category, keys in categories.items():
                if key in keys:
                    categorized[category].append((key, value))
                    found_category = True
                    break
            
            if not found_category:
                uncategorized.append((key, value))
        
        # Add uncategorized to 'Other'
        categorized['Other'] = uncategorized
        
        # Print categorized variables
        for category, vars_list in categorized.items():
            if vars_list:
                print(f"\n{category}:")
                for key, value in vars_list:
                    # Mask sensitive values
                    if 'pass' in key.lower() or 'secret' in key.lower() or 'token' in key.lower():
                        display_value = '*' * len(value) if value else ''
                    else:
                        display_value = value
                    print(f"  {key} = {display_value}")


def main():
    """Command-line interface for configuration loader."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Configuration Profile Manager')
    parser.add_argument('--list', action='store_true', help='List available profiles')
    parser.add_argument('--info', help='Show information about a profile')
    parser.add_argument('--validate', help='Validate a profile')
    
    args = parser.parse_args()
    
    if args.list:
        profiles = ConfigLoader.get_available_profiles()
        print("Available configuration profiles:")
        for profile in profiles:
            print(f"  - {profile}")
    
    elif args.info:
        ConfigLoader.print_profile_info(args.info)
    
    elif args.validate:
        if ConfigLoader.validate_profile(args.validate):
            print(f"✓ Profile '{args.validate}' is valid")
        else:
            print(f"✗ Profile '{args.validate}' is not valid")
    
    else:
        parser.print_help()


if __name__ == '__main__':
    main()