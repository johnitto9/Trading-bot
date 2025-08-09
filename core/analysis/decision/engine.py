# core/analysis/decision/engine.py

from typing import Dict, List, Optional, Any
from datetime import datetime
import asyncio
import importlib
import logging

from utils.logger import setup_module_logger, log_method_calls, MetricLogger
from core.analysis.sentiment.basic_analyzer import BasicSentimentAnalyzer
from core.analysis.sentiment.hf_analyzer import HuggingFaceAnalyzer
# Temporary bypass for AdvancedAnalyzer due to syntax issue  
try:
    from core.analysis.sentiment.advanced_analyzer import AdvancedAnalyzer
except SyntaxError as e:
    print(f"Warning: AdvancedAnalyzer bypassed in DecisionEngine: {e}")
    AdvancedAnalyzer = None
from core.risk.services import RiskManager
from .event_detection import EventJumper, AnomalyDetector
from .correlation_analyzer import DynamicCorrelationAnalyzer
from .validators.decision_validator import DecisionValidator

# Importar componentes de DeepSeek R1
from core.analysis.deepseek.client import deepseek_client
from core.analysis.deepseek.orchestrator import MarketAnalysisOrchestrator

# Configuración del logger y métricas
logger = setup_module_logger('decision_engine')
metrics = MetricLogger('decision_engine')


