/**
 * Trading Platform - Frontend Application
 * JavaScript para integración con backend FastAPI
 * Análisis Cuantitativo y Backtesting
 */

// Configuración de la API
const API_BASE = 'http://localhost:8000/api';  // Puerto del backend FastAPI
const UPDATE_INTERVAL = 30000; // 30 segundos

// Variables globales
let charts = {
    fearGreed: null,
    mainChart: null,
    backtestChart: null
};
let intervals = {};
let state = {
    paperTradingActive: false,
    currentBacktest: null,
    whaleAlerts: [],
    marketIntelligence: null
};

/**
 * Inicialización de la aplicación
 */
document.addEventListener('DOMContentLoaded', function() {
    console.log('🚀 Trading Platform Frontend Iniciando...');
    
    // Inicializar componentes
    initializeTabs();
    initializeCharts();
    initializeEventListeners();
    initializeDateInputs();
    
    // Cargar datos iniciales
    loadInitialData();
    
    // Configurar actualizaciones periódicas
    setupPeriodicUpdates();
    
    console.log('✅ Frontend inicializado correctamente');
});

/**
 * NAVEGACIÓN Y TABS
 */
function initializeTabs() {
    // Configurar event listeners para los tabs
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabButtons.forEach(button => {
        button.addEventListener('click', () => {
            const tabName = button.getAttribute('data-tab');
            
            // Actualizar botones activos
            tabButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');
            
            // Actualizar contenido activo
            tabContents.forEach(content => {
                content.classList.remove('active');
                if (content.id === `${tabName}-tab`) {
                    content.classList.add('active');
                }
            });
            
            // Disparar eventos específicos de tab
            onTabChange(tabName);
        });
    });
}

function onTabChange(tabName) {
    if (tabName === 'monitor') {
        // Actualizar datos del monitor
        updateMarketIntelligence();
        updateNews();
        updateMainChart();
    } else if (tabName === 'backtesting') {
        // Cargar datos de backtesting si es necesario
        refreshBacktestData();
    }
}

/**
 * INICIALIZACIÓN DE GRÁFICOS
 */
function initializeCharts() {
    // Fear & Greed Gauge
    initializeFearGreedGauge();
    
    // Gráfico principal (Chart.js)
    initializeMainChart();
    
    // Gráfico de backtest
    initializeBacktestChart();
}

function initializeFearGreedGauge() {
    const canvas = document.getElementById('fear-greed-gauge');
    if (canvas) {
        const ctx = canvas.getContext('2d');
        
        charts.fearGreed = new Chart(ctx, {
            type: 'doughnut',
            data: {
                datasets: [{
                    data: [50, 50], // Valores iniciales
                    backgroundColor: ['#00d4ff', '#374151'],
                    borderWidth: 0,
                    cutout: '75%'
                }]
            },
            options: {
                responsive: false,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: false }
                }
            }
        });
    }
}

function initializeMainChart() {
    const canvas = document.getElementById('main-chart');
    if (canvas) {
        const ctx = canvas.getContext('2d');
        
        charts.mainChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Precio',
                    data: [],
                    borderColor: '#00d4ff',
                    backgroundColor: 'rgba(0, 212, 255, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    intersect: false,
                    mode: 'index'
                },
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        grid: { color: '#374151' },
                        ticks: { color: '#b8bcc8' }
                    },
                    y: {
                        grid: { color: '#374151' },
                        ticks: { color: '#b8bcc8' }
                    }
                }
            }
        });
    }
}

function initializeBacktestChart() {
    const canvas = document.getElementById('equity-chart');
    if (canvas) {
        const ctx = canvas.getContext('2d');
        
        charts.backtestChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Capital',
                    data: [],
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16, 185, 129, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        grid: { color: '#374151' },
                        ticks: { color: '#b8bcc8' }
                    },
                    y: {
                        grid: { color: '#374151' },
                        ticks: { 
                            color: '#b8bcc8',
                            callback: function(value) {
                                return '$' + value.toLocaleString();
                            }
                        }
                    }
                }
            }
        });
    }
}

/**
 * EVENT LISTENERS
 */
