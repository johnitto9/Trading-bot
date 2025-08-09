"""
Módulo para gestión segura de claves de API de exchanges.
"""

import os
import json
import base64
import logging
from typing import Dict, Optional, Tuple, Any
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import yaml
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class ApiKeyConfig(BaseModel):
    """Modelo para configuración de claves API."""
    exchange: str
    api_key: str
    api_secret: str
    testnet: bool = False
    description: Optional[str] = None
    permissions: Optional[Dict[str, bool]] = None


class KeyManager:
    """
    Gestor de claves API para exchanges.
    
    Proporciona almacenamiento seguro y rotación de claves API.
    """
    
    def __init__(self, config_path: str = None, encryption_key: str = None):
        """
        Inicializa el gestor de claves.
        
        Args:
            config_path: Ruta al archivo de configuración de claves.
            encryption_key: Clave de encriptación. Si no se proporciona, se usa
                           la variable de entorno TRADING_BOT_KEY_ENCRYPTION.
        """
        self.config_path = config_path or os.getenv(
            'TRADING_BOT_KEY_CONFIG', 
            str(Path.home() / '.trading_bot' / 'api_keys.enc')
        )
        
        # Asegurar que el directorio existe
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        
        # Obtener o generar clave de encriptación
        self._setup_encryption(encryption_key)
        
        # Cargar configuración
        self.keys: Dict[str, ApiKeyConfig] = {}
        self._load_keys()
    
    def _setup_encryption(self, encryption_key: Optional[str] = None):
        """
        Configura la encriptación de claves.
        
        Args:
            encryption_key: Clave de encriptación. Si no se proporciona, se usa
                           la variable de entorno TRADING_BOT_KEY_ENCRYPTION.
        """
        key_env = os.getenv('TRADING_BOT_KEY_ENCRYPTION')
        
        if encryption_key:
            # Usar clave proporcionada
            key_bytes = self._derive_key(encryption_key)
        elif key_env:
            # Usar clave de variable de entorno
            key_bytes = base64.urlsafe_b64decode(key_env)
        else:
            # Generar nueva clave y guardarla en archivo local seguro
            key_bytes = Fernet.generate_key()
            key_file = Path.home() / '.trading_bot' / '.key'
            
            if not key_file.exists():
                with open(key_file, 'wb') as f:
                    f.write(key_bytes)
                os.chmod(key_file, 0o600)  # Solo lectura/escritura para usuario
                logger.info(f"Clave de encriptación generada y guardada en {key_file}")
            else:
                with open(key_file, 'rb') as f:
                    key_bytes = f.read().strip()
        
        self.cipher = Fernet(key_bytes)
    
    def _derive_key(self, password: str, salt: bytes = None) -> bytes:
        """
        Deriva una clave de encriptación de una contraseña.
        
        Args:
            password: Contraseña para derivar la clave.
            salt: Sal para derivación de clave.
        
        Returns:
            bytes: Clave derivada.
        """
        if salt is None:
            # Usar un salt fijo para consistencia (no ideal para producción,
            # pero simplifica la configuración)
            salt = b'trading_bot_salt'
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        return key
    
    def _load_keys(self):
        """Carga las claves de API desde el archivo encriptado."""
        if not os.path.exists(self.config_path):
            logger.info(f"No se encontró archivo de configuración de claves en {self.config_path}")
            return
        
        try:
            with open(self.config_path, 'rb') as f:
                encrypted_data = f.read()
            
            decrypted_data = self.cipher.decrypt(encrypted_data).decode('utf-8')
            config_data = json.loads(decrypted_data)
            
            for name, key_data in config_data.items():
                self.keys[name] = ApiKeyConfig(**key_data)
            
            logger.info(f"Claves cargadas correctamente: {len(self.keys)} configuraciones")
        
        except Exception as e:
            logger.error(f"Error cargando claves: {e}")
            # No lanzar excepción, iniciar con claves vacías
    
    def _save_keys(self):
        """Guarda las claves encriptadas en el archivo de configuración."""
        try:
            # Convertir claves a diccionario para JSON
            keys_dict = {name: key.dict() for name, key in self.keys.items()}
            
            # Encriptar y guardar
            encrypted_data = self.cipher.encrypt(json.dumps(keys_dict).encode('utf-8'))
            
            with open(self.config_path, 'wb') as f:
                f.write(encrypted_data)
            
            # Asegurar permisos correctos
            os.chmod(self.config_path, 0o600)
            
            logger.info(f"Claves guardadas correctamente en {self.config_path}")
        
        except Exception as e:
            logger.error(f"Error guardando claves: {e}")
            raise
    
    def add_key(self, name: str, api_key: str, api_secret: str, 
                exchange: str, testnet: bool = False, 
                description: str = None, permissions: Dict[str, bool] = None):
        """
        Añade una nueva configuración de clave API.
        
        Args:
            name: Nombre de la configuración.
            api_key: Clave de API.
            api_secret: Secreto de API.
            exchange: Nombre del exchange.
            testnet: Si se debe usar testnet.
            description: Descripción opcional.
            permissions: Permisos de la clave.
        """
        self.keys[name] = ApiKeyConfig(
            exchange=exchange,
            api_key=api_key,
            api_secret=api_secret,
            testnet=testnet,
            description=description,
            permissions=permissions
        )
        
        self._save_keys()
        logger.info(f"Configuración de clave '{name}' añadida correctamente")
    
    def remove_key(self, name: str):
        """
        Elimina una configuración de clave API.
        
        Args:
            name: Nombre de la configuración a eliminar.
        """
        if name in self.keys:
            del self.keys[name]
            self._save_keys()
            logger.info(f"Configuración de clave '{name}' eliminada correctamente")
        else:
            logger.warning(f"No se encontró configuración de clave '{name}'")
    
    def get_key(self, name: str) -> Optional[ApiKeyConfig]:
        """
        Obtiene una configuración de clave API por nombre.
        
        Args:
            name: Nombre de la configuración.
        
        Returns:
            Optional[ApiKeyConfig]: Configuración de clave o None si no existe.
        """
        return self.keys.get(name)
    
    def list_keys(self) -> Dict[str, Dict[str, Any]]:
        """
        Lista todas las configuraciones de claves disponibles.
        Nota: No devuelve las claves secretas reales, solo información segura.
        
        Returns:
            Dict[str, Dict[str, Any]]: Diccionario con nombres de configuraciones
                                     y sus metadatos.
        """
        result = {}
        for name, config in self.keys.items():
            # Evitar incluir secretos en el listado
            result[name] = {
                "exchange": config.exchange,
                "testnet": config.testnet,
                "description": config.description,
                "permissions": config.permissions,
                # Enmascara la clave API para visualización segura
                "api_key_masked": f"{config.api_key[:4]}...{config.api_key[-4:]}" 
                                   if len(config.api_key) > 8 else "****"
            }
        return result
    
    def validate_key_permissions(self, name: str) -> Tuple[bool, Dict[str, str]]:
        """
        Valida los permisos de una clave de API con el exchange.
        
        Args:
            name: Nombre de la configuración de clave.
        
        Returns:
            Tuple[bool, Dict[str, str]]: (válido, detalles de validación)
        """
        # Esta función requiere implementación específica para cada exchange
        # Aquí solo devuelve un placeholder
        if name not in self.keys:
            return False, {"error": "Configuración de clave no encontrada"}
        
        return True, {"status": "Validación de permisos no implementada para este exchange"}
    
    def import_from_config(self, config_path: str, password: Optional[str] = None):
        """
        Importa claves desde un archivo de configuración YAML o JSON.
        
        Args:
            config_path: Ruta al archivo de configuración.
            password: Contraseña para archivos encriptados.
        """
        try:
            if config_path.endswith('.yaml') or config_path.endswith('.yml'):
                with open(config_path, 'r') as f:
                    config_data = yaml.safe_load(f)
            elif config_path.endswith('.json'):
                with open(config_path, 'r') as f:
                    config_data = json.load(f)
            else:
                raise ValueError("Formato de archivo no soportado. Use YAML o JSON.")
            
            # Procesar configuraciones
            if 'api_keys' in config_data:
                for name, key_data in config_data['api_keys'].items():
                    self.add_key(
                        name=name,
                        api_key=key_data.get('api_key'),
                        api_secret=key_data.get('api_secret'),
                        exchange=key_data.get('exchange'),
                        testnet=key_data.get('testnet', False),
                        description=key_data.get('description'),
                        permissions=key_data.get('permissions')
                    )
            
            logger.info(f"Claves importadas correctamente desde {config_path}")
        
        except Exception as e:
            logger.error(f"Error importando claves desde {config_path}: {e}")
            raise