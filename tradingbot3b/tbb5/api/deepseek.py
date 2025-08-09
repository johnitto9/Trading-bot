# DEPRECATED: All AI integration is now handled by AIRiskAnalyzer in core.risk.ai_risk_analyzer.
# This file is not used and will be removed.
"""
# DEPRECATED: All AI integration is now handled by AIRiskAnalyzer in core.risk.ai_risk_analyzer.
# This file is not used and will be removed.

"""
Mock DeepSeek API module for testing.
"""

# import logging
# import json
# from typing import List, Dict, Any, Optional, Union

# # Setup logging
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger("deepseek_api")

# # DEPRECATED: All AI integration is now handled by AIRiskAnalyzer in core.risk.ai_risk_analyzer
# # class DeepSeekAPI:
    """
    # Mock client for DeepSeek R1 API interactions.
    """
    
    # def __init__(self):
        # """Initialize the mock API client."""
        # logger.info("Initializing Mock DeepSeekAPI")
        # self.model_name = "deepseek-r1-mock"
        # self.temperature = 0.7
        # self.max_tokens = 1000
        # self.top_p = 0.9
        """Initialize the mock API client."""
        # logger.info("Initializing Mock DeepSeekAPI")
        # self.model_name = "deepseek-r1-mock"
        # self.temperature = 0.7
        # self.max_tokens = 1000
        # self.top_p = 0.9
    
    # def generate_completion(self, messages: List[Dict[str, str]], 
                          # temperature: Optional[float] = None,
                          # max_tokens: Optional[int] = None,
                          # top_p: Optional[float] = None) -> Dict[str, Any]:
        """
        # Mock generation of completions.
        Mock generation of completions.
        
        Args:
            messages: List of message dictionaries (role, content)
            temperature: Sampling temperature 
            max_tokens: Maximum tokens to generate
            top_p: Top-p sampling parameter
            
        Returns:
            Mock API response
        """
        logger.info(f"[MOCK] Generating completion with {len(messages)} messages")
        
        # Extract the last user message
        last_message = ""
        for msg in reversed(messages):
            if msg["role"] == "user":
                last_message = msg["content"]
                break
        
        # Generate a mock response based on the user message
        mock_response = self._generate_mock_response(last_message)
        
        return {
            "id": "mock-completion-123456",
            "object": "chat.completion",
            "created": 1714000000,
            "model": self.model_name,
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": mock_response
                    },
                    "index": 0,
                    "finish_reason": "stop"
                }
            ],
            "usage": {
                "prompt_tokens": 150,
                "completion_tokens": 200,
                "total_tokens": 350
            }
        }
    
    def chat(self, user_message: str, chat_history: Optional[List[Dict[str, str]]] = None,
             temperature: Optional[float] = None) -> Dict[str, Any]:
        """
        Mock simple chat interface.
        
        Args:
            user_message: The user's message
            chat_history: Optional chat history
            temperature: Optional temperature override
            
        Returns:
            Mock response
        """
        logger.info(f"[MOCK] Chat with message: {user_message[:30]}...")
        
        # Generate a mock response
        mock_response = self._generate_mock_response(user_message)
        
        return {
            "message": mock_response,
            "model": self.model_name
        }
    
    def generate_embeddings(self, texts: List[str]) -> Dict[str, Any]:
        """
        Mock embeddings generation.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            Mock embedding response
        """
        logger.info(f"[MOCK] Generating embeddings for {len(texts)} texts")
        
        # Return mock embeddings
        return {
            "embeddings": [[0.1, 0.2, 0.3] for _ in texts],
            "model": self.model_name
        }
    
    def _generate_mock_response(self, message: str) -> str:
        """
        Generate a mock response based on the user message.
        
        Args:
            message: User message
            
        Returns:
            Mock response text
        """
        # Generate different responses based on keywords in the message
        if "market" in message.lower() or "análisis" in message.lower():
            return "Los mercados muestran una tendencia alcista con soporte en niveles clave. El volumen ha aumentado un 15% en las últimas 24 horas, lo que sugiere un interés creciente de los compradores."
        
        elif "risk" in message.lower() or "riesgo" in message.lower():
            return "El perfil de riesgo actual es moderado. Se recomienda mantener stop loss en niveles de soporte clave y limitar la exposición a un máximo del 2% del capital por operación."
        
        elif "strategy" in message.lower() or "estrategia" in message.lower():
            return "La estrategia de seguimiento de tendencia muestra los mejores resultados en las condiciones actuales. Considere entradas en retrocesos a medias móviles clave."
        
        else:
            return "He analizado los datos proporcionados y recomiendo mantener las posiciones actuales mientras se monitorea la volatilidad del mercado. Los indicadores técnicos muestran señales mixtas pero con tendencia positiva."