function initializeEventListeners() {
    // Controles de Paper Trading
    setupPaperTradingControls();
    
    // Formulario de Backtest
    setupBacktestForm();
    
    // Controles de gráficos
    setupChartControls();
    
    // Controles de riesgo
    setupRiskControls();
    
    // Controles de noticias
    setupNewsControls();
}

function setupPaperTradingControls() {
    const startBtn = document.getElementById('start-paper-trading');
    const stopBtn = document.getElementById('stop-paper-trading');
    
    if (startBtn) {
        startBtn.addEventListener('click', async () => {
            await startPaperTrading();
        });
    }
    
    if (stopBtn) {
        stopBtn.addEventListener('click', async () => {
            await stopPaperTrading();
        });
    }
}

function setupBacktestForm() {
    const form = document.getElementById('backtest-form');
    
    if (form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            await runBacktest();
        });
    }
}

function setupChartControls() {
    const refreshBtn = document.getElementById('chart-refresh');
    const symbolSelect = document.getElementById('chart-symbol');
    
    if (refreshBtn) {
        refreshBtn.addEventListener('click', () => {
            updateMainChart();
        });
    }
    
    if (symbolSelect) {
        symbolSelect.addEventListener('change', () => {
            updateMainChart();
        });
    }
}

function setupRiskControls() {
    const riskSlider = document.getElementById('risk-per-trade');
    const riskDisplay = document.getElementById('risk-display');
    
    if (riskSlider && riskDisplay) {
        riskSlider.addEventListener('input', (e) => {
            riskDisplay.textContent = `${e.target.value}%`;
        });
    }
}

function setupNewsControls() {
    const refreshBtn = document.getElementById('refresh-news');
    
    if (refreshBtn) {
        refreshBtn.addEventListener('click', () => {
            updateNews();
        });
    }
}

/**
 * INICIALIZACIÓN DE FECHAS
 */
function initializeDateInputs() {
    const today = new Date();
    const lastMonth = new Date(today);
    lastMonth.setMonth(lastMonth.getMonth() - 1);
    
    const startInput = document.getElementById('bt-start-date');
    const endInput = document.getElementById('bt-end-date');
    
    if (startInput) {
        startInput.value = formatDateForInput(lastMonth);
    }
    
    if (endInput) {
        endInput.value = formatDateForInput(today);
    }
}

function formatDateForInput(date) {
    return date.toISOString().split('T')[0];
}

/**
 * CARGA DE DATOS INICIALES
 */
async function loadInitialData() {
    showSystemStatus('Cargando datos iniciales...');
    
    try {
        // Verificar conexión con backend
        await checkBackendConnection();
        
        // Cargar inteligencia de mercado
        await updateMarketIntelligence();
        
        // Cargar noticias
        await updateNews();
        
        // Cargar datos de gráfico principal
        await updateMainChart();
        
        // Actualizar estado del sistema
        updateSystemStatus('online');
        
    } catch (error) {
        console.error('❌ Error cargando datos iniciales:', error);
        updateSystemStatus('offline');
        showErrorMessage('Error conectando con el backend. Usando datos de demostración.');
        
        // Cargar datos de demostración
        loadMockData();
    }
}

async function checkBackendConnection() {
    const response = await fetch(`${API_BASE}/../health`);
    if (!response.ok) {
        throw new Error(`Backend not available: ${response.status}`);
    }
    return response.json();
}

function loadMockData() {
    // Datos mock para demostración sin backend
    const mockIntelligence = {
        fear_greed_index: { value: 45, classification: "Fear" },
        whale_alerts: [
            { symbol: "BTC", activity: "Large Transfer", amount_usd: 5000000, timestamp: new Date().toISOString() },
            { symbol: "ETH", activity: "Exchange Inflow", amount_usd: 2000000, timestamp: new Date().toISOString() }
        ],
        market_analysis: {
            risk_assessment: "MEDIO",
            recommendation: "HOLD",
            confidence: 75
        }
    };
    
    displayMarketIntelligence(mockIntelligence);
    generateMockChartData();
}

/**
 * INTELIGENCIA DE MERCADO
 */
