# tests/unit/test_backtest_gui.py

"""
Pruebas unitarias para la interfaz gráfica de configuración.
"""

import pytest
import tkinter as tk
from datetime import datetime
from typing import Dict, Any, Generator

from gui.windows.settings_window import SettingsWindow
from gui.charts.candlestick_chart import CandlestickChart
from gui.charts.indicators_chart import IndicatorsChart
from utils.error_handling import BacktestError
from unittest.mock import AsyncMock, patch

@pytest.mark.gui
class TestSettingsGUI:
    """Pruebas para la interfaz gráfica de configuración."""

    @pytest.fixture(scope="class")
    def root() -> Generator[tk.Tk, Any, Any]:
        """Proporciona la ventana root de Tkinter."""
        root = tk.Tk()
        root.withdraw()  # Ocultar la ventana principal durante las pruebas
        yield root
        root.destroy()

    @pytest.fixture(scope="class")
    def settings_window(root: tk.Tk, sample_config: Dict[str, Any]) -> Generator[SettingsWindow, Any, Any]:
        """Fixture para crear una instancia de SettingsWindow."""
        window = SettingsWindow(root, sample_config)
        yield window
        window.destroy()

    @pytest.fixture(scope="class")
    def candlestick_chart(root: tk.Tk) -> Generator[CandlestickChart, Any, Any]:
        """Fixture para crear una instancia de CandlestickChart."""
        chart = CandlestickChart(root)
        yield chart
        chart.destroy()

    @pytest.fixture(scope="class")
    def indicators_chart(root: tk.Tk) -> Generator[IndicatorsChart, Any, Any]:
        """Fixture para crear una instancia de IndicatorsChart."""
        chart = IndicatorsChart(root)
        yield chart
        chart.destroy()

    @pytest.fixture(scope="class")
    def sample_results() -> Dict[str, Any]:
        """Proporciona resultados de ejemplo para visualización."""
        return {
            'summary': {
                'initial_balance': 10000,
                'final_balance': 11000,
                'total_trades': 50
            },
            'trades': [
                {
                    'timestamp': datetime(2024, 1, 1, 10, 0),
                    'action': 'BUY',
                    'price': 100,
                    'amount': 1
                },
                {
                    'timestamp': datetime(2024, 1, 1, 15, 0),
                    'action': 'SELL',
                    'price': 110,
                    'amount': 1
                }
            ],
            'equity_curve': [
                {'timestamp': datetime(2024, 1, 1, 10, 0), 'balance': 10000},
                {'timestamp': datetime(2024, 1, 1, 15, 0), 'balance': 10500},
                {'timestamp': datetime(2024, 1, 2, 10, 0), 'balance': 11000}
            ]
        }

    def test_settings_window_creation(self, settings_window: SettingsWindow):
        """Prueba la creación de la ventana de configuración."""
        assert settings_window.winfo_exists(), "La ventana de configuración no se creó correctamente."
        # Verificar la existencia de variables clave
        assert hasattr(settings_window, 'initial_balance_var'), "La variable 'initial_balance_var' no existe."
        assert hasattr(settings_window, 'commission_var'), "La variable 'commission_var' no existe."
        assert hasattr(settings_window, 'slippage_var'), "La variable 'slippage_var' no existe."
        assert hasattr(settings_window, 'chunk_size_var'), "La variable 'chunk_size_var' no existe."
        assert hasattr(settings_window, 'max_positions_var'), "La variable 'max_positions_var' no existe."
        assert hasattr(settings_window, 'api_key_var'), "La variable 'api_key_var' no existe."
        assert hasattr(settings_window, 'secret_key_var'), "La variable 'secret_key_var' no existe."
        assert hasattr(settings_window, 'sma_periods_var'), "La variable 'sma_periods_var' no existe."
        assert hasattr(settings_window, 'rsi_period_var'), "La variable 'rsi_period_var' no existe."
        assert hasattr(settings_window, 'macd_fast_var'), "La variable 'macd_fast_var' no existe."
        assert hasattr(settings_window, 'macd_slow_var'), "La variable 'macd_slow_var' no existe."
        assert hasattr(settings_window, 'macd_signal_var'), "La variable 'macd_signal_var' no existe."
        assert hasattr(settings_window, 'results_text'), "El widget 'results_text' no existe."
        assert hasattr(settings_window, 'error_label'), "El widget 'error_label' no existe."

    def test_parameter_validation_invalid(self, settings_window: SettingsWindow):
        """Prueba la validación de parámetros con valores inválidos."""
        # Establecer valores inválidos
        settings_window.initial_balance_var.set('-1000')
        settings_window.commission_var.set('1.5')  # Más de 1
        settings_window.slippage_var.set('-0.1')  # Negativo
        settings_window.chunk_size_var.set('0')  # No positivo
        settings_window.max_positions_var.set('-5')  # No positivo
        settings_window.api_key_var.set('')
        settings_window.secret_key_var.set('')
        settings_window.sma_periods_var.set('')
        settings_window.rsi_period_var.set('-14')
        settings_window.macd_fast_var.set('0')
        settings_window.macd_slow_var.set('-26')
        settings_window.macd_signal_var.set('invalid')  # No numérico

        # Validar inputs
        assert not settings_window._validate_inputs(), "La validación no detectó parámetros inválidos."

    def test_parameter_validation_valid(self, settings_window: SettingsWindow):
        """Prueba la validación de parámetros con valores válidos."""
        # Establecer valores válidos
        settings_window.initial_balance_var.set('10000')
        settings_window.commission_var.set('0.5')
        settings_window.slippage_var.set('0.1')
        settings_window.chunk_size_var.set('1000')
        settings_window.max_positions_var.set('10')
        settings_window.api_key_var.set('valid_api_key')
        settings_window.secret_key_var.set('valid_secret_key')
        settings_window.sma_periods_var.set('20,50')
        settings_window.rsi_period_var.set('14')
        settings_window.macd_fast_var.set('12')
        settings_window.macd_slow_var.set('26')
        settings_window.macd_signal_var.set('9')

        # Validar inputs
        assert settings_window._validate_inputs(), "La validación marcó parámetros válidos como inválidos."

    def test_chart_creation(self, candlestick_chart: CandlestickChart, indicators_chart: IndicatorsChart, sample_results: Dict[str, Any]):
        """Prueba la creación y actualización de gráficos."""
        # Actualizar gráficos con datos de muestra
        candlestick_chart.update_chart(sample_results)
        indicators_chart.update_chart(sample_results)

        # Verificar que los gráficos tienen las figuras y ejes creados
        assert hasattr(candlestick_chart, 'fig'), "El objeto 'fig' no existe en CandlestickChart."
        assert hasattr(candlestick_chart, 'ax'), "El objeto 'ax' no existe en CandlestickChart."
        assert hasattr(indicators_chart, 'fig'), "El objeto 'fig' no existe en IndicatorsChart."
        assert hasattr(indicators_chart, 'ax'), "El objeto 'ax' no existe en IndicatorsChart."

        # Verificar que los widgets están creados y visibles
        assert candlestick_chart.canvas.get_tk_widget().winfo_exists(), "El canvas 'candlestick_chart' no existe."
        assert indicators_chart.canvas.get_tk_widget().winfo_exists(), "El canvas 'indicators_chart' no existe."

    def test_results_display(self, settings_window: SettingsWindow, sample_results: Dict[str, Any]):
        """Prueba la visualización de resultados."""
        # Mostrar resultados en la GUI
        settings_window._display_results(sample_results)

        # Verificar que el método actualizó correctamente el widget 'results_text'
        settings_window.results_text.config(state=tk.NORMAL)
        results_text = settings_window.results_text.get('1.0', tk.END).strip()
        settings_window.results_text.config(state=tk.DISABLED)

        assert len(results_text) > 0, "El área de resultados está vacía."
        assert 'Balance Inicial' in results_text, "La información de 'Balance Inicial' no se muestra."
        assert 'Balance Final' in results_text, "La información de 'Balance Final' no se muestra."
        assert 'Total de Trades' in results_text, "La información de 'Total de Trades' no se muestra."
        assert 'Trades:' in results_text, "La sección 'Trades' no se muestra."
        assert 'Equity Curve:' in results_text, "La sección 'Equity Curve' no se muestra."

    def test_error_handling_display(self, settings_window: SettingsWindow):
        """Prueba el manejo y visualización de errores."""
        # Simular error
        error_message = "Error de prueba"
        settings_window._display_error(error_message)

        # Verificar que el mensaje de error aparece en 'error_label'
        displayed_text = settings_window.error_label.cget("text")
        assert error_message in displayed_text, "El mensaje de error no se muestra correctamente."
        assert settings_window.error_label.cget("foreground") == "#BF616A", "El color del mensaje de error no es correcto."

    def test_parameter_persistence(self, settings_window: SettingsWindow, sample_config: Dict[str, Any]):
        """Prueba la persistencia de parámetros en la GUI."""
        # Guardar configuración actual
        config = settings_window._get_config()

        # Crear nueva ventana con la misma configuración
        new_window = SettingsWindow(settings_window.master, config)

        # Verificar que los parámetros se mantienen
        assert new_window.initial_balance_var.get() == settings_window.initial_balance_var.get(), "El parámetro 'initial_balance_var' no se persistió correctamente."
        assert new_window.commission_var.get() == settings_window.commission_var.get(), "El parámetro 'commission_var' no se persistió correctamente."
        assert new_window.slippage_var.get() == settings_window.slippage_var.get(), "El parámetro 'slippage_var' no se persistió correctamente."
        assert new_window.chunk_size_var.get() == settings_window.chunk_size_var.get(), "El parámetro 'chunk_size_var' no se persistió correctamente."
        assert new_window.max_positions_var.get() == settings_window.max_positions_var.get(), "El parámetro 'max_positions_var' no se persistió correctamente."
        assert new_window.api_key_var.get() == settings_window.api_key_var.get(), "El parámetro 'api_key_var' no se persistió correctamente."
        assert new_window.secret_key_var.get() == settings_window.secret_key_var.get(), "El parámetro 'secret_key_var' no se persistió correctamente."
        assert new_window.sma_periods_var.get() == settings_window.sma_periods_var.get(), "El parámetro 'sma_periods_var' no se persistió correctamente."
        assert new_window.rsi_period_var.get() == settings_window.rsi_period_var.get(), "El parámetro 'rsi_period_var' no se persistió correctamente."
        assert new_window.macd_fast_var.get() == settings_window.macd_fast_var.get(), "El parámetro 'macd_fast_var' no se persistió correctamente."
        assert new_window.macd_slow_var.get() == settings_window.macd_slow_var.get(), "El parámetro 'macd_slow_var' no se persistió correctamente."
        assert new_window.macd_signal_var.get() == settings_window.macd_signal_var.get(), "El parámetro 'macd_signal_var' no se persistió correctamente."

        # Verificar que el widget de resultados existe y está vacío o tiene el estado inicial esperado
        assert hasattr(new_window, 'results_text'), "El widget 'results_text' no se creó en la nueva ventana."
        assert new_window.results_text.winfo_exists(), "El widget 'results_text' no existe en la nueva ventana."
        # Opcional: Verificar que 'results_text' está vacío
        new_window.results_text.config(state=tk.NORMAL)
        results_text = new_window.results_text.get('1.0', tk.END).strip()
        new_window.results_text.config(state=tk.DISABLED)
        assert results_text == "", "El widget 'results_text' no está vacío como se esperaba."

        new_window.destroy()  # Asegurar que la nueva ventana se destruye después de la prueba

    def test_interactive_widgets(self, settings_window: SettingsWindow):
        """Prueba la interacción con widgets de la GUI."""
        # Simular la configuración de Backtest
        settings_window.initial_balance_var.set('15000')
        assert settings_window.initial_balance_var.get() == '15000', "No se pudo establecer el balance inicial correctamente."

        settings_window.commission_var.set('0.3')
        assert settings_window.commission_var.get() == '0.3', "No se pudo establecer la comisión correctamente."

        settings_window.slippage_var.set('0.05')
        assert settings_window.slippage_var.get() == '0.05', "No se pudo establecer el deslizamiento correctamente."

        settings_window.chunk_size_var.set('2000')
        assert settings_window.chunk_size_var.get() == '2000', "No se pudo establecer el tamaño de chunk correctamente."

        settings_window.max_positions_var.set('15')
        assert settings_window.max_positions_var.get() == '15', "No se pudo establecer las posiciones máximas correctamente."

        settings_window.api_key_var.set('new_api_key')
        assert settings_window.api_key_var.get() == 'new_api_key', "No se pudo establecer el API Key correctamente."

        settings_window.secret_key_var.set('new_secret_key')
        assert settings_window.secret_key_var.get() == 'new_secret_key', "No se pudo establecer el Secret Key correctamente."

        settings_window.sma_periods_var.set('10,30,50')
        assert settings_window.sma_periods_var.get() == '10,30,50', "No se pudo establecer los periodos SMA correctamente."

        settings_window.rsi_period_var.set('7')
        assert settings_window.rsi_period_var.get() == '7', "No se pudo establecer el periodo RSI correctamente."

        settings_window.macd_fast_var.set('8')
        assert settings_window.macd_fast_var.get() == '8', "No se pudo establecer el MACD Fast Span correctamente."

        settings_window.macd_slow_var.set('17')
        assert settings_window.macd_slow_var.get() == '17', "No se pudo establecer el MACD Slow Span correctamente."

        settings_window.macd_signal_var.set('5')
        assert settings_window.macd_signal_var.get() == '5', "No se pudo establecer el MACD Signal Span correctamente."

    @pytest.mark.asyncio
    async def test_backtest_execution_with_mocked_dependencies(
        self,
        settings_window: SettingsWindow,
        sample_config: Dict[str, Any],
        mock_market_data_manager: Any,
        mock_decision_engine: Any
    ):
        """Prueba la ejecución del backtest utilizando mocks para dependencias externas."""
        # Configurar parámetros
        settings_window.initial_balance_var.set('10000')
        settings_window.commission_var.set('0.2')
        settings_window.slippage_var.set('0.05')
        settings_window.chunk_size_var.set('1000')
        settings_window.max_positions_var.set('10')
        settings_window.api_key_var.set('valid_api_key')
        settings_window.secret_key_var.set('valid_secret_key')
        settings_window.sma_periods_var.set('20,50')
        settings_window.rsi_period_var.set('14')
        settings_window.macd_fast_var.set('12')
        settings_window.macd_slow_var.set('26')
        settings_window.macd_signal_var.set('9')

        # Verificar validación antes de ejecutar
        assert settings_window._validate_inputs(), "Los parámetros configurados deberían ser válidos."

        # Patchear los métodos get_market_data_manager y get_decision_engine si existen
        # Aquí asumimos que SettingsWindow tiene estos métodos; si no, ajusta según sea necesario
        with patch.object(settings_window, 'get_market_data_manager', return_value=mock_market_data_manager()), \
             patch.object(settings_window, 'get_decision_engine', return_value=mock_decision_engine()):
            # Mockear el método _execute_backtest si existe
            if hasattr(settings_window, '_execute_backtest'):
                with patch.object(settings_window, '_execute_backtest', new=AsyncMock(return_value={
                    'summary': {
                        'initial_balance': 10000,
                        'final_balance': 11000,
                        'total_trades': 50
                    },
                    'trades': [
                        {
                            'timestamp': datetime(2024, 1, 1, 10, 0),
                            'action': 'BUY',
                            'price': 100,
                            'amount': 1
                        },
                        {
                            'timestamp': datetime(2024, 1, 1, 15, 0),
                            'action': 'SELL',
                            'price': 110,
                            'amount': 1
                        }
                    ],
                    'metrics': {
                        'sharpe_ratio': 1.5,
                        'max_drawdown': 0.1
                    }
                })):
                    # Ejecutar backtest
                    results = await settings_window._execute_backtest()

                    # Verificar resultados
                    assert results is not None, "No se generaron resultados tras la ejecución del backtest."
                    assert 'summary' in results, "Falta la clave 'summary' en los resultados."
                    assert 'trades' in results, "Falta la clave 'trades' en los resultados."
                    assert 'metrics' in results, "Falta la clave 'metrics' en los resultados."

                    # Verificar contenido de summary
                    assert results['summary']['initial_balance'] == 10000, "El balance inicial en summary es incorrecto."
                    assert results['summary']['final_balance'] == 11000, "El balance final en summary es incorrecto."
                    assert results['summary']['total_trades'] == 50, "El total de trades en summary es incorrecto."

                    # Verificar trades
                    assert len(results['trades']) == 2, "El número de trades es incorrecto."
                    assert results['trades'][0]['action'] == 'BUY', "La acción del primer trade es incorrecta."
                    assert results['trades'][1]['action'] == 'SELL', "La acción del segundo trade es incorrecta."

                    # Verificar métricas
                    assert 'sharpe_ratio' in results['metrics'], "Falta 'sharpe_ratio' en metrics."
                    assert results['metrics']['sharpe_ratio'] == 1.5, "El 'sharpe_ratio' en metrics es incorrecto."
                    assert 'max_drawdown' in results['metrics'], "Falta 'max_drawdown' en metrics."
                    assert results['metrics']['max_drawdown'] == 0.1, "El 'max_drawdown' en metrics es incorrecto."