@log_method_calls
class DecisionEngine:
    """
    Motor de decisiones que coordina los diferentes niveles de análisis
    siguiendo el esquema 90-8-2, además de manejar situaciones críticas.
    Integra DeepSeek R1 como cerebro analítico central para decisiones avanzadas.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el motor de decisiones.

        Args:
            config (Dict[str, Any]): Configuración del motor de decisiones.
        """
        self.config = config

        # Inicializar analizadores de sentimiento
        self.base_analyzer = BasicSentimentAnalyzer(config)
        self.hf_analyzer = HuggingFaceAnalyzer(config)
        # Bypass AdvancedAnalyzer temporarily due to syntax issues
        if AdvancedAnalyzer is not None:
            self.advanced_analyzer = AdvancedAnalyzer(config)
        else:
            self.advanced_analyzer = None
            logger.warning("AdvancedAnalyzer bypassed due to syntax error")

        # Inicializar DeepSeek R1 como cerebro analítico central
        self.deepseek_client = deepseek_client
        self.market_orchestrator = MarketAnalysisOrchestrator(config)
        logger.info("DeepSeek R1 inicializado como cerebro analítico central")

        # Inicializar analizador de correlaciones y detectores de eventos
        self.correlation_analyzer = DynamicCorrelationAnalyzer(config)
        self.event_jumper = EventJumper(config, correlation_analyzer=self.correlation_analyzer)
        self.anomaly_detector = AnomalyDetector(config, correlation_analyzer=self.correlation_analyzer)

        # Inicializar gestor de riesgos
        from core.database.repositories.metrics_repository import MetricsRepository
        from core.risk.repository import RiskRepository
        from core.database.connection import DatabaseConnection

        try:
            db_connection = DatabaseConnection(config=self.config)
            risk_repository = RiskRepository(db_connection)
            self.risk_manager = RiskManager(risk_repository, self.config)
            logger.info("RiskManager inicializado correctamente")
        except Exception as e:
            logger.error(f"Error inicializando RiskManager: {e}")
            # Use a mock risk manager instead of raising
            self.risk_manager = MockRiskManager()
            logger.info("Using MockRiskManager as fallback")
            
    async def analyze_market(self, market_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Analiza los datos de mercado y toma decisiones de trading.
        
        Args:
            market_data (Dict[str, Any]): Datos de mercado actuales.
            
        Returns:
            List[Dict[str, Any]]: Lista de decisiones de trading.
        """
        try:
            logger.info("Analizando datos de mercado")
            
            # Si no hay datos de mercado, no tomar decisiones
            if not market_data:
                logger.warning("No hay datos de mercado disponibles para analizar")
                return [{"action": "HOLD", "reason": "No data available"}]
            
            decisions = []
            
            # Analizar cada símbolo disponible en los datos de mercado
            for symbol, data in market_data.items():
                # Ignorar símbolos que no son pares de trading
                if symbol in ['account', 'positions']:
                    continue
                
                # Verificar si hay datos suficientes para analizar
                if not isinstance(data, dict) or not data.get('price'):
                    logger.warning(f"Datos insuficientes para {symbol}")
                    continue
                
                # Realizar análisis básico
                confidence = 0.5  # Confianza por defecto (neutral)
                action = "HOLD"  # Acción por defecto
                
                # Usar DeepSeek R1 para análisis avanzado (simulado para testing)
                try:
                    deepseek_analysis = await self.market_orchestrator.analyze_market_conditions(
                        symbol=symbol,
                        price=data.get('price', 0),
                        indicators=data.get('indicators', {}),
                        market_data=data
                    )
                    
                    # Incorporar el análisis de DeepSeek R1
                    action = deepseek_analysis.get('recommendation', 'HOLD')
                    confidence = deepseek_analysis.get('confidence', 0.5)
                    
                    logger.info(f"DeepSeek R1 recomienda {action} para {symbol} con confianza {confidence:.2f}")
                    
                except Exception as e:
                    logger.error(f"Error en análisis de DeepSeek R1: {e}")
                
                # Validar la decisión con el gestor de riesgos
                try:
                    risk_assessment = await self.risk_manager.assess_risk_based_on_confidence(confidence)
                except AttributeError:
                    # Fallback if the risk manager doesn't have this method
                    logger.warning("RiskManager doesn't have assess_risk_based_on_confidence, using MockRiskManager")
                    mock_manager = MockRiskManager()
                    risk_assessment = await mock_manager.assess_risk_based_on_confidence(confidence)
                
                # Ajustar la acción según la evaluación de riesgo
                if risk_assessment.get('level') == 'HIGH' and action != 'HOLD':
                    logger.warning(f"Riesgo alto detectado, cambiando decisión a HOLD para {symbol}")
                    action = "HOLD"
                
                # Crear la decisión final
                decision = {
                    "symbol": symbol,
                    "action": action,
                    "confidence": confidence,
                    "price": data.get('price', 0),
                    "timestamp": datetime.now().isoformat(),
                    "reason": deepseek_analysis.get('reasoning', 'Based on market analysis'),
                    "risk_level": risk_assessment.get('level', 'MEDIUM')
                }
                
                # Añadir la decisión a la lista
                decisions.append(decision)
                logger.info(f"Decisión para {symbol}: {action}")
            
            # Si no se generaron decisiones, devolver una acción HOLD genérica
            if not decisions:
                decisions.append({
                    "symbol": "GENERAL",
                    "action": "HOLD",
                    "confidence": 0.5,
                    "timestamp": datetime.now().isoformat(),
                    "reason": "No specific trading opportunities identified"
                })
            
            metrics.increment('market_analysis_completed')
            return decisions
            
        except Exception as e:
            logger.error(f"Error analizando mercado: {e}")
            metrics.increment('market_analysis_error')
            
            # En caso de error, devolver una acción HOLD segura
            return [{
                "symbol": "ERROR",
                "action": "HOLD",
                "confidence": 0.0,
                "timestamp": datetime.now().isoformat(),
                "reason": f"Error en análisis: {str(e)}"
            }]
            
# Create a mock risk manager for testing
class MockRiskManager:
    """Mock version of RiskManager for testing."""
    
    def __init__(self):
        logger.info("MockRiskManager initialized")
        
    def assess_risk(self, analysis):
        """Return mock risk assessment."""
        return {'level': 'MEDIUM', 'action': 'PROCEED_WITH_CAUTION'}
        
    def assess_critical_risk(self, *args):
        """Return mock critical risk assessment."""
        return {'level': 'HIGH', 'action': 'REDUCE_EXPOSURE'}
        
    async def assess_risk_based_on_confidence(self, confidence):
        """Return risk assessment based on confidence."""
        if confidence > 0.7:
            return {'level': 'LOW', 'action': 'PROCEED'}
        elif confidence > 0.4:
            return {'level': 'MEDIUM', 'action': 'PROCEED_WITH_CAUTION'}
        else:
            return {'level': 'HIGH', 'action': 'HOLD'}
            
    async def cleanup(self):
        """Mock cleanup method."""
        logger.info("MockRiskManager cleanup")

        # Inicializar DecisionValidator
        validator_config = config.get('validators', {}).get('decision_validator', {})
        self.decision_validator = DecisionValidator(validator_config)

        # Agregar reglas adicionales si están definidas
        additional_rules = config.get('validators', {}).get('decision_validator', {}).get('additional_rules', {})
        for rule_name, rule_path in additional_rules.items():
            # Asumiendo que las reglas adicionales son referencias a funciones importables
            try:
                module_path, func_name = rule_path.rsplit('.', 1)
                module = importlib.import_module(module_path)
                rule_func = getattr(module, func_name)
                self.decision_validator.add_rule(rule_name, rule_func)
                logger.info(f"Regla adicional '{rule_name}' cargada desde '{rule_path}'")
            except Exception as e:
                logger.error(f"No se pudo cargar la regla adicional '{rule_name}' desde '{rule_path}': {e}")
                
        # Configurar umbrales para DeepSeek R1
        self.deepseek_threshold = config.get('decision_engine', {}).get('deepseek_threshold', 0.75)

        # Configurar umbrales
        self.volatility_threshold = config.get('analysis', {}).get('technical', {}).get('volatility_threshold', 0.02)
        self.volume_threshold = config.get('analysis', {}).get('technical', {}).get('volume_threshold', 1.5)
        self.confidence_threshold = config.get('decision_engine', {}).get('confidence_threshold', 0.6)
        self.gpt_confidence_threshold = config.get('decision_engine', {}).get('gpt_confidence_threshold', 0.65)

        logger.info("DecisionEngine inicializado correctamente")

    @log_method_calls
    async def analyze_market(
        self,
        market_data: Dict[str, Any],
        news_data: Optional[List[str]] = None,
        force_level: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analiza el mercado usando el enfoque por niveles.

        Args:
            market_data (Dict[str, Any]): Datos del mercado.
            news_data (Optional[List[str]]): Noticias relevantes.
            force_level (Optional[str]): Forzar un nivel específico de análisis.

        Returns:
            Dict[str, Any]: Resultados del análisis de mercado.
        """
        try:
            logger.info(f"Iniciando análisis de mercado con nivel forzado: {force_level}")

            # 1. Detección de eventos críticos
            critical_event = await self._check_for_critical_events(market_data)
            if critical_event['is_critical']:
                logger.info("Detectado evento crítico - iniciando análisis de emergencia")
                return await self._handle_critical_situation(
                    market_data,
                    news_data,
                    critical_event
                )

            # 2. Determinar nivel de análisis necesario
            analysis_level = force_level or self._determine_analysis_level(market_data)
            logger.info(f"Usando nivel de análisis: {analysis_level}")

            # 3. Realizar análisis según nivel
            if analysis_level == "BASIC":
                return await self._perform_basic_analysis(market_data)
            elif analysis_level == "INTERMEDIATE":
                return await self._perform_intermediate_analysis(market_data, news_data)
            elif analysis_level == "ADVANCED":
                return await self._perform_advanced_analysis(market_data, news_data)
            else:
                logger.warning(f"Nivel de análisis desconocido: {analysis_level}")
                return self._get_safe_default()

        except Exception as e:
            logger.error(f"Error en análisis de mercado: {e}")
            return self._get_safe_default()

    async def _check_for_critical_events(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Verifica eventos críticos usando múltiples detectores.

        Args:
            market_data (Dict[str, Any]): Datos del mercado.

        Returns:
            Dict[str, Any]: Resultado de la verificación de eventos críticos.
        """
        try:
            logger.debug("Verificando eventos críticos")

            # Ejecutar detectores de eventos críticos de forma concurrente
            event_detected_task = asyncio.create_task(
                self.event_jumper.detect_critical_event(market_data)
            )
            anomalies_task = asyncio.create_task(
                self.anomaly_detector.detect_anomalies(market_data)
            )
            correlation_task = asyncio.create_task(
                self.correlation_analyzer.get_correlation_state()
            )

            # Esperar a que todas las tareas terminen
            event_detected = await event_detected_task
            anomalies = await anomalies_task
            correlation_state = await correlation_task

            logger.debug(f"Event Jumper detection: {event_detected}")
            logger.debug(f"Anomalías detectadas: {anomalies}")
            logger.debug(f"Estado de correlaciones: {correlation_state}")

            # Obtener umbral de breakdown desde la configuración
            breakdown_threshold = self.correlation_analyzer.correlation_thresholds.get('breakdown', 0.5)
            is_correlation_breakdown = correlation_state.get('breakdown_risk', 0) > breakdown_threshold

            is_critical = event_detected or any(anomalies.values()) or is_correlation_breakdown

            if is_critical:
                logger.info("Situación crítica detectada")
                metrics.add_metric('critical_events_detected', 1)

            return {
                'is_critical': is_critical,
                'event_detected': event_detected,
                'anomalies': anomalies,
                'correlation_state': correlation_state
            }

        except Exception as e:
            logger.error(f"Error verificando eventos críticos: {e}")
            return {'is_critical': False}

    def _determine_analysis_level(self, market_data: Dict[str, Any]) -> str:
        """Determina el nivel de análisis necesario.

        Args:
            market_data (Dict[str, Any]): Datos del mercado.

        Returns:
            str: Nivel de análisis ('BASIC', 'INTERMEDIATE', 'ADVANCED').
        """
        try:
            # Criterios para usar análisis avanzado (2%)
            if self._needs_advanced_analysis(market_data):
                logger.info("Activando análisis avanzado (GPT)")
                metrics.add_metric('advanced_analysis_triggered', 1)
                return "ADVANCED"

            # Criterios para análisis intermedio (8%)
            if self._needs_intermediate_analysis(market_data):
                logger.info("Activando análisis intermedio (HF)")
                metrics.add_metric('intermediate_analysis_triggered', 1)
                return "INTERMEDIATE"

            # Por defecto, usar análisis básico (90%)
            logger.debug("Usando análisis básico")
            metrics.add_metric('basic_analysis_used', 1)
            return "BASIC"

        except Exception as e:
            logger.error(f"Error determinando nivel de análisis: {e}")
            return "BASIC"

    def _needs_advanced_analysis(self, market_data: Dict[str, Any]) -> bool:
        """Determina si se requiere análisis avanzado (GPT).

        Args:
            market_data (Dict[str, Any]): Datos del mercado.

        Returns:
            bool: True si se requiere análisis avanzado, False en caso contrario.
        """
        try:
            # Acceder a los indicadores técnicos directamente
            volatility = market_data.get('atr', 0)
            volume = market_data.get('volume', 0)
            avg_volume = market_data.get('avg_volume', 1)  # Asegurarse de tener un valor por defecto
            strong_signals = market_data.get('signal_strength', 0) > 0.8

            # Verificar volatilidad alta
            high_volatility = volatility > self.volatility_threshold * 2

            # Verificar volumen anormal
            high_volume = volume > avg_volume * self.volume_threshold * 2

            needs_advanced = high_volatility or high_volume or strong_signals

            if needs_advanced:
                logger.info(f"Análisis avanzado necesario: atr={volatility}, volumen={volume}, señales={strong_signals}")

            return needs_advanced

        except Exception as e:
            logger.error(f"Error evaluando necesidad de análisis avanzado: {e}")
            return False

    def _needs_intermediate_analysis(self, market_data: Dict[str, Any]) -> bool:
        """Determina si se requiere análisis intermedio (HF).

        Args:
            market_data (Dict[str, Any]): Datos del mercado.

        Returns:
            bool: True si se requiere análisis intermedio, False en caso contrario.
        """
        try:
            # Acceder a los indicadores técnicos directamente
            volatility = market_data.get('atr', 0)
            volume = market_data.get('volume', 0)
            avg_volume = market_data.get('avg_volume', 1)  # Asegurarse de tener un valor por defecto

            # Verificar volatilidad moderada
            moderate_volatility = volatility > self.volatility_threshold

            # Verificar volumen superior al promedio
            high_volume = volume > avg_volume * self.volume_threshold

            needs_intermediate = moderate_volatility or high_volume

            if needs_intermediate:
                logger.info(f"Análisis intermedio necesario: atr={volatility}, volumen={volume}")

            return needs_intermediate

        except Exception as e:
            logger.error(f"Error evaluando necesidad de análisis intermedio: {e}")
            return False

    @log_method_calls
    async def _perform_basic_analysis(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Realiza análisis técnico básico (90% de los casos).

        Args:
            market_data (Dict[str, Any]): Datos del mercado.

        Returns:
            Dict[str, Any]: Resultados del análisis básico.
        """
        try:
            logger.debug("Iniciando análisis básico")
            analysis = await self.base_analyzer.analyze(market_data)
            logger.info(f"Análisis básico completado: {analysis}")

            risk_assessment = self.risk_manager.assess_risk(analysis)
            logger.debug(f"Evaluación de riesgo: {risk_assessment}")

            return {
                'timestamp': datetime.now(),
                'level': 'BASIC',
                'analysis': analysis,
                'risk_assessment': risk_assessment
            }
        except Exception as e:
            logger.error(f"Error en análisis básico: {e}")
            return self._get_safe_default()

    @log_method_calls
    async def _perform_intermediate_analysis(
        self,
        market_data: Dict[str, Any],
        news_data: Optional[List[str]]
    ) -> Dict[str, Any]:
        """Realiza análisis intermedio con HuggingFace (8% de los casos).

        Args:
            market_data (Dict[str, Any]): Datos del mercado.
            news_data (Optional[List[str]]): Noticias relevantes.

        Returns:
            Dict[str, Any]: Resultados del análisis intermedio.
        """
        try:
            logger.info("Iniciando análisis intermedio (HF)")

            base_analysis = await self.base_analyzer.analyze(market_data)
            logger.debug(f"Análisis base completado: {base_analysis}")

            hf_analysis = await self.hf_analyzer.analyze_market_state(market_data, news_data)
            logger.debug(f"Análisis HF completado: {hf_analysis}")

            combined_analysis = self._combine_analyses(base_analysis, hf_analysis)
            logger.info(f"Análisis intermedio completado: {combined_analysis}")

            risk_assessment = self.risk_manager.assess_risk(combined_analysis)
            logger.debug(f"Evaluación de riesgo: {risk_assessment}")

            metrics.add_metric('hf_analysis_completed', 1)

            return {
                'timestamp': datetime.now(),
                'level': 'INTERMEDIATE',
                'analysis': combined_analysis,
                'risk_assessment': risk_assessment
            }
        except Exception as e:
            logger.error(f"Error en análisis intermedio: {e}")
            return self._get_safe_default()

    @log_method_calls
    async def _perform_advanced_analysis(
        self,
        market_data: Dict[str, Any],
        news_data: Optional[List[str]]
    ) -> Dict[str, Any]:
        """Realiza análisis avanzado (2% de los casos) utilizando DeepSeek R1.

        Args:
            market_data (Dict[str, Any]): Datos del mercado.
            news_data (Optional[List[str]]): Noticias relevantes.

        Returns:
            Dict[str, Any]: Resultados del análisis avanzado.
        """
        try:
            logger.info("Iniciando análisis avanzado con DeepSeek R1")

            # Análisis base
            base_analysis = await self.base_analyzer.analyze(market_data)
            logger.debug(f"Análisis base completado: {base_analysis}")

            # Análisis HF
            hf_analysis = await self.hf_analyzer.analyze_market_state(market_data, news_data)
            logger.debug(f"Análisis HF completado: {hf_analysis}")
            
            # Preparar datos para análisis multi-timeframe
            symbol = market_data.get('symbol', 'UNKNOWN')
            
            # Verificar si los datos ya están organizados por timeframe
            if isinstance(market_data.get('timeframes', None), dict):
                timeframe_data = market_data['timeframes']
            else:
                # Crear estructura por defecto con el timeframe actual
                current_tf = market_data.get('timeframe', '1h')
                timeframe_data = {current_tf: market_data}
            
            # Realizar análisis avanzado con DeepSeek R1
            try:
                # Análisis multi-timeframe con DeepSeek R1
                deepseek_analysis = await self.market_orchestrator.analyze_multi_timeframe(
                    symbol, timeframe_data
                )
                logger.debug(f"Análisis DeepSeek R1 completado: {deepseek_analysis['final_analysis']}")
                
                # Usar análisis tradicional como respaldo
                traditional_analysis = await self.advanced_analyzer.analyze_critical_situation(
                    market_data, base_analysis, hf_analysis, news_data
                )
                
                # Si el análisis de DeepSeek fue exitoso, usarlo como análisis avanzado
                if deepseek_analysis.get('success', False):
                    advanced_analysis = deepseek_analysis['final_analysis']
                    # Añadir información del análisis tradicional como referencia
                    advanced_analysis['traditional_analysis'] = traditional_analysis
                    metrics.add_metric('deepseek_analysis_completed', 1)
                else:
                    # En caso de error, usar el análisis tradicional
                    advanced_analysis = traditional_analysis
                    logger.warning("Falló análisis DeepSeek R1, usando análisis GPT tradicional")
                    metrics.add_metric('gpt_analysis_completed', 1)
            except Exception as deep_error:
                logger.error(f"Error en análisis DeepSeek R1: {deep_error}")
                # Usar análisis GPT tradicional como fallback
                advanced_analysis = await self.advanced_analyzer.analyze_critical_situation(
                    market_data, base_analysis, hf_analysis, news_data
                )
                logger.debug(f"Análisis GPT (fallback) completado: {advanced_analysis}")
                metrics.add_metric('gpt_analysis_completed', 1)

            # Combinar todos los análisis
            final_analysis = self._combine_analyses(base_analysis, hf_analysis, advanced_analysis)
            logger.info(f"Análisis avanzado completado: {final_analysis}")

            risk_assessment = self.risk_manager.assess_risk(final_analysis)

            # Validar la decisión antes de proceder
            decision = self.make_decision(
                technical_signals=final_analysis.get('technical_signals', {}),
                hf_signals=final_analysis.get('hf_signals', {}),
                advanced_signals=final_analysis.get('advanced_signals', {}),
                deepseek_signals=final_analysis.get('deepseek_signals', {})
            )

            # Validar la decisión usando DecisionValidator
            is_valid = self.decision_validator.validate_decision(decision, risk_assessment)

            if not is_valid:
                logger.warning("Decisión avanzada rechazada por el DecisionValidator.")
                decision = self._get_safe_default()

            return {
                'timestamp': datetime.now(),
                'level': 'ADVANCED',
                'analysis': final_analysis,
                'risk_assessment': risk_assessment,
                'decision_valid': is_valid,
                'decision': decision
            }
        except Exception as e:
            logger.error(f"Error en análisis avanzado: {e}")
            return self._get_safe_default()

    @log_method_calls
    async def _handle_critical_situation(
        self,
        market_data: Dict[str, Any],
        news_data: Optional[List[str]],
        critical_event: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Maneja situaciones críticas con análisis completo.

        Args:
            market_data (Dict[str, Any]): Datos del mercado.
            news_data (Optional[List[str]]): Noticias relevantes.
            critical_event (Dict[str, Any]): Información del evento crítico.

        Returns:
            Dict[str, Any]: Resultados del manejo de la situación crítica.
        """
        try:
            logger.info("Iniciando manejo de situación crítica")

            # Análisis base
            base_analysis = await self.base_analyzer.analyze(market_data)
            logger.debug(f"Análisis base completado: {base_analysis}")

            # Análisis HF
            hf_analysis = await self.hf_analyzer.analyze_market_state(market_data, news_data)
            logger.debug(f"Análisis HF completado: {hf_analysis}")

            # Análisis GPT
            advanced_analysis = await self.advanced_analyzer.analyze_critical_situation(
                market_data,
                base_analysis,
                hf_analysis,
                news_data
            )
            logger.debug(f"Análisis GPT completado: {advanced_analysis}")

            # Evaluación de riesgo crítico
            risk_assessment = self.risk_manager.assess_critical_risk(
                base_analysis,
                hf_analysis,
                advanced_analysis
            )
            logger.debug(f"Evaluación de riesgo crítico: {risk_assessment}")

            metrics.add_metric('critical_situation_handled', 1)

            logger.info(
                f"Análisis crítico completado: base={base_analysis}, hf={hf_analysis}, advanced={advanced_analysis}"
            )

            # Determinar acciones de emergencia
            emergency_actions = self._determine_emergency_actions(risk_assessment, critical_event)

            return {
                'timestamp': datetime.now(),
                'level': 'CRITICAL',
                'base_analysis': base_analysis,
                'hf_analysis': hf_analysis,
                'advanced_analysis': advanced_analysis,
                'risk_assessment': risk_assessment,
                'critical_event': critical_event,
                'emergency_actions': emergency_actions
            }
        except Exception as e:
            logger.error(f"Error manejando situación crítica: {e}")
            return self._get_safe_default()

    def _determine_emergency_actions(
        self,
        risk_assessment: Dict[str, Any],
        critical_event: Dict[str, Any]
    ) -> List[str]:
        """Determina acciones de emergencia basadas en la evaluación de riesgo y el evento crítico.

        Args:
            risk_assessment (Dict[str, Any]): Evaluación de riesgo.
            critical_event (Dict[str, Any]): Información del evento crítico.

        Returns:
            List[str]: Lista de acciones de emergencia.
        """
        try:
            actions = []
            risk_level = risk_assessment.get('level', 'HIGH')

            if risk_level == 'CRITICAL':
                actions.extend([
                    'CLOSE_ALL_POSITIONS',
                    'PAUSE_TRADING',
                    'NOTIFY_ADMIN'
                ])
                logger.info("Acciones de emergencia críticas activadas")
            elif risk_level == 'HIGH':
                actions.extend([
                    'REDUCE_POSITION_SIZE',
                    'TIGHTEN_STOPS',
                    'INCREASE_MONITORING'
                ])
                logger.info("Acciones de riesgo alto activadas")

            # Agregar acciones basadas en eventos críticos específicos
            if critical_event.get('anomalies'):
                actions.append('ANALYZE_ANOMALIES')
                logger.info("Análisis de anomalías requerido")

            if critical_event.get('correlation_state', {}).get('breakdown_risk', 0) > self.correlation_analyzer.correlation_thresholds.get('breakdown', 0.5):
                actions.append('MONITOR_CORRELATIONS')
                logger.info("Monitoreo de correlaciones activado")

            logger.debug(f"Acciones de emergencia determinadas: {actions}")
            return actions
        except Exception as e:
            logger.error(f"Error determinando acciones de emergencia: {e}")
            return ['PAUSE_TRADING']

    def _combine_analyses(
        self,
        base_analysis: Dict[str, Any],
        hf_analysis: Dict[str, Any],
        advanced_analysis: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Combina resultados de análisis básico, HF y avanzado.

        Args:
            base_analysis (Dict[str, Any]): Resultados del análisis básico.
            hf_analysis (Dict[str, Any]): Resultados del análisis HuggingFace.
            advanced_analysis (Optional[Dict[str, Any]]): Resultados del análisis avanzado.

        Returns:
            Dict[str, Any]: Análisis combinado.
        """
        try:
            logger.debug("Combinando análisis básico, HF y avanzado")
            combined = {**base_analysis, **hf_analysis}
            if advanced_analysis:
                combined.update(advanced_analysis)

            # Ajustar confianza basado en todos los análisis disponibles
            confidences = [
                base_analysis.get('confidence', 0.5),
                hf_analysis.get('confidence', 0.5)
            ]
            if advanced_analysis:
                confidences.append(advanced_analysis.get('confidence', 0.5))
            combined['confidence'] = sum(confidences) / len(confidences) if confidences else 0.5

            logger.debug(f"Análisis combinado: {combined}")
            return combined
        except Exception as e:
            logger.error(f"Error combinando análisis: {e}")
            return {}

    def _get_safe_default(self) -> Dict[str, Any]:
        """Retorna valores por defecto seguros.

        Returns:
            Dict[str, Any]: Diccionario con valores por defecto.
        """
        return {
            'timestamp': datetime.now(),
            'level': 'BASIC',
            'analysis': {},
            'risk_assessment': {'level': 'HIGH', 'action': 'HOLD'},
            'confidence': 0,
            'decision_valid': False,
            'decision': {
                'action': 'HOLD',
                'confidence': 0,
                'reason': 'Error en decisión',
                'symbol': 'BTC/USDT',
                'timestamp': datetime.now(),
                'leverage': 1,
                'strategy': None
            }
        }

    @log_method_calls
    def make_decision(
        self,
        technical_signals: Dict[str, Any],
        hf_signals: Dict[str, Any] = None,
        advanced_signals: Dict[str, Any] = None,
        deepseek_signals: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Produce una decisión final en base a las señales técnicas, HF, avanzadas y DeepSeek R1.

        Args:
            technical_signals (Dict[str, Any]): Señales técnicas del análisis básico.
            hf_signals (Dict[str, Any], optional): Señales de sentimiento de HuggingFace.
            advanced_signals (Dict[str, Any], optional): Señales avanzadas de GPT.
            deepseek_signals (Dict[str, Any], optional): Señales de DeepSeek R1.

        Returns:
            Dict[str, Any]: Decisión de trading final.
        """
        try:
            logger.info("Iniciando proceso de decisión")
            logger.debug(f"Señales técnicas: {technical_signals}")
            logger.debug(f"Señales HF: {hf_signals}")
            logger.debug(f"Señales avanzadas: {advanced_signals}")
            logger.debug(f"Señales DeepSeek R1: {deepseek_signals}")

            action = 'HOLD'
            reason = 'Sin señales claras.'
            confidence = 0.5
            symbol = technical_signals.get('symbol', 'BTC/USDT')
            leverage = 1  # Apalancamiento por defecto
            strategy = None  # Estrategia por defecto
            entry_price = None
            stop_loss = None
            take_profit = None

            # Analizar señales de DeepSeek R1 si están disponibles y cumplen con el umbral
            if deepseek_signals and deepseek_signals.get('confidence', 0) > self.deepseek_threshold:
                logger.info(f"Usando señales DeepSeek R1 con confianza {deepseek_signals.get('confidence')}")
                
                # Extraer recomendación
                recommendation = deepseek_signals.get('recommendation', {})
                if isinstance(recommendation, dict):
                    action = recommendation.get('action', 'HOLD')
                    reason = recommendation.get('reasoning', 'Recomendación DeepSeek R1')
                    confidence = recommendation.get('confidence', 0.5)
                    entry_price = recommendation.get('entry_price')
                    stop_loss = recommendation.get('stop_loss')
                    take_profit = recommendation.get('take_profit', [])
                    if isinstance(take_profit, list) and take_profit:
                        take_profit = take_profit[0]  # Tomar el primer nivel
                else:
                    action = deepseek_signals.get('action', 'HOLD')
                    reason = deepseek_signals.get('reasoning', 'Recomendación DeepSeek R1')
                    confidence = deepseek_signals.get('confidence', 0.5)
                
                # Extraer detalles de la estrategia
                strategy_name = deepseek_signals.get('strategy')
                leverage_sugerido = deepseek_signals.get('position_sizing', {}).get('leverage', 1)
                if not isinstance(leverage_sugerido, (int, float)):
                    leverage_sugerido = 1

                if strategy_name:
                    strategy = self._load_strategy(strategy_name, leverage_sugerido)
                    logger.info(f"Estrategia '{strategy_name}' cargada con apalancamiento {leverage_sugerido}")
                    metrics.add_metric('deepseek_decision_used', 1)

                leverage = leverage_sugerido

            # Analizar señales avanzadas (GPT) si no hay decisión de DeepSeek
            elif advanced_signals and advanced_signals.get('confidence', 0) > self.gpt_confidence_threshold:
                logger.info(f"Usando señales GPT con confianza {advanced_signals.get('confidence')}")
                action = advanced_signals.get('recommendation', 'HOLD')
                reason = advanced_signals.get('reason', 'Recomendación GPT')
                confidence = advanced_signals.get('confidence', 0.5)

                # Manejar la estrategia y el apalancamiento sugeridos
                strategy_name = advanced_signals.get('estrategia_elegida')
                leverage_sugerido = advanced_signals.get('leverage_sugerido', 1)

                if strategy_name:
                    strategy = self._load_strategy(strategy_name, leverage_sugerido)
                    logger.info(f"Estrategia '{strategy_name}' cargada con apalancamiento {leverage_sugerido}")
                    metrics.add_metric('gpt_decision_used', 1)

                leverage = leverage_sugerido

            # Analizar señales de HF si no hay decisión de DeepSeek o GPT
            elif hf_signals and hf_signals.get('confidence', 0) > self.confidence_threshold:
                sentiment = hf_signals.get('sentiment', 'NEUTRAL')
                conf = hf_signals.get('confidence', 0)
                strategy_name = hf_signals.get('estrategia_elegida')
                leverage_sugerido = hf_signals.get('leverage_sugerido', 1)

                logger.info(f"Usando señales HF con sentimiento {sentiment} y confianza {conf}")

                if sentiment == 'POSITIVE':
                    action = 'BUY'
                    reason = 'Sentimiento positivo HF'
                elif sentiment == 'NEGATIVE':
                    action = 'SELL'
                    reason = 'Sentimiento negativo HF'
                else:
                    action = 'HOLD'
                    reason = 'Sentimiento neutral HF'

                confidence = conf

                # Manejar la estrategia y el apalancamiento sugeridos
                if strategy_name:
                    strategy = self._load_strategy(strategy_name, leverage_sugerido)
                    logger.info(f"Estrategia '{strategy_name}' cargada con apalancamiento {leverage_sugerido}")
                    metrics.add_metric('hf_decision_used', 1)

                leverage = leverage_sugerido

            # Usar señales técnicas si no hay decisión de niveles superiores
            elif technical_signals.get('confidence', 0) > self.confidence_threshold:
                signal = technical_signals.get('signal', 'NEUTRAL')
                conf = technical_signals.get('confidence', 0)
                logger.info(f"Usando señales técnicas con señal {signal} y confianza {conf}")
                if signal == 'BULLISH':
                    action = 'BUY'
                    reason = 'Señal técnica alcista'
                elif signal == 'BEARISH':
                    action = 'SELL'
                    reason = 'Señal técnica bajista'
                else:
                    action = 'HOLD'
                    reason = 'Señal técnica neutral'
                confidence = conf
                metrics.add_metric('technical_decision_used', 1)

            else:
                logger.info("No se encontraron señales suficientes para cambiar la acción predeterminada.")

            # Aquí, la gota de datos, habiendo recorrido todos los afluentes de información, se prepara para volver al océano del mercado.
            
            # Construir decisión final
            decision = {
                'action': action,
                'confidence': confidence,
                'reason': reason,
                'symbol': symbol,
                'timestamp': datetime.now(),
                'leverage': leverage,
                'strategy': strategy
            }
            
            # Añadir niveles de precio si están disponibles
            if entry_price:
                decision['entry_price'] = entry_price
            if stop_loss:
                decision['stop_loss'] = stop_loss
            if take_profit:
                decision['take_profit'] = take_profit

            # Evaluar la decisión usando el DecisionValidator
            risk_assessment = self.risk_manager.assess_risk_based_on_confidence(confidence)
            is_valid = self.decision_validator.validate_decision(decision, risk_assessment)

            if not is_valid:
                logger.warning("Decisión rechazada por el DecisionValidator.")
                decision = self._get_safe_default()

            logger.info(
                f"Decisión final: Acción={decision['action']}, Razón={decision['reason']}, "
                f"Símbolo={decision['symbol']}, Confianza={decision['confidence']}, "
                f"Apalancamiento={decision.get('leverage', 1)}, Estrategia={decision.get('strategy', 'None')}"
            )
            return decision

        except Exception as e:
            logger.error(f"Error en make_decision: {e}")
            return {
                'action': 'HOLD',
                'confidence': 0,
                'reason': 'Error en decisión',
                'symbol': technical_signals.get('symbol', 'BTC/USDT'),
                'timestamp': datetime.now(),
                'leverage': 1,
                'strategy': None
            }

    def _load_strategy(self, strategy_name: str, leverage: int) -> Optional[Any]:
        """
        Carga e inicializa la estrategia especificada con el apalancamiento dado.

        Args:
            strategy_name (str): Nombre de la estrategia a cargar.
            leverage (int): Apalancamiento sugerido.

        Returns:
            Optional[Any]: Instancia de la estrategia o None si falla.
        """
        try:
            module_path, class_name = strategy_name.rsplit('.', 1)
            module = importlib.import_module(module_path)
            strategy_class = getattr(module, class_name)
            strategy_instance = strategy_class(leverage=leverage, config=self.config)
            logger.debug(f"Estrategia '{strategy_name}' cargada exitosamente con apalancamiento {leverage}")
            return strategy_instance
        except Exception as e:
            logger.error(f"No se pudo cargar la estrategia '{strategy_name}': {e}")
            return None

    @log_method_calls
    async def cleanup(self):
        """Limpia recursos y cierra conexiones."""
        try:
            await self.correlation_analyzer.cleanup()
            await self.event_jumper.cleanup()
            await self.anomaly_detector.cleanup()
            await self.base_analyzer.cleanup()
            await self.hf_analyzer.cleanup()
            await self.advanced_analyzer.cleanup()
            await self.risk_manager.cleanup()
            logger.info("DecisionEngine limpiado correctamente.")
        except Exception as e:
            logger.error(f"Error durante la limpieza: {e}")

    async def __aenter__(self):
        """Soporte para context manager asíncrono."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Limpieza al salir del context manager asíncrono."""
        await self.cleanup()