async function updateMarketIntelligence() {
    try {
        showIntelligenceLoading(true);
        
        const response = await fetch(`${API_BASE}/market-intelligence`);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const data = await response.json();
        state.marketIntelligence = data;
        
        displayMarketIntelligence(data);
        
    } catch (error) {
        console.error('❌ Error actualizando inteligencia de mercado:', error);
        showIntelligenceError();
    } finally {
        showIntelligenceLoading(false);
    }
}

function displayMarketIntelligence(data) {
    // Actualizar Fear & Greed
    updateFearGreedDisplay(data.fear_greed_index);
    
    // Actualizar alertas de ballenas
    updateWhaleAlerts(data.whale_alerts);
    
    // Actualizar evaluación de riesgo
    updateRiskAssessment(data.market_analysis);
}

function updateFearGreedDisplay(fearGreedData) {
    const valueEl = document.getElementById('fear-greed-value');
    const labelEl = document.getElementById('fear-greed-label');
    
    if (valueEl && labelEl) {
        valueEl.textContent = fearGreedData.value;
        
        // Usar el campo correcto para la clasificación (puede ser 'classification' o 'value_classification')
        const classification = fearGreedData.classification || fearGreedData.value_classification || 'Unknown';
        labelEl.textContent = classification;
        
        // Actualizar tooltip con información adicional si está disponible
        if (fearGreedData.data_source && fearGreedData.status) {
            const statusInfo = fearGreedData.status === 'live' ? 'Real-time' : 
                              fearGreedData.status === 'mock' ? 'Demo Data' : 
                              fearGreedData.status === 'fallback' ? 'Cached Data' : fearGreedData.status;
            valueEl.title = `Source: ${fearGreedData.data_source} | Status: ${statusInfo}`;
            
            if (fearGreedData.formatted_date) {
                labelEl.title = `Updated: ${fearGreedData.formatted_date}`;
            }
        }
        
        // Log información adicional para debugging
        if (fearGreedData.status === 'live') {
            console.log('📊 Fear & Greed Index updated with live data from alternative.me');
        } else if (fearGreedData.status === 'fallback') {
            console.log('⚠️ Using cached/fallback Fear & Greed data');
        }
        
        // Actualizar gauge
        if (charts.fearGreed) {
            const gaugeValue = fearGreedData.value;
            charts.fearGreed.data.datasets[0].data = [gaugeValue, 100 - gaugeValue];
            
            // Cambiar colores según el valor
            let color = '#00d4ff'; // Default
            if (gaugeValue <= 25) color = '#ef4444'; // Extreme Fear - Red
            else if (gaugeValue <= 45) color = '#f59e0b'; // Fear - Orange  
            else if (gaugeValue >= 75) color = '#10b981'; // Greed - Green
            
            charts.fearGreed.data.datasets[0].backgroundColor[0] = color;
            charts.fearGreed.update();
        }
    }
}

function updateWhaleAlerts(alerts) {
    const container = document.getElementById('whale-alerts');
    
    if (container && alerts && alerts.length > 0) {
        container.innerHTML = alerts.map(alert => `
            <div class="whale-alert">
                <div>
                    <span class="symbol">${alert.symbol}</span> - ${alert.alert_type}
                </div>
                <div class="amount">$${formatNumber(alert.amount_usd)}</div>
                <div class="time">${formatTime(alert.timestamp)}</div>
            </div>
        `).join('');
        
        state.whaleAlerts = alerts;
    } else if (container) {
        container.innerHTML = '<div class="loading">No hay alertas recientes</div>';
    }
}

function updateRiskAssessment(analysis) {
    const levelEl = document.getElementById('risk-level');
    const recommendationEl = document.getElementById('risk-recommendation');
    const confidenceEl = document.getElementById('confidence-score');
    
    if (levelEl) {
        const indicator = levelEl.querySelector('.risk-indicator');
        if (indicator) {
            indicator.textContent = analysis.risk_assessment;
            indicator.className = `risk-indicator ${analysis.risk_assessment}`;
        }
    }
    
    if (recommendationEl) {
        const action = analysis.recommendation === 'BUY' ? '📈 Considerar compra' :
                      analysis.recommendation === 'SELL' ? '📉 Considerar venta' :
                      '⏸️ Mantener posición';
        recommendationEl.textContent = action;
    }
    
    if (confidenceEl) {
        confidenceEl.textContent = Math.round(analysis.confidence || 0);
    }
}

