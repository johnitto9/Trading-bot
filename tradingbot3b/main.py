#!/usr/bin/env python3

import tkinter as tk
from config.config import Config
from core.analysis.market_data.data_manager import MarketDataManager
from utils.logger.metric_logger import MetricLogger
from utils.logger.base_logger import setup_module_logger
from utils.error_handling.handlers import setup_error_handling
from pathlib import Path
import argparse
import os
import sys
import logging
from datetime import datetime
import asyncio
from typing import Optional, Tuple

# Importaciones del core
from core.backtest.engine import BacktestEngine
from core.analysis.sentiment.hf_analyzer import HuggingFaceAnalyzer
from core.analysis.sentiment.advanced_analyzer import AdvancedAnalyzer
from core.analysis.sentiment.basic_analyzer import BasicSentimentAnalyzer
from core.analysis.decision.engine import DecisionEngine
from core.analysis.decision.event_detection.anomaly_detection import AnomalyDetector
from core.execution.order.order_executor import OrderExecutor
from core.execution.trade_execution_manager import TradeExecutionManager
from core.monitoring.alerts.alert_manager import AlertManager
from core.monitoring.metrics.collector import MetricsCollector
from core.monitoring.reporting.report_generator import ReportGenerator
from core.risk.calculations import RiskCalculationError, generate_risk_metrics
from core.risk.repository import RiskRepository
from core.risk.services import RiskManager, ParameterOptimizer, PerformanceMonitor
from gui.windows.main_window import TradingBotGUI

# Importar DatabaseConnection
from core.database.connection import DatabaseConnection

# Configuración del logger y métricas
logger = setup_module_logger('main')
metrics = MetricLogger('main')


