"""
Módulo para monitoreo de conexiones a exchanges.
"""

import asyncio
import logging
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable, Coroutine
import aiohttp
from core.exchange.adapters.base_adapter import BaseAdapter
from core.exchange.adapters.binance_adapter import BinanceAdapter
from utils.error_handling import ExchangeAdapterError

logger = logging.getLogger(__name__)

class ConnectionMonitor:
    """
    Monitor de conexiones a exchanges.
    
    Proporciona monitoreo de latencia, verificación de salud y reconexión automática.
    """
    
    def __init__(self):
        """Inicializa el monitor de conexiones."""
        self.adapters: Dict[str, BaseAdapter] = {}
        self.health_checks: Dict[str, Dict[str, Any]] = {}
        self.latency_history: Dict[str, List[float]] = {}
        self.error_rates: Dict[str, Dict[str, Any]] = {}
        self.connection_state: Dict[str, bool] = {}
        
        # Callbacks para notificaciones de eventos
        self.on_disconnect_callbacks: Dict[str, List[Callable[[], Coroutine]]] = {}
        self.on_reconnect_callbacks: Dict[str, List[Callable[[], Coroutine]]] = {}
        self.on_high_latency_callbacks: Dict[str, List[Callable[[float], Coroutine]]] = {}
        
        # Estado del monitor
        self.monitor_task: Optional[asyncio.Task] = None
        self.is_running = False
        self.circuit_breakers: Dict[str, Dict[str, Any]] = {}
        
        # Configuración
        self.health_check_interval = 30  # segundos
        self.latency_threshold = 500  # ms
        self.error_threshold = 5  # errores
        self.error_window = 300  # segundos (5 minutos)
    
    async def start(self):
        """Inicia el monitor de conexiones."""
        if self.is_running:
            logger.warning("Monitor de conexiones ya está en ejecución")
            return
        
        self.is_running = True
        self.monitor_task = asyncio.create_task(self._monitor_loop())
        logger.info("Monitor de conexiones iniciado")
    
    async def stop(self):
        """Detiene el monitor de conexiones."""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.monitor_task:
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Monitor de conexiones detenido")
    
    async def register_adapter(self, name: str, adapter: BaseAdapter):
        """
        Registra un adaptador para monitoreo.
        
        Args:
            name: Nombre del adaptador.
            adapter: Instancia del adaptador.
        """
        self.adapters[name] = adapter
        self.health_checks[name] = {"last_check": 0, "status": None}
        self.latency_history[name] = []
        self.error_rates[name] = {"count": 0, "timestamps": []}
        self.connection_state[name] = False
        self.circuit_breakers[name] = {"open": False, "until": 0, "failures": 0}
        self.on_disconnect_callbacks[name] = []
        self.on_reconnect_callbacks[name] = []
        self.on_high_latency_callbacks[name] = []
        
        # Realizar verificación inicial
        await self._check_connection(name)
        logger.info(f"Adaptador {name} registrado para monitoreo")
    
    def unregister_adapter(self, name: str):
        """
        Elimina un adaptador del monitoreo.
        
        Args:
            name: Nombre del adaptador.
        """
        if name in self.adapters:
            del self.adapters[name]
            del self.health_checks[name]
            del self.latency_history[name]
            del self.error_rates[name]
            del self.connection_state[name]
            del self.circuit_breakers[name]
            del self.on_disconnect_callbacks[name]
            del self.on_reconnect_callbacks[name]
            del self.on_high_latency_callbacks[name]
            logger.info(f"Adaptador {name} eliminado del monitoreo")
    
    def register_on_disconnect(self, adapter_name: str, callback: Callable[[], Coroutine]):
        """
        Registra un callback para eventos de desconexión.
        
        Args:
            adapter_name: Nombre del adaptador.
            callback: Función a llamar en caso de desconexión.
        """
        if adapter_name in self.on_disconnect_callbacks:
            self.on_disconnect_callbacks[adapter_name].append(callback)
    
    def register_on_reconnect(self, adapter_name: str, callback: Callable[[], Coroutine]):
        """
        Registra un callback para eventos de reconexión.
        
        Args:
            adapter_name: Nombre del adaptador.
            callback: Función a llamar en caso de reconexión.
        """
        if adapter_name in self.on_reconnect_callbacks:
            self.on_reconnect_callbacks[adapter_name].append(callback)
    
    def register_on_high_latency(self, adapter_name: str, callback: Callable[[float], Coroutine]):
        """
        Registra un callback para eventos de alta latencia.
        
        Args:
            adapter_name: Nombre del adaptador.
            callback: Función a llamar en caso de alta latencia.
        """
        if adapter_name in self.on_high_latency_callbacks:
            self.on_high_latency_callbacks[adapter_name].append(callback)
    
    async def _monitor_loop(self):
        """Bucle principal del monitor de conexiones."""
        try:
            while self.is_running:
                # Verificar cada adaptador
                for name in list(self.adapters.keys()):
                    if not self.is_running:
                        break
                    
                    # Si el circuit breaker está abierto, verificar si se debe cerrar
                    if self.circuit_breakers[name]["open"]:
                        if time.time() > self.circuit_breakers[name]["until"]:
                            logger.info(f"Circuit breaker para {name} cerrado")
                            self.circuit_breakers[name]["open"] = False
                            self.circuit_breakers[name]["failures"] = 0
                            # Intentar reconexión
                            await self._attempt_reconnect(name)
                        continue
                    
                    # Verificar salud de la conexión
                    await self._check_connection(name)
                
                await asyncio.sleep(self.health_check_interval)
        
        except asyncio.CancelledError:
            logger.info("Monitor de conexiones cancelado")
        
        except Exception as e:
            logger.error(f"Error en monitor de conexiones: {e}")
            if self.is_running:
                # Reiniciar el monitor si hay error
                self.monitor_task = asyncio.create_task(self._monitor_loop())
    
    async def _check_connection(self, name: str):
        """
        Verifica la salud de una conexión.
        
        Args:
            name: Nombre del adaptador.
        """
        if name not in self.adapters:
            return
        
        adapter = self.adapters[name]
        was_connected = self.connection_state[name]
        
        try:
            # Medir latencia
            start_time = time.time()
            
            # Verificar si es un adaptador de Binance y usar ping
            if isinstance(adapter, BinanceAdapter):
                if not adapter.client:
                    await adapter.initialize_client()
                await adapter.client.ping()
            else:
                # Método genérico: intentar obtener balance
                await adapter.get_account_balance()
            
            # Calcular latencia
            latency = (time.time() - start_time) * 1000  # ms
            
            # Registrar latencia
            self.latency_history[name].append(latency)
            if len(self.latency_history[name]) > 10:
                self.latency_history[name].pop(0)
            
            # Verificar latencia alta
            if latency > self.latency_threshold:
                logger.warning(f"Alta latencia detectada para {name}: {latency:.2f} ms")
                # Notificar alta latencia
                for callback in self.on_high_latency_callbacks[name]:
                    asyncio.create_task(callback(latency))
            
            # Actualizar estado de conexión
            if not was_connected:
                self.connection_state[name] = True
                logger.info(f"Conexión establecida con {name}")
                # Notificar reconexión
                for callback in self.on_reconnect_callbacks[name]:
                    asyncio.create_task(callback())
            
            # Actualizar último chequeo exitoso
            self.health_checks[name]["last_check"] = time.time()
            self.health_checks[name]["status"] = "healthy"
            
            # Reiniciar contador de errores
            self.circuit_breakers[name]["failures"] = 0
        
        except Exception as e:
            logger.error(f"Error en verificación de salud para {name}: {e}")
            
            # Registrar error
            now = time.time()
            self.error_rates[name]["count"] += 1
            self.error_rates[name]["timestamps"].append(now)
            
            # Limpiar timestamps antiguos
            self.error_rates[name]["timestamps"] = [
                t for t in self.error_rates[name]["timestamps"]
                if now - t < self.error_window
            ]
            
            # Actualizar estado de salud
            self.health_checks[name]["status"] = "unhealthy"
            
            # Actualizar estado de conexión si estaba conectado
            if was_connected:
                self.connection_state[name] = False
                logger.warning(f"Conexión perdida con {name}")
                # Notificar desconexión
                for callback in self.on_disconnect_callbacks[name]:
                    asyncio.create_task(callback())
            
            # Verificar circuit breaker
            self.circuit_breakers[name]["failures"] += 1
            if self.circuit_breakers[name]["failures"] >= 3:
                # Abrir circuit breaker
                backoff_time = min(30 * (2 ** (self.circuit_breakers[name]["failures"] - 3)), 300)
                self.circuit_breakers[name]["open"] = True
                self.circuit_breakers[name]["until"] = time.time() + backoff_time
                logger.warning(
                    f"Circuit breaker abierto para {name} durante {backoff_time} segundos "
                    f"después de {self.circuit_breakers[name]['failures']} fallos"
                )
            else:
                # Intentar reconexión inmediata
                await self._attempt_reconnect(name)
    
    async def _attempt_reconnect(self, name: str):
        """
        Intenta reconectar con un adaptador.
        
        Args:
            name: Nombre del adaptador.
        """
        if name not in self.adapters:
            return
        
        adapter = self.adapters[name]
        logger.info(f"Intentando reconexión con {name}")
        
        try:
            # Si es un adaptador de Binance, reinicializar cliente
            if isinstance(adapter, BinanceAdapter):
                if adapter.client:
                    try:
                        await adapter.client.close_connection()
                    except:
                        pass
                await adapter.initialize_client()
            
            # Verificar conexión
            await self._check_connection(name)
        
        except Exception as e:
            logger.error(f"Error en intento de reconexión con {name}: {e}")
            # Incrementar contador de fallos
            self.circuit_breakers[name]["failures"] += 1
    
    def get_connection_stats(self) -> Dict[str, Dict[str, Any]]:
        """
        Obtiene estadísticas de todas las conexiones.
        
        Returns:
            Dict[str, Dict[str, Any]]: Estadísticas por adaptador.
        """
        stats = {}
        now = time.time()
        
        for name in self.adapters:
            avg_latency = sum(self.latency_history[name]) / len(self.latency_history[name]) if self.latency_history[name] else 0
            recent_errors = len([t for t in self.error_rates[name]["timestamps"] if now - t < 60])
            
            stats[name] = {
                "connected": self.connection_state[name],
                "health": self.health_checks[name]["status"],
                "last_check": datetime.fromtimestamp(self.health_checks[name]["last_check"]).strftime("%Y-%m-%d %H:%M:%S") if self.health_checks[name]["last_check"] else None,
                "average_latency_ms": avg_latency,
                "recent_errors": recent_errors,
                "circuit_breaker": self.circuit_breakers[name]["open"],
            }
        
        return stats