/**
 * NOTICIAS EN VIVO
 */
async function updateNews() {
    try {
        console.log('[NEWS] FORENSE: Iniciando fetch de noticias...');
        showNewsLoading(true);
        
        const response = await fetch(`${API_BASE}/news`);
        console.log(`[NEWS] FORENSE: Response status: ${response.status}`);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const data = await response.json();
        console.log('[NEWS] FORENSE: Data received:', data);
        console.log(`[NEWS] FORENSE: Tipo de data: ${typeof data}, es array: ${Array.isArray(data)}`);
        
        if (Array.isArray(data) && data.length > 0) {
            console.log(`[NEWS] FORENSE: ${data.length} noticias recibidas`);
            
            // ANÁLISIS DE FUENTES
            const sources = data.map(n => n.source).filter(Boolean);
            const uniqueSources = [...new Set(sources)];
            console.log(`[NEWS] FORENSE: Fuentes únicas: ${uniqueSources.join(', ')}`);
            
            uniqueSources.forEach(source => {
                const count = sources.filter(s => s === source).length;
                console.log(`[NEWS] FORENSE: ${source}: ${count} artículos`);
            });
            
            // Log primeros 3 títulos
            data.slice(0, 3).forEach((news, i) => {
                console.log(`[NEWS] FORENSE: Item ${i+1} - Source: ${news.source}, Title: ${news.title?.substring(0, 60)}...`);
            });
        }
        
        displayNews(data);
        
        console.log('NOTICIAS actualizadas correctamente');
        
    } catch (error) {
        console.error('[NEWS] FORENSE: Error actualizando noticias:', error);
        showNewsError(error.message);
    } finally {
        showNewsLoading(false);
    }
}

function displayNews(newsData) {
    const container = document.getElementById('news-container');
    if (!container) return;
    
    // Handling both array directly or object with news property
    const newsArray = Array.isArray(newsData) ? newsData : (newsData.news || []);
    
    if (newsArray.length === 0) {
        container.innerHTML = '<div class="no-news">No hay noticias disponibles en este momento</div>';
        return;
    }
    
    // Limit to first 12 news items for better diversity display
    const limitedNews = newsArray.slice(0, 12);
    
    const newsHTML = limitedNews.map(news => {
        const publishedDate = news.published_at 
            ? new Date(news.published_at).toLocaleString('es', { 
                day: '2-digit', 
                month: '2-digit', 
                hour: '2-digit', 
                minute: '2-digit' 
              })
            : 'Fecha no disponible';
            
        return `
            <div class="news-item">
                <div class="news-content">
                    <h4 class="news-title">
                        <a href="${news.url || '#'}" target="_blank" rel="noopener noreferrer">
                            ${news.title || 'Título no disponible'}
                        </a>
                    </h4>
                    <p class="news-description">${news.description || news.summary || 'Sin descripción'}</p>
                    <div class="news-meta">
                        <span class="news-source">${news.source || 'Fuente desconocida'}</span>
                        <span class="news-date">${publishedDate}</span>
                    </div>
                </div>
            </div>
        `;
    }).join('');
    
    container.innerHTML = newsHTML;
}

function showNewsLoading(show) {
    const container = document.getElementById('news-container');
    if (!container) return;
    
    if (show) {
        container.innerHTML = `
            <div class="loading-spinner">
                <i class="fas fa-spinner fa-spin"></i>
                Actualizando noticias...
            </div>
        `;
    }
}

function showNewsError(errorMessage) {
    const container = document.getElementById('news-container');
    if (!container) return;
    
    container.innerHTML = `
        <div class="error-message">
            <i class="fas fa-exclamation-triangle"></i>
            Error cargando noticias: ${errorMessage}
        </div>
    `;
}

/**
 * GRÁFICO PRINCIPAL
 */
async function updateMainChart() {
    try {
        // Por ahora usamos datos mock
        generateMockChartData();
    } catch (error) {
        console.error('❌ Error actualizando gráfico principal:', error);
    }
}

