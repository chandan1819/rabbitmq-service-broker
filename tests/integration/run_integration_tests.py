#!/usr/bin/env python3
"""
Integration test runner with comprehensive reporting.

This script runs all integration tests and provides detailed reporting
on test results, performance metrics, and Docker container status.
"""

import sys
import os
import subprocess
import time
import json
import docker
from typing import Dict, List, Any, Optional

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from app.config import Config


class IntegrationTestRunner:
    """Runner for integration tests with comprehensive reporting."""
    
    def __init__(self):
        self.docker_client = None
        self.test_results = {}
        self.start_time = None
        self.end_time = None
        
    def setup_docker(self) -> bool:
        """Setup Docker client and verify connectivity."""
        try:
            self.docker_client = docker.from_env()
            self.docker_client.ping()
            print("✓ Docker connection established")
            return True
        except Exception as e:
            print(f"✗ Docker connection failed: {e}")
            return False
    
    def cleanup_test_containers(self):
        """Clean up any existing test containers."""
        if not self.docker_client:
            return
        
        try:
            containers = self.docker_client.containers.list(
                all=True,
                filters={'name': Config.CONTAINER_NAME_PREFIX}
            )
            
            if containers:
                print(f"Cleaning up {len(containers)} existing test containers...")
                for container in containers:
                    try:
                        if container.status == 'running':
                            container.stop(timeout=5)
                        container.remove(force=True)
                        print(f"  ✓ Removed {container.name}")
                    except Exception as e:
                        print(f"  ✗ Failed to remove {container.name}: {e}")
            else:
                print("✓ No existing test containers to clean up")
                
        except Exception as e:
            print(f"✗ Container cleanup failed: {e}")
    
    def run_test_suite(self, test_pattern: Optional[str] = None) -> Dict[str, Any]:
        """Run integration test suite with specified pattern."""
        test_dir = os.path.dirname(__file__)
        
        # Build pytest command
        cmd = [
            sys.executable, '-m', 'pytest',
            test_dir,
            '-v',
            '--tb=short',
            '--json-report',
            '--json-report-file=test_results.json'
        ]
        
        if test_pattern:
            cmd.extend(['-k', test_pattern])
        
        print(f"Running integration tests with command: {' '.join(cmd)}")
        print("-" * 80)
        
        # Run tests
        self.start_time = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.end_time = time.time()
        
        # Parse results
        test_results = {
            'exit_code': result.returncode,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'duration': self.end_time - self.start_time
        }
        
        # Try to load JSON report if available
        json_report_path = 'test_results.json'
        if os.path.exists(json_report_path):
            try:
                with open(json_report_path, 'r') as f:
                    json_report = json.load(f)
                test_results['json_report'] = json_report
                os.remove(json_report_path)  # Clean up
            except Exception as e:
                print(f"Warning: Could not parse JSON report: {e}")
        
        return test_results
    
    def print_test_summary(self, results: Dict[str, Any]):
        """Print comprehensive test summary."""
        print("\n" + "=" * 80)
        print("INTEGRATION TEST SUMMARY")
        print("=" * 80)
        
        # Basic results
        exit_code = results['exit_code']
        duration = results['duration']
        
        print(f"Exit Code: {exit_code}")
        print(f"Duration: {duration:.2f} seconds")
        
        # JSON report analysis
        if 'json_report' in results:
            report = results['json_report']
            summary = report.get('summary', {})
            
            print(f"\nTest Results:")
            print(f"  Total: {summary.get('total', 0)}")
            print(f"  Passed: {summary.get('passed', 0)}")
            print(f"  Failed: {summary.get('failed', 0)}")
            print(f"  Skipped: {summary.get('skipped', 0)}")
            print(f"  Errors: {summary.get('error', 0)}")
            
            # Test details
            if 'tests' in report:
                failed_tests = [t for t in report['tests'] if t['outcome'] == 'failed']
                if failed_tests:
                    print(f"\nFailed Tests:")
                    for test in failed_tests:
                        print(f"  ✗ {test['nodeid']}")
                        if 'call' in test and 'longrepr' in test['call']:
                            print(f"    {test['call']['longrepr'][:100]}...")
                
                skipped_tests = [t for t in report['tests'] if t['outcome'] == 'skipped']
                if skipped_tests:
                    print(f"\nSkipped Tests:")
                    for test in skipped_tests:
                        print(f"  - {test['nodeid']}")
                        if 'call' in test and 'longrepr' in test['call']:
                            print(f"    Reason: {test['call']['longrepr']}")
        
        # Docker status
        self.print_docker_status()
        
        # Performance metrics
        self.print_performance_metrics(results)
        
        print("\n" + "=" * 80)
    
    def print_docker_status(self):
        """Print Docker container status."""
        if not self.docker_client:
            return
        
        try:
            print(f"\nDocker Status:")
            
            # List all containers with our prefix
            containers = self.docker_client.containers.list(
                all=True,
                filters={'name': Config.CONTAINER_NAME_PREFIX}
            )
            
            if containers:
                print(f"  Test containers found: {len(containers)}")
                for container in containers:
                    print(f"    {container.name}: {container.status}")
            else:
                print("  ✓ No test containers remaining")
            
            # Docker system info
            info = self.docker_client.info()
            print(f"  Docker version: {info.get('ServerVersion', 'Unknown')}")
            print(f"  Containers running: {info.get('ContainersRunning', 0)}")
            print(f"  Images: {info.get('Images', 0)}")
            
        except Exception as e:
            print(f"  ✗ Could not get Docker status: {e}")
    
    def print_performance_metrics(self, results: Dict[str, Any]):
        """Print performance metrics from test results."""
        if 'json_report' not in results:
            return
        
        report = results['json_report']
        if 'tests' not in report:
            return
        
        print(f"\nPerformance Metrics:")
        
        # Find performance-related tests
        perf_tests = [t for t in report['tests'] if 'performance' in t['nodeid'].lower()]
        
        if perf_tests:
            total_perf_time = sum(t.get('duration', 0) for t in perf_tests)
            avg_perf_time = total_perf_time / len(perf_tests) if perf_tests else 0
            
            print(f"  Performance tests: {len(perf_tests)}")
            print(f"  Total performance test time: {total_perf_time:.2f}s")
            print(f"  Average performance test time: {avg_perf_time:.2f}s")
            
            # Find slowest tests
            slowest_tests = sorted(perf_tests, key=lambda x: x.get('duration', 0), reverse=True)[:3]
            if slowest_tests:
                print(f"  Slowest performance tests:")
                for test in slowest_tests:
                    duration = test.get('duration', 0)
                    test_name = test['nodeid'].split('::')[-1]
                    print(f"    {test_name}: {duration:.2f}s")
        
        # Overall test timing
        all_tests = [t for t in report['tests'] if t.get('duration')]
        if all_tests:
            total_test_time = sum(t['duration'] for t in all_tests)
            avg_test_time = total_test_time / len(all_tests)
            slowest_overall = max(all_tests, key=lambda x: x.get('duration', 0))
            
            print(f"  Total test execution time: {total_test_time:.2f}s")
            print(f"  Average test time: {avg_test_time:.2f}s")
            print(f"  Slowest test: {slowest_overall['nodeid'].split('::')[-1]} ({slowest_overall.get('duration', 0):.2f}s)")
    
    def run_specific_test_categories(self):
        """Run specific categories of integration tests."""
        categories = {
            'compliance': 'test_osb_compliance.py',
            'end_to_end': 'test_end_to_end.py',
            'docker': 'test_docker_integration.py',
            'api': 'test_osb_api_integration.py',
            'errors': 'test_error_scenarios.py',
            'performance': 'test_performance.py'
        }
        
        print("Available test categories:")
        for key, filename in categories.items():
            print(f"  {key}: {filename}")
        
        print("\nRunning all categories...")
        
        overall_results = {}
        for category, filename in categories.items():
            print(f"\n{'='*20} Running {category.upper()} tests {'='*20}")
            
            results = self.run_test_suite(filename)
            overall_results[category] = results
            
            # Quick summary for this category
            exit_code = results['exit_code']
            duration = results['duration']
            status = "PASSED" if exit_code == 0 else "FAILED"
            print(f"{category.upper()} tests {status} in {duration:.2f}s")
        
        return overall_results
    
    def generate_html_report(self, results: Dict[str, Any], output_file: str = 'integration_test_report.html'):
        """Generate HTML report of test results."""
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Integration Test Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background-color: #f0f0f0; padding: 20px; border-radius: 5px; }}
                .summary {{ margin: 20px 0; }}
                .test-result {{ margin: 10px 0; padding: 10px; border-left: 4px solid #ccc; }}
                .passed {{ border-left-color: #4CAF50; }}
                .failed {{ border-left-color: #f44336; }}
                .skipped {{ border-left-color: #ff9800; }}
                .metrics {{ background-color: #f9f9f9; padding: 15px; border-radius: 5px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Integration Test Report</h1>
                <p>Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p>Duration: {results.get('duration', 0):.2f} seconds</p>
            </div>
            
            <div class="summary">
                <h2>Summary</h2>
                <p>Exit Code: {results.get('exit_code', 'Unknown')}</p>
        """
        
        if 'json_report' in results:
            report = results['json_report']
            summary = report.get('summary', {})
            
            html_content += f"""
                <div class="metrics">
                    <h3>Test Metrics</h3>
                    <ul>
                        <li>Total: {summary.get('total', 0)}</li>
                        <li>Passed: {summary.get('passed', 0)}</li>
                        <li>Failed: {summary.get('failed', 0)}</li>
                        <li>Skipped: {summary.get('skipped', 0)}</li>
                        <li>Errors: {summary.get('error', 0)}</li>
                    </ul>
                </div>
            """
        
        html_content += """
            </div>
        </body>
        </html>
        """
        
        with open(output_file, 'w') as f:
            f.write(html_content)
        
        print(f"HTML report generated: {output_file}")


def main():
    """Main entry point for integration test runner."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Run integration tests with comprehensive reporting')
    parser.add_argument('--pattern', '-k', help='Test pattern to match')
    parser.add_argument('--category', '-c', help='Test category to run (compliance, end_to_end, docker, api, errors, performance)')
    parser.add_argument('--no-cleanup', action='store_true', help='Skip container cleanup before tests')
    parser.add_argument('--html-report', help='Generate HTML report to specified file')
    
    args = parser.parse_args()
    
    runner = IntegrationTestRunner()
    
    # Setup Docker
    if not runner.setup_docker():
        print("Docker is required for integration tests. Please start Docker and try again.")
        sys.exit(1)
    
    # Cleanup containers unless disabled
    if not args.no_cleanup:
        runner.cleanup_test_containers()
    
    # Run tests
    if args.category:
        # Run specific category
        test_pattern = f"test_{args.category}"
        results = runner.run_test_suite(test_pattern)
    elif args.pattern:
        # Run with pattern
        results = runner.run_test_suite(args.pattern)
    else:
        # Run all tests
        results = runner.run_test_suite()
    
    # Print summary
    runner.print_test_summary(results)
    
    # Generate HTML report if requested
    if args.html_report:
        runner.generate_html_report(results, args.html_report)
    
    # Final cleanup
    runner.cleanup_test_containers()
    
    # Exit with test result code
    sys.exit(results['exit_code'])


if __name__ == '__main__':
    main()