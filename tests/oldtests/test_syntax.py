#!/usr/bin/env python3
"""Quick syntax check for advanced_analyzer.py"""

try:
    import ast
    with open("core/analysis/sentiment/advanced_analyzer.py", "r", encoding="utf-8") as f:
        source = f.read()
    
    # Try to parse the AST
    ast.parse(source)
    print("✅ Syntax is correct!")
    
except SyntaxError as e:
    print(f"❌ Syntax error found:")
    print(f"   Line {e.lineno}: {e.text.strip() if e.text else 'N/A'}")
    print(f"   Error: {e.msg}")
    print(f"   Position: {e.offset}")
    
    # Show context around the error
    lines = source.split('\n')
    start = max(0, e.lineno - 5)
    end = min(len(lines), e.lineno + 5)
    
    print(f"\nContext around line {e.lineno}:")
    for i in range(start, end):
        marker = ">>> " if i == e.lineno - 1 else "    "
        print(f"{marker}{i+1:4d}: {lines[i]}")

except Exception as e:
    print(f"❌ Other error: {e}")