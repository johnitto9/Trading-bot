#!/usr/bin/env python3

import ast

try:
    with open('/mnt/c/Users/jamor/Downloads/tradingbot3/core/analysis/sentiment/advanced_analyzer.py', 'r') as f:
        content = f.read()
        quotes = content.count('"""')
        print(f'Triple quotes count: {quotes}')
        if quotes % 2 != 0:
            print('ERROR: Unmatched triple quotes!')
        else:
            print('Triple quotes are balanced')
        # Try to parse
        ast.parse(content)
        print('File parses successfully')
except SyntaxError as e:
    print(f'SyntaxError: {e}')
    if e.lineno:
        print(f'Error at line {e.lineno}')
        # Show context around error
        lines = content.splitlines()
        start = max(0, e.lineno - 5)
        end = min(len(lines), e.lineno + 5)
        for i in range(start, end):
            prefix = ">>>" if i == e.lineno - 1 else "   "
            print(f"{prefix} {i+1:4d}: {lines[i]}")
except Exception as e:
    print(f'Other error: {e}')