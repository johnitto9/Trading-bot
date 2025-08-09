import asyncio
import threading
import logging
import re
import hashlib
from datetime import datetime
import customtkinter as ctk
from tkinter import ttk
from playwright.async_api import async_playwright, Page
import pandas as pd

# ----------------------------
# CONFIGURACIÓN
# ----------------------------
URL = "https://www.coinglass.com/hyperliquid"
TIMEOUT = 30000  # ms

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

# ----------------------------
# FUNCIONES AUXILIARES
# ----------------------------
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

def create_row_hash(row_data, columns):
    """
    Crea un hash único para una fila de datos basándose en columnas específicas.
    Esto nos ayuda a identificar si una fila es realmente nueva o ya la habíamos visto.
    """
    # Crear string concatenando los valores más relevantes para identificación única
    if isinstance(row_data, dict):
        # Para whale activity
        relevant_data = {
            'address': str(row_data.get('Address', '')).strip(),
            'symbol': str(row_data.get('Symbol', '')).strip(),
            'activity': str(row_data.get('Activity', '')).strip(),
            'position': str(row_data.get('Position', '')).strip(),
            'price': str(row_data.get('Price', '')).strip(),
        }
    else:
        # Para top positions (row_data es una Serie de pandas)
        relevant_data = {
            'user': str(row_data.get('User', '')).strip() if hasattr(row_data, 'get') else str(row_data[1]).strip(),
            'symbol': str(row_data.get('Symbol', '')).strip() if hasattr(row_data, 'get') else str(row_data[2]).strip(),
            'position': str(row_data.get('Position', '')).strip() if hasattr(row_data, 'get') else str(row_data[4]).strip(),
        }
    
    # Crear hash MD5 de los datos relevantes
    content_str = str(sorted(relevant_data.items()))
    return hashlib.md5(content_str.encode()).hexdigest()

# ----------------------------
# FUNCIONES DE SCRAPING
# ----------------------------
async def scrape_overview(page: Page) -> pd.DataFrame:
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

async def scrape_latest_whales(page: Page, max_rows=None) -> pd.DataFrame:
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

async def scrape_bottom_table(page: Page) -> pd.DataFrame:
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

async def fetch_all():
    """
    Función principal que coordina el scraping de las tres secciones.
    Usa Playwright para renderizar la página y extraer datos dinámicos.
    """
    async with async_playwright() as p:
        # Configuración del navegador
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            # Configuración adicional para mejorar la carga
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        page = await context.new_page()
        
        try:
            # Navegar a la página
            logging.info(f"Navegando a {URL}...")
            await page.goto(URL, timeout=TIMEOUT, wait_until="networkidle")
            
            # Extraer datos de las tres secciones
            df_overview = await scrape_overview(page)
            df_whales = await scrape_latest_whales(page)
            df_bottom = await scrape_bottom_table(page)
            
            return df_overview, df_whales, df_bottom
            
        finally:
            await browser.close()

# ----------------------------
# GUI CON CUSTOMTKINTER Y SISTEMA DE ACUMULACIÓN
# ----------------------------
ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

class CoingglassApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        # Configuración de la ventana principal
        self.title("Coinglass Hyperliquid - Monitor Acumulativo v2.0")
        self.geometry("1200x800")
        
        # Variables de estado
        self.is_scraping = False
        
        # Sistema de acumulación de datos (memoria interna)
        # Cada uno mantiene un conjunto de hashes para identificar elementos únicos
        self.whale_activity_hashes = set()  # Conjunto de hashes de actividades ya vistas
        self.top_positions_hashes = set()   # Conjunto de hashes de posiciones ya vistas
        self.accumulated_whale_data = []     # Lista acumulada de datos de whale activity 
        self.accumulated_positions_data = [] # Lista acumulada de datos de top positions
        
        # Límites para evitar que las listas crezcan indefinidamente
        self.max_whale_activity = 100       # Máximo de actividades de ballenas a mantener
        self.max_top_positions = 200        # Máximo de posiciones a mantener
        
        self.setup_ui()
    
    def setup_ui(self):
        """Configura todos los elementos de la interfaz de usuario."""
        
        # Frame superior con controles
        control_frame = ctk.CTkFrame(self)
        control_frame.pack(fill="x", padx=10, pady=10)
        
        # Botón de actualización
        self.update_btn = ctk.CTkButton(
            control_frame,
            text="📊 Actualizar y Acumular Datos",
            command=self.on_update_click,
            font=ctk.CTkFont(size=14, weight="bold"),
            height=40,
            width=200
        )
        self.update_btn.pack(side="left", padx=10, pady=10)
        
        # Etiqueta de estado más informativa
        self.status_label = ctk.CTkLabel(
            control_frame,
            text="🟡 Esperando primera actualización...",
            font=ctk.CTkFont(size=12)
        )
        self.status_label.pack(side="left", padx=20, pady=10)
        
        # Botón para limpiar datos acumulados
        clear_btn = ctk.CTkButton(
            control_frame,
            text="🗑️ Limpiar Historial",
            command=self.clear_accumulated_data,
            width=130
        )
        clear_btn.pack(side="right", padx=10, pady=10)
        
        # Botón de debug 
        debug_btn = ctk.CTkButton(
            control_frame,
            text="🐛 Ver Estado",
            command=self.show_debug_info,
            width=100
        )
        debug_btn.pack(side="right", padx=10, pady=10)
        
        # Configuración de pestañas
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(expand=True, fill="both", padx=10, pady=(0, 10))
        
        # Crear las tres pestañas
        tab_names = [
            ("📈 Resumen General", "resumen"),
            ("🐋 Actividad Acumulada", "whales"),
            ("🏆 Posiciones Acumuladas", "positions")
        ]
        
        self.treeviews = {}
        
        for display_name, internal_name in tab_names:
            # Crear pestaña
            self.tabview.add(display_name)
            tab_frame = self.tabview.tab(display_name)
            
            # Crear frame con información adicional
            info_frame = ctk.CTkFrame(tab_frame)
            info_frame.pack(fill="x", padx=5, pady=(5, 0))
            
            # Etiqueta informativa para cada pestaña
            if internal_name == "resumen":
                info_text = "Estado actual del mercado (se actualiza completamente)"
            elif internal_name == "whales":
                info_text = "Historial de actividad de ballenas (nuevas entradas se agregan arriba)"
            else:
                info_text = "Evolución de top posiciones (nuevas entradas se agregan arriba)"
            
            info_label = ctk.CTkLabel(info_frame, text=info_text, font=ctk.CTkFont(size=10))
            info_label.pack(pady=5)
            
            # Crear Treeview con scrollbars
            tree_frame = ctk.CTkFrame(tab_frame)
            tree_frame.pack(expand=True, fill="both", padx=5, pady=(0, 5))
            
            # Treeview
            treeview = ttk.Treeview(tree_frame, show="headings")
            treeview.pack(expand=True, fill="both", side="left")
            
            # Scrollbars
            v_scrollbar = ctk.CTkScrollbar(tree_frame, orientation="vertical", command=treeview.yview)
            h_scrollbar = ctk.CTkScrollbar(tree_frame, orientation="horizontal", command=treeview.xview)
            
            treeview.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
            
            v_scrollbar.pack(side="right", fill="y")
            h_scrollbar.pack(side="bottom", fill="x")
            
            # Guardar referencia
            self.treeviews[internal_name] = treeview
    
    def clear_accumulated_data(self):
        """
        Limpia todos los datos acumulados y reinicia los contadores.
        Es útil para empezar "fresco" sin cerrar la aplicación.
        """
        self.whale_activity_hashes.clear()
        self.top_positions_hashes.clear()
        self.accumulated_whale_data.clear()
        self.accumulated_positions_data.clear()
        
        # Limpiar las tablas visibles también
        for treeview in self.treeviews.values():
            for item in treeview.get_children():
                treeview.delete(item)
        
        # Actualizar estado
        self.status_label.configure(text="🧹 Historial limpiado - Esperando nueva actualización...")
        logging.info("Datos acumulados limpiados por el usuario")
    
    def show_debug_info(self):
        """Muestra información de debug sobre el estado del sistema de acumulación."""
        debug_window = ctk.CTkToplevel(self)
        debug_window.geometry("600x500")
        debug_window.title("Estado del Sistema de Acumulación")
        
        debug_text = ctk.CTkTextbox(debug_window)
        debug_text.pack(expand=True, fill="both", padx=10, pady=10)
        
        # Información detallada sobre el estado actual
        info = f"""
ESTADO DEL SISTEMA DE ACUMULACIÓN

Configuración:
- URL objetivo: {URL}
- Timeout: {TIMEOUT}ms
- Límite whale activity: {self.max_whale_activity}
- Límite top positions: {self.max_top_positions}

Datos Acumulados:
- Actividades de ballenas únicas: {len(self.accumulated_whale_data)}
- Hashes de actividades: {len(self.whale_activity_hashes)}
- Top posiciones únicas: {len(self.accumulated_positions_data)}
- Hashes de posiciones: {len(self.top_positions_hashes)}

Estado Actual:
- Scraping en progreso: {self.is_scraping}
- Estado: {self.status_label.cget('text')}

Cómo Funciona el Sistema:
1. RESUMEN: Se reemplaza completamente en cada actualización (snapshot actual)
2. WHALE ACTIVITY: Se agregan solo actividades nuevas al principio de la lista
3. TOP POSITIONS: Se agregan solo posiciones nuevas al principio de la lista

Detección de Elementos Nuevos:
- Cada fila de datos genera un hash único basado en sus valores clave
- Solo se agregan elementos con hashes que no hemos visto antes
- Los elementos más nuevos aparecen arriba en las listas

Límites de Memoria:
- El sistema mantiene automáticamente un máximo de elementos
- Los elementos más antiguos se eliminan cuando se supera el límite
- Esto evita que el programa use demasiada memoria con el tiempo

Consejos:
- Usa "Limpiar Historial" para empezar fresco
- Los datos se ordenan automáticamente con los más nuevos arriba
- El sistema detecta automáticamente cambios reales vs. duplicados
"""
        
        debug_text.insert("0.0", info)
        debug_text.configure(state="disabled")
        
        # Botón para cerrar
        close_btn = ctk.CTkButton(debug_window, text="Cerrar", command=debug_window.destroy)
        close_btn.pack(pady=10)
    
    def on_update_click(self):
        """Maneja el clic en el botón de actualización con lógica de acumulación."""
        if self.is_scraping:
            return
        
        self.is_scraping = True
        self.update_btn.configure(state="disabled", text="⏳ Obteniendo y procesando...")
        self.status_label.configure(text="🔄 Extrayendo datos de Coinglass...")
        
        # Ejecutar scraping en un hilo separado
        threading.Thread(target=self.run_scraping, daemon=True).start()
    
    def run_scraping(self):
        """Ejecuta el scraping en un hilo separado con lógica de acumulación."""
        try:
            # Ejecutar el scraping asíncrono
            df_overview, df_whales, df_bottom = asyncio.run(fetch_all())
            
            # Actualizar la GUI en el hilo principal con lógica de acumulación
            self.after(0, lambda: self.update_tables_with_accumulation(df_overview, df_whales, df_bottom))
            
        except Exception as e:
            error_msg = f"❌ Error: {str(e)}"
            logging.error(error_msg)
            import traceback
            logging.error(traceback.format_exc())
            self.after(0, lambda: self.show_error(error_msg))
    
    def update_tables_with_accumulation(self, df_overview, df_whales, df_bottom):
        """
        Actualiza todas las tablas aplicando lógica de acumulación inteligente.
        
        - Resumen: Se reemplaza completamente (es un snapshot del estado actual)
        - Whale Activity: Se agregan solo elementos nuevos al principio
        - Top Positions: Se agregan solo elementos nuevos al principio
        """
        new_whales = 0
        new_positions = 0
        
        try:
            # 1. Actualizar Resumen (comportamiento normal - reemplazar)
            self.update_overview_table(df_overview)
            
            # 2. Acumular Whale Activity (solo agregar elementos nuevos)
            if not df_whales.empty:
                new_whales = self.accumulate_whale_activity(df_whales)
                self.update_accumulated_table("whales", self.accumulated_whale_data, 
                                               ["Address", "Symbol", "Activity", "Position", "Price", "Time"])
            
            # 3. Acumular Top Positions (solo agregar elementos nuevos)
            if not df_bottom.empty:
                new_positions = self.accumulate_top_positions(df_bottom)
                # Usar las columnas originales del DataFrame para mantener consistencia
                original_columns = list(df_bottom.columns) if not df_bottom.empty else []
                self.update_accumulated_table("positions", self.accumulated_positions_data, original_columns)
            
            # Actualizar estado con información detallada
            status_parts = []
            if not df_overview.empty:
                status_parts.append(f"📊 Resumen actualizado")
            if new_whales > 0:
                status_parts.append(f"🐋 {new_whales} nuevas actividades")
            elif len(self.accumulated_whale_data) > 0:
                status_parts.append(f"🐋 Sin nuevas actividades")
            if new_positions > 0:
                status_parts.append(f"🏆 {new_positions} nuevas posiciones")
            elif len(self.accumulated_positions_data) > 0:
                status_parts.append(f"🏆 Sin nuevas posiciones")
            
            if status_parts:
                status_msg = f"✅ {' | '.join(status_parts)} | Total: {len(self.accumulated_whale_data)} ballenas, {len(self.accumulated_positions_data)} posiciones"
            else:
                status_msg = "✅ Actualización completada"
            
            self.status_label.configure(text=status_msg)
            self.update_btn.configure(state="normal", text="📊 Actualizar y Acumular Datos")
            self.is_scraping = False
            
            # Log del resultado
            logging.info(f"Actualización completada: {new_whales} nuevas actividades, {new_positions} nuevas posiciones")
            
        except Exception as e:
            logging.error(f"Error durante actualización con acumulación: {e}")
            import traceback
            logging.error(traceback.format_exc())
            self.show_error(f"Error durante actualización: {str(e)}")
    
    def accumulate_whale_activity(self, df_whales):
        """
        Acumula nuevas actividades de ballenas con validación mejorada.
        Se asegura de no incluir headers como filas de datos.
        Retorna el número de nuevas actividades agregadas.
        """
        new_count = 0
        new_activities = []
        
        # Validar que el DataFrame no esté vacío y tenga las columnas esperadas
        if df_whales.empty:
            logging.warning("DataFrame de whale activity está vacío")
            return 0
        
        # Validar que las columnas sean las esperadas (no headers como datos)
        expected_columns = ["Address", "Symbol", "Activity", "Position", "Price", "Time"]
        actual_columns = list(df_whales.columns)
        
        logging.info(f"Columnas actuales de whale activity: {actual_columns}")
        
        # Procesar cada fila del DataFrame recién obtenido
        for idx, row in df_whales.iterrows():
            # Validar que la fila contenga datos reales, no headers repetidos
            address_value = str(row.get('Address', '')).strip()
            
            # Filtrar filas que obviamente son headers (contienen textos como "Address", "Symbol", etc.)
            if address_value.lower() in ['address', 'user', 'symbol', ''] or \
               address_value.lower().startswith('0x') == False and len(address_value) < 10:
                logging.debug(f"Filtrando fila sospechosa de ser header: {address_value}")
                continue
            
            # Crear diccionario con los datos de la fila
            row_dict = {
                'Address': str(row.get('Address', '')).strip(),
                'Symbol': str(row.get('Symbol', '')).strip(),
                'Activity': str(row.get('Activity', '')).strip(),
                'Position': str(row.get('Position', '')).strip(),
                'Price': str(row.get('Price', '')).strip(),
                'Time': str(row.get('Time', '')).strip(),
                'timestamp_added': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            # Validar que tengamos datos reales (no vacíos en campos clave)
            if not row_dict['Address'] or not row_dict['Symbol']:
                logging.debug(f"Filtrando fila con datos insuficientes: {row_dict}")
                continue
            
            # Crear hash único para esta actividad usando solo campos relevantes
            # (excluyendo 'Time' porque puede variar ligeramente entre scrappings)
            hash_data = {
                'address': row_dict['Address'].lower(),  # Normalizar case
                'symbol': row_dict['Symbol'].upper(),    # Normalizar case
                'activity': row_dict['Activity'].lower(), # Normalizar case
                'position': row_dict['Position'],
                'price': row_dict['Price']
            }
            
            # Crear hash de manera más robusta
            hash_string = str(sorted(hash_data.items()))
            row_hash = hashlib.md5(hash_string.encode()).hexdigest()
            
            # Si nunca hemos visto esta actividad, la agregamos
            if row_hash not in self.whale_activity_hashes:
                self.whale_activity_hashes.add(row_hash)
                new_activities.append(row_dict)
                new_count += 1
                logging.debug(f"Nueva actividad única detectada: {row_dict['Address'][:10]}... {row_dict['Symbol']} - {row_dict['Activity']}")
            else:
                logging.debug(f"Actividad duplicada ignorada: {row_dict['Address'][:10]}... {row_dict['Symbol']}")
        
        # Agregar nuevas actividades al principio de la lista acumulada
        # (los elementos más nuevos aparecen arriba)
        self.accumulated_whale_data = new_activities + self.accumulated_whale_data
        
        # Mantener solo los últimos N elementos para evitar uso excesivo de memoria
        if len(self.accumulated_whale_data) > self.max_whale_activity:
            # Remover elementos que superan el límite y sus hashes correspondientes
            removed_count = len(self.accumulated_whale_data) - self.max_whale_activity
            removed_items = self.accumulated_whale_data[self.max_whale_activity:]
            self.accumulated_whale_data = self.accumulated_whale_data[:self.max_whale_activity]
            
            # Remover los hashes de los elementos eliminados
            for item in removed_items:
                # Recrear el hash para poder eliminarlo del set
                item_hash_data = {
                    'address': item['Address'].lower(),
                    'symbol': item['Symbol'].upper(),
                    'activity': item['Activity'].lower(),
                    'position': item['Position'],
                    'price': item['Price']
                }
                item_hash_string = str(sorted(item_hash_data.items()))
                item_hash = hashlib.md5(item_hash_string.encode()).hexdigest()
                self.whale_activity_hashes.discard(item_hash)
            
            logging.info(f"Eliminados {removed_count} elementos antiguos de whale activity para mantener límite")
        
        return new_count
    
    def accumulate_top_positions(self, df_positions):
        """
        Acumula nuevas top positions usando un sistema de hash más robusto.
        Agrega solo posiciones genuinamente únicas o cambios reales.
        Retorna el número de nuevas posiciones agregadas.
        """
        new_count = 0
        new_positions = []
        
        # Validar que el DataFrame no esté vacío
        if df_positions.empty:
            logging.warning("DataFrame de top positions está vacío")
            return 0
        
        logging.info(f"Procesando {len(df_positions)} posiciones de la tabla...")
        
        # Procesar cada fila del DataFrame recién obtenido
        for idx, row in df_positions.iterrows():
            # Crear diccionario con los datos de la fila de manera más robusta
            row_dict = {}
            for col in df_positions.columns:
                try:
                    # Obtener el valor específico de la celda
                    cell_value = row.iloc[df_positions.columns.get_loc(col)]
                    # Verificar si es nulo de manera segura
                    if pd.isna(cell_value):
                        row_dict[col] = ""
                    else:
                        row_dict[col] = str(cell_value).strip()
                except (IndexError, KeyError) as e:
                    logging.warning(f"Error al procesar columna '{col}' en fila {idx}: {e}")
                    row_dict[col] = ""
            
            # Validar que tengamos datos mínimos válidos
            user_field = row_dict.get('User', '') or row_dict.get('user', '')
            symbol_field = row_dict.get('Symbol', '') or row_dict.get('symbol', '')
            position_field = row_dict.get('Position', '') or row_dict.get('position', '')
            
            # Filtrar filas que obviamente son headers o datos inválidos
            if not user_field or not symbol_field or \
               user_field.lower() in ['user', 'trader', 'address'] or \
               symbol_field.lower() in ['symbol', 'pair', 'token']:
                logging.debug(f"Filtrando fila inválida: User={user_field}, Symbol={symbol_field}")
                continue
            
            # Agregar marca temporal de cuándo lo detectamos
            row_dict['timestamp_added'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Crear hash único usando solo los campos más estables e importantes
            # No usamos campos que pueden variar frecuentemente como PnL o precios actuales
            hash_data = {
                'user': user_field.lower().strip(),          # Normalizar user
                'symbol': symbol_field.upper().strip(),       # Normalizar symbol  
                'side': row_dict.get('Side', '').lower().strip(),  # Long/Short
                'position_size': position_field.strip(),      # El tamaño de la posición
                # Incluir entry price para distinguir entre diferentes posiciones del mismo trader
                'entry_price': row_dict.get('Entry_Price', '').strip()
            }
            
            # Filtrar campos vacíos del hash (para que no interfieran)
            hash_data = {k: v for k, v in hash_data.items() if v}
            
            # Crear hash robusto y consistente
            hash_string = str(sorted(hash_data.items()))
            row_hash = hashlib.md5(hash_string.encode()).hexdigest()
            
            # Log para debug del proceso de hash
            logging.debug(f"Row {idx}: Hash data = {hash_data}, Hash = {row_hash[:8]}...")
            
            # Si nunca hemos visto esta combinación exacta, la agregamos
            if row_hash not in self.top_positions_hashes:
                self.top_positions_hashes.add(row_hash)
                new_positions.append(row_dict)
                new_count += 1
                # Log más detallado para debug
                user_info = user_field[:15] if user_field else 'Unknown'
                logging.info(f"Nueva posición única: {user_info}... {symbol_field} {row_dict.get('Side', '')} {position_field}")
            else:
                # Log cuando se detecta un duplicado
                user_info = user_field[:15] if user_field else 'Unknown'
                logging.debug(f"Posición duplicada: {user_info}... {symbol_field}")
        
        # Agregar nuevas posiciones al principio de la lista acumulada
        self.accumulated_positions_data = new_positions + self.accumulated_positions_data
        
        # Mantener solo los últimos N elementos para gestión de memoria
        if len(self.accumulated_positions_data) > self.max_top_positions:
            removed_count = len(self.accumulated_positions_data) - self.max_top_positions
            removed_items = self.accumulated_positions_data[self.max_top_positions:]
            self.accumulated_positions_data = self.accumulated_positions_data[:self.max_top_positions]
            
            # Remover los hashes de los elementos eliminados de manera consistente
            for item in removed_items:
                # Recrear el hash exactamente de la misma manera que lo creamos arriba
                removed_hash_data = {
                    'user': item.get('User', '').lower().strip(),
                    'symbol': item.get('Symbol', '').upper().strip(),
                    'side': item.get('Side', '').lower().strip(),
                    'position_size': item.get('Position', '').strip(),
                    'entry_price': item.get('Entry_Price', '').strip()
                }
                # Filtrar campos vacíos igual que arriba
                removed_hash_data = {k: v for k, v in removed_hash_data.items() if v}
                removed_hash_string = str(sorted(removed_hash_data.items()))
                removed_hash = hashlib.md5(removed_hash_string.encode()).hexdigest()
                self.top_positions_hashes.discard(removed_hash)
            
            logging.info(f"Eliminados {removed_count} elementos antiguos de top positions para mantener límite")
        
        # Log final del resultado
        logging.info(f"Acumulación completada: {new_count} nuevas posiciones de {len(df_positions)} procesadas")
        logging.info(f"Total acumulado actual: {len(self.accumulated_positions_data)} posiciones")
        
        return new_count
    
    def update_accumulated_table(self, table_name, accumulated_data, expected_columns):
        """
        Actualiza una tabla con datos acumulados, mostrando todos los elementos guardados
        con los más nuevos arriba.
        """
        treeview = self.treeviews[table_name]
        
        # Limpiar datos existentes
        for item in treeview.get_children():
            treeview.delete(item)
        
        if not accumulated_data:
            # Mostrar mensaje si no hay datos acumulados
            treeview["columns"] = ("Estado",)
            treeview.heading("Estado", text="Estado")
            treeview.insert("", "end", values=("No hay datos acumulados aún",))
            return
        
        # Usar las columnas esperadas más una columna de timestamp
        display_columns = expected_columns + ["Detectado en"]
        
        # Limpiar nombres de columnas
        clean_columns = [clean_column_name(col) for col in display_columns]
        
        # Asegurar unicidad de nombres
        unique_columns = []
        for i, col in enumerate(clean_columns):
            unique_col = col
            counter = 1
            while unique_col in unique_columns:
                unique_col = f"{col}_{counter}"
                counter += 1
            unique_columns.append(unique_col)
        
        try:
            treeview["columns"] = unique_columns
            
            # Configurar headers (mostrar nombres originales)
            for i, col in enumerate(unique_columns):
                original_col = display_columns[i] if i < len(display_columns) else col
                treeview.heading(col, text=original_col)
                treeview.column(col, width=120, minwidth=80, anchor="center")
            
            # Insertar datos acumulados (ya están ordenados con los más nuevos arriba)
            for item in accumulated_data:
                # Construir lista de valores en el orden correcto
                values = []
                for col in expected_columns:
                    values.append(item.get(col, ""))
                # Agregar timestamp
                values.append(item.get('timestamp_added', ''))
                
                treeview.insert("", "end", values=values)
            
            logging.info(f"Tabla {table_name} actualizada con {len(accumulated_data)} elementos acumulados")
            
        except Exception as e:
            logging.error(f"Error al configurar treeview acumulativo de {table_name}: {e}")
            # Fallback: mostrar mensaje de error
            treeview["columns"] = ("Error",)
            treeview.heading("Error", text="Error")
            treeview.insert("", "end", values=(f"Error al mostrar datos: {str(e)}",))
    
    def update_overview_table(self, df):
        """
        Actualiza la tabla de resumen (comportamiento normal - reemplazar completamente).
        Los datos se muestran horizontalmente (una fila, múltiples columnas).
        """
        treeview = self.treeviews["resumen"]
        
        # Limpiar datos existentes
        for item in treeview.get_children():
            treeview.delete(item)
        
        if df.empty:
            # Mostrar mensaje si no hay datos
            treeview["columns"] = ("Estado",)
            treeview.heading("Estado", text="Estado")
            treeview.insert("", "end", values=("No se pudieron obtener datos",))
            return
        
        # Configurar columnas con validación adicional
        columns = [clean_column_name(col) for col in df.columns]
        
        # Asegurarse de que todos los nombres de columnas sean únicos
        unique_columns = []
        for i, col in enumerate(columns):
            unique_col = col
            counter = 1
            while unique_col in unique_columns:
                unique_col = f"{col}_{counter}"
                counter += 1
            unique_columns.append(unique_col)
        
        try:
            treeview["columns"] = unique_columns
            treeview["displaycolumns"] = unique_columns
            
            # Configurar headers y anchos de columna
            for i, col in enumerate(unique_columns):
                original_col = df.columns[i]
                treeview.heading(col, text=original_col)  # Mostrar el nombre original en el header
                treeview.column(col, width=150, minwidth=100, anchor="center")
            
            # Insertar la única fila de datos
            values = [str(val) for val in df.iloc[0].values]
            treeview.insert("", "end", values=values)
            
            logging.info(f"Tabla de resumen actualizada exitosamente con {len(unique_columns)} columnas")
            
        except Exception as e:
            logging.error(f"Error al configurar treeview de resumen: {e}")
            # Fallback: mostrar mensaje de error
            treeview["columns"] = ("Error",)
            treeview.heading("Error", text="Error")
            treeview.insert("", "end", values=(f"Error al mostrar datos: {str(e)}",))
    
    def show_error(self, error_msg):
        """Muestra un mensaje de error y restablece el estado de la GUI."""
        self.status_label.configure(text=error_msg)
        self.update_btn.configure(state="normal", text="📊 Actualizar y Acumular Datos")
        self.is_scraping = False

# ----------------------------
# PUNTO DE ENTRADA
# ----------------------------
if __name__ == "__main__":
    # Configurar logging
    logging.info("Iniciando aplicación Coinglass Hyperliquid con sistema de acumulación v2.0...")
    
    # Crear y ejecutar la aplicación
    app = CoingglassApp()
    app.mainloop()