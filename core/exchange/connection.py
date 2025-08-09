import aiohttp
import logging
from typing import Optional
from config import Config
from utils.error_handling import ExchangeConnectionError
from utils.error_handling.decorators import retry_on_error, log_exceptions
from utils.timing.decorators import timing_decorator

class ExchangeConnection:
    """
    Clase para manejar la conexión a los APIs de los exchanges.
    """

    def __init__(self, exchange_name: str):
        self.exchange_name = exchange_name.lower()
        self.config = Config()
        self.logger = logging.getLogger(__name__)
        self.session: Optional[aiohttp.ClientSession] = None

        # Cargar credenciales: primero del entorno, luego de config/GUI
        import os
        self.api_key = os.getenv("BINANCE_API_KEY") or self.config.get(f"api.exchange.api_key", "")
        self.api_secret = os.getenv("BINANCE_API_SECRET") or self.config.get(f"api.exchange.secret", "")
        self.testnet = self.config.get(f"api.exchange.testnet", True)

        # URL base
        if self.exchange_name == "binance":
            if self.testnet:
                # Testnet endpoint
                self.base_url = "https://testnet.binance.vision"
            else:
                # Mainnet endpoint
                self.base_url = "https://api.binance.com"
        else:
            raise ExchangeConnectionError(f"Exchange {self.exchange_name} no soportado o mal configurado.")

    @retry_on_error(
        max_attempts=3,
        delay=2,
        backoff_factor=2,
        exceptions=(aiohttp.ClientError,),
        logger=logging.getLogger(__name__)
    )
    @log_exceptions(logging.getLogger(__name__))
    @timing_decorator(logger=logging.getLogger(__name__))
    async def initialize(self):
        """
        Inicializa la sesión HTTP para interactuar con el API del exchange.
        """
        try:
            if not self.api_key or not self.api_secret:
                raise ExchangeConnectionError("API Key o Secret vacíos; favor configurar en la GUI.")

            headers = {"X-MBX-APIKEY": self.api_key}
            self.session = aiohttp.ClientSession(headers=headers)

            ping_url = f"{self.base_url}/api/v3/ping"
            async with self.session.get(ping_url) as response:
                if response.status != 200:
                    raise ExchangeConnectionError(
                        f"Failed to connect to {self.exchange_name} (HTTP {response.status})."
                    )
            self.logger.info(f"Conexión inicializada con éxito para {self.exchange_name}. (Testnet={self.testnet})")

        except Exception as e:
            self.logger.error(f"Error inicializando conexión con {self.exchange_name}: {e}")
            raise ExchangeConnectionError(f"Error inicializando conexión con {self.exchange_name}: {e}") from e

    async def close(self):
        """
        Cierra la sesión HTTP.
        """
        try:
            if self.session:
                await self.session.close()
                self.logger.info(f"Sesión cerrada para {self.exchange_name}.")
        except Exception as e:
            self.logger.error(f"Error cerrando sesión para {self.exchange_name}: {e}")
            raise ExchangeConnectionError(f"Error cerrando sesión para {self.exchange_name}: {e}") from e

    async def get(self, endpoint: str, params: dict = {}) -> dict:
        """
        Realiza una solicitud GET al API del exchange.
        """
        if not self.session:
            raise ExchangeConnectionError("Sesión HTTP no inicializada.")
        url = f"{self.base_url}{endpoint}"
        try:
            async with self.session.get(url, params=params) as response:
                data = await response.json()
                if response.status != 200:
                    self.logger.error(f"Error en GET {url}: {data}")
                    raise ExchangeConnectionError(f"Error en GET {url}: {data}")
                return data
        except Exception as e:
            self.logger.error(f"Error realizando GET {url}: {e}")
            raise ExchangeConnectionError(f"Error realizando GET {url}: {e}") from e

    async def post(self, endpoint: str, data: dict = {}) -> dict:
        """
        Realiza una solicitud POST al API del exchange.
        """
        if not self.session:
            raise ExchangeConnectionError("Sesión HTTP no inicializada.")
        url = f"{self.base_url}{endpoint}"
        try:
            async with self.session.post(url, json=data) as response:
                resp_data = await response.json()
                if response.status not in [200, 201]:
                    self.logger.error(f"Error en POST {url}: {resp_data}")
                    raise ExchangeConnectionError(f"Error en POST {url}: {resp_data}")
                return resp_data
        except Exception as e:
            self.logger.error(f"Error realizando POST {url}: {e}")
            raise ExchangeConnectionError(f"Error realizando POST {url}: {e}") from e
