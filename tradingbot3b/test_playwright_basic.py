#!/usr/bin/env python3
"""
Test básico de Playwright para diagnosticar problemas específicos
"""

import asyncio
import sys

async def test_playwright_basic():
    print("=== TEST BÁSICO DE PLAYWRIGHT ===")
    
    try:
        print("1. Importando Playwright...")
        from playwright.async_api import async_playwright
        print("✅ Playwright importado correctamente")
        
        print("2. Iniciando Playwright...")
        async with async_playwright() as p:
            print("✅ Playwright iniciado")
            
            print("3. Lanzando navegador...")
            browser = await p.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-extensions',
                    '--disable-gpu',
                    '--no-first-run'
                ]
            )
            print("✅ Navegador lanzado")
            
            print("4. Creando contexto...")
            context = await browser.new_context()
            print("✅ Contexto creado")
            
            print("5. Creando página...")
            page = await context.new_page()
            print("✅ Página creada")
            
            print("6. Navegando a Google (test simple)...")
            await page.goto("https://www.google.com", timeout=10000)
            print("✅ Navegación exitosa")
            
            print("7. Obteniendo título...")
            title = await page.title()
            print(f"✅ Título obtenido: {title}")
            
            print("8. Cerrando navegador...")
            await browser.close()
            print("✅ Navegador cerrado")
        
        print("\n🎉 PLAYWRIGHT FUNCIONA CORRECTAMENTE")
        return True
        
    except Exception as e:
        print(f"\n❌ ERROR CON PLAYWRIGHT: {e}")
        import traceback
        print("Traceback completo:")
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_playwright_basic())
    if success:
        print("\n✅ Playwright está funcionando. El problema debe ser específico del scraper de Coinglass.")
    else:
        print("\n❌ Playwright tiene problemas básicos. Necesitamos instalar los navegadores.")
        print("\nEjecuta estos comandos en tu CMD:")
        print("playwright install")
        print("playwright install-deps")