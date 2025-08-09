// dashboard.js - Modern dashboard interactivity and transitions

document.addEventListener('DOMContentLoaded', function() {
    // Modal logic
    const modal = document.getElementById('backtest-modal');
    const openBtn = document.getElementById('run-backtest-btn');
    const closeModal = document.getElementById('close-modal');
    openBtn.onclick = () => { modal.classList.remove('hidden'); };
    closeModal.onclick = () => { modal.classList.add('hidden'); };
    modal.onclick = (e) => { if (e.target === modal) modal.classList.add('hidden'); };

    // --- Backtest table and modal integration ---
    const backtestTable = document.getElementById('backtests-table-body');
    function loadBacktests() {
        backtestTable.innerHTML = '<tr><td colspan="8" class="text-gray-400">Loading...</td></tr>';
        fetch('/api/backtests')
            .then(resp => resp.json())
            .then(backtests => {
                if (!backtests.length) {
                    backtestTable.innerHTML = '<tr><td colspan="8" class="text-gray-400">No backtests found.</td></tr>';
                    return;
                }
                backtestTable.innerHTML = '';
                backtests.forEach(b => {
                    const tr = document.createElement('tr');
                    tr.innerHTML = `
                        <td class="px-2 py-1">${b.symbol}</td>
                        <td class="px-2 py-1">${b.start} - ${b.end}</td>
                        <td class="px-2 py-1">${b.timeframe || ''}</td>
                        <td class="px-2 py-1">${b.strategy || ''}</td>
                        <td class="px-2 py-1">${b.status}</td>
                        <td class="px-2 py-1">${b.user || ''}</td>
                        <td class="px-2 py-1">${b.timestamp || ''}</td>
                        <td class="px-2 py-1">${b.result && b.result.pnl !== undefined ? b.result.pnl : ''}</td>
                    `;
                    backtestTable.appendChild(tr);
                });
            })
            .catch(() => {
                backtestTable.innerHTML = '<tr><td colspan="8" class="text-red-500">Failed to load backtests.</td></tr>';
            });
    }
    loadBacktests();

    // Backtest form submission
    document.getElementById('backtest-form').onsubmit = function(e) {
        e.preventDefault();
        const form = e.target;
        const data = Object.fromEntries(new FormData(form));
        modal.classList.add('hidden');
        // Show loading row
        backtestTable.insertAdjacentHTML('afterbegin', '<tr id="bt-loading"><td colspan="8" class="text-blue-500">Backtest running...</td></tr>');
        fetch('/api/backtests/run', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        })
        .then(resp => resp.json())
        .then(res => {
            // Poll for completion
            function pollStatus() {
                fetch(`/api/backtests/${res.id}/status`)
                    .then(r => r.json())
                    .then(status => {
                        if (status.status === 'Completed') {
                            document.getElementById('bt-loading')?.remove();
                            loadBacktests();
                        } else {
                            setTimeout(pollStatus, 1500);
                        }
                    })
                    .catch(() => {
                        document.getElementById('bt-loading')?.remove();
                        loadBacktests();
                    });
            }
            pollStatus();
        })
        .catch(() => {
            document.getElementById('bt-loading')?.remove();
            alert('Failed to run backtest.');
            loadBacktests();
        });
    };

    // --- Paper trading controls (real backend integration) ---
    const paperStatusEl = document.getElementById('paper-status');
    function updatePaperStatus() {
        paperStatusEl.textContent = '...';
        fetch('/api/paper/status')
            .then(resp => resp.json())
            .then(data => {
                if (data.running) {
                    paperStatusEl.textContent = 'Running';
                    paperStatusEl.className = 'font-bold text-green-600';
                } else {
                    paperStatusEl.textContent = 'Stopped';
                    paperStatusEl.className = 'font-bold text-red-600';
                }
            })
            .catch(() => {
                paperStatusEl.textContent = 'Error';
                paperStatusEl.className = 'font-bold text-gray-500';
            });
    }
    document.getElementById('paper-start').onclick = () => {
        paperStatusEl.textContent = '...';
        fetch('/api/paper/start', {method: 'POST'})
            .then(() => updatePaperStatus())
            .catch(() => {
                paperStatusEl.textContent = 'Error';
                paperStatusEl.className = 'font-bold text-gray-500';
            });
    };
    document.getElementById('paper-stop').onclick = () => {
        paperStatusEl.textContent = '...';
        fetch('/api/paper/stop', {method: 'POST'})
            .then(() => updatePaperStatus())
            .catch(() => {
                paperStatusEl.textContent = 'Error';
                paperStatusEl.className = 'font-bold text-gray-500';
            });
    };
    updatePaperStatus();

    // --- Live trading controls (real backend integration) ---
    const liveStatusEl = document.getElementById('live-status');
    function updateLiveStatus() {
        liveStatusEl.textContent = '...';
        fetch('/api/live/status')
            .then(resp => resp.json())
            .then(data => {
                if (data.running) {
                    liveStatusEl.textContent = 'Running';
                    liveStatusEl.className = 'font-bold text-green-600';
                } else {
                    liveStatusEl.textContent = 'Stopped';
                    liveStatusEl.className = 'font-bold text-red-600';
                }
            })
            .catch(() => {
                liveStatusEl.textContent = 'Error';
                liveStatusEl.className = 'font-bold text-gray-500';
            });
    }
    document.getElementById('live-start').onclick = () => {
        liveStatusEl.textContent = '...';
        fetch('/api/live/start', {method: 'POST'})
            .then(() => updateLiveStatus())
            .catch(() => {
                liveStatusEl.textContent = 'Error';
                liveStatusEl.className = 'font-bold text-gray-500';
            });
    };
    document.getElementById('live-stop').onclick = () => {
        liveStatusEl.textContent = '...';
        fetch('/api/live/stop', {method: 'POST'})
            .then(() => updateLiveStatus())
            .catch(() => {
                liveStatusEl.textContent = 'Error';
                liveStatusEl.className = 'font-bold text-gray-500';
            });
    };
    updateLiveStatus();

    // --- Fetch real news ---
    const newsList = document.getElementById('news-list');
    newsList.innerHTML = '<li class="text-gray-500">Loading news...</li>';
    fetch('/api/news')
        .then(resp => resp.json())
        .then(news => {
            newsList.innerHTML = '';
            if (news.length === 0) newsList.innerHTML = '<li class="text-gray-500">No news found.</li>';
            news.forEach(n => {
                const li = document.createElement('li');
                li.innerHTML = `<a href="${n.url}" class="text-blue-700 hover:underline" target="_blank">${n.title}</a>`;
                newsList.appendChild(li);
            });
        })
        .catch(() => {
            newsList.innerHTML = '<li class="text-red-500">Failed to load news.</li>';
        });

    // --- Fetch real BTC price and indicators ---
    const priceEl = document.getElementById('btc-price');
    const trendEl = document.getElementById('btc-trend');
    const rsiEl = document.getElementById('btc-rsi');
    const ma50El = document.getElementById('btc-ma50');
    const ma200El = document.getElementById('btc-ma200');
    priceEl.textContent = '...';
    rsiEl.textContent = ma50El.textContent = ma200El.textContent = '...';
    // --- BTC price/indicators update function ---
    function updateBTCPriceAndIndicators() {
        fetch('/api/price/binance')
            .then(resp => resp.json())
            .then(data => {
                priceEl.textContent = '$' + (data.price ? data.price.toLocaleString() : '--');
                rsiEl.textContent = data.rsi;
                ma50El.textContent = data.ma50;
                ma200El.textContent = data.ma200;
                trendEl.textContent = data.trend === 'up' ? '↑' : '↓';
                trendEl.className = 'ml-2 ' + (data.trend === 'up' ? 'text-green-600' : 'text-red-600') + ' font-semibold';
                // Show price indicator below chart
                let priceIndicator = document.getElementById('btc-price-indicator');
                if (!priceIndicator) {
                    priceIndicator = document.createElement('div');
                    priceIndicator.id = 'btc-price-indicator';
                    priceIndicator.className = 'text-center mt-2 text-xl font-bold';
                    chartEl.parentNode.insertBefore(priceIndicator, chartEl.nextSibling);
                }
                priceIndicator.textContent = 'BTC Price: $' + (data.price ? data.price.toLocaleString() : '--');
            })
            .catch(() => {
                priceEl.textContent = rsiEl.textContent = ma50El.textContent = ma200El.textContent = '--';
                trendEl.textContent = '?';
                trendEl.className = 'ml-2 text-gray-400 font-semibold';
            });
    }
    updateBTCPriceAndIndicators();
    setInterval(updateBTCPriceAndIndicators, 2000);

    // --- BTC chart update function (candlesticks) ---
    const chartEl = document.getElementById('btc-chart');
    function updateBTCChart() {
    const chartEl = document.getElementById('btc-chart');
    if (!chartEl) {
        alert('No se encontró el div btc-chart');
        console.error('[TEST] No se encontró el div btc-chart');
        document.body.insertAdjacentHTML('beforeend', '<div style="color:red;font-weight:bold;">[TEST] No se encontró el div btc-chart</div>');
        return;
    }
    chartEl.innerHTML = '';
    console.log('[TEST] Iniciando tests de Plotly...');
    if (typeof Plotly === 'undefined') {
        alert('Plotly no está definido');
        console.error('[TEST] Plotly no está definido');
        chartEl.innerHTML = '<div style="color:red;font-weight:bold;">[TEST] Plotly no está definido</div>';
        return;
    } else {
        console.log('[TEST] Plotly está definido. Version:', Plotly.version);
        chartEl.innerHTML = '<div style="color:green;font-weight:bold;">[TEST] Plotly está definido. Version: ' + Plotly.version + '</div>';
    }
    // Test 1: gráfico de barras mínimo
    try {
        Plotly.newPlot('btc-chart', [{x: [1,2,3], y: [2,3,4], type: 'bar', name: 'Bar'}], {title:'Test Bar'}, {displayModeBar: false});
        console.log('[TEST] Gráfico de barras renderizado correctamente');
        chartEl.insertAdjacentHTML('beforeend', '<div style="color:green;">[TEST] Gráfico de barras renderizado</div>');
    } catch (err) {
        console.error('[TEST] Error al renderizar gráfico de barras:', err);
        chartEl.insertAdjacentHTML('beforeend', '<div style="color:red;">[TEST] Error gráfico barras: '+err+'</div>');
    }
    // Test 2: gráfico de líneas mínimo
    try {
        Plotly.newPlot('btc-chart', [{x: [1,2,3], y: [3,2,1], type: 'scatter', mode: 'lines+markers', name: 'Line'}], {title:'Test Line'}, {displayModeBar: false});
        console.log('[TEST] Gráfico de líneas renderizado correctamente');
        chartEl.insertAdjacentHTML('beforeend', '<div style="color:green;">[TEST] Gráfico de líneas renderizado</div>');
    } catch (err) {
        console.error('[TEST] Error al renderizar gráfico de líneas:', err);
        chartEl.insertAdjacentHTML('beforeend', '<div style="color:red;">[TEST] Error gráfico líneas: '+err+'</div>');
    }
    // Test 3: gráfico candlestick mínimo
    try {
        Plotly.newPlot('btc-chart', [{
            x: ['2025-05-12','2025-05-13','2025-05-14'],
            open: [67000, 67200, 66900],
            high: [67400, 67450, 67050],
            low: [66800, 67000, 66600],
            close: [67200, 66900, 67300],
            type: 'candlestick',
            name: 'BTC/USD',
        }], {title:'Test Candlestick'}, {displayModeBar: false});
        console.log('[TEST] Gráfico candlestick renderizado correctamente');
        chartEl.insertAdjacentHTML('beforeend', '<div style="color:green;">[TEST] Gráfico candlestick renderizado</div>');
    } catch (err) {
        console.error('[TEST] Error al renderizar gráfico candlestick:', err);
        chartEl.insertAdjacentHTML('beforeend', '<div style="color:red;">[TEST] Error gráfico candlestick: '+err+'</div>');
    }

    // FORZAR: Renderizar un gráfico candlestick de ejemplo, sin importar datos del backend
    chartEl.innerHTML = '';
    const exampleData = [{
        x: [
            '2025-05-12',
            '2025-05-13',
            '2025-05-14',
            '2025-05-15',
            '2025-05-16',
            '2025-05-17',
            '2025-05-18'
        ],
        open: [67000, 67200, 66900, 67300, 67500, 67800, 68000],
        high: [67400, 67450, 67050, 67500, 67800, 68100, 68300],
        low: [66800, 67000, 66600, 67100, 67300, 67650, 67800],
        close: [67200, 66900, 67300, 67500, 67800, 68000, 68200],
        type: 'candlestick',
        name: 'BTC/USD',
    }];
    const layout = {
        margin: { t: 10, r: 10, b: 30, l: 40 },
        height: 220,
        xaxis: { title: 'Date' },
        yaxis: { title: 'Price (USD)' }
    };
    try {
        Plotly.newPlot('btc-chart', exampleData, layout, {displayModeBar: false});
    } catch (err) {
        // Si falla, intentar un gráfico lineal simple
        Plotly.newPlot('btc-chart', [{
            x: exampleData[0].x,
            y: exampleData[0].close,
            type: 'scatter',
            mode: 'lines+markers',
            name: 'BTC/USD'
        }], layout, {displayModeBar: false});
    }
    // No llamar al backend ni fetch

        chartEl.innerHTML = '<div class="text-gray-400">Loading chart...</div>';
        fetch('/api/price/btc/history')
            .then(resp => resp.json())
            .then(data => {
                console.log('[BTC CHART] Payload recibido:', data);
                // Logs detallados de los arrays ohlc
                console.log('[BTC CHART] ohlc.x:', data.ohlc && data.ohlc.x);
                console.log('[BTC CHART] ohlc.open:', data.ohlc && data.ohlc.open);
                console.log('[BTC CHART] ohlc.high:', data.ohlc && data.ohlc.high);
                console.log('[BTC CHART] ohlc.low:', data.ohlc && data.ohlc.low);
                console.log('[BTC CHART] ohlc.close:', data.ohlc && data.ohlc.close);
                if (data.ohlc) {
                    // Si ohlc está presente, graficar solo los primeros 10 valores y convertir timestamps a fechas legibles
                    const ohlc = data.ohlc;
                    // Usar directamente los timestamps numéricos para candlestick
const x = ohlc.x.slice(0, 10);
                    // Validación de datos antes de graficar
                    const arrs = {
                        x: x,
                        open: ohlc.open.slice(0, 10),
                        high: ohlc.high.slice(0, 10),
                        low: ohlc.low.slice(0, 10),
                        close: ohlc.close.slice(0, 10)
                    };
                    const lens = Object.fromEntries(Object.entries(arrs).map(([k,v]) => [k, v.length]));
                    const allSameLen = Object.values(lens).every(l => l === lens.x);
                    let errMsg = '';
                    if (!allSameLen) {
                        errMsg = '[BTC CHART] Los arrays no tienen la misma longitud: ' + JSON.stringify(lens);
                    } else {
                        for (const key of Object.keys(arrs)) {
                            for (let i = 0; i < arrs[key].length; i++) {
                                if (arrs[key][i] == null || isNaN(arrs[key][i])) {
                                    errMsg = `[BTC CHART] Valor inválido en ${key}[${i}]: ${arrs[key][i]}`;
                                    break;
                                }
                            }
                            if (errMsg) break;
                        }
                    }
                    // Validar que x es estrictamente creciente y sin duplicados
                    if (!errMsg) {
                        const xArr = arrs.x;
                        for (let i = 1; i < xArr.length; i++) {
                            if (xArr[i] <= xArr[i-1]) {
                                errMsg = `[BTC CHART] El eje x no es estrictamente creciente: x[${i-1}]=${xArr[i-1]}, x[${i}]=${xArr[i]}`;
                                break;
                            }
                        }
                        const xSet = new Set(xArr);
                        if (!errMsg && xSet.size !== xArr.length) {
                            errMsg = `[BTC CHART] El eje x tiene valores duplicados.`;
                        }
                    }
                    // SOLO TEST: Renderizar gráfico de velas de ejemplo con ApexCharts (neutraliza lógica BTC/Plotly)
                    (function() {
                        const chartEl = document.getElementById('btc-chart');
                        chartEl.innerHTML = '<div id="apex-btc-chart" style="width:100%;min-height:220px;"></div>';
                        const exampleSeries = [{
                            data: [
                                { x: new Date('2025-05-18T12:00:00Z'), y: [100, 110, 90, 105] },
                                { x: new Date('2025-05-18T13:00:00Z'), y: [105, 115, 100, 110] },
                                { x: new Date('2025-05-18T14:00:00Z'), y: [110, 120, 105, 115] },
                                { x: new Date('2025-05-18T15:00:00Z'), y: [115, 125, 110, 120] },
                                { x: new Date('2025-05-18T16:00:00Z'), y: [120, 130, 115, 125] }
                            ]
                        }];
                        const options = {
                            chart: {
                                type: 'candlestick',
                                height: 220,
                                width: chartEl.offsetWidth || 600,
                                toolbar: { show: false }
                            },
                            title: { text: 'TEST EJEMPLO VELAS', align: 'left' },
                            xaxis: { type: 'datetime' },
                            yaxis: { tooltip: { enabled: true } },
                            series: exampleSeries
                        };
                        try {
                            if (window.apexChartObj && typeof window.apexChartObj.destroy === 'function') {
                                window.apexChartObj.destroy();
                            }
                            window.apexChartObj = new ApexCharts(document.querySelector("#apex-btc-chart"), options);
                            window.apexChartObj.render().catch(err => {
                                chartEl.innerHTML = `<div style='color:red;font-weight:bold;'>[BTC CHART] Error render ApexCharts (test): ${err}</div>`;
                            });
                        } catch (err) {
                            chartEl.innerHTML = `<div style='color:red;font-weight:bold;'>[BTC CHART] Error general ApexCharts (test): ${err}</div>`;
                        }
                    })();
                    // FIN TEST SOLO EJEMPLO
                    // (Toda la lógica BTC/Plotly está neutralizada temporalmente)
                    // --- Código original eliminado para evitar conflictos y errores de redeclaración ---

                } else {
                    console.log('[BTC CHART] Fallback: line+markers');
                    try {
                        const x = data.x.map(ts => new Date(ts));
                        Plotly.newPlot('btc-chart', [{
                            x: x,
                            y: data.y,
                            type: 'scatter',
                            mode: 'lines+markers',
                            name: 'BTC/USD'
                        }], {
                            margin: { t: 10, r: 10, b: 30, l: 40 },
                            height: 220,
                            xaxis: { title: 'Date' },
                            yaxis: { title: 'Price (USD)' }
                        }, {displayModeBar: false});
                    } catch (err) {
                        console.error('[BTC CHART] Error al renderizar fallback:', err);
                    }
                }
                chartEl.innerHTML = '';
            })
            .catch((e) => {
                console.error('[BTC CHART] Error general:', e);
                chartEl.innerHTML = '<div class="text-red-500">Failed to load chart.</div>';
            });
    }
    updateBTCChart();
    setInterval(updateBTCChart, 2000);

    // --- Live Order Book for BTC ---
    const btcSection = document.querySelector('section:has(#btc-price)');
    let bookDiv = document.getElementById('btc-orderbook');
    if (!bookDiv) {
        bookDiv = document.createElement('div');
        bookDiv.id = 'btc-orderbook';
        bookDiv.innerHTML = '<div class="text-gray-400">Loading order book...</div>';
        btcSection.appendChild(bookDiv);
    }
    async function updateOrderBook() {
        try {
            const resp = await fetch('/api/book/binance');
            const data = await resp.json();
            let html = '<div class="flex flex-row gap-8"><div><span class="font-semibold">Bids</span><ul class="text-green-700">';
            for (const [price, qty] of data.bids.slice(0,7)) html += `<li>${price} <span class='text-xs text-gray-500'>(${qty})</span></li>`;
            html += '</ul></div><div><span class="font-semibold">Asks</span><ul class="text-red-700">';
            for (const [price, qty] of data.asks.slice(0,7)) html += `<li>${price} <span class='text-xs text-gray-500'>(${qty})</span></li>`;
            html += '</ul></div></div>';
            bookDiv.innerHTML = html;
        } catch {
            bookDiv.innerHTML = '<div class="text-red-500">Failed to load order book.</div>';
        }
    }
    updateOrderBook();
    setInterval(updateOrderBook, 2000);

});