function generateMockChartData() {
    if (!charts.mainChart) return;
    
    const labels = [];
    const data = [];
    const now = new Date();
    
    // Generar últimas 24 horas
    for (let i = 23; i >= 0; i--) {
        const time = new Date(now);
        time.setHours(time.getHours() - i);
        labels.push(time.toLocaleTimeString('es', { hour: '2-digit', minute: '2-digit' }));
        
        // Precio base con variación
        const basePrice = 115000;
        const variation = (Math.random() - 0.5) * 4000;
        data.push(basePrice + variation);
    }
    
    charts.mainChart.data.labels = labels;
    charts.mainChart.data.datasets[0].data = data;
    charts.mainChart.update();
}

/**
 * PAPER TRADING
 */
async function startPaperTrading() {
    try {
        const startBtn = document.getElementById('start-paper-trading');
        const stopBtn = document.getElementById('stop-paper-trading');
        
        if (startBtn) startBtn.disabled = true;
        
        // Llamada al backend (simulada por ahora)
        console.log('🔄 Iniciando Paper Trading...');
        
        // Simular respuesta
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        state.paperTradingActive = true;
        
        if (startBtn) startBtn.disabled = true;
        if (stopBtn) stopBtn.disabled = false;
        
        showSuccessMessage('Paper Trading iniciado exitosamente');
        
        // Simular updates de trading
        startTradingUpdates();
        
    } catch (error) {
        console.error('❌ Error iniciando Paper Trading:', error);
        showErrorMessage('Error al iniciar Paper Trading');
        
        const startBtn = document.getElementById('start-paper-trading');
        if (startBtn) startBtn.disabled = false;
    }
}

async function stopPaperTrading() {
    try {
        const startBtn = document.getElementById('start-paper-trading');
        const stopBtn = document.getElementById('stop-paper-trading');
        
        if (stopBtn) stopBtn.disabled = true;
        
        console.log('⏹️ Deteniendo Paper Trading...');
        
        // Simular respuesta
        await new Promise(resolve => setTimeout(resolve, 500));
        
        state.paperTradingActive = false;
        
        if (startBtn) startBtn.disabled = false;
        if (stopBtn) stopBtn.disabled = true;
        
        // Detener updates
        stopTradingUpdates();
        
        showSuccessMessage('Paper Trading detenido');
        
    } catch (error) {
        console.error('❌ Error deteniendo Paper Trading:', error);
        showErrorMessage('Error al detener Paper Trading');
        
        const stopBtn = document.getElementById('stop-paper-trading');
        if (stopBtn) stopBtn.disabled = false;
    }
}

function startTradingUpdates() {
    if (intervals.trading) clearInterval(intervals.trading);
    
    intervals.trading = setInterval(() => {
        if (state.paperTradingActive) {
            updateTradingData();
        }
    }, 10000); // Actualizar cada 10 segundos
}

function stopTradingUpdates() {
    if (intervals.trading) {
        clearInterval(intervals.trading);
        intervals.trading = null;
    }
}

function updateTradingData() {
    // Simular actualización de balance y PnL
    const balanceEl = document.getElementById('paper-balance');
    const pnlEl = document.getElementById('paper-pnl');
    const positionsEl = document.getElementById('open-positions');
    
    if (balanceEl) {
        const currentBalance = 10000 + (Math.random() - 0.5) * 2000;
        balanceEl.textContent = `$${currentBalance.toFixed(2)}`;
    }
    
    if (pnlEl) {
        const pnl = (Math.random() - 0.5) * 500;
        pnlEl.textContent = `$${pnl.toFixed(2)}`;
        pnlEl.className = `value pnl ${pnl >= 0 ? 'positive' : 'negative'}`;
    }
    
    if (positionsEl) {
        const positions = Math.floor(Math.random() * 3);
        positionsEl.textContent = positions.toString();
    }
}

/**
 * BACKTESTING
 */