def parse_arguments():
    """Parsea los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(description="Advanced Trading Bot")
    parser.add_argument("--config", type=str, help="Ruta al archivo de configuración", default="config/config.yaml")
    parser.add_argument("--debug", action="store_true", help="Habilitar modo debug")
    parser.add_argument("--no-gui", action="store_true", help="Ejecutar sin GUI (modo consola)")
    parser.add_argument("--backtest", action="store_true", help="Ejecutar en modo backtest")
    return parser.parse_args()


def setup_environment():
    """Configura el entorno de ejecución y asegura que los directorios necesarios existan."""
    try:
        os.chdir(Path(__file__).parent)
        required_directories = ["logs", "data", "results", "config"]
        for directory in required_directories:
            Path(directory).mkdir(exist_ok=True)
        logger.info("Entorno configurado correctamente")
    except Exception as e:
        logger.error(f"Error configurando el entorno: {e}")
        raise


def initialize_logging(debug_mode: bool):
    """Inicializa el sistema de logging."""
    log_level = logging.DEBUG if debug_mode else logging.INFO
    logger.setLevel(log_level)
    logging.getLogger().setLevel(log_level)  # Asegura que el root logger también tenga el nivel correcto
    logger.info(f"Nivel de logging establecido a: {logging.getLevelName(log_level)}")
    return logger


async def cleanup_and_exit(app: Optional[TradingBotGUI], db_connection: Optional[DatabaseConnection],
                           trade_execution_manager: Optional[TradeExecutionManager],
                           risk_manager: Optional[RiskManager]):
    """Limpia recursos y cierra la aplicación de forma ordenada."""
    try:
        logger.info("Iniciando proceso de cierre...")
        metrics.add_metric('cleanup_start', datetime.now().isoformat())

        if trade_execution_manager:
            await trade_execution_manager.cleanup()
            logger.info("TradeExecutionManager limpiado correctamente")
            if hasattr(metrics, 'increment'):
                metrics.increment('trade_execution_manager_cleaned')

        if risk_manager:
            await risk_manager.cleanup()
            logger.info("RiskManager limpiado correctamente")
            if hasattr(metrics, 'increment'):
                metrics.increment('risk_manager_cleaned')

        if app and hasattr(app, "stop_bot"):
            await app.stop_bot()
            logger.info("Bot detenido")
            if hasattr(metrics, 'increment'):
                metrics.increment('bot_stopped')

        if app and hasattr(app, "save_settings"):
            await app.save_settings()
            logger.info("Configuración guardada")
            if hasattr(metrics, 'increment'):
                metrics.increment('settings_saved')

        if db_connection and hasattr(db_connection, 'close'):
            await db_connection.close()
            logger.info("Base de datos cerrada")
            if hasattr(metrics, 'increment'):
                metrics.increment('database_closed')

        metrics.add_metric('cleanup_end', datetime.now().isoformat())
        metrics.add_metrics({'operation': 'cleanup', 'status': 'success'})
        metrics.flush_metrics()

        logger.info("Bot cerrado correctamente")
        if app:
            app.destroy()
    except Exception as e:
        logger.error(f"Error al cerrar la aplicación: {e}", exc_info=True)
        if hasattr(metrics, 'add_metric'):
            metrics.add_metric('cleanup_error', str(e))
            metrics.add_metrics({'operation': 'cleanup', 'status': 'error'})
            metrics.flush_metrics()
        if app:
            app.destroy()
        sys.exit(1)


async def setup_gui(config: Config, db_connection: DatabaseConnection) -> Tuple[TradingBotGUI, MarketDataManager, TradeExecutionManager, RiskManager]:
    """Configura la interfaz gráfica y los componentes necesarios."""
    # Inicializar MarketDataManager con db_connection
    db_manager = MarketDataManager(config, db_connection=db_connection)
    await db_manager.initialize()  # Asumiendo que existe este método

    # Inicializar RiskRepository y otros servicios necesarios
    risk_repository = RiskRepository(pool=db_connection.pool)  # Pasando el pool directamente
    parameter_optimizer = ParameterOptimizer(risk_repository, config)
    performance_monitor = PerformanceMonitor(risk_repository, config)
    risk_manager = RiskManager(risk_repository, config, parameter_optimizer, performance_monitor)

    # Inicializar TradeExecutionManager con las dependencias necesarias
    order_executor = OrderExecutor(config)
    trade_execution_manager = TradeExecutionManager(
        exchange_config=config.get('api', {}).get('exchange', {}),
        market_data_manager=db_manager,
        order_executor=order_executor,
        risk_manager=risk_manager
    )
    await trade_execution_manager.initialize()  # Asumiendo que existe este método

    # Crear instancia de TradingBotGUI, que ya hereda de Tk.
    app = TradingBotGUI(config, db_manager, trade_execution_manager, risk_manager)

    return app, db_manager, trade_execution_manager, risk_manager


async def run_gui_mode(config: Config, db_connection: DatabaseConnection):
    """Ejecuta el bot en modo GUI."""
    try:
        start_time = datetime.now()
        metrics.add_metric('gui_start', start_time.isoformat())

        app, db_manager, trade_execution_manager, risk_manager = await setup_gui(config, db_connection)

        # Configurar cierre de la aplicación
        app.protocol("WM_DELETE_WINDOW",
                     lambda: asyncio.create_task(cleanup_and_exit(app, db_connection, trade_execution_manager, risk_manager)))

        logger.info("GUI inicializada correctamente")
        metrics.add_metrics({
            'gui_init_time': (datetime.now() - start_time).total_seconds(),
            'operation': 'gui',
            'status': 'start'
        })
        metrics.flush_metrics()

        # Mantener la GUI actualizada
        while True:
            try:
                app.update()
            except tk.TclError:
                # La ventana fue cerrada
                break
            await asyncio.sleep(0.01)  # 10ms delay

    except Exception as e:
        logger.error(f"Error en modo GUI: {e}", exc_info=True)
        if hasattr(metrics, 'add_metric'):
            metrics.add_metric('gui_error', str(e))
            metrics.add_metrics({'operation': 'gui', 'status': 'error'})
            metrics.flush_metrics()
        raise


async def run_console_mode(config: Config, db_connection: DatabaseConnection):
    """Ejecuta el bot en modo consola."""
    try:
        logger.info("Iniciando modo consola...")

        # Inicializar MarketDataManager con db_connection ya pasado
        db_manager = MarketDataManager(config, db_connection=db_connection)
        await db_manager.initialize()  # Asumiendo que existe este método

        # Inicializar RiskRepository y otros servicios necesarios
        risk_repository = RiskRepository(pool=db_connection.pool)  # Pasando el pool directamente
        parameter_optimizer = ParameterOptimizer(risk_repository, config)
        performance_monitor = PerformanceMonitor(risk_repository, config)
        risk_manager = RiskManager(risk_repository, config, parameter_optimizer, performance_monitor)

        # Inicializar TradeExecutionManager con las dependencias necesarias
        order_executor = OrderExecutor(config)
        trade_execution_manager = TradeExecutionManager(
            exchange_config=config.get('api', {}).get('exchange', {}),
            market_data_manager=db_manager,
            order_executor=order_executor,
            risk_manager=risk_manager
        )
        await trade_execution_manager.initialize()  # Asumiendo que existe este método

        # Inicializar otros componentes necesarios
        base_analyzer = BasicSentimentAnalyzer(config)
        hf_analyzer = HuggingFaceAnalyzer(config)
        advanced_analyzer = AdvancedAnalyzer(config)
        anomaly_detector = AnomalyDetector(config)
        decision_engine = DecisionEngine(config, base_analyzer, hf_analyzer, advanced_analyzer, anomaly_detector, trade_execution_manager)
        alert_manager = AlertManager(config)
        metrics_collector = MetricsCollector(risk_repository=risk_repository, config=config)
        report_generator = ReportGenerator(config=config, metrics_repository=metrics_collector, trade_repository=trade_execution_manager.trade_repository)

        # Bucle principal de la consola
        try:
            while True:
                logger.info("Modo consola operativo - Presione Ctrl+C para salir")
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("Interrumpido por el usuario")
            if hasattr(metrics, 'increment'):
                metrics.increment('console_mode_interrupted')

        await cleanup_and_exit(None, db_connection, trade_execution_manager, risk_manager)

    except Exception as e:
        logger.error(f"Error en modo consola: {e}", exc_info=True)
        if hasattr(metrics, 'add_metric'):
            metrics.add_metric('console_error', str(e))
            metrics.add_metrics({'operation': 'console', 'status': 'error'})
            metrics.flush_metrics()
        raise


async def run_backtest_mode(config: Config, db_connection: DatabaseConnection):
    """Ejecuta el bot en modo backtest."""
    try:
        start_time = datetime.now()

        # Inicializar MarketDataManager con db_connection ya pasado
        db_manager = MarketDataManager(config, db_connection=db_connection)
        await db_manager.initialize()  # Asumiendo que existe este método

        # Inicializar TradeExecutionManager sin conexión real al exchange
        risk_repository = RiskRepository(pool=db_connection.pool)  # Pasando el pool directamente
        parameter_optimizer = ParameterOptimizer(risk_repository, config)
        performance_monitor = PerformanceMonitor(risk_repository, config)
        risk_manager = RiskManager(risk_repository, config, parameter_optimizer, performance_monitor)

        order_executor = OrderExecutor(config)
        trade_execution_manager = TradeExecutionManager(
            exchange_config=config.get('api', {}).get('exchange', {}),
            market_data_manager=db_manager,
            order_executor=order_executor,
            risk_manager=risk_manager,
            backtest_mode=True  # Asumiendo que tienes una flag para modo backtest
        )
        await trade_execution_manager.initialize()  # Asumiendo que existe este método

        backtest_engine = BacktestEngine(config, trade_execution_manager)
        results = await backtest_engine.run()

        # Guardar resultados del backtest
        await db_manager.save_backtest_result(results)  # Asumiendo que existe este método

        metrics.add_metrics({
            'backtest_duration': (datetime.now() - start_time).total_seconds(),
            'results': str(results),
            'operation': 'backtest',
            'status': 'success'
        })
        metrics.flush_metrics()

        logger.info("Resultados del backtest generados y guardados correctamente")
        await cleanup_and_exit(None, db_connection, trade_execution_manager, risk_manager)

    except Exception as e:
        logger.error(f"Error en modo Backtest: {e}", exc_info=True)
        if hasattr(metrics, 'add_metric'):
            metrics.add_metric('backtest_error', str(e))
            metrics.add_metrics({'operation': 'backtest', 'status': 'error'})
            metrics.flush_metrics()
        raise


async def main_async():
    """Punto de entrada asíncrono principal."""
    args = parse_arguments()
    setup_environment()
    initialize_logging(args.debug)
    setup_error_handling(logger)

    config_path = args.config or "config/config.yaml"
    config = Config(config_path)

    # Inicializar conexión a la base de datos
    db_config = config.get('data', {})  # Cambiado de 'database' a 'data'

    # Verificar si db_config tiene la clave 'user'
    if 'user' not in db_config:
        logger.error("La configuración de la base de datos no contiene la clave 'user'. Verifica tu archivo de configuración.")
        sys.exit(1)

    db_connection = DatabaseConnection(config=db_config)
    try:
        await db_connection.initialize()
        logger.info("Conexión a la base de datos establecida correctamente")
    except Exception as e:
        logger.error(f"Error al inicializar la conexión a la base de datos: {e}")
        sys.exit(1)

    try:
        if args.backtest:
            await run_backtest_mode(config, db_connection)
        elif args.no_gui:
            await run_console_mode(config, db_connection)
        else:
            await run_gui_mode(config, db_connection)
    except Exception as e:
        logger.error(f"Error en la ejecución principal: {e}", exc_info=True)
        if hasattr(metrics, 'add_metric'):
            metrics.add_metric('main_error', str(e))
            metrics.add_metrics({'operation': 'main', 'status': 'error'})
            metrics.flush_metrics()
        await cleanup_and_exit(None, db_connection, None, None)
        sys.exit(1)


def main():
    """Punto de entrada principal."""
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
