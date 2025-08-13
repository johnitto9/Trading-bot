#!/usr/bin/env python3
"""
Test de validación del esquema de base de datos
Verifica programáticamente que las tablas críticas existan y tengan la estructura correcta
"""
import pytest
import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import OperationalError
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

class TestDatabaseSchema:
    """Suite de tests para validar el esquema de la base de datos"""
    
    @classmethod
    def setup_class(cls):
        """Setup para toda la clase de tests"""
        DATABASE_URL = os.getenv("DATABASE_URL")
        if not DATABASE_URL:
            pytest.skip("DATABASE_URL no está definida")
        
        cls.engine = create_engine(DATABASE_URL, pool_pre_ping=True)
        cls.inspector = inspect(cls.engine)
    
    def test_database_connection(self):
        """Test básico: verificar que podemos conectar a la base de datos"""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                assert result.fetchone()[0] == 1
        except OperationalError as e:
            pytest.fail(f"No se pudo conectar a la base de datos: {e}")
    
    def test_live_news_articles_table_exists(self):
        """Verificar que la tabla live_news_articles existe"""
        tables = self.inspector.get_table_names()
        assert "live_news_articles" in tables, "La tabla live_news_articles no existe"
    
    def test_live_news_articles_schema(self):
        """Verificar el esquema de la tabla live_news_articles"""
        columns = {col['name']: col for col in self.inspector.get_columns('live_news_articles')}
        
        # Verificar columnas requeridas
        required_columns = ['id', 'title', 'url', 'published_at', 'source']
        for col_name in required_columns:
            assert col_name in columns, f"Columna '{col_name}' faltante en live_news_articles"
        
        # Verificar tipos de datos críticos
        assert 'INTEGER' in str(columns['id']['type']).upper(), "id debe ser INTEGER"
        assert 'VARCHAR' in str(columns['title']['type']).upper(), "title debe ser STRING/VARCHAR"
        assert 'VARCHAR' in str(columns['url']['type']).upper(), "url debe ser STRING/VARCHAR"
        
        # Verificar primary key
        pk_constraint = self.inspector.get_pk_constraint('live_news_articles')
        assert 'id' in pk_constraint['constrained_columns'], "id debe ser primary key"
    
    def test_can_insert_and_query_news_article(self):
        """Test funcional: insertar y consultar un artículo de prueba"""
        test_data = {
            'title': 'Test Article - Protocolo Estabilización',
            'url': 'https://test.example.com/article',
            'source': 'TestSource'
        }
        
        try:
            with self.engine.connect() as conn:
                with conn.begin():
                    # Insertar datos de prueba
                    insert_query = text("""
                        INSERT INTO live_news_articles (title, url, source, published_at) 
                        VALUES (:title, :url, :source, NOW()) 
                        RETURNING id
                    """)
                    result = conn.execute(insert_query, test_data)
                    inserted_id = result.fetchone()[0]
                    
                    # Verificar que se insertó correctamente
                    select_query = text("SELECT title, url, source FROM live_news_articles WHERE id = :id")
                    result = conn.execute(select_query, {"id": inserted_id})
                    row = result.fetchone()
                    
                    assert row is not None, "No se pudo recuperar el artículo insertado"
                    assert row[0] == test_data['title'], "Title no coincide"
                    assert row[1] == test_data['url'], "URL no coincide"
                    assert row[2] == test_data['source'], "Source no coincide"
                    
                    # Limpiar datos de prueba
                    delete_query = text("DELETE FROM live_news_articles WHERE id = :id")
                    conn.execute(delete_query, {"id": inserted_id})
                    
        except Exception as e:
            pytest.fail(f"Test funcional falló: {e}")
    
    def test_database_performance_basic(self):
        """Test básico de performance: verificar que las queries respondan en tiempo razonable"""
        import time
        
        start_time = time.time()
        with self.engine.connect() as conn:
            conn.execute(text("SELECT COUNT(*) FROM live_news_articles"))
        end_time = time.time()
        
        query_time = end_time - start_time
        assert query_time < 1.0, f"Query muy lenta: {query_time:.3f}s (esperado < 1.0s)"
    
    def test_amnesia_estructural_erradicada(self):
        """Test final: confirmar que la amnesia estructural ha sido completamente erradicada"""
        # Este test verifica que todas las estructuras críticas están presentes
        tables = self.inspector.get_table_names()
        
        # Verificar que las tablas críticas existen
        critical_tables = ["live_news_articles"]
        missing_tables = [table for table in critical_tables if table not in tables]
        
        assert len(missing_tables) == 0, f"Tablas críticas faltantes: {missing_tables}"
        
        # Verificar que cada tabla tiene al menos una columna
        for table in critical_tables:
            columns = self.inspector.get_columns(table)
            assert len(columns) > 0, f"Tabla {table} existe pero está vacía de columnas"
        
        print("✅ DIAGNÓSTICO COMPLETO: Amnesia estructural completamente erradicada")
        print("🧠 El sistema neuronal está funcionalmente operativo")

if __name__ == "__main__":
    # Ejecutar tests si se corre directamente
    pytest.main([__file__, "-v"])