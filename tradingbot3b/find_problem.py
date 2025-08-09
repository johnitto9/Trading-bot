#!/usr/bin/env python3
"""Find the exact location of the unmatched quote"""

import ast

# Read the file
with open("core/analysis/sentiment/advanced_analyzer.py", "r", encoding="utf-8") as f:
    content = f.read()

# Split into lines
lines = content.split('\n')

# Try binary search to find the problem
def test_lines(end_line):
    test_content = '\n'.join(lines[:end_line])
    try:
        ast.parse(test_content)
        return True
    except SyntaxError:
        return False

# Binary search
low = 1
high = len(lines)
last_good = 0

print(f"Binary search through {len(lines)} lines to find the problem...")

while low <= high:
    mid = (low + high) // 2
    print(f"Testing lines 1-{mid}...", end=" ")
    
    if test_lines(mid):
        print("✅ OK")
        last_good = mid
        low = mid + 1
    else:
        print("❌ Problem here")
        high = mid - 1

print(f"\nResult: Last good line = {last_good}")
print(f"Problem likely between lines {last_good} and {last_good + 10}")

# Show the problem area
start = max(0, last_good - 5)
end = min(len(lines), last_good + 10)

print(f"\nContext around the problem:")
for i in range(start, end):
    if i < len(lines):
        marker = ">>> " if i == last_good else "    "
        print(f"{marker}{i+1:4d}: {repr(lines[i])}")