# validators/decision_validator.py

import logging
from typing import Dict, Any
from utils.logger import setup_module_logger
from utils.logger.metric_logger import MetricLogger

logger = setup_module_logger('decision_validator')
metrics = MetricLogger('decision_validator')


class DecisionValidator:
    """
    Valida las decisiones de trading antes de su ejecución.
    Puede incluir verificaciones de riesgo, cumplimiento de reglas, y otros criterios personalizados.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa el validador de decisiones con la configuración proporcionada.

        Args:
            config (Dict[str, Any]): Configuración específica del validador.
        """
        self.config = config
        self.max_risk_level = self.config.get('max_risk_level', 'HIGH')  # Por ejemplo: LOW, MEDIUM, HIGH, CRITICAL
        self.allowed_actions = self.config.get('allowed_actions', ['BUY', 'SELL', 'HOLD'])
        self.additional_rules = self.config.get('additional_rules', {})
        logger.info(f"DecisionValidator inicializado con max_risk_level={self.max_risk_level} y allowed_actions={self.allowed_actions}")

    def validate_decision(self, decision: Dict[str, Any], risk_assessment: Dict[str, Any]) -> bool:
        """
        Valida la decisión de trading basada en la evaluación de riesgo y otras reglas.

        Args:
            decision (Dict[str, Any]): Decisión de trading generada.
            risk_assessment (Dict[str, Any]): Evaluación de riesgo asociada.

        Returns:
            bool: True si la decisión es válida, False de lo contrario.
        """
        try:
            # Validar nivel de riesgo
            if not self._validate_risk_level(risk_assessment):
                return False

            # Validar acción permitida
            if not self._validate_action(decision):
                return False

            # Validar reglas adicionales
            if not self._validate_additional_rules(decision, risk_assessment):
                return False

            logger.debug(f"Decisión validada exitosamente: {decision}")
            metrics.increment('decision_validated')
            return True

        except Exception as e:
            logger.error(f"Error validando decisión: {e}")
            metrics.increment('decision_validation_error')
            return False

    def _validate_risk_level(self, risk_assessment: Dict[str, Any]) -> bool:
        """
        Valida que el nivel de riesgo de la decisión no exceda el máximo permitido.

        Args:
            risk_assessment (Dict[str, Any]): Evaluación de riesgo asociada.

        Returns:
            bool: True si el riesgo es aceptable, False de lo contrario.
        """
        risk_levels = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
        decision_risk_level = risk_assessment.get('level', 'HIGH').upper()
        max_risk_level = self.max_risk_level.upper()

        try:
            decision_risk_index = risk_levels.index(decision_risk_level)
        except ValueError:
            logger.warning(f"Nivel de riesgo desconocido en evaluación: {decision_risk_level}. Considerándolo como 'CRITICAL'.")
            decision_risk_index = risk_levels.index('CRITICAL')

        try:
            max_risk_index = risk_levels.index(max_risk_level)
        except ValueError:
            logger.warning(f"Nivel de riesgo máximo desconocido en configuración: {max_risk_level}. Usando 'CRITICAL'.")
            max_risk_index = risk_levels.index('CRITICAL')

        if decision_risk_index > max_risk_index:
            logger.warning(f"Decisión rechazada debido al nivel de riesgo: {decision_risk_level} (Máximo permitido: {max_risk_level})")
            metrics.increment('decision_rejected_risk_level')
            return False

        logger.debug(f"Nivel de riesgo {decision_risk_level} dentro del máximo permitido {max_risk_level}.")
        return True

    def _validate_action(self, decision: Dict[str, Any]) -> bool:
        """
        Valida que la acción de la decisión sea una de las permitidas.

        Args:
            decision (Dict[str, Any]): Decisión de trading generada.

        Returns:
            bool: True si la acción es permitida, False de lo contrario.
        """
        action = decision.get('action', 'HOLD').upper()
        if action not in self.allowed_actions:
            logger.warning(f"Decisión rechazada debido a acción inválida: {action}. Acciones permitidas: {self.allowed_actions}")
            metrics.increment('decision_rejected_invalid_action')
            return False

        logger.debug(f"Acción {action} es válida.")
        return True

    def _validate_additional_rules(self, decision: Dict[str, Any], risk_assessment: Dict[str, Any]) -> bool:
        """
        Valida las reglas adicionales especificadas en la configuración.

        Args:
            decision (Dict[str, Any]): Decisión de trading generada.
            risk_assessment (Dict[str, Any]): Evaluación de riesgo asociada.

        Returns:
            bool: True si todas las reglas adicionales son satisfechas, False de lo contrario.
        """
        for rule_name, rule_func in self.additional_rules.items():
            try:
                result = rule_func(decision, risk_assessment)
                if not result:
                    logger.warning(f"Decisión rechazada por la regla adicional: {rule_name}")
                    metrics.increment(f'decision_rejected_rule_{rule_name}')
                    return False
                logger.debug(f"Regla adicional '{rule_name}' pasada exitosamente.")
            except Exception as e:
                logger.error(f"Error ejecutando regla adicional '{rule_name}': {e}")
                metrics.increment(f'decision_validation_rule_error_{rule_name}')
                return False

        return True

    def add_rule(self, rule_name: str, rule_func):
        """
        Agrega una regla adicional de validación.

        Args:
            rule_name (str): Nombre de la regla.
            rule_func (callable): Función que implementa la regla. Debe aceptar (decision, risk_assessment) y retornar bool.
        """
        self.additional_rules[rule_name] = rule_func
        logger.info(f"Regla adicional '{rule_name}' agregada al DecisionValidator.")
