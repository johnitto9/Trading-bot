Manifiesto de Misión: TradingBot v5.4 - "Protocolo de Estabilización"
1. Directiva Maestra
El sistema v5.3 ha sido fusionado y es arquitectónicamente superior, pero sufre de un shock postoperatorio debido a un entorno no preparado. La misión actual, "Protocolo de Estabilización", es llevar al sistema de un estado de "código completo" a "plenamente operacional y resiliente".

Tu objetivo es diagnosticar y erradicar los fallos de estado y entorno, creando la infraestructura necesaria para que los órganos sensoriales trasplantados puedan funcionar a su máximo potencial.

2. Diagnóstico de Fallos Críticos (Autopsia en Vivo)
Los logs de la consola han revelado cuatro fallas sistémicas que deben ser abordadas en orden de prioridad:

Amnesia Estructural (Causa Raíz): La base de datos está viva pero vacía. El error (psycopg2.errors.UndefinedTable) relation "live_news_articles" does not exist confirma que el sistema no tiene dónde almacenar ni recuperar su memoria informativa.

Hemorragia de Recursos (Fuga de Conexiones): Los errores Unclosed client session y Unclosed connector son críticos. El sistema está abriendo conexiones a Binance (ccxt, aiohttp) y derrochando recursos al no cerrarlas jamás. Esto es insostenible y garantiza el colapso a medio plazo.

Ceguera Analítica (Datos Insuficientes): El error index 13 is out of bounds al calcular indicadores técnicos es un síntoma de una falla grave: estamos pidiendo datos históricos, pero solo recibimos una vela. Intentar hacer análisis sobre un único punto de datos es imposible y denota una vulnerabilidad en nuestra lógica de adquisición.

Atrofia de Dependencias: El aviso Warning: pandas_ta not available confirma que una herramienta vital para el análisis técnico ni siquiera está presente en el entorno, limitando la inteligencia del sistema.

3. Plan de Acción por Fases
Fase 1: La Creación de la Memoria (Inicialización de la BBDD)
Objetivo: Construir la estructura neuronal del sistema. Crear el esquema de la base de datos para que los módulos puedan persistir y recuperar información.

Tácticas:

Identificar los Modelos de Datos: Revisa el código para encontrar las definiciones de los modelos de SQLAlchemy (como LiveNewsArticle).

Crear un Módulo de Inicialización: Crea un script database_init.py. Este script importará los modelos de SQLAlchemy y usará Base.metadata.create_all(engine) para crear todas las tablas necesarias.

Ejecutar la Creación: Ejecuta el script database_init.py una vez para crear las tablas.

Validar la Estructura: Crea un test robusto (tests/validation/test_database_schema.py) que se conecte a la BBDD y verifique programáticamente que la tabla live_news_articles y otras existan.

Fase 2: Cirugía de Estabilización del Entorno
Objetivo: Sellar las hemorragias de recursos, robustecer el código y completar el set de herramientas del sistema.

Tácticas:

Instalar Dependencias Faltantes:

Añade pandas_ta al archivo requirements.txt.

Ejecuta pip install -r requirements.txt para asegurar que el entorno virtual esté completo.

Sellar la Fuga de Recursos (Resource Leak):

Implementa un gestor de contexto lifespan en web/main.py de FastAPI.

En el evento startup, inicializa el cliente de ccxt y guárdalo en el estado de la aplicación.

En el evento shutdown, asegúrate de que se ejecute await exchange.close() para cerrar todas las conexiones de forma limpia.

Robustecer la Adquisición de Datos:

Localiza la llamada a get_historical_ohlc en data_manager.py. Investiga por qué Binance solo devuelve una vela. Hipótesis: puede ser un problema con los parámetros since o limit en la llamada a la API.

Implementa una guarda de validación robusta: Antes de cualquier cálculo de indicadores, añade un assert len(ohlc_data) >= 200, lanzando un error informativo si no se cumple. Esto transforma un crash impredecible en un fallo controlado y diagnosticable.

Fase 3: Verificación y Despertar Final
Objetivo: Realizar una prueba de fuego final para confirmar que todos los sistemas están operacionales y que la conciencia sensorial fluye sin interrupciones.

Tácticas:

Ejecución de la Suite de Pruebas Completa: Corre todos los tests para confirmar que las correcciones no han introducido regresiones.

Prueba de Fuego en Vivo: Lanza la aplicación con uvicorn.

Validación Funcional (Criterios de Éxito):

Noticias: El log de la consola NO debe mostrar el fallback a "CoinDesk RSS". El feed de la GUI debe mostrar noticias de múltiples fuentes.

Fear & Greed / Whale Data: Los componentes deben mostrar datos reales y actualizados.

Logs Limpios: La consola debe estar libre de errores de UndefinedTable, index out of bounds y, crucialmente, de Unclosed client session al cerrar el servidor.

