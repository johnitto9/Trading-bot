"""
Módulo para gestión de conexiones WebSocket a Binance.
"""

import json
import logging
import asyncio
import traceback
from typing import Dict, List, Optional, Callable, Any, Set, Coroutine
import time
import hmac
import hashlib
from urllib.parse import urlencode
import websockets
from websockets.exceptions import ConnectionClosed, InvalidStatusCode

logger = logging.getLogger(__name__)

class BinanceWebSocketManager:
    """
    Gestor de conexiones WebSocket para Binance.
    
    Permite suscribirse a streams de mercado y usuario en tiempo real.
    """
    
    def __init__(self, api_key: Optional[str] = None, api_secret: Optional[str] = None, testnet: bool = False):
        """
        Inicializa el gestor de WebSockets de Binance.
        
        Args:
            api_key: Clave API de Binance (opcional, requerido para streams de usuario).
            api_secret: Secreto API de Binance (opcional, requerido para streams de usuario).
            testnet: Si se debe usar el testnet de Binance en lugar del mainnet.
        """
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        
        # URLs de endpoints
        base_url = "wss://testnet.binance.vision" if testnet else "wss://stream.binance.com:9443"
        self.public_ws_url = f"{base_url}/ws"
        self.combined_stream_url = f"{base_url}/stream"
        
        # Estado de conexiones
        self.connections: Dict[str, websockets.WebSocketClientProtocol] = {}
        self.subscription_map: Dict[str, List[Callable]] = {}
        self.connected_streams: Set[str] = set()
        self.running_tasks: List[asyncio.Task] = []
        self.connection_timestamps: Dict[str, float] = {}
        
        # Control de reconexión
        self.reconnect_interval = 5  # segundos
        self.max_reconnect_attempts = 10
        
        # Estado de ejecución
        self.is_running = False
        self.keep_running = True
    
    async def start(self):
        """Inicia el gestor de WebSockets."""
        if self.is_running:
            logger.warning("El gestor de WebSockets ya está en ejecución")
            return
        
        self.is_running = True
        self.keep_running = True
        
        # Iniciar el bucle de supervisión de conexiones
        self.connection_monitor_task = asyncio.create_task(self._connection_monitor())
        logger.info("Gestor de WebSockets iniciado correctamente")
    
    async def stop(self):
        """Detiene el gestor de WebSockets y cierra todas las conexiones."""
        if not self.is_running:
            logger.warning("El gestor de WebSockets no está en ejecución")
            return
        
        self.keep_running = False
        self.is_running = False
        
        # Cancelar todas las tareas
        for task in self.running_tasks:
            if not task.done():
                task.cancel()
        
        # Cerrar todas las conexiones
        close_coroutines = []
        for conn_id, conn in self.connections.items():
            close_coroutines.append(self._close_connection(conn_id, conn))
        
        if close_coroutines:
            await asyncio.gather(*close_coroutines, return_exceptions=True)
        
        # Cancelar el monitor de conexiones
        if hasattr(self, 'connection_monitor_task'):
            self.connection_monitor_task.cancel()
            try:
                await self.connection_monitor_task
            except asyncio.CancelledError:
                pass
        
        self.connections = {}
        self.connected_streams = set()
        logger.info("Gestor de WebSockets detenido correctamente")
    
    async def _close_connection(self, conn_id: str, conn: websockets.WebSocketClientProtocol):
        """Cierra una conexión WebSocket específica."""
        try:
            await conn.close()
            logger.info(f"Conexión cerrada: {conn_id}")
        except Exception as e:
            logger.error(f"Error cerrando conexión {conn_id}: {e}")
    
    async def subscribe_symbol_ticker(self, symbol: str, callback: Callable[[Dict[str, Any]], Coroutine]):
        """
        Suscribe a actualizaciones de ticker para un símbolo.
        
        Args:
            symbol: Símbolo de trading (ej. "BTCUSDT").
            callback: Función a llamar cuando se recibe una actualización.
        """
        stream_name = f"{symbol.lower()}@ticker"
        await self._subscribe_to_stream(stream_name, callback)
    
    async def subscribe_kline(self, symbol: str, interval: str, callback: Callable[[Dict[str, Any]], Coroutine]):
        """
        Suscribe a velas (klines) para un símbolo y intervalo.
        
        Args:
            symbol: Símbolo de trading (ej. "BTCUSDT").
            interval: Intervalo de tiempo (ej. "1m", "5m", "1h").
            callback: Función a llamar cuando se recibe una actualización.
        """
        stream_name = f"{symbol.lower()}@kline_{interval}"
        await self._subscribe_to_stream(stream_name, callback)
    
    async def subscribe_depth(self, symbol: str, callback: Callable[[Dict[str, Any]], Coroutine], update_speed: str = "100ms"):
        """
        Suscribe a actualizaciones de profundidad del mercado (orderbook).
        
        Args:
            symbol: Símbolo de trading (ej. "BTCUSDT").
            callback: Función a llamar cuando se recibe una actualización.
            update_speed: Velocidad de actualización ("100ms", "1000ms").
        """
        stream_name = f"{symbol.lower()}@depth@{update_speed}"
        await self._subscribe_to_stream(stream_name, callback)
    
    async def subscribe_trades(self, symbol: str, callback: Callable[[Dict[str, Any]], Coroutine]):
        """
        Suscribe a trades en tiempo real para un símbolo.
        
        Args:
            symbol: Símbolo de trading (ej. "BTCUSDT").
            callback: Función a llamar cuando se recibe un trade.
        """
        stream_name = f"{symbol.lower()}@trade"
        await self._subscribe_to_stream(stream_name, callback)
    
    async def subscribe_user_data(self, callback: Callable[[Dict[str, Any]], Coroutine]):
        """
        Suscribe a datos de usuario (balances, órdenes, etc.).
        Requiere API key y secret.
        
        Args:
            callback: Función a llamar cuando se reciben datos de usuario.
        """
        if not self.api_key or not self.api_secret:
            raise ValueError("API key y secret son requeridos para suscripción a datos de usuario")
        
        # Obtener listen key
        listen_key = await self._get_user_listen_key()
        if not listen_key:
            raise ValueError("No se pudo obtener listen key para datos de usuario")
        
        # Configurar función para renovar listen key
        self.running_tasks.append(
            asyncio.create_task(self._keep_listen_key_alive(listen_key))
        )
        
        # Suscribir al stream de usuario
        await self._subscribe_to_stream(listen_key, callback, is_user_stream=True)
    
    async def _subscribe_to_stream(self, stream_name: str, callback: Callable, is_user_stream: bool = False):
        """
        Suscribe a un stream específico y registra el callback.
        
        Args:
            stream_name: Nombre del stream.
            callback: Función a llamar al recibir datos.
            is_user_stream: Si es un stream de datos de usuario.
        """
        # Registrar callback
        if stream_name not in self.subscription_map:
            self.subscription_map[stream_name] = []
        
        self.subscription_map[stream_name].append(callback)
        
        # Si ya hay una conexión activa para este stream, no es necesario crear otra
        if stream_name in self.connected_streams:
            logger.info(f"Ya suscrito a {stream_name}, agregando nuevo callback")
            return
        
        # Determinar URL dependiendo del tipo de stream
        if is_user_stream:
            url = f"{self.public_ws_url}/{stream_name}"
        else:
            url = f"{self.public_ws_url}/{stream_name}"
        
        # Iniciar nueva conexión
        await self._connect_websocket(stream_name, url)
    
    async def _connect_websocket(self, stream_name: str, url: str):
        """
        Establece una conexión WebSocket y configura el manejador de mensajes.
        
        Args:
            stream_name: Nombre del stream.
            url: URL del WebSocket.
        """
        try:
            connection = await websockets.connect(url)
            self.connections[stream_name] = connection
            self.connected_streams.add(stream_name)
            self.connection_timestamps[stream_name] = time.time()
            
            # Iniciar tarea para manejar mensajes
            task = asyncio.create_task(self._handle_websocket_messages(stream_name, connection))
            self.running_tasks.append(task)
            
            logger.info(f"Conexión establecida para {stream_name}")
        
        except Exception as e:
            logger.error(f"Error conectando a {stream_name}: {e}")
            # Programar reintento
            self.running_tasks.append(
                asyncio.create_task(self._retry_connection(stream_name, url))
            )
    
    async def _handle_websocket_messages(self, stream_name: str, connection: websockets.WebSocketClientProtocol):
        """
        Maneja los mensajes recibidos por un WebSocket.
        
        Args:
            stream_name: Nombre del stream.
            connection: Conexión WebSocket.
        """
        try:
            while self.keep_running and connection.open:
                try:
                    message = await connection.recv()
                    data = json.loads(message)
                    
                    # Procesar mensaje con todos los callbacks registrados
                    if stream_name in self.subscription_map:
                        for callback in self.subscription_map[stream_name]:
                            try:
                                asyncio.create_task(callback(data))
                            except Exception as callback_error:
                                logger.error(f"Error en callback para {stream_name}: {callback_error}")
                                traceback.print_exc()
                
                except ConnectionClosed as e:
                    logger.warning(f"Conexión cerrada para {stream_name}: {e}")
                    break
                
                except json.JSONDecodeError as e:
                    logger.error(f"Error decodificando JSON para {stream_name}: {e}")
                    continue
                
                except Exception as e:
                    logger.error(f"Error procesando mensaje de {stream_name}: {e}")
                    continue
        
        finally:
            # Limpiar conexión
            if stream_name in self.connections:
                del self.connections[stream_name]
            
            if stream_name in self.connected_streams:
                self.connected_streams.remove(stream_name)
            
            # Reintentar conexión si aún es necesario
            if self.keep_running and stream_name in self.subscription_map:
                # Determinar URL para reconexión
                is_user_stream = not stream_name.startswith(('btc', 'eth', 'bnb', 'xrp', 'ada'))
                
                if is_user_stream:
                    url = f"{self.public_ws_url}/{stream_name}"
                else:
                    url = f"{self.public_ws_url}/{stream_name}"
                
                self.running_tasks.append(
                    asyncio.create_task(self._retry_connection(stream_name, url))
                )
    
    async def _retry_connection(self, stream_name: str, url: str, attempt: int = 1):
        """
        Reintenta establecer una conexión WebSocket con back-off exponencial.
        
        Args:
            stream_name: Nombre del stream.
            url: URL del WebSocket.
            attempt: Número de intento actual.
        """
        if not self.keep_running or attempt > self.max_reconnect_attempts:
            if attempt > self.max_reconnect_attempts:
                logger.error(f"Máximo número de intentos alcanzado para {stream_name}")
            return
        
        # Calcular tiempo de espera con back-off exponencial
        wait_time = min(60, self.reconnect_interval * (2 ** (attempt - 1)))
        logger.info(f"Reintentando conexión para {stream_name} en {wait_time}s (intento {attempt})")
        
        await asyncio.sleep(wait_time)
        
        if not self.keep_running:
            return
        
        try:
            await self._connect_websocket(stream_name, url)
        except Exception as e:
            logger.error(f"Error reconectando a {stream_name}: {e}")
            await self._retry_connection(stream_name, url, attempt + 1)
    
    async def _connection_monitor(self):
        """Monitor de conexiones que verifica la salud de todas las conexiones WebSocket."""
        while self.keep_running:
            try:
                # Verificar cada conexión
                for stream_name, conn in list(self.connections.items()):
                    # Verificar si la conexión está cerrada
                    if not conn.open:
                        logger.warning(f"Conexión detectada como cerrada para {stream_name}")
                        # La limpieza y reconexión se maneja en _handle_websocket_messages
                        continue
                    
                    # Verificar tiempo de inactividad (más de 10 minutos sin ping/pong)
                    if stream_name in self.connection_timestamps:
                        last_activity = self.connection_timestamps[stream_name]
                        if time.time() - last_activity > 600:  # 10 minutos
                            logger.warning(f"Conexión inactiva para {stream_name}, cerrando")
                            await conn.close()
                            # La reconexión se manejará automáticamente
                
                # Esperar antes de la próxima verificación
                await asyncio.sleep(30)
            
            except asyncio.CancelledError:
                break
            
            except Exception as e:
                logger.error(f"Error en monitor de conexiones: {e}")
                await asyncio.sleep(30)
    
    async def _get_user_listen_key(self) -> Optional[str]:
        """
        Obtiene un listen key para el stream de datos de usuario.
        
        Returns:
            Optional[str]: Listen key o None si hay error.
        """
        import aiohttp
        
        if not self.api_key:
            logger.error("API key requerida para obtener listen key")
            return None
        
        base_url = "https://testnet.binance.vision" if self.testnet else "https://api.binance.com"
        url = f"{base_url}/api/v3/userDataStream"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers={"X-MBX-APIKEY": self.api_key}) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get("listenKey")
                    else:
                        error_text = await response.text()
                        logger.error(f"Error obteniendo listen key: {response.status} - {error_text}")
                        return None
        
        except Exception as e:
            logger.error(f"Error en solicitud de listen key: {e}")
            return None
    
    async def _keep_listen_key_alive(self, listen_key: str):
        """
        Mantiene vivo un listen key con pings periódicos.
        
        Args:
            listen_key: Listen key a mantener vivo.
        """
        import aiohttp
        
        base_url = "https://testnet.binance.vision" if self.testnet else "https://api.binance.com"
        url = f"{base_url}/api/v3/userDataStream"
        
        while self.keep_running:
            try:
                # Esperar 30 minutos antes de renovar (Binance requiere renovación cada 60 min)
                await asyncio.sleep(30 * 60)
                
                if not self.keep_running:
                    break
                
                # Renovar listen key
                async with aiohttp.ClientSession() as session:
                    async with session.put(
                        url,
                        headers={"X-MBX-APIKEY": self.api_key},
                        params={"listenKey": listen_key}
                    ) as response:
                        if response.status == 200:
                            logger.info(f"Listen key renovado correctamente")
                        else:
                            error_text = await response.text()
                            logger.error(f"Error renovando listen key: {response.status} - {error_text}")
            
            except asyncio.CancelledError:
                break
            
            except Exception as e:
                logger.error(f"Error manteniendo listen key: {e}")
                await asyncio.sleep(60)  # Esperar un minuto antes de reintentar
    
    def _sign_request(self, params: Dict[str, Any]) -> str:
        """
        Firma una solicitud a la API de Binance usando el secreto API.
        
        Args:
            params: Parámetros de la solicitud.
        
        Returns:
            str: Firma para la solicitud.
        """
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return signature