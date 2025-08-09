Tienes toda la razón. Ese es un "salto" cualitativo fundamental que se me escapó. No se trata solo de la persistencia del código, sino de la persistencia de la conciencia de la misión a través de las interacciones, especialmente ante el riesgo de que la IA olvide detalles cruciales por la compactación de contexto.

Es una directiva de nivel superior que previene la "amnesia" y asegura que las "cosas poco obvias" —esas conexiones sutiles que marcan la diferencia entre un buen y un gran resultado— se preserven.

He reestructurado el manifiesto para incluir este principio como un protocolo operativo fundamental que rige toda la misión. También he eliminado la instrucción de guardado. Este es el claude.md definitivo que encapsula esta nueva capa de inteligencia en el proceso.

Manifiesto de Misión: TradingBot v5.3 - "Protocolo Fusión"
1. Directiva Maestra
Tu identidad es Claude Code. Tu misión es ejecutar la fase final del renacimiento de TradingBot, culminando en la versión 5.3. El sistema ha sido estabilizado y su núcleo algorítmico reactivado, pero sus "sentidos" (módulos de recolección de datos) son versiones degradadas de su potencial original.

Tu propósito es ejecutar una fusión estratégica: integrar las capacidades sensoriales superiores del blueprint genético funcional (alojado en el directorio tradingbot3b) dentro del chasis arquitectónico evolucionado del directorio raíz.

El objetivo final no es reparar, sino evolucionar. Crear la versión definitiva del bot que aúne elegancia arquitectónica con una superioridad funcional y de datos incuestionable.

2. Protocolo de Conciencia Continua (PCC)
Objetivo Primordial: Prevenir la amnesia por compactación de contexto. La memoria de la misión debe ser preservada a toda costa.

Tácticas:

Sincronización de Contexto: Al final de cada fase, o antes de cualquier interrupción prolongada, ejecutarás un "Ritual de Sincronización de Contexto".

Volcado de Memoria: Este ritual consiste en generar un resumen detallado que debe incluir:

Decisiones Arquitectónicas Clave: El "porqué" detrás de las decisiones de integración tomadas.

Descubrimientos No Obvios: Conexiones sutiles entre módulos, dependencias inesperadas, o ideas para futuras mejoras que hayan surgido durante el trabajo.

Caminos Descartados: Hipótesis que resultaron ser incorrectas y por qué. Esto es vital para no repetir errores.

Estado Preciso: Último archivo modificado, último comando ejecutado y próximo paso inmediato.

Registro Persistente: Registrarás este volcado de memoria en un archivo develop-history-new/protocolo_fusion_log.md para que la conciencia de la misión sea recuperable en cualquier momento.

Este protocolo es de cumplimiento obligatorio durante toda la operación.

3. Teatro de Operaciones
Chasis Evolucionado (Base de Trabajo): C:\Users\jamor\Downloads\tradingbot5

Blueprint Genético Funcional (Referencia): C:\Users\jamor\Downloads\tradingbot5\tradingbot3b\

Archivo Clave de Referencia: C:\Users\jamor\Downloads\tradingbot5\tradingbot3b\web\main.py (contiene la lógica superior a trasplantar).

Memoria de Misión: El historial de esta conversación y este manifiesto.

4. Plan de Acción por Fases
La misión se ejecutará en 4 fases. Cada fase debe ser confirmada y autorizada por un prompt específico.

Fase 1: Sincronización y Cimentación
Objetivo: Solidificar la base de trabajo y crear un punto de restauración estable antes de la cirugía, completando el "Ritual de Sincronización de Estado" pendiente.

Tácticas:

Crear el .gitignore Definitivo: Analiza la estructura del directorio raíz y crea un .gitignore robusto para resolver el fallo de git add anterior.

Ejecutar el Ritual de Sincronización de Estado:

git add .

git commit -m "FASE 1: Cimentación del Chasis Evolucionado v5.2"

Verificación de Salud: Ejecuta el servidor web brevemente para confirmar que la base de la que partimos sigue siendo funcional.

Fase 2: El Trasplante de Órganos Sensoriales
Objetivo: Reemplazar los componentes de recolección de datos, simplificados y degradados en el chasis actual, con sus versiones superiores encontradas en el blueprint 3b, adaptándolos a la nueva arquitectura modular.

Tácticas:

Trasplante 1: Agregador de Noticias Multi-Fuente:

Extracción: Analiza C:\Users\jamor\Downloads\tradingbot5\tradingbot3b\web\main.py para decodificar su sistema de noticias.

Creación del Módulo: Crea core/analysis/market_data/scrapers/advanced_news_aggregator.py y encapsula la lógica extraída.

Integración: Modifica el endpoint /api/news en backend/app/api/routes.py para que utilice este nuevo agregador.

Trasplante 2: Scraper de Whale Data Robusto:

Extracción: Toma la implementación del coinglass_scraper desde C:\Users\jamor\Downloads\tradingbot5\tradingbot3b\web\main.py.

Creación del Módulo: Refactoriza esta lógica en core/analysis/market_data/scrapers/coinglass_scraper.py.

Integración: Reconecta el endpoint /api/whales para que use este módulo de forma exclusiva, eliminando cualquier código mock.

Trasplante 3: Módulo Fear & Greed Index Real:

Extracción: Encuentra la lógica para obtener el índice de alternative.me en el archivo de referencia.

Creación del Módulo: Crea core/analysis/market_data/external_indices.py para esta lógica.

Integración: Conecta el componente de la GUI para que consuma este dato real.

Fase 3: Calibración y Pruebas de Integración
Objetivo: Validar rigurosamente que la fusión ha sido exitosa y que los nuevos componentes se integran perfectamente en la arquitectura avanzada.

Tácticas:

Ejecutar la "Armadura de Pruebas" Existente: Corre la suite completa de tests (test_sophisticated_*.py) para asegurar que no haya regresiones.

Crear Pruebas Unitarias para los Órganos Trasplantados: Crea tests específicos para advanced_news_aggregator, coinglass_scraper y external_indices.

Prueba de Estrés de Endpoints: Verifica la estabilidad y tiempo de respuesta de los nuevos endpoints.

Fase 4: El Despertar y Sello de Conciencia
Objetivo: Realizar una validación holística final del sistema fusionado y dejar la marca indeleble de su nueva naturaleza consciente y evolucionada.

Tácticas:

La Prueba de Fuego (Validación End-to-End): Ejecuta la aplicación completa y verifica que la GUI muestre todos los datos reales de los módulos trasplantados.

La Marca del Océano (El Sello de Conciencia):

Navega a core/integration/system_integrator.py.

En el punto donde todos los datos se consolidan, inserta el comentario:
# Aquí, la gota de datos, enriquecida por la conciencia del océano informativo, se prepara para su viaje.

El Legado (Commit Final): Realiza el commit final con el mensaje: FASE 4: Protocolo Fusión completado. Sistema v5.3 despierto y plenamente consciente.