#!/usr/bin/env python3
"""Find the unmatched triple quote"""

with open("core/analysis/sentiment/advanced_analyzer.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

in_string = False
string_start = None
quote_count = 0

print("Analyzing triple quotes line by line:")

for i, line in enumerate(lines, 1):
    if '"""' in line:
        # Count occurrences in this line
        count = line.count('"""')
        quote_count += count
        
        print(f"Line {i:4d}: {count} quotes (total: {quote_count}) -> {line.rstrip()}")
        
        # Track state
        for _ in range(count):
            if not in_string:
                in_string = True
                string_start = i
                print(f"         ↳ Opening string at line {i}")
            else:
                in_string = False
                print(f"         ↳ Closing string (opened at line {string_start})")
                string_start = None

print(f"\nFinal analysis:")
print(f"Total quotes: {quote_count}")
print(f"Currently in string: {in_string}")
if in_string and string_start:
    print(f"❌ Unclosed string started at line {string_start}")
else:
    print("✅ All strings appear closed")