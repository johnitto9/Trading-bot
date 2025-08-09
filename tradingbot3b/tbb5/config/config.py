from typing import Any, Dict
from config.config_loader import load_config
from utils.error_handling import ConfigurationError

class Config:
    """
    Clase Config que carga y almacena las configuraciones del bot.
    Implementa el patrón Singleton para asegurar una única instancia.
    """
    _instance = None

    def __new__(cls, config_path: str = "config/config.yaml"):
        if cls._instance is None:
            cls._instance = super(Config, cls).__new__(cls)
            from dotenv import load_dotenv
            import os
            load_dotenv()
            cls._instance.RISK_DB_URL = os.getenv('RISK_DB_URL')
            if not cls._instance.RISK_DB_URL:
                raise RuntimeError('RISK_DB_URL environment variable is not set. Please set it in your environment or .env file.')
            # Best practice: Never hardcode secrets, always use env vars or secret managers.
            try:
                cls._instance._config = load_config(config_path)
            except ConfigurationError as ce:
                raise ce
        return cls._instance

    def get(self, key: str, default: Any = None) -> Any:
        """
        Obtiene el valor de una configuración específica (p.ej. "api.exchange.api_key").
        """
        keys = key.split('.')
        value = self._config
        try:
            for k in keys:
                value = value[k]
            return value
        except KeyError:
            return default

    def set(self, key: str, new_value: Any) -> None:
        """
        Actualiza dinámicamente un valor de configuración (p.ej. "api.exchange.api_key").
        """
        keys = key.split('.')
        data = self._config
        try:
            for k in keys[:-1]:
                data = data[k]
            data[keys[-1]] = new_value
        except KeyError as e:
            raise ConfigurationError(
                f"No se pudo actualizar la configuración para '{key}': {str(e)}"
            )

    def get_all(self) -> Dict[str, Any]:
        """Obtiene todas las configuraciones."""
        return self._config
