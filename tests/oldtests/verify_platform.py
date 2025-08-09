#!/usr/bin/env python3
"""
Script de verificación rápida para la Trading Platform.
Verifica que todos los componentes estén en su lugar antes de la presentación.
"""
import os
import sys
from pathlib import Path

def check_file_exists(file_path: str, description: str) -> bool:
    """Verifica si un archivo existe"""
    if os.path.exists(file_path):
        size = os.path.getsize(file_path)
        print(f"✅ {description}: {file_path} ({size:,} bytes)")
        return True
    else:
        print(f"❌ {description}: {file_path} NOT FOUND")
        return False

def verify_platform_structure():
    """Verifica la estructura completa de la plataforma"""
    print("🔍 TRADING PLATFORM - VERIFICATION")
    print("=" * 50)
    
    all_good = True
    
    # Backend files
    backend_files = [
        ("backend/app/main.py", "Backend Entry Point"),
        ("backend/app/api/routes.py", "API Routes"),
        ("backend/app/core/logic.py", "Core Logic"),
        ("backend/app/database/connection.py", "Database Connection"),
        ("backend/app/database/schema.sql", "Database Schema"),
    ]
    
    # Frontend files
    frontend_files = [
        ("frontend/index.html", "Frontend HTML"),
        ("frontend/style.css", "Frontend CSS"),
        ("frontend/app.js", "Frontend JavaScript"),
    ]
    
    # Configuration files
    config_files = [
        ("requirements.txt", "Main Requirements"),
        ("trading_platform_requirements.txt", "Platform Requirements"),
        ("start_platform.sh", "Start Script"),
    ]
    
    print("\n📁 Backend Components:")
    for file_path, description in backend_files:
        all_good &= check_file_exists(file_path, description)
    
    print("\n🌐 Frontend Components:")
    for file_path, description in frontend_files:
        all_good &= check_file_exists(file_path, description)
    
    print("\n⚙️  Configuration Files:")
    for file_path, description in config_files:
        all_good &= check_file_exists(file_path, description)
    
    # Check if start script is executable
    if os.path.exists("start_platform.sh"):
        if os.access("start_platform.sh", os.X_OK):
            print("✅ Start script is executable")
        else:
            print("⚠️  Start script needs execution permissions: chmod +x start_platform.sh")
    
    print("\n" + "=" * 50)
    if all_good:
        print("🎉 PLATFORM VERIFICATION PASSED!")
        print("📖 Ready for presentation. Start with: bash start_platform.sh")
        print("🌐 Frontend: frontend/index.html")
        print("📊 API docs: http://localhost:8001/api/docs")
    else:
        print("⚠️  PLATFORM VERIFICATION FAILED - Some files missing")
    
    return all_good

def quick_syntax_check():
    """Verificación rápida de sintaxis de archivos Python clave"""
    print("\n🐍 Python Syntax Check:")
    
    python_files = [
        "backend/app/main.py",
        "backend/app/api/routes.py", 
        "backend/app/core/logic.py"
    ]
    
    for file_path in python_files:
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    compile(f.read(), file_path, 'exec')
                print(f"✅ {file_path}: Syntax OK")
            except SyntaxError as e:
                print(f"❌ {file_path}: Syntax Error - {e}")
                return False
        else:
            print(f"⚠️  {file_path}: File not found")
    
    return True

if __name__ == "__main__":
    print("🚀 Trading Platform Verification")
    
    structure_ok = verify_platform_structure()
    syntax_ok = quick_syntax_check()
    
    if structure_ok and syntax_ok:
        print("\n✅ PLATFORM READY FOR DEMO!")
        sys.exit(0)
    else:
        print("\n❌ PLATFORM NEEDS ATTENTION")
        sys.exit(1)