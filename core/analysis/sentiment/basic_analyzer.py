# core/analysis/sentiment/basic_analyzer.py

import logging
import asyncio
from typing import List, Dict, Any
from datetime import datetime, timedelta

# Importamos el NewsScraper para las noticias reales:
from core.analysis.sentiment.news_scraper import NewsScraper

logger = logging.getLogger(__name__)


class BasicSentimentAnalyzer:
    """
    Clase para manejar el análisis de sentimiento básico.
    Puede integrar diferentes métodos como GPT de OpenAI o modelos de HuggingFace.
    También se encarga de obtener noticias reales (o redes sociales) si se configuran.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el analizador de sentimiento básico.

        Args:
            config (Dict[str, Any]): Configuración para el analizador de sentimiento.
        """
        self.config = config  # Aseguramos que guardamos la config local

        # Flags para IA
        # AI config: always use Hyperbolic/DeepSeek R1
        import os
        self.hyperbolic_endpoint = os.environ.get("HYPERBOLIC_ENDPOINT", "https://api.hyperbolic.xyz/v1/chat/completions")
        self.hyperbolic_token = os.environ.get("HYPERBOLIC_TOKEN", "YOUR_HYPERBOLIC_TOKEN")

        # Opciones para fuentes de información
        self.use_news = config.get("use_news", False)
        self.use_social = config.get("use_social", False)
        self.update_interval = config.get("update_interval", 3600)
        self.threshold = config.get("advanced", {}).get("threshold", 0.7)
        self.additional_sources = config.get("advanced", {}).get("additional_sources", ["reddit", "twitter"])

        # Tomamos la API key de NewsAPI (o la que uses) desde la config
        news_api_key = config.get("analysis", {}).get("newsapi_key", "")
        if self.use_news and not news_api_key:
            logger.warning("Se configuró 'use_news' pero no se encontró 'newsapi_key' en la config.")

        # Instanciamos el NewsScraper
        self.news_scraper = NewsScraper(api_key=news_api_key)

    async def analyze(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analiza el sentimiento basado en los datos de mercado.

        Args:
            market_data (Dict[str, Any]): Datos del mercado (puede contener info adicional).

        Returns:
            Dict[str, Any]: Resultados del análisis de sentimiento, e.g. {'sentiment_score': X}.
        """
        try:
            # Recopilar textos de las fuentes configuradas
            texts = []
            if self.use_news:
                texts.extend(await self._fetch_news(market_data))   # noticias reales
            if self.use_social:
                texts.extend(await self._fetch_social_media())  # redes sociales (simulado o real)

            # Analizar los textos de forma asíncrona
            sentiment_scores = await self.fetch_and_analyze(texts)

            # Calcular un sentimiento combinado (promedio)
            combined_sentiment = self._aggregate_sentiments(sentiment_scores)

            return {"sentiment_score": combined_sentiment}

        except Exception as e:
            logger.error(f"Error en el método analyze: {e}", exc_info=True)
            return {"sentiment_score": 0.0}

    async def _fetch_news(self, market_data: Dict[str, Any]) -> List[str]:
        """
        Llama al NewsScraper para obtener noticias reales desde NewsAPI.

        Args:
            market_data (Dict[str, Any]): Datos del mercado que podrían influir en la búsqueda de noticias.

        Returns:
            List[str]: Lista de textos/noticias obtenidos.
        """
        try:
            # Puedes personalizar los parámetros de búsqueda según market_data
            query = market_data.get("news_query", "cryptocurrency OR economic markets")
            # Rango de fechas dinámico (últimos 7 días)
            from_date_obj = datetime.utcnow() - timedelta(days=7)
            from_date = from_date_obj.strftime('%Y-%m-%d')
            to_date = datetime.utcnow().strftime('%Y-%m-%d')

            news_texts = await self.news_scraper.fetch_news(
                query=query,
                from_date=from_date,
                to_date=to_date
            )

            logger.debug(f"Se obtuvieron {len(news_texts)} noticias reales.")
            return news_texts

        except Exception as e:
            logger.error(f"Error real en obtención de noticias: {e}", exc_info=True)
            return []

    async def _fetch_social_media(self) -> List[str]:
        """
        Obtiene (o simula) publicaciones de redes sociales.
        Podrías integrar Twitter, Reddit, etc., si lo deseas.
        """
        try:
            # Ejemplo simulado:
            mock_social = [
                "El sentimiento en Twitter es muy bullish sobre BTC.",
                "En Reddit predicen una corrección fuerte pronto."
            ]
            logger.debug("Datos de redes sociales (simulados) obtenidos.")
            return mock_social
        except Exception as e:
            logger.error(f"Error obteniendo datos de redes sociales: {e}", exc_info=True)
            return []

    async def analyze_sentiment(self, text: str) -> float:
        """
        Analiza el sentimiento de un texto individual.

        Args:
            text (str): Texto a analizar.

        Returns:
            float: Puntuación de sentimiento entre -1 (negativo) y 1 (positivo).
        """
        try:
            if self.use_gpt:
                # Utiliza GPT si se habilitó
                sentiment = await self._analyze_with_gpt(text)
            elif self.use_fine_tuned_model and self.sentiment_pipeline:
                sentiment = await self._analyze_with_finetuned_model(text)
            else:
                sentiment = await self._analyze_with_basic_model(text)

            logger.info(f"Sentimiento analizado: {sentiment:.4f}")
            return sentiment
        except Exception as e:
            logger.error(f"Error analizando sentimiento: {e}", exc_info=True)
            return 0.0

    async def _analyze_with_gpt(self, text: str) -> float:
        """
        Utiliza GPT de OpenAI para analizar el sentimiento (retorna float entre -1 y 1).

        Args:
            text (str): Texto a analizar.

        Returns:
            float: Valor entre -1 y 1.
        """
        try:
            import openai

            openai.api_key = self.config.get("api", {}).get("openai", {}).get("api_key", "")
            if not openai.api_key:
                logger.warning("No se ha configurado la API key de OpenAI. Devolviendo 0.0")
                return 0.0

            response = await openai.ChatCompletion.acreate(
                model=self.gpt_model_name,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Analyze the sentiment of the following text and return a score between -1 (negative) "
                            "and 1 (positive)."
                        )
                    },
                    {"role": "user", "content": text}
                ]
            )
            sentiment_text = response['choices'][0]['message']['content'].strip()
            sentiment_score = float(sentiment_text)
            logger.debug(f"Sentimiento con GPT ({self.gpt_model_name}): {sentiment_score:.4f}")
            return sentiment_score
        except Exception as e:
            logger.error(f"Error analizando sentimiento con GPT: {e}", exc_info=True)
            return 0.0

    async def _analyze_with_finetuned_model(self, text: str) -> float:
        """
        Analiza el sentimiento con un modelo fine-tuned de HuggingFace, si está inicializado.

        Args:
            text (str): Texto a analizar.
        Args:
            text (str): Texto a analizar.

        Returns:
            float: Valor -1..1
        """
        try:
            from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
            analyzer = SentimentIntensityAnalyzer()
            # Ejecutar de manera síncrona en un hilo separado
            loop = asyncio.get_event_loop()
            scores = await loop.run_in_executor(None, analyzer.polarity_scores, text)
            sentiment_score = scores['compound']  # -1..1
            logger.debug(f"Sentimiento (básico VADER): {sentiment_score:.4f}")
            return sentiment_score
        except Exception as e:
            logger.error(f"Error usando modelo básico (VADER): {e}", exc_info=True)
            return 0.0

    async def fetch_and_analyze(self, texts: List[str]) -> Dict[str, float]:
        """
        Procesa una lista de textos en paralelo, retornando {'text_0': score, ...}.

        Args:
            texts (List[str]): Lista de textos.

        Returns:
            Dict[str, float]: Scores por cada texto.
        """
        results = {}
        tasks = []

        for idx, t in enumerate(texts):
            tasks.append(asyncio.create_task(self.analyze_sentiment(t)))

        sentiments = await asyncio.gather(*tasks, return_exceptions=True)
        for i, val in enumerate(sentiments):
            if isinstance(val, Exception):
                logger.error(f"Error analizando texto {i}: {val}")
                results[f"text_{i}"] = 0.0
            else:
                results[f"text_{i}"] = val

        return results

    async def _aggregate_sentiments(self, sentiment_scores: Dict[str, float]) -> float:
        """
        Promedia las puntuaciones calculadas, devolviendo un único valor global.

        Args:
            sentiment_scores (Dict[str, float]): p.ej. {'text_0': 0.25, 'text_1': -0.1, ...}

        Returns:
            float: Promedio de dichas puntuaciones.
        """
        try:
            if not sentiment_scores:
                return 0.0
            total = sum(sentiment_scores.values())
            count = len(sentiment_scores)
            combined = total / count
            logger.debug(f"Puntuación combinada de sentimiento: {combined:.4f}")
            return combined
        except Exception as e:
            logger.error(f"Error en _aggregate_sentiments: {e}", exc_info=True)
            return 0.0

    def cleanup(self):
        """
        Libera recursos si fuera necesario.
        Por ejemplo, cerrar pipelines, sesiones de aiohttp, etc.
        """
        try:
            if self.use_fine_tuned_model and self.sentiment_pipeline:
                del self.sentiment_pipeline
                logger.info("Pipeline HuggingFace eliminado correctamente.")
            if self.use_news and self.news_scraper:
                asyncio.create_task(self.news_scraper.close())
            logger.info("Recursos de BasicSentimentAnalyzer limpiados correctamente.")
        except Exception as e:
            logger.error(f"Error durante cleanup de BasicSentimentAnalyzer: {e}", exc_info=True)
