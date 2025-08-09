# Plan de Acción Definitivo para la Reparación y Puesta en Marcha de `tradingbot3`

Asistente, el objetivo es ejecutar una reparación final y precisa del proyecto. Los intentos anteriores revelaron problemas fundamentales de entorno y de inicialización de código que causaron fallos en cascada. Este plan soluciona esas causas raíz. **No queremos datos mock, ni soluciones temporales, ni cambiar la tecnología (Playwright se queda).**

### Contexto de los Fallos Críticos

1.  **`NotImplementedError` en Playwright:** La causa raíz es una incompatibilidad entre la política de eventos `asyncio` por defecto que usa `uvicorn` en Windows (`ProactorEventLoop`) y la forma en que Playwright necesita gestionar subprocesos. El scraper es funcional, pero el entorno de ejecución es hostil.
2.  **`AttributeError: 'Config' object has no attribute '_config'`:** La clase `Config` se instancia en varios módulos antes de que el evento `startup` de FastAPI la haya cargado, resultando en un objeto "vacío" que causa fallos en todas las llamadas a la API de Binance. Es un problema de orden de inicialización.
3.  **`SyntaxError` en `advanced_analyzer.py`:** Un error de sintaxis simple (un docstring mal cerrado) está impidiendo que se carguen todos los módulos que dependen de él, como el `DecisionEngine`.

### **Fase 0: Limpieza de Soluciones Temporales**

Antes de aplicar los arreglos correctos, debemos revertir todos los "bypass" y soluciones parciales que se implementaron. El objetivo es trabajar sobre una base de código limpia.

1.  **Revertir `web/main.py`:** Elimina cualquier función de datos "mock" para `scrape_whale_data` y `get_news`. Restaura la importación original del scraper:
    ```python
    from core.analysis.market_data.scrapers.coinglass_scraper import scrape_whale_data
    ```
2.  **Revertir `core/analysis/__init__.py`:** Elimina los bloques `try...except` que envolvían las importaciones de `AdvancedAnalyzer` y `DecisionEngine`. Deben ser imports directos.
3.  **Revertir `core/analysis/decision/engine.py`:** Elimina el `try...except` alrededor de la importación de `AdvancedAnalyzer`.

### **Fase 1: El Arreglo Fundamental**

Aplica estas tres soluciones en orden.

**1.1. Solución al `NotImplementedError` de Playwright/Asyncio**

* **Archivo a modificar:** `web/main.py`
* **Acción:** Justo al principio del archivo, antes de cualquier otra línea de código, inserta este bloque. Forzará a `asyncio` a usar una política compatible con Playwright en Windows.

    ```python
    # web/main.py

    import sys
    import asyncio

    # --- FIX CRÍTICO PARA PLAYWRIGHT EN WINDOWS ---
    # En Windows, el event loop por defecto de asyncio (ProactorEventLoop) no es compatible
    # con la forma en que Playwright maneja subprocesos. Forzamos el uso de
    # SelectorEventLoop, que sí es compatible.
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    # --- FIN DEL FIX ---

    # El resto de tus imports (FastAPI, etc.) van DESPUÉS de este bloque.
    from fastapi import FastAPI, Request, HTTPException, WebSocket
    # ... resto del archivo
    ```

**1.2. Solución al `AttributeError` del Objeto de Configuración**

* **Archivo a modificar:** `config/config.py`
* **Acción:** Reemplaza el método `__new__` completo con esta versión mejorada, que asegura que la configuración se cargue de forma segura en el momento de la creación de la instancia, evitando así el problema de inicialización.

    ```python
    # config/config.py

    def __new__(cls, config_path: str = "config/config.yaml"):
        if not hasattr(cls, '_instance'):
            cls._instance = super(Config, cls).__new__(cls)
            cls._instance._config = {}  # Inicializar el atributo para evitar errores
            try:
                # Carga la configuración la primera vez que se instancia
                cls._instance._config = load_config(config_path)
                print("INFO: Configuración cargada y validada en la creación de la instancia.")
            except Exception as e:
                print(f"ERROR FATAL: No se pudo cargar el archivo de configuración '{config_path}': {e}")
                # En lugar de continuar con un config vacío, es mejor fallar rápido.
                raise e
        return cls._instance
    ```

**1.3. Solución al `SyntaxError`**

* **Archivo a modificar:** `core/analysis/sentiment/advanced_analyzer.py`
* **Acción:** Revisa el archivo (especialmente cerca de las líneas 1125-1166 que mencionaba el error) y encuentra el `"""` o `'''` que no tiene su par de cierre. Asegúrate de que todos los docstrings y comentarios multilínea estén correctamente cerrados.

### **Fase 2: Ejecución y Verificación Final**

Una vez aplicados los tres arreglos:

1.  **Asegura el Entorno:**
    * Verifica que la base de datos de Docker esté corriendo: `docker-compose up -d`
    * Asegura que todas las dependencias estén instaladas: `pip install -r requirements.txt`
    * Confirma que Playwright tiene sus navegadores: `playwright install`
2.  **Inicializa la Base de Datos (solo si es la primera vez):**
    * `python init_database.py`
3.  **Ejecuta la Aplicación:**
    * `uvicorn web.main.app --reload`
4.  **Verifica los Criterios de Éxito:**
    * La aplicación debe arrancar **sin ningún `AttributeError` o `NotImplementedError`**.
    * Abre `http://127.0.0.1:8000`.
    * La sección de noticias debe mostrar artículos reales de la base de datos (o un mensaje de "base de datos vacía", pero no un error).
    * La sección "Whale Scrapper" debe mostrar un estado de carga y, después de unos segundos, poblarse con **datos reales extraídos en vivo de Coinglass**.
    * Todas las demás secciones (precio, libro de órdenes) deben funcionar correctamente.

Este plan es exhaustivo y ataca la raíz de los problemas. Al finalizar, el sistema debe ser estable y completamente funcional.