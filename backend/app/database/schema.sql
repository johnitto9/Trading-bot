-- Schema para la plataforma de análisis quant
-- Integrado con el sistema existente de trading bot

CREATE TABLE IF NOT EXISTS trades (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    trade_type VARCHAR(4) NOT NULL, -- 'BUY' o 'SELL'
    price NUMERIC(20, 8) NOT NULL,
    quantity NUMERIC(20, 8) NOT NULL,
    pnl NUMERIC(20, 8),
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    backtest_id VARCHAR(50),
    strategy VARCHAR(100),
    risk_score NUMERIC(5, 2)
);

CREATE TABLE IF NOT EXISTS whale_alerts (
    id SERIAL PRIMARY KEY,
    tx_hash VARCHAR(100) UNIQUE,
    symbol VARCHAR(20),
    amount_usd NUMERIC(20, 2),
    alert_type VARCHAR(50), -- ej: 'EXCHANGE_INFLOW', 'LARGE_TRANSFER'
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    source VARCHAR(50) DEFAULT 'coinglass'
);

CREATE TABLE IF NOT EXISTS market_intelligence (
    id SERIAL PRIMARY KEY,
    fear_greed_value INTEGER,
    sentiment_score NUMERIC(5, 2),
    risk_assessment VARCHAR(20), -- 'BAJO', 'MEDIO', 'ALTO'
    whale_activity_summary TEXT,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS backtest_results (
    id VARCHAR(50) PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    strategy VARCHAR(100),
    total_pnl NUMERIC(20, 8),
    total_trades INTEGER,
    win_rate NUMERIC(5, 2),
    max_drawdown NUMERIC(5, 2),
    sharpe_ratio NUMERIC(8, 4),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    status VARCHAR(20) DEFAULT 'RUNNING'
);

-- Índices para optimizar consultas
CREATE INDEX IF NOT EXISTS idx_trades_backtest_id ON trades(backtest_id);
CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp);
CREATE INDEX IF NOT EXISTS idx_whale_alerts_timestamp ON whale_alerts(timestamp);
CREATE INDEX IF NOT EXISTS idx_whale_alerts_symbol ON whale_alerts(symbol);