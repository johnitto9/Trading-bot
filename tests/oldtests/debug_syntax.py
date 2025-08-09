#!/usr/bin/env python3
"""Debug syntax errors in advanced_analyzer"""

import ast
import sys

try:
    with open("core/analysis/sentiment/advanced_analyzer.py", "r", encoding="utf-8") as f:
        source = f.read()
    
    # Try to parse
    ast.parse(source)
    print("✅ File parsed successfully!")
    
except SyntaxError as e:
    print(f"❌ SyntaxError at line {e.lineno}: {e.msg}")
    
    lines = source.split('\n')
    
    # Show the problematic area
    start = max(0, e.lineno - 10)
    end = min(len(lines), e.lineno + 10)
    
    print("\nContext:")
    for i in range(start, end):
        marker = ">>> " if i == e.lineno - 1 else "    "
        line = lines[i] if i < len(lines) else ""
        print(f"{marker}{i+1:4d}: {repr(line)}")
    
    # Count quotes in the entire file
    quote_count = source.count('"""')
    print(f"\nTotal triple-quote count in file: {quote_count}")
    if quote_count % 2 != 0:
        print("❌ Odd number of triple quotes - there's an unmatched quote!")
    else:
        print("✅ Even number of triple quotes - balance looks correct")
        
except Exception as e:
    print(f"❌ Error: {e}")