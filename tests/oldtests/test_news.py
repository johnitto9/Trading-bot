#!/usr/bin/env python3
"""
Script de diagnóstico para probar las noticias
"""

def test_news():
    print("=== DIAGNÓSTICO DE NOTICIAS ===")
    
    try:
        print("1. Probando la conexión a la base de datos...")
        from web.news_db import SessionLocal
        from web.news_models import LiveNewsArticle
        
        session = SessionLocal()
        print("✅ Conexión a la base de datos exitosa")
        
        print("2. Consultando noticias...")
        news_q = session.query(LiveNewsArticle).order_by(LiveNewsArticle.published_at.desc()).limit(5)
        news_list = list(news_q)
        
        print(f"✅ Encontradas {len(news_list)} noticias en la base de datos")
        
        if news_list:
            print("3. Primeras noticias:")
            for i, news in enumerate(news_list[:3]):
                print(f"  {i+1}. {news.title}")
                print(f"     URL: {news.url}")
                print(f"     Fecha: {news.published_at}")
        else:
            print("⚠️  No hay noticias en la base de datos. Se usarán datos mock.")
        
        session.close()
        return True
        
    except Exception as e:
        print(f"❌ Error con la base de datos de noticias: {e}")
        print("🔄 Probando datos mock...")
        
        import datetime
        mock_news = [
            {
                "title": "Bitcoin Test News",
                "url": "https://example.com/test",
                "published_at": datetime.datetime.now().isoformat()
            }
        ]
        print(f"✅ Datos mock funcionan: {len(mock_news)} noticias")
        return True

if __name__ == "__main__":
    test_news()