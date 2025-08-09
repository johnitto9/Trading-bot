"""
Mock knowledge base para DeepSeek R1.
Versión simplificada para pruebas.
"""

import logging
from typing import Dict, List, Any, Optional, Union
import json
import os

# Configuración del logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('knowledge_base')

class TradingKnowledgeBase:
    """
    Mock base de conocimiento para análisis de trading.
    """
    
    def __init__(self, db_path: str = "./trading_db"):
        """Inicializa la base de conocimientos simulada."""
        logger.info("Inicializando TradingKnowledgeBase MOCK")
        self.config = {}
        self.db_path = db_path
        
    async def query(self, 
                    query_text: str, 
                    strategy_name: Optional[str] = None,
                    n_results: int = 5) -> List[Dict[str, Any]]:
        """
        Mock consulta a la base de conocimientos.
        
        Args:
            query_text: Texto de la consulta
            strategy_name: Nombre de la estrategia opcional
            n_results: Número de resultados a devolver
            
        Returns:
            Lista de resultados simulados
        """
        logger.info(f"[MOCK] Consultando base de conocimientos: '{query_text[:50]}...'")
        
        # Generar respuestas simuladas
        results = []
        for i in range(min(n_results, 5)):
            results.append({
                "id": f"doc{i+1}",
                "content": f"Este es un documento simulado para la consulta: {query_text[:20]}...",
                "metadata": {
                    "source": f"trading_knowledge_{i+1}.txt",
                    "relevance": 0.9 - (i * 0.1),
                    "strategy": strategy_name or "general",
                    "category": "market_analysis" if i % 2 == 0 else "technical_indicators"
                }
            })
        
        return results
    
    def add_market_pattern(self, pattern_data, pattern_type, symbol, timeframe, metadata=None):
        """Mock add market pattern"""
        logger.info(f"[MOCK] Adding market pattern: {pattern_type}")
        return "mock_pattern_id"
    
    def find_similar_patterns(self, current_pattern, symbol=None, pattern_type=None, n_results=5):
        """Mock find similar patterns"""
        logger.info(f"[MOCK] Finding similar patterns")
        return []
    
    def store_trading_decision(self, decision_data, market_context, outcome=None):
        """Mock store trading decision"""
        logger.info(f"[MOCK] Storing trading decision")
        return "mock_decision_id"
    
    def find_similar_decisions(self, market_context, symbol=None, strategy=None, n_results=5):
        """Mock find similar decisions"""
        logger.info(f"[MOCK] Finding similar decisions")
        return []
    
    def store_market_analysis(self, analysis_data, symbol, timeframe, analysis_type="technical"):
        """Mock store market analysis"""
        logger.info(f"[MOCK] Storing market analysis")
        return "mock_analysis_id"
    
    def store_market_event(self, event_data, event_type, symbol, severity="medium"):
        """Mock store market event"""
        logger.info(f"[MOCK] Storing market event")
        return "mock_event_id"
    
    def update_trading_decision_outcome(self, decision_id, outcome):
        """Mock update trading decision outcome"""
        logger.info(f"[MOCK] Updating trading decision outcome")
        return True
    
    def get_recent_analyses(self, symbol=None, timeframe=None, limit=10):
        """Mock get recent analyses"""
        logger.info(f"[MOCK] Getting recent analyses")
        return []
    
    def get_decision_statistics(self, symbol=None, strategy=None, days=30):
        """Mock get decision statistics"""
        logger.info(f"[MOCK] Getting decision statistics")
        return {
            "total_decisions": 10,
            "successful_decisions": 7,
            "failed_decisions": 3,
            "pending_decisions": 0,
            "total_profit_loss": 250.0,
            "action_distribution": {"BUY": 6, "SELL": 4, "HOLD": 0},
            "confidence_avg": 0.75,
            "profit_factor": 2.5,
            "win_rate": 70.0
        }
    
    async def add_knowledge(self, content, metadata):
        """Mock add knowledge"""
        logger.info(f"[MOCK] Adding knowledge")
        return "mock_doc_id"
    
    async def cleanup(self):
        """Limpia los recursos."""
        logger.info("[MOCK] Limpiando recursos de TradingKnowledgeBase")


# Instancia singleton de la base de conocimiento
trading_knowledge_base = TradingKnowledgeBase(db_path="./chroma_db/trading")