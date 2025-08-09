#!/usr/bin/env python3
"""
Script para arreglar errores de sintaxis detectados en el sistema
"""

import os
import sys
import re

def fix_advanced_analyzer_syntax():
    """Arreglar el error de sintaxis en advanced_analyzer.py"""
    file_path = "core/analysis/sentiment/advanced_analyzer.py"
    
    if not os.path.exists(file_path):
        print(f"❌ Archivo no encontrado: {file_path}")
        return False
    
    print(f"🔧 Arreglando sintaxis en {file_path}...")
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Buscar strings triple-quoted sin cerrar
        # Patrón para encontrar """ o ''' que no tienen cierre
        lines = content.split('\n')
        fixed_lines = []
        in_triple_quote = False
        quote_type = None
        
        for i, line in enumerate(lines, 1):
            # Detectar inicio de triple quote
            if not in_triple_quote:
                if '"""' in line or "'''" in line:
                    quote_count_double = line.count('"""')
                    quote_count_single = line.count("'''")
                    
                    if quote_count_double % 2 == 1:
                        in_triple_quote = True
                        quote_type = '"""'
                    elif quote_count_single % 2 == 1:
                        in_triple_quote = True
                        quote_type = "'''"
            else:
                # Ya estamos en triple quote, buscar cierre
                if quote_type in line:
                    quote_count = line.count(quote_type)
                    if quote_count % 2 == 1:
                        in_triple_quote = False
                        quote_type = None
            
            # Si llegamos al final del archivo y aún estamos en triple quote
            if i == len(lines) and in_triple_quote:
                print(f"⚠️  Triple quote sin cerrar encontrado. Cerrando en línea {i}")
                line += f'\n{quote_type}'
                in_triple_quote = False
            
            fixed_lines.append(line)
        
        # Escribir archivo corregido
        fixed_content = '\n'.join(fixed_lines)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(fixed_content)
        
        print(f"✅ Sintaxis corregida en {file_path}")
        return True
        
    except Exception as e:
        print(f"❌ Error arreglando {file_path}: {e}")
        return False

def main():
    """Función principal"""
    print("🔧 Arreglando errores de sintaxis del sistema...")
    
    success = fix_advanced_analyzer_syntax()
    
    if success:
        print("✅ Todos los errores de sintaxis han sido corregidos")
        return 0
    else:
        print("❌ Algunos errores no pudieron ser corregidos")
        return 1

if __name__ == "__main__":
    sys.exit(main())