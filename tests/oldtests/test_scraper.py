#!/usr/bin/env python3
"""
Script de diagnóstico para probar el scraper de ballenas
"""

import asyncio
import sys
import os

# Agregar el path del scraper
sys.path.append(os.path.join(os.path.dirname(__file__), 'core', 'analysis', 'market_data', 'scrapers'))

async def test_scraper():
    print("=== DIAGNÓSTICO DEL SCRAPER ===")
    
    try:
        print("1. Intentando importar el scraper...")
        from coinglass_scraper import scrape_whale_data
        print("✅ Scraper importado exitosamente")
        
        print("\n2. Probando el scraper (esto puede tomar 30-60 segundos)...")
        result = await scrape_whale_data()
        
        print("\n3. Resultado del scraping:")
        for section, data in result.items():
            print(f"\n{section.upper()}:")
            print(f"  Columnas: {len(data['columns'])} - {data['columns']}")
            print(f"  Filas: {len(data['rows'])}")
            if data['rows']:
                print(f"  Primera fila: {data['rows'][0]}")
        
        print("\n✅ SCRAPER FUNCIONA CORRECTAMENTE")
        return True
        
    except ImportError as e:
        print(f"❌ Error de importación: {e}")
        return False
        
    except Exception as e:
        print(f"❌ Error durante el scraping: {e}")
        import traceback
        print("Traceback completo:")
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_scraper())
    if success:
        print("\n🎉 El scraper está funcionando. El problema debe estar en la integración con FastAPI.")
    else:
        print("\n💥 El scraper tiene problemas. Necesitamos arreglarlo.")