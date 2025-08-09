#!/usr/bin/env python3
"""Check character encoding around problem area"""

with open("core/analysis/sentiment/advanced_analyzer.py", "rb") as f:
    data = f.read()

# Look for lines around 1126
lines = data.decode('utf-8').split('\n')

print("Examining lines 1110-1130:")
for i in range(1110, min(1131, len(lines))):
    line = lines[i]
    if '"""' in line:
        print(f"Line {i+1:4d}: {repr(line)}")  # repr shows exact characters
        
        # Show each character's code point
        for j, char in enumerate(line):
            if char == '"':
                print(f"         Position {j}: '{char}' (U+{ord(char):04X})")
    else:
        print(f"Line {i+1:4d}: {line}")