async function runBacktest() {
    try {
        showLoadingOverlay(true, 'Ejecutando backtest...');
        
        const formData = new FormData(document.getElementById('backtest-form'));
        const params = Object.fromEntries(formData.entries());
        
        console.log('🧪 Ejecutando backtest con parámetros:', params);
        
        // Llamada al backend
        const response = await fetch(`${API_BASE}/backtest`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(params)
        });
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const result = await response.json();
        state.currentBacktest = result;
        
        updateBacktestStatus('running', 'Backtest en ejecución...');
        
        // Esperar resultados
        await pollBacktestResults(result.backtest_id);
        
    } catch (error) {
        console.error('❌ Error ejecutando backtest:', error);
        showErrorMessage('Error al ejecutar backtest');
        updateBacktestStatus('failed', 'Error en el backtest');
        
        // Simular backtest local si falla el backend
        await runMockBacktest();
        
    } finally {
        showLoadingOverlay(false);
    }
}

async function pollBacktestResults(backtestId) {
    const maxAttempts = 30; // 30 intentos (2.5 minutos)
    let attempts = 0;
    
    const poll = async () => {
        try {
            attempts++;
            
            const response = await fetch(`${API_BASE}/backtest-status/${backtestId}`);
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            
            const status = await response.json();
            
            if (status.status === 'COMPLETED') {
                // Obtener resultados completos
                const tradesResponse = await fetch(`${API_BASE}/backtest-trades/${backtestId}`);
                const tradesData = await tradesResponse.json();
                
                displayBacktestResults(tradesData);
                updateBacktestStatus('completed', 'Backtest completado');
                
            } else if (status.status === 'FAILED') {
                throw new Error('Backtest failed');
                
            } else if (attempts >= maxAttempts) {
                throw new Error('Backtest timeout');
                
            } else {
                // Continuar polling
                setTimeout(poll, 5000); // Esperar 5 segundos
            }
            
        } catch (error) {
            console.error('❌ Error en polling de backtest:', error);
            updateBacktestStatus('failed', 'Error obteniendo resultados');
        }
    };
    
    setTimeout(poll, 5000); // Primer intento en 5 segundos
}

async function runMockBacktest() {
    console.log('🎭 Ejecutando backtest simulado...');
    
    // Simular tiempo de procesamiento
    await new Promise(resolve => setTimeout(resolve, 3000));
    
    const mockResults = {
        backtest_id: 'mock-' + Date.now(),
        status: 'COMPLETED',
        symbol: 'BTC/USDT',
        trades: generateMockTrades(),
        summary: {
            total_trades: 24,
            pnl: 1250.00,
            win_rate: 67.5,
            max_drawdown: 8.2,
            sharpe_ratio: 1.45,
            total_return_pct: 12.5
        }
    };
    
    displayBacktestResults(mockResults);
    updateBacktestStatus('completed', 'Backtest completado (simulado)');
}

function generateMockTrades() {
    const trades = [];
    const now = new Date();
    
    for (let i = 0; i < 24; i++) {
        const time = new Date(now);
        time.setHours(time.getHours() - (24 - i));
        
        const isBuy = i % 2 === 0;
        const price = 115000 + (Math.random() - 0.5) * 10000;
        const quantity = 0.01 + Math.random() * 0.09;
        const pnl = isBuy ? 0 : (Math.random() - 0.3) * 200;
        
        trades.push({
            timestamp: time.toISOString(),
            type: isBuy ? 'BUY' : 'SELL',
            price: price.toFixed(2),
            quantity: quantity.toFixed(4),
            pnl: pnl.toFixed(2),
            rsi: (30 + Math.random() * 40).toFixed(1)
        });
    }
    
    return trades;
}

function displayBacktestResults(results) {
    // Mostrar KPIs
    displayBacktestKPIs(results.summary);
    
    // Actualizar tabla de trades
    displayBacktestTrades(results.trades);
    
    // Actualizar gráfico de capital
    updateBacktestChart(results.trades);
    
    // Mostrar sección de resultados
    const kpisGrid = document.getElementById('kpi-grid');
    if (kpisGrid) {
        kpisGrid.style.display = 'grid';
    }
    
    // Mostrar paneles de equity chart y trades table
    const equityPanel = document.getElementById('equity-chart-panel');
    const tradesPanel = document.getElementById('trades-table-panel');
    if (equityPanel) equityPanel.style.display = 'block';
    if (tradesPanel) tradesPanel.style.display = 'block';
    
    const noResults = document.querySelector('.no-results');
    if (noResults) {
        noResults.style.display = 'none';
    }
}

