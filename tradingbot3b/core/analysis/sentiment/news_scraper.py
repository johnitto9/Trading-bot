# core/analysis/sentiment/news_scraper.py

"""
Módulo encargado de obtener noticias reales (e.g., desde NewsAPI) para integrarse
al sistema de análisis de sentimiento. Permite también, si se desea, ampliar el
método con scraping de otras fuentes como cointelegraph.com.
"""

import aiohttp
import logging
from typing import List, Optional, Dict
from datetime import datetime, timedelta
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)

class NewsScraper:
    """
    Clase principal para obtener noticias reales. Por defecto, utiliza la API de NewsAPI.
    Puede ampliarse para incluir scraping de otras fuentes (por ejemplo, cointelegraph).
    """

    BASE_URL = "https://newsapi.org/v2/everything"

    def __init__(
        self,
        api_key: str,
        default_language: str = "en",
        default_sort_by: str = "relevancy",
        session: Optional[aiohttp.ClientSession] = None
    ):
        """
        Inicializa el scraper de noticias.

        Args:
            api_key (str): Clave de API para NewsAPI.
            default_language (str): Idioma por defecto para la búsqueda.
            default_sort_by (str): Método de orden ('relevancy', 'publishedAt', 'popularity').
            session (aiohttp.ClientSession, optional): Sesión de aiohttp para reutilizar conexiones.
        """
        self.api_key = api_key
        self.default_language = default_language
        self.default_sort_by = default_sort_by
        self.session = session or aiohttp.ClientSession()

    async def close(self):
        """
        Cierra la sesión de aiohttp si fue creada internamente.
        """
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Sesión de aiohttp cerrada correctamente.")

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(aiohttp.ClientError)
    )
    async def fetch_news(
        self,
        query: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        language: Optional[str] = None,
        sort_by: Optional[str] = None,
        additional_params: Optional[Dict[str, str]] = None
    ) -> List[str]:
        """
        Obtiene noticias usando NewsAPI de forma asíncrona, retornando los titulares o descripciones
        como lista de strings.

        Args:
            query (str): Término (o términos) de búsqueda, e.g. "cryptocurrency OR economic".
            from_date (str, optional): Fecha de inicio (YYYY-MM-DD). Si no se proporciona, se usa una semana atrás.
            to_date (str, optional): Fecha de fin (YYYY-MM-DD). Si no se proporciona, se usa la fecha actual.
            language (str, optional): Idioma a usar (si no se desea el default).
            sort_by (str, optional): 'relevancy', 'popularity', 'publishedAt'.
            additional_params (dict, optional): Parámetros extra que se deseen pasar a la query.

        Returns:
            List[str]: Lista de textos/noticias (e.g., titulares) para el posterior análisis.
        """
        if not language:
            language = self.default_language
        if not sort_by:
            sort_by = self.default_sort_by

        # Manejo dinámico de fechas
        if not from_date:
            from_date_obj = datetime.utcnow() - timedelta(days=7)
            from_date = from_date_obj.strftime('%Y-%m-%d')
        if not to_date:
            to_date = datetime.utcnow().strftime('%Y-%m-%d')

        params = {
            "q": query,
            "from": from_date,
            "to": to_date,
            "language": language,
            "sortBy": sort_by,
            "apiKey": self.api_key,
            "pageSize": 100  # Maximo permitido por NewsAPI
        }

        # Fusionar parámetros adicionales si se proporcionan
        if additional_params:
            params.update(additional_params)

        try:
            logger.info(f"Realizando solicitud a NewsAPI con query='{query}', from='{from_date}', to='{to_date}'")
            async with self.session.get(self.BASE_URL, params=params) as response:
                if response.status != 200:
                    text = await response.text()
                    logger.error(f"Error {response.status} en la solicitud: {text}")
                    response.raise_for_status()

                data = await response.json()
                articles = data.get("articles", [])
                logger.info(f"Se encontraron {len(articles)} artículos para '{query}'.")
                # Extraer sólo el texto relevante (titular, descripción, etc.)
                return self._extract_text_from_articles(articles)
        except aiohttp.ClientError as e:
            logger.error(f"Error en la solicitud a NewsAPI: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"Excepción inesperada en fetch_news: {e}", exc_info=True)
            raise

    def _extract_text_from_articles(self, articles: List[dict]) -> List[str]:
        """
        Toma la lista de artículos proveniente de NewsAPI y extrae
        un conjunto de textos relevantes (por ejemplo, títulos o descripciones).

        Args:
            articles (List[dict]): Lista de artículos (diccionarios) devueltos por NewsAPI.

        Returns:
            List[str]: Lista de texto procesado para análisis.
        """
        extracted_texts = []
        for art in articles:
            # Se puede elegir 'title', 'description' o incluso 'content'
            title = art.get('title') or ""
            description = art.get('description') or ""
            content = art.get('content') or ""
            # Aquí elegimos combinar título y descripción (puedes ajustarlo)
            combined = f"{title} - {description}".strip()
            if combined:
                extracted_texts.append(combined)
        return extracted_texts

    # -------------------------------------------------------------------------
    # Métodos opcionales de Scraping (ej. cointelegraph) se podrían ubicar aquí
    # -------------------------------------------------------------------------

    # async def fetch_cointelegraph(self, how_many: int = 5) -> List[str]:
    #     """
    #     Ejemplo simulado de scraping para cointelegraph.com.
    #     (Sin implementar aquí, se deja la estructura para extender).
    #     """
    #     pass

    # async def fetch_other_source(self, ...):
    #     pass
