"""
Enhanced Coinglass Scraper - Trasplante del Sistema Superior
Implementación evolucionada que combina las capacidades del blueprint genético
con la arquitectura modular del chasis evolucionado.
"""
import asyncio
from playwright.async_api import async_playwright
import pandas as pd
import logging
import re
import hashlib
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configuración superior del blueprint
URL = "https://www.coinglass.com/hyperliquid"
TIMEOUT = 30000  # ms

logger = logging.getLogger("enhanced_coinglass_scraper")

def clean_column_name(name):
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

def parse_overview_data_intelligently(labels, values):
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
                # Esta "etiqueta" es un porcentaje, probablemente corresponde a Short Position/Margin
                if i > 0:  # Tiene sentido solo si hay una etiqueta anterior
                    prev_label = labels[i-1] if i > 0 else ""
                    if "Long Position" in prev_label:
                        parsed_data["Short Position"] = value
                    elif "Long Margin" in prev_label:
                        parsed_data["Short Margin"] = value
                    else:
                        # Caso genérico - crear nombre basado en posición
                        parsed_data[f"Short_Metric_{i}"] = value
            else:
                # Es una etiqueta normal
                parsed_data[label.strip()] = value.strip()
    
    # Logging para debug
    logging.info(f"Datos parseados inteligentemente: {list(parsed_data.keys())}")
    
    return parsed_data