function displayBacktestKPIs(summary) {
    const kpiElements = {
        'kpi-pnl': `$${formatNumber(summary.pnl || 0)}`,
        'kpi-trades': summary.total_trades || 0,
        'kpi-winrate': `${(summary.win_rate || 0).toFixed(1)}%`,
        'kpi-drawdown': `${(summary.max_drawdown || 0).toFixed(1)}%`,
        'kpi-sharpe': (summary.sharpe_ratio || 0).toFixed(2),
        'kpi-return': `${(summary.total_return_pct || 0).toFixed(1)}%`
    };
    
    Object.entries(kpiElements).forEach(([id, value]) => {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = value;
            
            // Añadir clases para colores
            if (id === 'kpi-pnl' || id === 'kpi-return') {
                const numValue = parseFloat(value.replace(/[^\d.-]/g, ''));
                element.className = `kpi-value ${numValue >= 0 ? 'positive' : 'negative'}`;
            } else {
                element.className = 'kpi-value';
            }
        }
    });
}

function displayBacktestTrades(trades) {
    const tbody = document.getElementById('trades-tbody');
    
    if (tbody && trades && trades.length > 0) {
        tbody.innerHTML = trades.slice(0, 50).map(trade => {
            const pnlValue = parseFloat(trade.pnl || 0);
            const pnlClass = pnlValue > 0 ? 'positive' : pnlValue < 0 ? 'negative' : '';
            
            return `
                <tr>
                    <td>${formatDateTime(trade.timestamp)}</td>
                    <td class="${trade.trade_type.toLowerCase()}">${trade.trade_type}</td>
                    <td>$${formatNumber(trade.price)}</td>
                    <td>${trade.quantity}</td>
                    <td class="pnl ${pnlClass}">$${formatNumber(trade.pnl)}</td>
                    <td>${trade.rsi || '--'}</td>
                    <td>${trade.risk_score ? (trade.risk_score * 100).toFixed(1) + '%' : '--'}</td>
                </tr>
            `;
        }).join('');
    } else if (tbody) {
        tbody.innerHTML = '<tr><td colspan="7" class="no-data">No hay trades disponibles</td></tr>';
    }
}

function updateBacktestChart(trades) {
    if (!charts.backtestChart || !trades || trades.length === 0) return;
    
    let capital = 10000; // Capital inicial
    const labels = [];
    const data = [];
    
    trades.forEach(trade => {
        const pnl = parseFloat(trade.pnl || 0);
        capital += pnl;
        
        labels.push(formatDateTime(trade.timestamp));
        data.push(capital);
    });
    
    charts.backtestChart.data.labels = labels.slice(-20); // Últimos 20 puntos
    charts.backtestChart.data.datasets[0].data = data.slice(-20);
    charts.backtestChart.update();
}

function clearBacktestResults() {
    // Limpiar KPIs
    const kpiElements = ['kpi-pnl', 'kpi-trades', 'kpi-winrate', 'kpi-drawdown', 'kpi-sharpe'];
    kpiElements.forEach(id => {
        const element = document.getElementById(id);
        if (element) element.textContent = '0';
    });
    
    // Limpiar tabla
    const tbody = document.getElementById('trades-tbody');
    if (tbody) {
        tbody.innerHTML = '<tr><td colspan="7" class="no-data">No hay trades de backtest disponibles</td></tr>';
    }
    
    // Limpiar gráfico
    if (charts.backtestChart) {
        charts.backtestChart.data.labels = [];
        charts.backtestChart.data.datasets[0].data = [];
        charts.backtestChart.update();
    }
    
    // Ocultar resultados
    const kpisGrid = document.getElementById('kpi-grid');
    if (kpisGrid) {
        kpisGrid.style.display = 'none';
    }
    
    // Ocultar paneles
    const equityPanel = document.getElementById('equity-chart-panel');
    const tradesPanel = document.getElementById('trades-table-panel');
    if (equityPanel) equityPanel.style.display = 'none';
    if (tradesPanel) tradesPanel.style.display = 'none';
    
    const noResults = document.querySelector('.no-results');
    if (noResults) {
        noResults.style.display = 'block';
    }
    
    updateBacktestStatus('ready', 'Listo para ejecutar');
    state.currentBacktest = null;
}

