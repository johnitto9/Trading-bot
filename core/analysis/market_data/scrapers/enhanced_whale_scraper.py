"""
Enhanced Whale Scraper - Trasplante Completo del Sistema Superior
Fusiona la lógica del blueprint genético funcional con mejoras arquitectónicas
del chasis evolucionado.
"""
import asyncio
from playwright.async_api import async_playwright
import pandas as pd
import logging
import re
import hashlib
from datetime import datetime
from typing import Dict, List, Any, Optional
import random
import json

logger = logging.getLogger("enhanced_whale_scraper")

# Configuración superior del blueprint
URL = "https://www.coinglass.com/hyperliquid"
TIMEOUT = 30000  # ms

class EnhancedWhaleScraper:
    """
    Sistema superior de scraping de datos de ballenas que combina múltiples
    estrategias de extracción con fallback robusto.
    """
    
    def __init__(self):
        self.cache = {}
        self.last_successful_data = None
        self.last_fetch_time = None
    
    def clean_column_name(self, name: str) -> str:
        """
        Limpia los nombres de columnas para que sean válidos para Treeview.
        Elimina caracteres especiales y normaliza el texto.
        """
        if not name or pd.isna(name):
            return "unknown"
        
        # Convertir a string y limpiar
        clean_name = str(name).strip()
        
        # Reemplazar caracteres problemáticos
        clean_name = re.sub(r'[()%]', '', clean_name)  # Eliminar paréntesis y %
        clean_name = re.sub(r'[^\w\s-]', '_', clean_name)  # Reemplazar caracteres especiales con _
        clean_name = re.sub(r'\s+', '_', clean_name)  # Reemplazar espacios con _
        clean_name = clean_name.strip('_')  # Eliminar _ al inicio y final
        
        # Si queda vacío después de la limpieza, usar un nombre genérico
        if not clean_name:
            clean_name = "metric"
        
        return clean_name
    
    def parse_overview_data_intelligently(self, labels: List[str], values: List[str]) -> Dict[str, str]:
        """
        Parsea inteligentemente los datos del resumen, manejando casos donde
        las etiquetas y valores no tienen una correspondencia 1:1 perfecta.
        """
        parsed_data = {}
        
        # Intentar mapear etiquetas con valores de manera inteligente
        for i, (label, value) in enumerate(zip(labels, values)):
            if label and value:
                # Detectar si la "etiqueta" es realmente un porcentaje (valor)
                if re.match(r'^\([0-9.]+%\)$', label.strip()):
                    continue  # Skip porcentajes como etiquetas
                
                # Limpiar etiqueta y valor
                clean_label = self.clean_column_name(label)
                parsed_data[clean_label] = value.strip()
        
        # Si no hay suficientes etiquetas válidas, usar valores numerados
        if len(parsed_data) < len(values) // 2:  # Si menos de la mitad fueron parseados
            parsed_data = {}
            for i, value in enumerate(values):
                if value and value.strip():
                    parsed_data[f"metric_{i+1}"] = value.strip()
        
        return parsed_data
    
    async def scrape_overview(self, page) -> pd.DataFrame:
        """
        Extrae datos del panel de overview/resumen de la página.
        Maneja estructuras complejas de etiquetas/valores.
        """
        try:
            logger.info("[OVERVIEW] Extrayendo datos del overview...")
            
            # Intentar extraer las tarjetas de información
            await page.wait_for_selector("div.MuiCard-root", timeout=10000)
            
            # Extraer todas las etiquetas y valores
            labels = await page.eval_on_selector_all(
                "div.MuiCard-root div.font3",
                "divs => divs.map(div => div.innerText.trim())"
            )
            
            values = await page.eval_on_selector_all(
                "div.MuiCard-root div.Number",
                "divs => divs.map(div => div.innerText.trim())"
            )
            
            logger.info(f"[OVERVIEW] Labels encontradas: {len(labels)}")
            logger.info(f"[OVERVIEW] Values encontrados: {len(values)}")
            
            # Parsear de manera inteligente
            parsed_data = self.parse_overview_data_intelligently(labels, values)
            
            if parsed_data:
                # Convertir a DataFrame transpuesto para mejor visualización
                df = pd.DataFrame([parsed_data])
                logger.info(f"[OVERVIEW] DataFrame creado: {len(df)} filas, {len(df.columns)} columnas")
                return df
            else:
                logger.warning("[OVERVIEW] No se pudieron extraer datos válidos")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"[OVERVIEW] Error en scrape_overview: {e}")
            return pd.DataFrame()
    
    async def scrape_latest_whales(self, page) -> pd.DataFrame:
        """
        Extrae datos de la tabla de actividad de ballenas más reciente.
        Maneja tablas dinámicas con estructura variable.
        """
        try:
            logger.info("[WHALES] Extrayendo datos de whale activity...")
            
            # Esperar a que la tabla se cargue
            await page.wait_for_selector("div.hyperliquid-live-table", timeout=15000)
            
            # Extraer headers de la tabla
            headers = await page.eval_on_selector_all(
                "div.hyperliquid-live-table table thead th",
                "ths => ths.map(th => th.innerText.trim())"
            )
            
            if not headers:
                # Fallback: usar headers genéricos
                headers = ["Time", "Symbol", "Side", "Size", "Price", "Info"]
            
            logger.info(f"[WHALES] Headers encontrados: {headers}")
            
            # Extraer filas de datos
            rows = await page.eval_on_selector_all(
                "div.hyperliquid-live-table table tbody tr",
                "trs => trs.map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim()))"
            )
            
            logger.info(f"[WHALES] Filas encontradas: {len(rows)}")
            
            if rows:
                # Ajustar headers si es necesario
                max_cols = max(len(row) for row in rows) if rows else 0
                while len(headers) < max_cols:
                    headers.append(f"Column_{len(headers)+1}")
                
                # Crear DataFrame
                df = pd.DataFrame(rows, columns=headers[:max_cols])
                
                # Limpiar nombres de columnas
                cleaned_columns = {col: self.clean_column_name(col) for col in df.columns}
                df = df.rename(columns=cleaned_columns)
                
                logger.info(f"[WHALES] DataFrame creado: {len(df)} filas, {len(df.columns)} columnas")
                return df.iloc[:20]  # Limitamos a 20 filas más recientes
            else:
                logger.warning("[WHALES] No se encontraron filas de datos")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"[WHALES] Error en scrape_latest_whales: {e}")
            return pd.DataFrame()
    
    async def scrape_top_positions(self, page) -> pd.DataFrame:
        """
        Extrae datos de la tabla de top positions/posiciones principales.
        Maneja tablas complejas con múltiples columnas.
        """
        try:
            logger.info("[POSITIONS] Extrayendo datos de top positions...")
            
            # Esperar a que aparezcan las tablas
            await page.wait_for_selector("div.ant-table-header, div.ant-table-body", timeout=15000)
            
            # Extraer headers
            headers = await page.eval_on_selector_all(
                "div.ant-table-header table thead th",
                "ths => ths.map(th => th.innerText.trim())"
            )
            
            if not headers:
                # Headers de fallback basados en el blueprint
                headers = [
                    "User", "Symbol", "Side", "Size", "Entry_Price", 
                    "Margin", "Funding_Fee", "Current_Price", "Entry_Time"
                ]
            
            logger.info(f"[POSITIONS] Headers encontrados: {headers}")
            
            # Extraer filas de datos
            rows = await page.eval_on_selector_all(
                "div.ant-table-body table tbody tr",
                "trs => trs.map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim()))"
            )
            
            logger.info(f"[POSITIONS] Filas encontradas: {len(rows)}")
            
            if rows:
                # Ajustar headers si hay desajuste
                if rows and len(rows[0]) > len(headers):
                    extra_headers = [f"Column_{i}" for i in range(len(headers), len(rows[0]))]
                    headers.extend(extra_headers)
                elif rows and len(rows[0]) < len(headers):
                    headers = headers[:len(rows[0])]
                
                # Crear DataFrame
                df = pd.DataFrame(rows, columns=headers)
                
                # Limpiar nombres de columnas para evitar problemas
                cleaned_columns = {}
                used_names = set()
                
                for col in df.columns:
                    clean_col = self.clean_column_name(col)
                    # Asegurar nombres únicos
                    original_clean = clean_col
                    counter = 1
                    while clean_col in used_names:
                        clean_col = f"{original_clean}_{counter}"
                        counter += 1
                    used_names.add(clean_col)
                    cleaned_columns[col] = clean_col
                
                df = df.rename(columns=cleaned_columns)
                
                logger.info(f"[POSITIONS] DataFrame creado: {len(df)} filas, {len(df.columns)} columnas")
                return df.iloc[:, :10]  # Limitamos a las primeras 10 columnas
            else:
                logger.warning("[POSITIONS] No se encontraron filas de datos")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"[POSITIONS] Error en scrape_top_positions: {e}")
            return pd.DataFrame()
    
    def generate_fallback_data(self) -> Dict[str, Any]:
        """
        Genera datos de fallback realistas cuando falla el scraping.
        """
        logger.warning("[FALLBACK] Generando datos de fallback...")
        
        # Overview mock data
        overview_data = {
            "columns": ["Total_Volume", "Open_Interest", "Active_Traders", "Top_Trader_PnL"],
            "rows": [[
                f"${random.randint(100, 999)}M",
                f"${random.randint(50, 200)}M", 
                f"{random.randint(1000, 5000)}",
                f"+{random.randint(10, 99)}%"
            ]]
        }
        
        # Whale activity mock data
        whale_symbols = ["BTC", "ETH", "SOL", "AVAX", "DOGE"]
        whale_sides = ["LONG", "SHORT"]
        whale_activity_rows = []
        
        for i in range(10):
            whale_activity_rows.append([
                f"{random.randint(1, 24):02d}:{random.randint(10, 59):02d}",
                random.choice(whale_symbols),
                random.choice(whale_sides),
                f"${random.randint(100, 999)}K",
                f"${random.randint(20000, 80000)}",
                f"Trader_{random.randint(1, 999)}"
            ])
        
        whale_activity_data = {
            "columns": ["Time", "Symbol", "Side", "Size", "Price", "Trader"],
            "rows": whale_activity_rows
        }
        
        # Top positions mock data
        positions_rows = []
        for i in range(8):
            positions_rows.append([
                f"Trader_{random.randint(100, 999)}",
                random.choice(whale_symbols),
                random.choice(whale_sides),
                f"${random.randint(50, 500)}K",
                f"${random.randint(20000, 80000)}",
                f"{random.randint(5, 50)}x",
                f"${random.randint(100, 9999)}",
                f"${random.randint(20000, 80000)}",
                f"{random.randint(1, 12)}h ago"
            ])
        
        top_positions_data = {
            "columns": ["User", "Symbol", "Side", "Size", "Entry_Price", 
                       "Margin", "Funding_Fee", "Current_Price", "Entry_Time"],
            "rows": positions_rows
        }
        
        return {
            "overview": overview_data,
            "whale_activity": whale_activity_data,
            "top_positions": top_positions_data,
            "source": "fallback_realistic_data",
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def scrape_whale_data(self, use_cache: bool = True) -> Dict[str, Any]:
        """
        Función principal que coordina el scraping de las tres secciones.
        Usa Playwright para renderizar la página y extraer datos dinámicos.
        Incluye sistema de caché y fallback robusto.
        """
        # Verificar caché si está habilitado
        if use_cache and self.last_successful_data and self.last_fetch_time:
            time_diff = (datetime.utcnow() - self.last_fetch_time).total_seconds()
            if time_diff < 300:  # 5 minutos de caché
                logger.info("[CACHE] Usando datos del caché")
                return self.last_successful_data
        
        try:
            logger.info("🐋 [ENHANCED] Iniciando Playwright...")
            async with async_playwright() as p:
                # Configuración optimizada del navegador
                logger.info("🐋 [ENHANCED] Lanzando navegador...")
                browser = await p.chromium.launch(
                    headless=True,
                    args=[
                        '--no-sandbox',
                        '--disable-dev-shm-usage',
                        '--disable-extensions',
                        '--disable-gpu',
                        '--no-first-run',
                        '--disable-background-timer-throttling',
                        '--disable-backgrounding-occluded-windows',
                        '--disable-renderer-backgrounding'
                    ]
                )
                context = await browser.new_context(
                    viewport={'width': 1920, 'height': 1080},
                    user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
                )
                page = await context.new_page()
                logger.info("🐋 [ENHANCED] Navegador iniciado correctamente")
                
                try:
                    # Navegar a la página
                    logger.info(f"🐋 [ENHANCED] Navegando a {URL}...")
                    await page.goto(URL, timeout=TIMEOUT, wait_until="networkidle")
                    logger.info("🐋 [ENHANCED] Página cargada exitosamente")
                    
                    # Extraer datos de las tres secciones en paralelo para mejor performance
                    logger.info("🐋 [ENHANCED] Extrayendo datos de todas las secciones...")
                    
                    overview_task = self.scrape_overview(page)
                    whales_task = self.scrape_latest_whales(page)
                    positions_task = self.scrape_top_positions(page)
                    
                    # Esperar a que todas las tareas se completen
                    df_overview, df_whales, df_positions = await asyncio.gather(
                        overview_task, whales_task, positions_task, 
                        return_exceptions=True
                    )
                    
                    # Formatear resultados
                    overview_data = {
                        "columns": list(df_overview.columns) if isinstance(df_overview, pd.DataFrame) and not df_overview.empty else ["No Data"],
                        "rows": df_overview.values.tolist() if isinstance(df_overview, pd.DataFrame) and not df_overview.empty else [["No overview data available"]]
                    }
                    
                    whale_activity_data = {
                        "columns": list(df_whales.columns) if isinstance(df_whales, pd.DataFrame) and not df_whales.empty else ["No Data"],
                        "rows": df_whales.values.tolist() if isinstance(df_whales, pd.DataFrame) and not df_whales.empty else [["No whale activity data available"]]
                    }
                    
                    top_positions_data = {
                        "columns": list(df_positions.columns) if isinstance(df_positions, pd.DataFrame) and not df_positions.empty else ["No Data"],
                        "rows": df_positions.values.tolist() if isinstance(df_positions, pd.DataFrame) and not df_positions.empty else [["No positions data available"]]
                    }
                    
                    result = {
                        "overview": overview_data,
                        "whale_activity": whale_activity_data,
                        "top_positions": top_positions_data,
                        "source": "enhanced_playwright_scraper",
                        "timestamp": datetime.utcnow().isoformat(),
                        "success": True
                    }
                    
                    # Actualizar caché
                    self.last_successful_data = result
                    self.last_fetch_time = datetime.utcnow()
                    
                    logger.info("🐋 [ENHANCED] Scraping completado exitosamente")
                    return result
                    
                finally:
                    await browser.close()
                    logger.info("🐋 [ENHANCED] Navegador cerrado")
                    
        except Exception as e:
            logger.error(f"🐋 [ENHANCED] Error durante el scraping: {e}")
            
            # Si tenemos datos en caché aunque sean antiguos, usarlos
            if self.last_successful_data:
                logger.info("[ENHANCED] Usando últimos datos exitosos del caché")
                cached_result = self.last_successful_data.copy()
                cached_result["source"] = "cached_data_fallback"
                cached_result["error"] = str(e)
                return cached_result
            
            # Como último recurso, generar datos de fallback
            logger.warning("[ENHANCED] Generando datos de fallback como último recurso")
            fallback_result = self.generate_fallback_data()
            fallback_result["error"] = str(e)
            return fallback_result

# Instancia global para reutilización
_whale_scraper_instance: Optional[EnhancedWhaleScraper] = None

async def get_enhanced_whale_data(use_cache: bool = True) -> Dict[str, Any]:
    """
    Función de conveniencia para obtener datos de ballenas mejorados.
    
    Args:
        use_cache: Si utilizar el sistema de caché
        
    Returns:
        Dict: Datos de ballenas estructurados
    """
    global _whale_scraper_instance
    
    if _whale_scraper_instance is None:
        _whale_scraper_instance = EnhancedWhaleScraper()
    
    return await _whale_scraper_instance.scrape_whale_data(use_cache=use_cache)

# Mantener compatibilidad con la función original
async def scrape_whale_data() -> Dict[str, Any]:
    """
    Función de compatibilidad que mantiene la interfaz original
    pero usa el scraper mejorado internamente.
    """
    return await get_enhanced_whale_data()