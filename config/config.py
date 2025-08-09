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