/**
 * ACTUALIZACIONES PERIÓDICAS
 */
function setupPeriodicUpdates() {
    // Actualizar inteligencia de mercado cada 30 segundos
    intervals.marketIntelligence = setInterval(() => {
        if (document.getElementById('monitor-tab').classList.contains('active')) {
            updateMarketIntelligence();
        }
    }, UPDATE_INTERVAL);
    
    // Actualizar gráfico principal cada 60 segundos
    intervals.mainChart = setInterval(() => {
        if (document.getElementById('monitor-tab').classList.contains('active')) {
            updateMainChart();
        }
    }, 60000);
}

/**
 * UTILIDADES Y HELPERS
 */
function formatNumber(num) {
    if (typeof num === 'string') num = parseFloat(num);
    if (isNaN(num)) return '0';
    return num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatTime(timestamp) {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / (1000 * 60));
    
    if (diffMins < 1) return 'Ahora';
    if (diffMins < 60) return `${diffMins}m`;
    if (diffMins < 1440) return `${Math.floor(diffMins / 60)}h`;
    return `${Math.floor(diffMins / 1440)}d`;
}

function formatDateTime(timestamp) {
    const date = new Date(timestamp);
    return date.toLocaleString('es', { 
        day: '2-digit', 
        month: '2-digit', 
        hour: '2-digit', 
        minute: '2-digit' 
    });
}

/**
 * UI FEEDBACK Y ESTADOS
 */
function showLoadingOverlay(show, text = 'Cargando...') {
    const overlay = document.getElementById('loading-overlay');
    const textEl = overlay?.querySelector('.loading-text');
    
    if (overlay) {
        overlay.style.display = show ? 'flex' : 'none';
        if (textEl && text) {
            textEl.textContent = text;
        }
    }
}

function showSystemStatus(message) {
    const statusEl = document.getElementById('backend-status');
    if (statusEl) {
        statusEl.textContent = message;
    }
}

function updateSystemStatus(status) {
    const statusEl = document.getElementById('system-status');
    const statusText = statusEl?.querySelector('.status-text');
    const statusDot = statusEl?.querySelector('.status-dot');
    
    if (statusText && statusDot) {
        if (status === 'online') {
            statusText.textContent = 'Sistema Online';
            statusDot.style.background = '#10b981';
        } else {
            statusText.textContent = 'Sistema Desconectado';
            statusDot.style.background = '#ef4444';
        }
    }
}

function updateBacktestStatus(status, message) {
    const statusEl = document.getElementById('backtest-status');
    
    if (statusEl) {
        statusEl.textContent = message;
        statusEl.className = `status-badge ${status}`;
    }
}

function showIntelligenceLoading(show) {
    const statusEl = document.getElementById('intelligence-status');
    if (statusEl) {
        statusEl.innerHTML = show ? '<span class="loading-spinner"></span>' : '';
    }
}

function showIntelligenceError() {
    const container = document.getElementById('whale-alerts');
    if (container) {
        container.innerHTML = '<div class="loading text-danger">Error cargando datos</div>';
    }
}

function showErrorMessage(message) {
    console.error('❌', message);
    // TODO: Implementar sistema de notificaciones toast
}

function showSuccessMessage(message) {
    console.log('✅', message);
    // TODO: Implementar sistema de notificaciones toast
}

function refreshBacktestData() {
    // Refresh de datos específicos del backtest si es necesario
    console.log('🔄 Refreshing backtest data...');
}

/**
 * CLEANUP
 */
window.addEventListener('beforeunload', () => {
    // Limpiar intervalos al cerrar la página
    Object.values(intervals).forEach(interval => {
        if (interval) clearInterval(interval);
    });
    
    // Limpiar gráficos
    Object.values(charts).forEach(chart => {
        if (chart) chart.destroy();
    });
    
    console.log('🧹 Frontend cleanup completed');
});