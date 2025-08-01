#!/usr/bin/env python3
"""
Validation script for integration tests.

This script validates that all integration test files are properly structured,
can be imported, and have the expected test classes and methods.
"""

import sys
import os
import importlib.util
import inspect
from typing import List, Dict, Any

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


class TestValidator:
    """Validator for integration test structure and content."""
    
    def __init__(self):
        self.test_dir = os.path.dirname(__file__)
        self.validation_results = {}
    
    def find_test_files(self) -> List[str]:
        """Find all test files in the integration directory."""
        test_files = []
        for filename in os.listdir(self.test_dir):
            if filename.startswith('test_') and filename.endswith('.py'):
                test_files.append(filename)
        return sorted(test_files)
    
    def validate_test_file(self, filename: str) -> Dict[str, Any]:
        """Validate a single test file."""
        filepath = os.path.join(self.test_dir, filename)
        module_name = filename[:-3]  # Remove .py extension
        
        result = {
            'filename': filename,
            'importable': False,
            'test_classes': [],
            'test_methods': [],
            'fixtures': [],
            'errors': []
        }
        
        try:
            # Try to import the module
            spec = importlib.util.spec_from_file_location(module_name, filepath)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            result['importable'] = True
            
            # Find test classes and methods
            for name, obj in inspect.getmembers(module):
                if inspect.isclass(obj) and name.startswith('Test'):
                    result['test_classes'].append(name)
                    
                    # Find test methods in the class
                    for method_name, method_obj in inspect.getmembers(obj):
                        if inspect.ismethod(method_obj) or inspect.isfunction(method_obj):
                            if method_name.startswith('test_'):
                                result['test_methods'].append(f"{name}.{method_name}")
                
                elif inspect.isfunction(obj) and name.startswith('test_'):
                    result['test_methods'].append(name)
                
                elif hasattr(obj, '_pytestfixturefunction'):
                    result['fixtures'].append(name)
        
        except Exception as e:
            result['errors'].append(str(e))
        
        return result
    
    def validate_all_tests(self) -> Dict[str, Any]:
        """Validate all test files."""
        test_files = self.find_test_files()
        
        overall_result = {
            'total_files': len(test_files),
            'importable_files': 0,
            'total_test_classes': 0,
            'total_test_methods': 0,
            'total_fixtures': 0,
            'files_with_errors': 0,
            'file_results': {}
        }
        
        for filename in test_files:
            result = self.validate_test_file(filename)
            overall_result['file_results'][filename] = result
            
            if result['importable']:
                overall_result['importable_files'] += 1
            
            overall_result['total_test_classes'] += len(result['test_classes'])
            overall_result['total_test_methods'] += len(result['test_methods'])
            overall_result['total_fixtures'] += len(result['fixtures'])
            
            if result['errors']:
                overall_result['files_with_errors'] += 1
        
        return overall_result
    
    def print_validation_report(self, results: Dict[str, Any]):
        """Print comprehensive validation report."""
        print("=" * 80)
        print("INTEGRATION TEST VALIDATION REPORT")
        print("=" * 80)
        
        print(f"Total test files: {results['total_files']}")
        print(f"Importable files: {results['importable_files']}")
        print(f"Files with errors: {results['files_with_errors']}")
        print(f"Total test classes: {results['total_test_classes']}")
        print(f"Total test methods: {results['total_test_methods']}")
        print(f"Total fixtures: {results['total_fixtures']}")
        
        print("\nFile Details:")
        print("-" * 40)
        
        for filename, file_result in results['file_results'].items():
            status = "✓" if file_result['importable'] else "✗"
            print(f"{status} {filename}")
            
            if file_result['test_classes']:
                print(f"    Test classes: {', '.join(file_result['test_classes'])}")
            
            if file_result['test_methods']:
                print(f"    Test methods: {len(file_result['test_methods'])}")
                # Show first few methods as examples
                example_methods = file_result['test_methods'][:3]
                if len(file_result['test_methods']) > 3:
                    example_methods.append(f"... and {len(file_result['test_methods']) - 3} more")
                print(f"      Examples: {', '.join(example_methods)}")
            
            if file_result['fixtures']:
                print(f"    Fixtures: {', '.join(file_result['fixtures'])}")
            
            if file_result['errors']:
                print(f"    Errors:")
                for error in file_result['errors']:
                    print(f"      - {error}")
            
            print()
        
        # Validation summary
        print("Validation Summary:")
        print("-" * 20)
        
        if results['files_with_errors'] == 0:
            print("✓ All test files are valid and importable")
        else:
            print(f"✗ {results['files_with_errors']} files have errors")
        
        if results['total_test_methods'] > 0:
            print(f"✓ Found {results['total_test_methods']} test methods across {results['total_test_classes']} test classes")
        else:
            print("✗ No test methods found")
        
        print("=" * 80)
    
    def validate_test_coverage(self) -> Dict[str, Any]:
        """Validate test coverage of different scenarios."""
        expected_test_categories = {
            'osb_compliance': ['test_osb_compliance.py'],
            'end_to_end': ['test_end_to_end.py'],
            'docker_integration': ['test_docker_integration.py'],
            'api_integration': ['test_osb_api_integration.py'],
            'error_scenarios': ['test_error_scenarios.py'],
            'performance': ['test_performance.py']
        }
        
        test_files = self.find_test_files()
        coverage_result = {
            'expected_categories': len(expected_test_categories),
            'covered_categories': 0,
            'missing_categories': [],
            'extra_files': []
        }
        
        # Check coverage
        all_expected_files = set()
        for category, files in expected_test_categories.items():
            all_expected_files.update(files)
            
            if any(f in test_files for f in files):
                coverage_result['covered_categories'] += 1
            else:
                coverage_result['missing_categories'].append(category)
        
        # Find extra files
        for test_file in test_files:
            if test_file not in all_expected_files and not test_file.startswith('__'):
                coverage_result['extra_files'].append(test_file)
        
        return coverage_result
    
    def check_required_dependencies(self) -> Dict[str, Any]:
        """Check if required dependencies are available."""
        required_modules = [
            'pytest',
            'docker',
            'requests',
            'jsonschema',
            'psutil',
            'flask'
        ]
        
        dependency_result = {
            'total_required': len(required_modules),
            'available': 0,
            'missing': [],
            'versions': {}
        }
        
        for module_name in required_modules:
            try:
                module = importlib.import_module(module_name)
                dependency_result['available'] += 1
                
                # Try to get version
                if hasattr(module, '__version__'):
                    dependency_result['versions'][module_name] = module.__version__
                elif hasattr(module, 'version'):
                    dependency_result['versions'][module_name] = module.version
                else:
                    dependency_result['versions'][module_name] = 'Unknown'
                    
            except ImportError:
                dependency_result['missing'].append(module_name)
        
        return dependency_result
    
    def run_full_validation(self):
        """Run complete validation suite."""
        print("Running integration test validation...")
        print()
        
        # Validate test structure
        test_results = self.validate_all_tests()
        self.print_validation_report(test_results)
        
        # Check test coverage
        print("\nTest Coverage Analysis:")
        print("-" * 30)
        coverage_results = self.validate_test_coverage()
        
        print(f"Expected test categories: {coverage_results['expected_categories']}")
        print(f"Covered categories: {coverage_results['covered_categories']}")
        
        if coverage_results['missing_categories']:
            print(f"Missing categories: {', '.join(coverage_results['missing_categories'])}")
        else:
            print("✓ All expected test categories are covered")
        
        if coverage_results['extra_files']:
            print(f"Extra test files: {', '.join(coverage_results['extra_files'])}")
        
        # Check dependencies
        print("\nDependency Check:")
        print("-" * 20)
        dep_results = self.check_required_dependencies()
        
        print(f"Required dependencies: {dep_results['total_required']}")
        print(f"Available dependencies: {dep_results['available']}")
        
        if dep_results['missing']:
            print(f"Missing dependencies: {', '.join(dep_results['missing'])}")
        else:
            print("✓ All required dependencies are available")
        
        print("\nAvailable versions:")
        for module, version in dep_results['versions'].items():
            print(f"  {module}: {version}")
        
        # Overall validation result
        print("\n" + "=" * 80)
        print("OVERALL VALIDATION RESULT")
        print("=" * 80)
        
        issues = []
        if test_results['files_with_errors'] > 0:
            issues.append(f"{test_results['files_with_errors']} files have import errors")
        
        if test_results['total_test_methods'] == 0:
            issues.append("No test methods found")
        
        if coverage_results['missing_categories']:
            issues.append(f"Missing test categories: {', '.join(coverage_results['missing_categories'])}")
        
        if dep_results['missing']:
            issues.append(f"Missing dependencies: {', '.join(dep_results['missing'])}")
        
        if issues:
            print("✗ VALIDATION FAILED")
            print("Issues found:")
            for issue in issues:
                print(f"  - {issue}")
            return False
        else:
            print("✓ VALIDATION PASSED")
            print("All integration tests are properly structured and ready to run.")
            return True


def main():
    """Main entry point for test validation."""
    validator = TestValidator()
    success = validator.run_full_validation()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()