document.addEventListener('DOMContentLoaded', function() {

  // — Precio & Indicadores
  const priceEl = document.getElementById('btc-price'),
        trendEl = document.getElementById('btc-trend'),
        rsiEl   = document.getElementById('btc-rsi'),
        ma50El  = document.getElementById('btc-ma50'),
        ma200El = document.getElementById('btc-ma200');
  let lastGoodPriceData = null;

  function displayPrice(data) {
    priceEl.textContent = '$' + Number(data.price).toLocaleString();
    rsiEl.textContent   = data.rsi    ?? '--';
    ma50El.textContent  = data.ma50   ?? '--';
    ma200El.textContent = data.ma200  ?? '--';
    trendEl.textContent = data.trend === 'up'   ? '↑'
                        : data.trend === 'down' ? '↓'
                        : '?';
    trendEl.className   = 'ml-2 font-semibold ' +
      (data.trend === 'up'   ? 'text-green-600'
       : data.trend === 'down'? 'text-red-600'
       : 'text-gray-400');
  }

  function updateBTCPrice() {
    fetch('/api/price/binance')
      .then(r=>r.json())
      .then(data=>{
        if (data?.price != null) {
          lastGoodPriceData = data; displayPrice(data); console.log('[PRICE] Updated');
        } else if (lastGoodPriceData) {
          displayPrice(lastGoodPriceData); console.log('[PRICE] Cached');
        } else {
          priceEl.textContent = rsiEl.textContent = ma50El.textContent = ma200El.textContent = '...';
          trendEl.textContent = '?'; trendEl.className = 'ml-2 font-semibold text-gray-400';
          console.log('[PRICE] No data');
        }
      })
      .catch(err=>{
        console.error('[PRICE] Error',err);
        if (lastGoodPriceData) displayPrice(lastGoodPriceData);
      });
  }
  updateBTCPrice();
  setInterval(updateBTCPrice,2000);

  // — Chart de velas con botón conmutable (FASE 3: Cristalización de la Realidad)
  const chartEl = document.getElementById('btc-chart'),
        MAX_CANDLES = 60;
  let candleBuffer = [], lastTimestampValue = 0;
  let chartMode = 'candlestick'; // Default: velas
  
  // Crear botón conmutable si no existe
  function ensureChartToggleButton() {
    let toggleBtn = document.getElementById('chart-toggle-btn');
    if (!toggleBtn) {
      toggleBtn = document.createElement('button');
      toggleBtn.id = 'chart-toggle-btn';
      toggleBtn.className = 'mb-2 px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors';
      toggleBtn.textContent = '📊 Cambiar a Línea';
      toggleBtn.onclick = toggleChartMode;
      
      // Insertar antes del gráfico
      const chartContainer = chartEl.parentElement;
      chartContainer.insertBefore(toggleBtn, chartEl);
    }
    return toggleBtn;
  }
  
  function toggleChartMode() {
    const toggleBtn = ensureChartToggleButton();
    
    if (chartMode === 'candlestick') {
      chartMode = 'line';
      toggleBtn.textContent = '🕯️ Cambiar a Velas';
    } else {
      chartMode = 'candlestick';
      toggleBtn.textContent = '📊 Cambiar a Línea';
    }
    
    // Re-renderizar con el nuevo modo
    if (candleBuffer.length >= 3) {
      renderBTCChart(candleBuffer);
    }
  }

  function renderBTCChart(buf) {
    ensureChartToggleButton(); // Asegurar que el botón existe
    
    const x = buf.map(d=>d.t),
          o = buf.map(d=>d.o),
          h = buf.map(d=>d.h),
          l = buf.map(d=>d.l),
          c = buf.map(d=>d.c);
    
    const layout = {
      margin:{t:10,r:10,b:30,l:40}, height:260,
      xaxis:{ title:'Fecha', rangeslider:{visible:false},
        tickformat:"%d-%m %H:%M", range:[x[0], x.at(-1)] },
      yaxis:{ title:'Precio (USD)' },
      showlegend: false
    };
    
    let traces;
    
    if (chartMode === 'candlestick') {
      // Vista de velas OHLC
      traces = [{ 
        x, 
        open: o, 
        high: h, 
        low: l, 
        close: c, 
        type: 'candlestick', 
        name: 'BTC/USDT',
        increasing: { line: { color: '#26a69a' } },
        decreasing: { line: { color: '#ef5350' } }
      }];
    } else {
      // Vista de línea (solo close prices)
      traces = [{
        x,
        y: c,
        type: 'scatter',
        mode: 'lines',
        name: 'BTC/USDT',
        line: { 
          color: '#1f77b4',
          width: 2
        }
      }];
    }
    
    Plotly.react('btc-chart', traces, layout, { 
      displayModeBar: false, 
      responsive: true 
    });
  }

  function updateBTCChart() {
    fetch('/api/price/btc/history')
      .then(r=>r.json())
      .then(data=>{
        const rawX = (data?.ohlc?.x||[]).map(ts=>typeof ts==='number'?new Date(ts).toISOString():ts),
              rawO = data?.ohlc?.open  || [],
              rawH = data?.ohlc?.high  || [],
              rawL = data?.ohlc?.low   || [],
              rawC = data?.ohlc?.close || [];
        const len = Math.min(MAX_CANDLES, rawX.length, rawO.length, rawH.length, rawL.length, rawC.length),
              sliceX = rawX.slice(-len),
              sliceO = rawO.slice(-len),
              sliceH = rawH.slice(-len),
              sliceL = rawL.slice(-len),
              sliceC = rawC.slice(-len);
        let added=0;
        sliceX.forEach((t,i)=>{
          const tv = Date.parse(t);
          if (tv>lastTimestampValue) {
            candleBuffer.push({t,o:sliceO[i],h:sliceH[i],l:sliceL[i],c:sliceC[i]});
            lastTimestampValue = tv; added++;
          }
        });
        if (candleBuffer.length>MAX_CANDLES) candleBuffer=candleBuffer.slice(-MAX_CANDLES);
        if (candleBuffer.length>=3) {
          renderBTCChart(candleBuffer);
          console.log(`[CHART] ${added?'Added '+added:'No new'} candles`);
        } else {
          chartEl.innerHTML = '<div class="text-gray-500 font-bold">Esperando datos...</div>';
        }
      })
      .catch(err=>{
        console.error('[CHART] Error',err);
        if (candleBuffer.length>=3) renderBTCChart(candleBuffer);
        else chartEl.innerHTML = '<div class="text-red-500 font-bold">Error cargando gráfico</div>';
      });
  }
  updateBTCChart();
  setInterval(updateBTCChart,5000);

  // — Order Book
  const btcSection = document.querySelector('section:has(#btc-price)'),
        bookDiv = document.getElementById('btc-orderbook');
  let lastGoodOB = null;
  if (btcSection && !bookDiv) {
    const div = document.createElement('div');
    div.id = 'btc-orderbook';
    btcSection.appendChild(div);
  }

  function renderOrderBook(data) {
    const bids = data.bids.slice(0,7).map(([p,q])=>
      `<li>${Number(p).toLocaleString()} <span class="text-xs text-gray-500">(${q})</span></li>`
    ).join('');
    const asks = data.asks.slice(0,7).map(([p,q])=>
      `<li>${Number(p).toLocaleString()} <span class="text-xs text-gray-500">(${q})</span></li>`
    ).join('');
    document.getElementById('btc-orderbook').innerHTML = 
      `<div class="flex gap-8">
        <div><span class="font-semibold">Bids</span><ul class="text-green-700">${bids}</ul></div>
        <div><span class="font-semibold">Asks</span><ul class="text-red-700">${asks}</ul></div>
      </div>`;
  }

  function isValidOB(d) {
    return d && Array.isArray(d.bids) && Array.isArray(d.asks) && d.bids.length && d.asks.length;
  }

  function updateOrderBook() {
    fetch('/api/book/binance')
      .then(r=>r.json())
      .then(data=>{
        if (isValidOB(data)) {
          lastGoodOB = data; renderOrderBook(data); console.log('[ORDERBOOK] Updated');
        } else if (lastGoodOB) {
          renderOrderBook(lastGoodOB); console.log('[ORDERBOOK] Cached');
        } else {
          document.getElementById('btc-orderbook').innerHTML =
            '<div class="text-gray-400">Esperando libro de órdenes...</div>';
        }
      })
      .catch(err=>{
        console.error('[ORDERBOOK] Error',err);
        if (lastGoodOB) renderOrderBook(lastGoodOB);
        else document.getElementById('btc-orderbook').innerHTML =
          '<div class="text-red-500">Error al cargar libro</div>';
      });
  }
  updateOrderBook();
  setInterval(updateOrderBook,2000);

  // — Live News
  const newsList = document.getElementById('news-list');
  let lastGoodNews = [];
  function renderNews(items) {
    const limited = items.slice(0, 5);
    newsList.innerHTML = !limited.length
      ? '<li class="text-gray-500">No news found.</li>'
      : limited.map(n=>
        `<li>
          <a href="${n.url}" class="text-blue-700 hover:underline" target="_blank" rel="noopener noreferrer">
            ${n.title}
          </a>
          <span class="text-xs text-gray-400 ml-2">${n.published_at ? new Date(n.published_at).toLocaleString() : ''}</span>
        </li>`).join('');
    console.log('[NEWS] Rendered', limited.length, 'news items');
  }

  function fetchNews() {
    newsList.innerHTML = '<li class="text-gray-500">Loading news... (debug)</li>';
    fetch('/api/news')
      .then(r=>r.json())
      .then(data=>{
        let newsArr = [];
        if (Array.isArray(data)) {
          newsArr = data;
          console.log('[NEWS] Recibido array directo:', newsArr);
        } else if (data && Array.isArray(data.news)) {
          newsArr = data.news;
          console.log('[NEWS] Recibido objeto con .news:', newsArr);
        } else {
          console.warn('[NEWS] Respuesta inesperada de /api/news:', data);
        }
        lastGoodNews = newsArr;
        renderNews(newsArr);
        console.log('[NEWS] Updated, count:', newsArr.length);
      })
      .catch(err=>{
        console.error('[NEWS] Error',err);
        renderNews(lastGoodNews);
        console.log('[NEWS] Cached');
      });
  }
  fetchNews();
  setInterval(fetchNews, 1200000); // 20 minutos

  // — Fear & Greed
  const fngLoading = document.getElementById('fng-loading'),
        fngData    = document.getElementById('fng-data'),
        fngValue   = document.getElementById('fng-value'),
        fngClass   = document.getElementById('fng-classification'),
        fngDate    = document.getElementById('fng-date'),
        fngUpdate  = document.getElementById('fng-update');

  function renderFNG(d) {
    fngValue.textContent = d.value;
    fngClass.textContent = d.value_classification;
    const date = new Date(Number(d.timestamp)*1000);
    fngDate.textContent = date.toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'})
                        + ' ' +
                        date.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'});
    const secs = Number(d.time_until_update);
    const tstr = secs < 60
      ? `Next update in ${secs}s`
      : secs < 3600
        ? `Next update in ${Math.floor(secs/60)}m ${secs%60}s`
        : `Next update in ${Math.floor(secs/3600)}h ${Math.floor((secs%3600)/60)}m`;
    fngUpdate.textContent = tstr;
    fngLoading.classList.add('hidden');
    fngData.classList.remove('hidden');
  }

  function fetchFNG() {
    console.log('[FNG] Starting fetch...');
    fetch('/api/market-intelligence')
      .then(r=>{
        console.log('[FNG] Response status:', r.status);
        return r.json();
      })
      .then(data=>{
        console.log('[FNG] Response data:', data);
        if (data.fear_greed) {
          // Adaptar formato del backend al frontend
          const fngData = {
            value: data.fear_greed.value,
            value_classification: data.fear_greed.label,
            timestamp: Math.floor(data.fear_greed.timestamp / 1000),
            time_until_update: 3600 // 1 hora
          };
          console.log('[FNG] Adapted data:', fngData);
          renderFNG(fngData);
        } else {
          console.error('[FNG] No fear_greed data in response');
          throw new Error('No fear_greed data');
        }
      })
      .catch(err=>{
        console.error('[FNG] Error:', err);
        fngLoading.textContent = 'Error loading Fear & Greed Index';
        fngData.classList.add('hidden');
      });
  }
  if (fngLoading && fngData) fetchFNG();

  // — Whale Data with Swiper
  let whaleSwiper = null;
  let lastWhaleData = null;
  let firstLoad = true;

  // Inicializar Swiper
  function initWhaleSwiper() {
    if (document.querySelector('#whale-card .swiper') && typeof Swiper !== 'undefined') {
      if (!whaleSwiper) {
        whaleSwiper = new Swiper('#whale-card .swiper', {
          loop: false,
          autoHeight: true,
          pagination: { el: '.swiper-pagination', clickable: true },
          slidesPerView: 1,
          spaceBetween: 10,
          speed: 350
        });
      } else {
        whaleSwiper.update();
      }
    }
  }

  // Llamamos a initSwiper aquí para inicializarlo tan pronto como sea posible
  setTimeout(initWhaleSwiper, 100);

  function renderTable(columns, rows) {
    if (!Array.isArray(columns) || !columns.length) return '<div class="text-red-600">Sin columnas</div>';
    if (!Array.isArray(rows) || !rows.length) return '<div class="text-yellow-600">Sin filas</div>';
    return `<table class="min-w-full text-xs">
      <thead>
        <tr>${columns.map(c=>`<th class="px-2 py-1 text-gray-500">${c}</th>`).join('')}</tr>
      </thead>
      <tbody>
        ${rows.map(r=>`<tr>${r.map(v=>`<td class="px-2 py-1">${v}</td>`).join('')}</tr>`).join('')}
      </tbody>
    </table>`;
  }

  // Renderizado tipo recuadros para overview
  function renderOverviewCards(columns, rows) {
    if (!Array.isArray(columns) || !columns.length) return '<div class="text-red-600">Sin columnas</div>';
    if (!Array.isArray(rows) || !rows.length) return '<div class="text-yellow-600">Sin datos</div>';
    const values = rows[0];
    // Mapea columnas a íconos
    function getIcon(label) {
      const l = label.toLowerCase();
      if (l.includes('position')) return '📈';
      if (l.includes('margin')) return '💰';
      if (l.includes('pnl')) return '💹';
      if (l.includes('short')) return '🔻';
      if (l.includes('long')) return '🔺';
      if (l.includes('profit')) return '💵';
      if (l.includes('%') || l.includes('percent')) return '📊';
      if (l.includes('loss')) return '🔻';
      return '🐋';
    }
    // Watermark de fondo
    return `<div class="whale-overview-cards grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4 relative">
      ${columns.map((c,i) => `
        <div class="whale-card bg-white shadow rounded-lg p-4 flex flex-col items-center border border-blue-300 relative">
          <div class="whale-card-icon text-2xl mb-1">${getIcon(c)}</div>
          <div class="whale-card-label text-xs text-gray-600 mb-1 break-words">${c}</div>
          <div class="whale-card-value text-base font-bold text-blue-700 break-words">${values[i] ?? '--'}</div>
        </div>`).join('')}
      <div class="whale-card whale-card-spacer"></div>
    </div>`;
  }

  // Esta función controla específicamente la visibilidad de cada sección
  function setWhaleSection(section, data) {
    const spinner = document.getElementById(`whale-${section}-spinner`);
    const error = document.getElementById(`whale-${section}-error`);
    const content = document.getElementById(`whale-${section}-content`);
    
    if (!spinner || !error || !content) return;
    
    if (data && data.rows && data.rows.length > 0) {
      // Renderizado según sección
      if (section === 'overview') {
        content.innerHTML = renderOverviewCards(data.columns, data.rows);
      } else {
        // Limitar a 12 filas para activity y positions
        const limitedRows = data.rows.slice(0, 12);
        content.innerHTML = renderTable(data.columns, limitedRows);
      }
      content.classList.remove('hidden');
      content.hidden = false;
      spinner.hidden = true;
      spinner.classList.remove('hidden');
      spinner.style.display = 'none';
      error.hidden = true;
      // Enhanced logging
      console.log(`[WHALE][${section}] Spinner forcibly hidden. Spinner display:`, getComputedStyle(spinner).display, '| hidden:', spinner.hidden, '| class:', spinner.className);
      console.log(`[WHALE][${section}] Content display:`, getComputedStyle(content).display, '| hidden:', content.hidden, '| class:', content.className);
    } else {
      // No hay datos, mostrar error
      content.hidden = true;
      spinner.hidden = true;
      spinner.classList.remove('hidden');
      spinner.style.display = 'none';
      error.hidden = false;
      error.textContent = `Sin datos de ${section}.`;
      // Enhanced logging
      console.log(`[WHALE][${section}] Spinner forcibly hidden (no data). Spinner display:`, getComputedStyle(spinner).display, '| hidden:', spinner.hidden, '| class:', spinner.className);
      console.log(`[WHALE][${section}] Content display (no data):`, getComputedStyle(content).display, '| hidden:', content.hidden, '| class:', content.className);
    }
  }

  function fetchWhaleDataAndUpdate() {
    const url = '/api/market-intelligence';
    console.log('[WHALE] Starting fetch from:', url);
    
    // Solo mostrar spinners en la primera carga
    if (firstLoad) {
      const spinners = ['overview', 'activity', 'positions'].map(sec => 
        document.getElementById(`whale-${sec}-spinner`));
      spinners.forEach(spinner => {
        if (spinner) spinner.hidden = false;
      });
    }
    
    fetch(url)
      .then(r => {
        if (!r.ok) throw new Error(`Error del servidor: ${r.status}`);
        return r.json();
      })
      .then(data => {
        // Solo actualizar si es la primera carga o si los datos cambiaron
        const dataChanged = !lastWhaleData || JSON.stringify(data) !== JSON.stringify(lastWhaleData);
        
        if (firstLoad || dataChanged) {
          // Guardamos los datos para futuras comparaciones
          lastWhaleData = data;
          
          // Adaptar datos de whale_activity desde market-intelligence
          const mockWhaleOverview = {
            columns: ['Metric', 'Value'],
            rows: [
              ['Total Alerts', data.whale_activity?.alerts_count || 0],
              ['Last Alert', data.whale_activity?.last_alert || 'N/A'],
              ['Total Volume', data.whale_activity?.total_volume || '0']
            ]
          };
          
          setWhaleSection('overview', mockWhaleOverview);
          setWhaleSection('activity', mockWhaleOverview);
          setWhaleSection('positions', mockWhaleOverview);
          
          // Ya no es primera carga
          firstLoad = false;
          
          // Actualizar o inicializar Swiper
          setTimeout(initWhaleSwiper, 100);
          
          console.log('[WHALE] Data actualizada');
        } else {
          // Los datos no han cambiado, asegurarnos de que no haya spinners visibles
          ['overview', 'activity', 'positions'].forEach(sec => {
            const spinner = document.getElementById(`whale-${sec}-spinner`);
            if (spinner) spinner.hidden = true;
          });
          console.log('[WHALE] Sin cambios en los datos');
        }
      })
      .catch(err => {
        console.error('[WHALE] Error:', err);
        // Ocultar spinners y mostrar errores
        ['overview', 'activity', 'positions'].forEach(sec => {
          const spinner = document.getElementById(`whale-${sec}-spinner`);
          const error = document.getElementById(`whale-${sec}-error`);
          const content = document.getElementById(`whale-${sec}-content`);
          
          if (spinner) spinner.hidden = true;
          if (error) {
            error.hidden = false;
            error.textContent = `Error: ${err.message}`;
          }
          if (content) content.hidden = true;
        });
      });
  }

  // Iniciar la carga de datos
  fetchWhaleDataAndUpdate();
  
  // Actualizar cada 20 minutos (1200000 ms)
  setInterval(fetchWhaleDataAndUpdate, 1200000);

  // 🌊 FASE 3: Order Book Vivo y Funcional - Componente completamente real
  function updateOrderBook() {
    fetch('/api/book/binance')
      .then(r => r.json())
      .then(data => {
        if (data && data.bids && data.asks) {
          // Actualizar métricas del spread
          document.getElementById('order-book-spread').textContent = 
            data.spread ? `$${data.spread}` : '$--';
          document.getElementById('order-book-spread-percent').textContent = 
            data.spread_percent ? `${data.spread_percent}%` : '--%';
          
          // Actualizar volúmenes totales
          document.getElementById('total-bid-volume').textContent = 
            data.total_bid_volume ? data.total_bid_volume.toFixed(4) : '--';
          document.getElementById('total-ask-volume').textContent = 
            data.total_ask_volume ? data.total_ask_volume.toFixed(4) : '--';

          // Renderizar asks (vendedores) - ordenados de mayor a menor precio
          const asksContainer = document.getElementById('order-book-asks');
          asksContainer.innerHTML = data.asks
            .slice(0, 10)  // Top 10 asks
            .reverse()     // Mostrar precios más altos primero
            .map(([price, quantity]) => `
              <div class="flex justify-between text-xs bg-red-50 px-2 py-1 rounded">
                <span class="text-red-600 font-mono">${price.toFixed(2)}</span>
                <span class="text-gray-700">${quantity.toFixed(4)}</span>
              </div>
            `).join('');

          // Renderizar bids (compradores) - ordenados de mayor a menor precio  
          const bidsContainer = document.getElementById('order-book-bids');
          bidsContainer.innerHTML = data.bids
            .slice(0, 10)  // Top 10 bids
            .map(([price, quantity]) => `
              <div class="flex justify-between text-xs bg-green-50 px-2 py-1 rounded">
                <span class="text-green-600 font-mono">${price.toFixed(2)}</span>
                <span class="text-gray-700">${quantity.toFixed(4)}</span>
              </div>
            `).join('');

          console.log('✅ [ORDER_BOOK] Datos actualizados:', {
            spread: data.spread,
            bids: data.bids?.length,
            asks: data.asks?.length,
            source: data.source
          });
        } else {
          throw new Error('Datos de Order Book inválidos');
        }
      })
      .catch(err => {
        console.error('❌ [ORDER_BOOK] Error:', err);
        
        // Mostrar error en la interfaz
        ['order-book-asks', 'order-book-bids'].forEach(id => {
          const container = document.getElementById(id);
          container.innerHTML = `
            <div class="text-center text-gray-500 py-4">
              <div class="text-red-500">⚠️ Error cargando datos</div>
              <div class="text-xs">${err.message}</div>
            </div>
          `;
        });
        
        // Limpiar métricas
        document.getElementById('order-book-spread').textContent = 'Error';
        document.getElementById('order-book-spread-percent').textContent = 'Error';
        document.getElementById('total-bid-volume').textContent = 'Error';
        document.getElementById('total-ask-volume').textContent = 'Error';
      });
  }

  // Inicializar Order Book
  updateOrderBook();
  
  // Actualizar cada 3 segundos (datos en vivo)
  setInterval(updateOrderBook, 3000);
});