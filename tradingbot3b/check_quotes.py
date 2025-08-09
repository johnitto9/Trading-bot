#!/usr/bin/env python3
"""Find unmatched triple quotes"""

with open("core/analysis/sentiment/advanced_analyzer.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

in_docstring = False
docstring_start = 0

for i, line in enumerate(lines, 1):
    if '"""' in line:
        count = line.count('"""')
        print(f"Line {i:4d}: {count} triple-quotes -> {line.rstrip()}")
        
        if count % 2 == 1:  # Odd number means toggle state
            if not in_docstring:
                in_docstring = True
                docstring_start = i
                print(f"         ↳ Starting docstring at line {i}")
            else:
                in_docstring = False
                print(f"         ↳ Ending docstring (started at line {docstring_start})")

if in_docstring:
    print(f"\n❌ ERROR: Docstring started at line {docstring_start} was never closed!")
else:
    print(f"\n✅ All docstrings appear to be balanced")