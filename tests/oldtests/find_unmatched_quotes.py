#!/usr/bin/env python3

import re

def find_unmatched_quotes(file_path):
    with open(file_path, 'r') as f:
        content = f.read()
        lines = content.splitlines()
    
    # Find all triple quote positions
    pattern = r'"""'
    matches = []
    
    for line_num, line in enumerate(lines, 1):
        for match in re.finditer(pattern, line):
            matches.append((line_num, match.start(), line.strip()))
    
    print(f"Found {len(matches)} triple quotes:")
    
    # Show all matches
    for i, (line_num, pos, line_content) in enumerate(matches):
        status = "OPEN" if i % 2 == 0 else "CLOSE"
        print(f"{i+1:2d}. Line {line_num:4d}, pos {pos:2d}: {status:<5} | {line_content}")
    
    if len(matches) % 2 != 0:
        print(f"\nERROR: Odd number of quotes ({len(matches)}). Last unmatched:")
        line_num, pos, line_content = matches[-1]
        print(f"Line {line_num}: {line_content}")
        
        # Show context around unmatched quote
        print("\nContext around unmatched quote:")
        start = max(0, line_num - 5)
        end = min(len(lines), line_num + 5)
        for i in range(start, end):
            prefix = ">>>" if i == line_num - 1 else "   "
            print(f"{prefix} {i+1:4d}: {lines[i]}")

if __name__ == "__main__":
    find_unmatched_quotes("/mnt/c/Users/jamor/Downloads/tradingbot3/core/analysis/sentiment/advanced_analyzer.py")