async def scrape_overview(page) -> pd.DataFrame:
    """
    Extrae todas las métricas del panel resumen con parsing inteligente.
    Maneja casos donde las etiquetas y valores tienen estructuras complejas.
    """
    try:
        # Esperar a que aparezcan las tarjetas del resumen
        await page.wait_for_selector("div.MuiCard-root", timeout=TIMEOUT)
        cards = await page.query_selector_all("div.MuiCard-root")
        
        logging.info(f"Encontradas {len(cards)} tarjetas en el DOM")
        
        all_labels = []
        all_values = []
        
        # Extraer todas las etiquetas y valores de todas las tarjetas
        for i, card in enumerate(cards):
            labels = await card.eval_on_selector_all(
                "div.font3", 
                "els => els.map(e => e.innerText.trim())"
            )
            values = await card.eval_on_selector_all(
                "div.Number", 
                "els => els.map(e => e.innerText.trim())"
            )
            
            logging.info(f"Tarjeta {i}: {len(labels)} etiquetas, {len(values)} valores")
            logging.debug(f"  Etiquetas: {labels}")
            logging.debug(f"  Valores: {values}")
            
            all_labels.extend(labels)
            all_values.extend(values)
        
        # Parsear inteligentemente los datos
        parsed_data = parse_overview_data_intelligently(all_labels, all_values)
        
        # Crear DataFrame con una sola fila
        if parsed_data:
            df = pd.DataFrame([parsed_data])
            
            # Limpiar nombres de columnas para que sean compatibles con Treeview
            cleaned_columns = {}
            for col in df.columns:
                clean_col = clean_column_name(col)
                cleaned_columns[col] = clean_col
            
            df = df.rename(columns=cleaned_columns)
            
            # Limitar a las primeras 10 columnas
            df = df.iloc[:, :10]
            
            # Log para debug
            logging.info(f"DataFrame final - Shape: {df.shape}")
            logging.info(f"Columnas limpias: {list(df.columns)}")
            logging.info(f"Valores: {df.iloc[0].tolist()}")
            
            return df
        else:
            logging.warning("No se pudieron extraer datos válidos del resumen")
            return pd.DataFrame()
        
    except Exception as e:
        logging.error(f"Error en scrape_overview: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return pd.DataFrame()

async def scrape_latest_whales(page, max_rows=None) -> pd.DataFrame:
    """
    Extrae la tabla de Latest Whale Activity.
    Tabla virtualizada con 6 columnas fijas.
    """
    try:
        headers = ["Address", "Symbol", "Activity", "Position", "Price", "Time"]
        
        await page.wait_for_selector("div.hyperliquid-live-table", timeout=TIMEOUT)
        row_elements = await page.query_selector_all("div.hyperliquid-live-table")
        
        if max_rows:
            row_elements = row_elements[:max_rows]
        
        rows = []
        for row_element in row_elements:
            # Buscar las celdas dentro de cada fila
            cells = await row_element.query_selector_all(":scope div.MuiGrid-container > div")
            
            # Solo procesar filas que tengan exactamente 6 celdas
            if len(cells) == 6:
                texts = []
                for cell in cells:
                    text = await cell.inner_text()
                    texts.append(text.strip())
                rows.append(texts)
        
        df = pd.DataFrame(rows, columns=headers)
        
        # Log para debug
        logging.info(f"Whale activity extraída: {len(df)} filas x {len(df.columns)} columnas")
        
        return df.iloc[:, :10]  # Limitamos a 10 columnas (aunque solo hay 6)
        
    except Exception as e:
        logging.error(f"Error en scrape_latest_whales: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return pd.DataFrame()

async def scrape_bottom_table(page) -> pd.DataFrame:
    """
    Extrae la tabla inferior de Top Positions.
    Usa Ant Design con header y body separados.
    Nueva versión con mejor detección de columnas.
    """
    try:
        # Esperar ambas partes de la tabla
        await page.wait_for_selector("div.ant-table-header table", timeout=TIMEOUT)
        await page.wait_for_selector("div.ant-table-body table", timeout=TIMEOUT)
        
        # Extraer headers con mejor lógica
        headers = await page.eval_on_selector_all(
            "div.ant-table-header table thead th",
            "ths => ths.map(th => th.innerText.trim()).filter(text => text.length > 0)"
        )
        
        # Si no hay headers válidos, usar headers por defecto basados en la estructura conocida
        if not headers or len(headers) < 5:
            logging.warning("Headers de top positions están vacíos o incompletos, usando headers por defecto")
            headers = [
                "#", "User", "Symbol", "Side", "Position", 
                "Unrealized PNL", "Entry Price", "Liq.Price", 
                "Margin", "Funding Fee", "Current Price", "Entry Time"
            ]
        
        # Extraer filas de datos
        rows = await page.eval_on_selector_all(
            "div.ant-table-body table tbody tr",
            "trs => trs.map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim()))"
        )
        
        # Si las filas tienen más columnas que headers, ajustar
        if rows and len(rows[0]) > len(headers):
            # Crear headers adicionales para columnas extra
            extra_headers = [f"Column_{i}" for i in range(len(headers), len(rows[0]))]
            headers.extend(extra_headers)
        elif rows and len(rows[0]) < len(headers):
            # Recortar headers si hay menos columnas de datos
            headers = headers[:len(rows[0])]
        
        # Crear DataFrame
        df = pd.DataFrame(rows, columns=headers)
        
        # Limpiar nombres de columnas para evitar problemas con caracteres especiales
        cleaned_columns = {}
        used_names = set()
        
        for col in df.columns:
            clean_col = clean_column_name(col)
            # Asegurar nombres únicos
            original_clean = clean_col
            counter = 1
            while clean_col in used_names:
                clean_col = f"{original_clean}_{counter}"
                counter += 1
            used_names.add(clean_col)
            cleaned_columns[col] = clean_col
        
        df = df.rename(columns=cleaned_columns)
        
        # Log para debug
        logging.info(f"Top positions extraídas: {len(df)} filas x {len(df.columns)} columnas")
        logging.info(f"Headers originales: {headers}")
        logging.info(f"Columnas finales: {list(df.columns)}")
        
        return df.iloc[:, :10]  # Limitamos a las primeras 10 columnas
        
    except Exception as e:
        logging.error(f"Error en scrape_bottom_table: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return pd.DataFrame()

async def scrape_whale_data():
    """
    Función principal que coordina el scraping de las tres secciones.
    Usa Playwright para renderizar la página y extraer datos dinámicos.
    Retorna los datos en formato dict para API.
    """
    try:
        logging.info("🐋 Iniciando Playwright...")
        async with async_playwright() as p:
            # Configuración del navegador con opciones específicas para Windows
            logging.info("🐋 Lanzando navegador...")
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
            context = await browser.new_context(
                # Configuración adicional para mejorar la carga
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            )
            page = await context.new_page()
            logging.info("🐋 Navegador iniciado correctamente")
            
            try:
                # Navegar a la página
                logging.info(f"🐋 Navegando a {URL}...")
                await page.goto(URL, timeout=TIMEOUT, wait_until="networkidle")
                logging.info("🐋 Página cargada exitosamente")
                
                # Extraer datos de las tres secciones
                logging.info("🐋 Extrayendo datos del overview...")
                df_overview = await scrape_overview(page)
                
                logging.info("🐋 Extrayendo datos de whale activity...")
                df_whales = await scrape_latest_whales(page)
                
                logging.info("🐋 Extrayendo datos de top positions...")
                df_bottom = await scrape_bottom_table(page)
                
                # Formatear para retorno como API
                overview_data = {
                    "columns": list(df_overview.columns) if not df_overview.empty else ["No Data"],
                    "rows": df_overview.values.tolist() if not df_overview.empty else [["No overview data available"]]
                }
                
                whale_activity_data = {
                    "columns": list(df_whales.columns) if not df_whales.empty else ["No Data"],
                    "rows": df_whales.values.tolist() if not df_whales.empty else [["No whale activity data available"]]
                }
                
                top_positions_data = {
                    "columns": list(df_bottom.columns) if not df_bottom.empty else ["No Data"],
                    "rows": df_bottom.values.tolist() if not df_bottom.empty else [["No positions data available"]]
                }
                
                result = {
                    "overview": overview_data,
                    "whale_activity": whale_activity_data,
                    "top_positions": top_positions_data
                }
                
                logging.info("🐋 Scraping completado exitosamente")
                return result
                
            finally:
                await browser.close()
                logging.info("🐋 Navegador cerrado")
                
    except Exception as e:
        logging.error(f"🐋 Error durante el scraping con Playwright: {e}")
        import traceback
        logging.error(f"🐋 Traceback: {traceback.format_exc()}")
        
        # Intentar usar el scraper fallback
        try:
            logging.info("🔄 Intentando usar scraper fallback...")
            from .fallback_scraper import scrape_whale_data_fallback
            return await scrape_whale_data_fallback()
        except Exception as fallback_error:
            logging.error(f"🐋 Error también en scraper fallback: {fallback_error}")
            
            # Retornar datos de error final
            return {
                "overview": {
                    "columns": ["Error"],
                    "rows": [[f"Both scrapers failed. Playwright: {str(e)}, Fallback: {str(fallback_error)}"]]
                },
                "whale_activity": {
                    "columns": ["Error"],
                    "rows": [[f"Both scrapers failed. Playwright: {str(e)}, Fallback: {str(fallback_error)}"]]
                },
                "top_positions": {
                    "columns": ["Error"],
                    "rows": [[f"Both scrapers failed. Playwright: {str(e)}, Fallback: {str(fallback_error)}"]]
                }
            }