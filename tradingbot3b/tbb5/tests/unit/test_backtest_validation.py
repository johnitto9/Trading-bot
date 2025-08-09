"""
Pruebas unitarias para la validación de parámetros de backtest.
"""

import pytest
from datetime import datetime
from typing import Dict, Any

from core.backtest.engine import BacktestEngine
from utils.error_handling import BacktestError

class TestBacktestValidation:
    """Pruebas para la validación de parámetros de backtest."""

    @pytest.fixture
    def valid_config(self):
        """Proporciona una configuración válida base."""
        return {
            'backtest': {
                'initial_balance': 10000,
                'commission': 0.001,
                'slippage': 0.0005,
                'max_positions': 3
            }
        }

    def test_validate_symbol(self, valid_config):
        """Prueba la validación de símbolos."""
        engine = BacktestEngine(valid_config)
        
        valid_symbols = ['BTC/USDT', 'ETH/USDT', 'XRP/USDT']
        invalid_symbols = ['BTC', 'ETH/', '/USDT', '', None]
        
        for symbol in valid_symbols:
            assert engine._validate_symbol(symbol) is True
            
        for symbol in invalid_symbols:
            assert engine._validate_symbol(symbol) is False

    def test_validate_timeframe(self, valid_config):
        """Prueba la validación de timeframes."""
        engine = BacktestEngine(valid_config)
        
        valid_timeframes = ['1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '1d']
        invalid_timeframes = ['2m', '7m', '25h', 'invalid']
        
        for timeframe in valid_timeframes:
            assert engine._validate_timeframe(timeframe) is True
            
        for timeframe in invalid_timeframes:
            assert engine._validate_timeframe(timeframe) is False

    def test_validate_dates(self, valid_config):
        """Prueba la validación de fechas."""
        engine = BacktestEngine(valid_config)
        
        valid_dates = [
            ('2024-01-01', '2024-01-31'),
            ('2024-01-01 00:00:00', '2024-01-31 23:59:59')
        ]
        
        invalid_dates = [
            ('2024-01-31', '2024-01-01'),  # Inicio después del fin
            ('2024-13-01', '2024-01-31'),  # Fecha inválida
            ('2024-01-01', '2024-02-30'),  # Fecha inválida
            ('invalid', '2024-01-31'),     # Formato inválido
        ]
        
        for start_date, end_date in valid_dates:
            assert engine._validate_dates(start_date, end_date) is True
            
        for start_date, end_date in invalid_dates:
            with pytest.raises((ValueError, BacktestError)):
                engine._validate_dates(start_date, end_date)

    def test_validate_parameters(self, valid_config):
        """Prueba la validación de parámetros de trading."""
        engine = BacktestEngine(valid_config)
        
        valid_params = [
            {'initial_balance': 1000},
            {'initial_balance': 1000000},
            {'commission': 0.0001},
            {'commission': 0.01},
            {'slippage': 0.0001},
            {'slippage': 0.01},
            {'max_positions': 1},
            {'max_positions': 10}
        ]
        
        invalid_params = [
            {'initial_balance': -1000},
            {'initial_balance': 0},
            {'commission': -0.001},
            {'commission': 1.5},
            {'slippage': -0.0005},
            {'slippage': 1.0},
            {'max_positions': 0},
            {'max_positions': -1}
        ]
        
        for params in valid_params:
            config = valid_config.copy()
            config['backtest'].update(params)
            assert engine._validate_parameters(config['backtest']) is True
            
        for params in invalid_params:
            config = valid_config.copy()
            config['backtest'].update(params)
            assert engine._validate_parameters(config['backtest']) is False

    def test_validate_combined_parameters(self, valid_config):
        """Prueba la validación de combinaciones de parámetros."""
        engine = BacktestEngine(valid_config)
        
        invalid_combinations = [
            {
                'initial_balance': 1000,
                'max_positions': 10,  # Demasiadas posiciones para el balance
                'commission': 0.01
            },
            {
                'initial_balance': 100000,
                'commission': 0.01,
                'slippage': 0.01  # Combinación de commission y slippage muy alta
            }
        ]
        
        for params in invalid_combinations:
            config = valid_config.copy()
            config['backtest'].update(params)
            assert engine._validate_parameters(config['backtest']) is False

    def test_validate_timeframe_date_combination(self, valid_config):
        """Prueba la validación de combinaciones de timeframe y fechas."""
        engine = BacktestEngine(valid_config)
        
        valid_combinations = [
            ('1m', '2024-01-01', '2024-01-02'),  # 1 día de datos por minuto
            ('1h', '2024-01-01', '2024-01-31'),  # 1 mes de datos por hora
            ('1d', '2024-01-01', '2024-12-31')   # 1 año de datos diarios
        ]
        
        invalid_combinations = [
            ('1m', '2024-01-01', '2024-12-31'),  # Demasiados datos por minuto
            ('1s', '2024-01-01', '2024-01-02'),  # Timeframe no soportado
        ]
        
        for timeframe, start_date, end_date in valid_combinations:
            assert engine._validate_backtest_period(timeframe, start_date, end_date) is True
            
        for timeframe, start_date, end_date in invalid_combinations:
            assert engine._validate_backtest_period(timeframe, start_date, end_date) is False

    def test_validate_gui_inputs(self, valid_config):
        """Prueba la validación de entradas desde la GUI."""
        engine = BacktestEngine(valid_config)
        
        valid_gui_inputs = [
            {
                'symbol': 'BTC/USDT',
                'timeframe': '1h',
                'start_date': '2024-01-01',
                'end_date': '2024-01-31',
                'initial_balance': '10000',
                'commission': '0.001',
                'slippage': '0.0005'
            }
        ]
        
        invalid_gui_inputs = [
            {
                'symbol': 'BTC/USDT',
                'timeframe': '1h',
                'start_date': 'invalid',
                'end_date': '2024-01-31',
                'initial_balance': 'invalid',
                'commission': '0.001',
                'slippage': '0.0005'
            },
            {
                'symbol': 'BTC/USDT',
                'timeframe': '1h',
                'start_date': '2024-01-01',
                'end_date': '2024-01-31',
                'initial_balance': '-1000',
                'commission': '0.001',
                'slippage': '0.0005'
            }
        ]
        
        for inputs in valid_gui_inputs:
            assert engine._validate_gui_inputs(inputs) is True
            
        for inputs in invalid_gui_inputs:
            assert engine._validate_gui_inputs(inputs) is False

    def test_validate_risk_parameters(self, valid_config):
        """Prueba la validación de parámetros de riesgo."""
        engine = BacktestEngine(valid_config)
        
        valid_risk_params = [
            {'max_drawdown': 0.2, 'position_size_limit': 0.1},
            {'max_drawdown': 0.3, 'position_size_limit': 0.05}
        ]
        
        invalid_risk_params = [
            {'max_drawdown': -0.1, 'position_size_limit': 0.1},
            {'max_drawdown': 0.2, 'position_size_limit': 1.5}
        ]
        
        for params in valid_risk_params:
            config = valid_config.copy()
            config['backtest']['risk'] = params
            assert engine._validate_risk_parameters(config['backtest']) is True
            
        for params in invalid_risk_params:
            config = valid_config.copy()
            config['backtest']['risk'] = params
            assert engine._validate_risk_parameters(config['backtest']) is False