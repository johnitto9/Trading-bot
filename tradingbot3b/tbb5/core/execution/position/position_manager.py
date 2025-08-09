# core/execution/position/position_manager.py

import logging
from typing import Dict, Optional, List
import asyncio
from utils.logger import setup_module_logger, log_method_calls
from utils.logger.metric_logger import MetricLogger

logger = setup_module_logger('position_manager')
metrics = MetricLogger('position_manager')


@log_method_calls
class PositionManager:
    """
    Gestiona las posiciones abiertas de trading, incluyendo la apertura, cierre,
    ajustes de tamaño, niveles de SL/TP y seguimiento de ganancias y pérdidas.
    """

    def __init__(self):
        """
        Inicializa el PositionManager con estructuras de datos para almacenar
        las posiciones y un bloqueo para manejo de concurrencia asíncrona.
        """
        self.lock = asyncio.Lock()
        self.open_positions: Dict[str, Dict] = {}
        self.closed_positions: List[Dict] = []
        logger.info("PositionManager inicializado correctamente.")
        metrics.increment('position_manager_initialized')
        
    async def initialize(self):
        """
        Inicializa el gestor de posiciones de manera asíncrona.
        Si se requiere cargar posiciones desde una base de datos u otra fuente,
        se puede hacer aquí.
        """
        logger.info("Inicializando PositionManager...")
        # Aquí se podrían cargar posiciones desde una BD si fuera necesario
        return True

    async def open_position(self, position_id: str, details: Dict):
        """
        Abre una nueva posición y la agrega al diccionario de posiciones abiertas.

        Args:
            position_id (str): Identificador único de la posición.
            details (Dict): Detalles de la posición.
        """
        async with self.lock:
            self.open_positions[position_id] = details
            logger.debug(f"Posición abierta: {position_id} -> {details}")
            metrics.increment('positions_opened')

    async def close_position(self, position_id: str, close_details: Dict):
        """
        Cierra una posición existente, moviéndola de abiertas a cerradas.

        Args:
            position_id (str): Identificador único de la posición.
            close_details (Dict): Detalles de cierre de la posición, incluyendo 'exit_price' y opcionalmente 'stop_loss' y 'take_profit'.
        """
        async with self.lock:
            if position_id in self.open_positions:
                position = self.open_positions.pop(position_id)
                position.update(close_details)
                position['status'] = 'closed'
                self.closed_positions.append(position)
                logger.info(f"Posición cerrada: {position_id} -> {position}")
                metrics.increment('positions_closed')
            else:
                logger.warning(f"Posición {position_id} no encontrada para cerrar.")
                metrics.increment('close_position_not_found')

    async def update_position(self, position_id: str, updates: Dict):
        """
        Actualiza los detalles de una posición existente.

        Args:
            position_id (str): Identificador único de la posición.
            updates (Dict): Detalles a actualizar, como 'amount', 'stop_loss', 'take_profit'.
        """
        async with self.lock:
            if position_id in self.open_positions:
                self.open_positions[position_id].update(updates)
                logger.debug(f"Posición actualizada (abierta): {position_id} -> {updates}")
                metrics.increment('positions_updated')
            else:
                # Buscar en posiciones cerradas
                for pos in self.closed_positions:
                    if pos.get('position_id') == position_id:
                        pos.update(updates)
                        logger.debug(f"Posición actualizada (cerrada): {position_id} -> {updates}")
                        metrics.increment('positions_updated')
                        break
                else:
                    logger.warning(f"Posición {position_id} no encontrada para actualizar.")
                    metrics.increment('update_position_not_found')

    async def get_position(self, position_id: str) -> Optional[Dict]:
        """
        Obtiene los detalles de una posición específica.

        Args:
            position_id (str): Identificador único de la posición.

        Returns:
            Optional[Dict]: Detalles de la posición si existe, de lo contrario None.
        """
        async with self.lock:
            position = self.open_positions.get(position_id)
            if position:
                return position
            else:
                for pos in self.closed_positions:
                    if pos.get('position_id') == position_id:
                        return pos
            return None

    async def list_open_positions(self) -> List[Dict]:
        """
        Lista todas las posiciones actualmente abiertas.

        Returns:
            List[Dict]: Lista de posiciones abiertas.
        """
        async with self.lock:
            return list(self.open_positions.values())

    async def list_closed_positions(self) -> List[Dict]:
        """
        Lista todas las posiciones cerradas.

        Returns:
            List[Dict]: Lista de posiciones cerradas.
        """
        async with self.lock:
            return self.closed_positions.copy()

    async def calculate_pnl(self, position_id: str) -> Optional[float]:
        """
        Calcula las ganancias y pérdidas (PnL) de una posición específica.

        Args:
            position_id (str): Identificador único de la posición.

        Returns:
            Optional[float]: Valor de PnL si la posición está cerrada o cancelada, de lo contrario None.
        """
        async with self.lock:
            position = await self.get_position(position_id)
            if position and position.get('status') in ['closed', 'canceled']:
                # Asegurarse de que se tienen los precios de entrada y salida
                entry_price = position.get('entry_price')
                exit_price = position.get('exit_price')
                amount = position.get('amount', 0)
                side = position.get('side', 'BUY').upper()

                if entry_price is None or exit_price is None:
                    logger.warning(f"Precios de entrada o salida faltantes para la posición {position_id}.")
                    return None

                pnl = (exit_price - entry_price) * amount if side == 'BUY' else (entry_price - exit_price) * amount
                logger.debug(f"PnL calculado para la posición {position_id}: {pnl}")
                metrics.increment('pnl_calculated')
                return pnl

            logger.warning(f"Posición {position_id} no está cerrada o no existe para calcular PnL.")
            metrics.increment('calculate_pnl_not_applicable')
            return None
            
    async def cleanup(self):
        """
        Limpia los recursos utilizados por el gestor de posiciones.
        """
        logger.info("Liberando recursos del PositionManager...")
        # No hay recursos específicos que liberar en esta implementación base,
        # pero en una implementación más compleja se podrían cerrar conexiones, etc.
        return True
        
    async def __aenter__(self):
        """
        Soporte para context manager asíncrono (async with).
        """
        await self.initialize()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """
        Limpieza al salir del context manager asíncrono.
        """
        await self.cleanup()
