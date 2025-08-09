#!/usr/bin/env python
"""
Test Runner Script - Runs all tests for the trading bot system.

This script provides a convenient way to run all or selected tests for
the trading bot, including unit tests, integration tests, and end-to-end tests.
"""

import os
import sys
import argparse
import subprocess
import time
from datetime import datetime

def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Run tests for the trading bot')
    
    parser.add_argument('--unit', action='store_true',
                       help='Run unit tests')
    
    parser.add_argument('--integration', action='store_true',
                       help='Run integration tests')
    
    parser.add_argument('--performance', action='store_true',
                       help='Run performance tests')
    
    parser.add_argument('--all', action='store_true',
                       help='Run all tests')
    
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Verbose output')
    
    parser.add_argument('--xml', action='store_true',
                       help='Generate XML test reports')
    
    parser.add_argument('--module', type=str,
                       help='Run tests for a specific module')
    
    parser.add_argument('--jobs', '-j', type=int, default=0,
                       help='Number of parallel jobs')
    
    return parser.parse_args()

def run_tests(test_type, module=None, verbose=False, xml=False, jobs=0):
    """Run the specified tests."""
    start_time = time.time()
    
    # Base pytest command
    cmd = ['pytest']
    
    # Add verbosity
    if verbose:
        cmd.extend(['-v'])
    else:
        cmd.extend(['-v'])  # Always show at least test names
        
    # Add parallelism if requested
    if jobs > 0:
        cmd.extend([f'-n={jobs}'])
    
    # Add XML report generation if requested
    if xml:
        report_dir = 'test-reports'
        os.makedirs(report_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        cmd.extend([f'--junitxml={report_dir}/{test_type}_{timestamp}.xml'])
    
    # Add test type marker
    if test_type == 'unit':
        cmd.extend(['-m', 'not integration and not performance'])
    elif test_type == 'integration':
        cmd.extend(['-m', 'integration and not performance'])
    elif test_type == 'performance':
        cmd.extend(['-m', 'performance'])
    
    # Add specific module if provided
    if module:
        cmd.append(f'tests/{module}')
    else:
        if test_type == 'unit':
            cmd.append('tests/unit/')
        elif test_type == 'integration':
            cmd.append('tests/integration/')
        elif test_type == 'performance':
            cmd.append('tests/performance/')
        elif test_type == 'all':
            cmd.append('tests/')
    
    # Print the command being run
    print(f"Running command: {' '.join(cmd)}")
    
    # Run the tests
    result = subprocess.run(cmd)
    
    # Report time taken
    duration = time.time() - start_time
    print(f"\nTests completed in {duration:.2f} seconds")
    
    return result.returncode

def main():
    """Main entry point."""
    args = parse_args()
    
    # Default to running all tests if no specific test type is specified
    if not (args.unit or args.integration or args.performance or args.all):
        args.all = True
    
    exit_code = 0
    
    # Run the requested tests
    if args.all or args.unit:
        print("\n*** Running Unit Tests ***\n")
        unit_result = run_tests('unit', args.module, args.verbose, args.xml, args.jobs)
        exit_code = max(exit_code, unit_result)
    
    if args.all or args.integration:
        print("\n*** Running Integration Tests ***\n")
        integration_result = run_tests('integration', args.module, args.verbose, args.xml, args.jobs)
        exit_code = max(exit_code, integration_result)
    
    if args.all or args.performance:
        print("\n*** Running Performance Tests ***\n")
        performance_result = run_tests('performance', args.module, args.verbose, args.xml, args.jobs)
        exit_code = max(exit_code, performance_result)
    
    # Return overall status
    return exit_code

if __name__ == "__main__":
    sys.exit(main())