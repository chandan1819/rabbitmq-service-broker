#!/usr/bin/env python3
"""
Comprehensive test coverage report generator.

This script generates detailed coverage reports and validates test quality.
"""

import sys
import os
import subprocess
import json
import xml.etree.ElementTree as ET
from typing import Dict, List, Any, Optional
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


class CoverageReporter:
    """Generate comprehensive test coverage reports."""
    
    def __init__(self):
        self.project_root = project_root
        self.coverage_threshold = 90.0  # Minimum coverage percentage
        self.coverage_data = {}
        self.test_results = {}
    
    def run_tests_with_coverage(self) -> bool:
        """Run all tests with coverage collection."""
        print("Running tests with coverage collection...")
        
        # Run unit tests with coverage
        unit_cmd = [
            sys.executable, '-m', 'pytest',
            'tests/unit/',
            '--cov=app',
            '--cov-report=term-missing',
            '--cov-report=xml:coverage.xml',
            '--cov-report=html:htmlcov',
            '--cov-report=json:coverage.json',
            '--junit-xml=test-results.xml',
            '-v'
        ]
        
        print("Running unit tests...")
        result = subprocess.run(unit_cmd, capture_output=True, text=True, cwd=self.project_root)
        
        if result.returncode != 0:
            print(f"Unit tests failed with exit code {result.returncode}")
            print("STDOUT:", result.stdout)
            print("STDERR:", result.stderr)
            return False
        
        print("✓ Unit tests completed successfully")
        return True
    
    def load_coverage_data(self) -> bool:
        """Load coverage data from generated reports."""
        coverage_json_path = self.project_root / 'coverage.json'
        
        if not coverage_json_path.exists():
            print("Coverage JSON file not found")
            return False
        
        try:
            with open(coverage_json_path, 'r') as f:
                self.coverage_data = json.load(f)
            print("✓ Coverage data loaded successfully")
            return True
        except Exception as e:
            print(f"Failed to load coverage data: {e}")
            return False
    
    def load_test_results(self) -> bool:
        """Load test results from JUnit XML."""
        test_results_path = self.project_root / 'test-results.xml'
        
        if not test_results_path.exists():
            print("Test results XML file not found")
            return False
        
        try:
            tree = ET.parse(test_results_path)
            root = tree.getroot()
            
            self.test_results = {
                'total': int(root.get('tests', 0)),
                'failures': int(root.get('failures', 0)),
                'errors': int(root.get('errors', 0)),
                'skipped': int(root.get('skipped', 0)),
                'time': float(root.get('time', 0.0))
            }
            
            self.test_results['passed'] = (
                self.test_results['total'] - 
                self.test_results['failures'] - 
                self.test_results['errors'] - 
                self.test_results['skipped']
            )
            
            print("✓ Test results loaded successfully")
            return True
        except Exception as e:
            print(f"Failed to load test results: {e}")
            return False
    
    def analyze_coverage_by_module(self) -> Dict[str, Any]:
        """Analyze coverage by module."""
        if not self.coverage_data:
            return {}
        
        files = self.coverage_data.get('files', {})
        modules = {}
        
        for filepath, file_data in files.items():
            # Extract module name from file path
            if filepath.startswith('app/'):
                module_path = filepath[4:]  # Remove 'app/' prefix
                if module_path.endswith('.py'):
                    module_path = module_path[:-3]  # Remove '.py' suffix
                
                module_parts = module_path.split('/')
                module_name = module_parts[0] if module_parts else 'root'
                
                if module_name not in modules:
                    modules[module_name] = {
                        'files': [],
                        'total_statements': 0,
                        'covered_statements': 0,
                        'missing_lines': []
                    }
                
                modules[module_name]['files'].append(filepath)
                modules[module_name]['total_statements'] += file_data.get('summary', {}).get('num_statements', 0)
                modules[module_name]['covered_statements'] += file_data.get('summary', {}).get('covered_lines', 0)
                modules[module_name]['missing_lines'].extend(file_data.get('missing_lines', []))
        
        # Calculate coverage percentages
        for module_name, module_data in modules.items():
            if module_data['total_statements'] > 0:
                coverage_pct = (module_data['covered_statements'] / module_data['total_statements']) * 100
                module_data['coverage_percentage'] = round(coverage_pct, 2)
            else:
                module_data['coverage_percentage'] = 100.0
        
        return modules
    
    def identify_uncovered_code(self) -> List[Dict[str, Any]]:
        """Identify uncovered code sections."""
        uncovered_sections = []
        
        if not self.coverage_data:
            return uncovered_sections
        
        files = self.coverage_data.get('files', {})
        
        for filepath, file_data in files.items():
            missing_lines = file_data.get('missing_lines', [])
            if missing_lines:
                uncovered_sections.append({
                    'file': filepath,
                    'missing_lines': missing_lines,
                    'missing_count': len(missing_lines),
                    'total_lines': file_data.get('summary', {}).get('num_statements', 0),
                    'coverage_pct': file_data.get('summary', {}).get('percent_covered', 0)
                })
        
        # Sort by number of missing lines (descending)
        uncovered_sections.sort(key=lambda x: x['missing_count'], reverse=True)
        
        return uncovered_sections
    
    def analyze_test_quality(self) -> Dict[str, Any]:
        """Analyze test quality metrics."""
        quality_metrics = {
            'test_count': self.test_results.get('total', 0),
            'pass_rate': 0.0,
            'average_test_time': 0.0,
            'test_categories': {},
            'test_distribution': {}
        }
        
        if self.test_results.get('total', 0) > 0:
            quality_metrics['pass_rate'] = (
                self.test_results.get('passed', 0) / self.test_results.get('total', 1)
            ) * 100
            
            quality_metrics['average_test_time'] = (
                self.test_results.get('time', 0.0) / self.test_results.get('total', 1)
            )
        
        # Analyze test distribution by counting test files
        test_files = list(Path(self.project_root / 'tests').rglob('test_*.py'))
        
        for test_file in test_files:
            category = test_file.parent.name
            if category not in quality_metrics['test_categories']:
                quality_metrics['test_categories'][category] = 0
            quality_metrics['test_categories'][category] += 1
        
        return quality_metrics
    
    def generate_recommendations(self) -> List[str]:
        """Generate recommendations for improving test coverage."""
        recommendations = []
        
        # Check overall coverage
        overall_coverage = self.coverage_data.get('totals', {}).get('percent_covered', 0)
        if overall_coverage < self.coverage_threshold:
            recommendations.append(
                f"Overall coverage ({overall_coverage:.1f}%) is below threshold ({self.coverage_threshold}%). "
                "Add more tests to improve coverage."
            )
        
        # Check module coverage
        modules = self.analyze_coverage_by_module()
        for module_name, module_data in modules.items():
            if module_data['coverage_percentage'] < 85.0:
                recommendations.append(
                    f"Module '{module_name}' has low coverage ({module_data['coverage_percentage']:.1f}%). "
                    f"Consider adding tests for {len(module_data['files'])} files in this module."
                )
        
        # Check for files with many uncovered lines
        uncovered_sections = self.identify_uncovered_code()
        for section in uncovered_sections[:3]:  # Top 3 files with most uncovered lines
            if section['missing_count'] > 10:
                recommendations.append(
                    f"File '{section['file']}' has {section['missing_count']} uncovered lines. "
                    "This file needs significant test coverage improvement."
                )
        
        # Check test quality
        quality = self.analyze_test_quality()
        if quality['pass_rate'] < 95.0:
            recommendations.append(
                f"Test pass rate ({quality['pass_rate']:.1f}%) is below 95%. "
                "Fix failing tests to improve reliability."
            )
        
        if quality['test_count'] < 100:
            recommendations.append(
                f"Total test count ({quality['test_count']}) is relatively low. "
                "Consider adding more comprehensive tests."
            )
        
        return recommendations
    
    def print_coverage_summary(self):
        """Print coverage summary."""
        if not self.coverage_data:
            print("No coverage data available")
            return
        
        totals = self.coverage_data.get('totals', {})
        overall_coverage = totals.get('percent_covered', 0)
        
        print("\n" + "=" * 80)
        print("COVERAGE SUMMARY")
        print("=" * 80)
        
        print(f"Overall Coverage: {overall_coverage:.2f}%")
        print(f"Total Statements: {totals.get('num_statements', 0)}")
        print(f"Covered Statements: {totals.get('covered_lines', 0)}")
        print(f"Missing Statements: {totals.get('missing_lines', 0)}")
        
        # Coverage status
        if overall_coverage >= self.coverage_threshold:
            print(f"✓ Coverage meets threshold ({self.coverage_threshold}%)")
        else:
            print(f"✗ Coverage below threshold ({self.coverage_threshold}%)")
        
        # Module breakdown
        print("\nCoverage by Module:")
        print("-" * 40)
        
        modules = self.analyze_coverage_by_module()
        for module_name, module_data in sorted(modules.items()):
            coverage_pct = module_data['coverage_percentage']
            status = "✓" if coverage_pct >= 85.0 else "✗"
            print(f"{status} {module_name:20} {coverage_pct:6.2f}% ({len(module_data['files'])} files)")
    
    def print_test_summary(self):
        """Print test execution summary."""
        if not self.test_results:
            print("No test results available")
            return
        
        print("\n" + "=" * 80)
        print("TEST EXECUTION SUMMARY")
        print("=" * 80)
        
        print(f"Total Tests: {self.test_results['total']}")
        print(f"Passed: {self.test_results['passed']}")
        print(f"Failed: {self.test_results['failures']}")
        print(f"Errors: {self.test_results['errors']}")
        print(f"Skipped: {self.test_results['skipped']}")
        print(f"Execution Time: {self.test_results['time']:.2f} seconds")
        
        if self.test_results['total'] > 0:
            pass_rate = (self.test_results['passed'] / self.test_results['total']) * 100
            avg_time = self.test_results['time'] / self.test_results['total']
            print(f"Pass Rate: {pass_rate:.2f}%")
            print(f"Average Test Time: {avg_time:.3f} seconds")
        
        # Test quality assessment
        quality = self.analyze_test_quality()
        print(f"\nTest Categories:")
        for category, count in quality['test_categories'].items():
            print(f"  {category}: {count} files")
    
    def print_uncovered_code(self):
        """Print uncovered code analysis."""
        uncovered_sections = self.identify_uncovered_code()
        
        if not uncovered_sections:
            print("\n✓ All code is covered by tests!")
            return
        
        print("\n" + "=" * 80)
        print("UNCOVERED CODE ANALYSIS")
        print("=" * 80)
        
        print(f"Files with uncovered code: {len(uncovered_sections)}")
        
        print("\nTop files needing coverage improvement:")
        print("-" * 60)
        
        for i, section in enumerate(uncovered_sections[:10], 1):
            print(f"{i:2}. {section['file']}")
            print(f"    Missing lines: {section['missing_count']}")
            print(f"    Coverage: {section['coverage_pct']:.1f}%")
            
            # Show some missing line ranges
            missing_lines = section['missing_lines']
            if missing_lines:
                ranges = self._group_consecutive_lines(missing_lines)
                range_strs = [f"{r[0]}-{r[1]}" if r[0] != r[1] else str(r[0]) for r in ranges[:3]]
                if len(ranges) > 3:
                    range_strs.append(f"... and {len(ranges) - 3} more ranges")
                print(f"    Line ranges: {', '.join(range_strs)}")
            print()
    
    def _group_consecutive_lines(self, lines: List[int]) -> List[tuple]:
        """Group consecutive line numbers into ranges."""
        if not lines:
            return []
        
        lines = sorted(lines)
        ranges = []
        start = lines[0]
        end = lines[0]
        
        for line in lines[1:]:
            if line == end + 1:
                end = line
            else:
                ranges.append((start, end))
                start = end = line
        
        ranges.append((start, end))
        return ranges
    
    def print_recommendations(self):
        """Print recommendations for improvement."""
        recommendations = self.generate_recommendations()
        
        if not recommendations:
            print("\n✓ No recommendations - test coverage looks good!")
            return
        
        print("\n" + "=" * 80)
        print("RECOMMENDATIONS FOR IMPROVEMENT")
        print("=" * 80)
        
        for i, recommendation in enumerate(recommendations, 1):
            print(f"{i}. {recommendation}")
            print()
    
    def generate_html_report(self, output_file: str = 'coverage_report.html'):
        """Generate HTML coverage report."""
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Test Coverage Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background-color: #f0f0f0; padding: 20px; border-radius: 5px; }}
                .summary {{ margin: 20px 0; }}
                .module {{ margin: 10px 0; padding: 10px; border-left: 4px solid #ccc; }}
                .high-coverage {{ border-left-color: #4CAF50; }}
                .medium-coverage {{ border-left-color: #ff9800; }}
                .low-coverage {{ border-left-color: #f44336; }}
                .metrics {{ background-color: #f9f9f9; padding: 15px; border-radius: 5px; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Test Coverage Report</h1>
                <p>Generated on: {self._get_timestamp()}</p>
            </div>
        """
        
        if self.coverage_data:
            totals = self.coverage_data.get('totals', {})
            overall_coverage = totals.get('percent_covered', 0)
            
            html_content += f"""
            <div class="summary">
                <h2>Coverage Summary</h2>
                <div class="metrics">
                    <p><strong>Overall Coverage:</strong> {overall_coverage:.2f}%</p>
                    <p><strong>Total Statements:</strong> {totals.get('num_statements', 0)}</p>
                    <p><strong>Covered Statements:</strong> {totals.get('covered_lines', 0)}</p>
                    <p><strong>Missing Statements:</strong> {totals.get('missing_lines', 0)}</p>
                </div>
            </div>
            """
            
            # Module coverage
            modules = self.analyze_coverage_by_module()
            if modules:
                html_content += """
                <div class="summary">
                    <h2>Coverage by Module</h2>
                    <table>
                        <tr>
                            <th>Module</th>
                            <th>Coverage</th>
                            <th>Files</th>
                            <th>Statements</th>
                        </tr>
                """
                
                for module_name, module_data in sorted(modules.items()):
                    coverage_pct = module_data['coverage_percentage']
                    coverage_class = (
                        'high-coverage' if coverage_pct >= 90 else
                        'medium-coverage' if coverage_pct >= 75 else
                        'low-coverage'
                    )
                    
                    html_content += f"""
                        <tr class="{coverage_class}">
                            <td>{module_name}</td>
                            <td>{coverage_pct:.2f}%</td>
                            <td>{len(module_data['files'])}</td>
                            <td>{module_data['total_statements']}</td>
                        </tr>
                    """
                
                html_content += """
                    </table>
                </div>
                """
        
        html_content += """
        </body>
        </html>
        """
        
        with open(output_file, 'w') as f:
            f.write(html_content)
        
        print(f"HTML report generated: {output_file}")
    
    def _get_timestamp(self) -> str:
        """Get current timestamp."""
        from datetime import datetime
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    def run_comprehensive_analysis(self) -> bool:
        """Run comprehensive test coverage analysis."""
        print("Starting comprehensive test coverage analysis...")
        
        # Run tests with coverage
        if not self.run_tests_with_coverage():
            return False
        
        # Load coverage and test data
        if not self.load_coverage_data():
            return False
        
        if not self.load_test_results():
            return False
        
        # Print analysis
        self.print_test_summary()
        self.print_coverage_summary()
        self.print_uncovered_code()
        self.print_recommendations()
        
        # Generate HTML report
        self.generate_html_report()
        
        # Check if coverage meets threshold
        overall_coverage = self.coverage_data.get('totals', {}).get('percent_covered', 0)
        meets_threshold = overall_coverage >= self.coverage_threshold
        
        print("\n" + "=" * 80)
        print("FINAL ASSESSMENT")
        print("=" * 80)
        
        if meets_threshold:
            print("✓ Test coverage analysis PASSED")
            print(f"  Coverage ({overall_coverage:.2f}%) meets threshold ({self.coverage_threshold}%)")
        else:
            print("✗ Test coverage analysis FAILED")
            print(f"  Coverage ({overall_coverage:.2f}%) below threshold ({self.coverage_threshold}%)")
        
        return meets_threshold


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate comprehensive test coverage report')
    parser.add_argument('--threshold', type=float, default=90.0, help='Coverage threshold percentage')
    parser.add_argument('--html-report', help='Generate HTML report to specified file')
    
    args = parser.parse_args()
    
    reporter = CoverageReporter()
    reporter.coverage_threshold = args.threshold
    
    success = reporter.run_comprehensive_analysis()
    
    if args.html_report:
        reporter.generate_html_report(args.html_report)
    
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())