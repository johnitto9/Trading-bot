import os
import logging
import json
import time
from typing import List, Dict, Any, Optional, Union

from config import config
from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from database.chroma_db import ChromaDBManager
from core.searcher import FileSearcher

logger = logging.getLogger("localsearch.api.rag")

class RAGSystem:
    """
    Retrieval-Augmented Generation system that combines file search with
    AI-powered responses using the DeepSeek R1 model.
    """
    
    def __init__(self, db_manager: ChromaDBManager, searcher: FileSearcher):
        self.db_manager = db_manager
        self.searcher = searcher
        self.ai_client = AIRiskAnalyzer()
        self.config = config
    
    def query(self, query: str, chat_history: Optional[List[Dict[str, str]]] = None,
             k: int = 5, threshold: float = 0.3) -> Dict[str, Any]:
        """
        Process a query using RAG to retrieve context and generate a response.
        
        Args:
            query: User's query text
            chat_history: Optional chat history for context
            k: Number of documents to retrieve
            threshold: Similarity threshold for retrieval
            
        Returns:
            Dictionary with AI response and retrieved context
        """
        start_time = time.time()
        
        # Step 1: Retrieve relevant documents
        search_results = self.searcher.search(
            query=query,
            limit=k,
            threshold=threshold
        )
        
        # Step 2: Prepare context from retrieved documents
        context = self._prepare_context(search_results)
        
        # Step 3: Construct prompt with context
        messages = self._construct_prompt(query, context, chat_history)
        
        # Step 4: Generate AI response
        response = self.ai_client.generate_completion(messages=messages)
        
        if "error" in response:
            return {
                "error": response["error"],
                "query": query,
                "retrieved_docs": search_results
            }
        
        # Step 5: Extract and format the response
        try:
            ai_message = response["choices"][0]["message"]["content"]
            
            # Calculate timing
            duration = time.time() - start_time
            
            return {
                "response": ai_message,
                "query": query,
                "retrieved_docs": search_results,
                "duration": duration,
                "model": self.ai_client.model_name
            }
        except (KeyError, IndexError) as e:
            logger.error(f"Error extracting response: {str(e)}")
            return {
                "error": "Failed to extract response from API result",
                "query": query,
                "retrieved_docs": search_results
            }
    
    def _prepare_context(self, search_results: List[Dict]) -> str:
        """
        Prepare context from search results for the AI prompt.
        
        Args:
            search_results: List of search result documents
            
        Returns:
            Formatted context string
        """
        if not search_results:
            return "No relevant documents found."
        
        context_parts = []
        for i, doc in enumerate(search_results):
            # Format document information
            file_name = doc.get("file_name", "Unknown")
            file_path = doc.get("file_path", "Unknown")
            score = doc.get("score", 0.0)
            content = doc.get("content_preview", "")
            
            if not content and "metadata" in doc:
                # Try to get content from another field
                content = doc.get("text", "")
            
            # Add document to context
            context_parts.append(f"Document {i+1}: {file_name} (Relevance: {score:.2f})")
            context_parts.append(f"Path: {file_path}")
            context_parts.append(f"Content: {content}")
            context_parts.append("-" * 40)
        
        return "\n".join(context_parts)
    
    def _construct_prompt(self, query: str, context: str, 
                        chat_history: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
        """
        Construct a prompt with system instructions, chat history, and retrieved context.
        
        Args:
            query: User's query
            context: Retrieved document context
            chat_history: Optional chat history
            
        Returns:
            List of message dictionaries for the AI
        """
        # Start with system message
        system_prompt = """Eres un asistente de IA con acceso a un sistema de búsqueda de archivos local.
Al responder preguntas, utiliza el contexto de documentos recuperados proporcionado a continuación para informar tus respuestas.
Si la respuesta se encuentra en el contexto, proporciona la respuesta y cita los documentos fuente.
Si la respuesta no se encuentra en el contexto, utiliza tu conocimiento general pero indícalo claramente.
Sé siempre útil, preciso y claro en tus respuestas.

Cuando te refieras a documentos, utiliza sus números y nombres de archivo, por ejemplo: "Según el Documento 1 (ejemplo.txt), ..."

IMPORTANTE: Todas tus respuestas deben estar en español.
"""
        
        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        # Add chat history if provided
        if chat_history:
            messages.extend(chat_history)
        
        # Add context and query
        user_message = f"""Consulta: {query}

Contexto Recuperado:
{context}

Basándote en el contexto anterior, por favor responde a mi consulta: {query}"""
        
        messages.append({"role": "user", "content": user_message})
        
        return messages
    
    def chat_with_files(self, query: str, conversation_id: Optional[str] = None, 
                     history: Optional[List[Dict[str, str]]] = None,
                     context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Maintain a conversation with context about user's files.
        
        Args:
            query: User's query or message
            conversation_id: Optional conversation ID for history tracking
            history: Optional chat history for context
            context: Optional context data (e.g., specific file information)
            
        Returns:
            Response with AI message and conversation tracking
        """
        # In a real implementation, you would:
        # 1. Retrieve conversation history from a database using conversation_id
        # 2. Process the query with RAG
        # 3. Save the updated conversation to the database
        # 4. Return the response
        
        # Use provided context if available
        if context:
            # Prepare specific context for the query
            specific_context = self._prepare_specific_context(context)
            
            # Create a custom message list with the specific context
            messages = self._construct_prompt(query, specific_context, history)
            
            # Generate response using the AI client directly
            response = self.ai_client.generate_completion(messages=messages)
            
            if "error" in response:
                return {
                    "error": response["error"],
                    "query": query,
                    "retrieved_docs": [context]  # Use the provided context as the retrieved doc
                }
            
            try:
                ai_message = response["choices"][0]["message"]["content"]
                
                return {
                    "response": ai_message,
                    "query": query,
                    "retrieved_docs": [context],  # Use the provided context as the retrieved doc
                    "model": self.ai_client.model_name
                }
            except (KeyError, IndexError) as e:
                logger.error(f"Error extracting response: {str(e)}")
                return {
                    "error": "Failed to extract response from API result",
                    "query": query,
                    "retrieved_docs": [context]
                }
        else:
            # For queries without specific context, use the standard RAG query
            return self.query(query, history)
            
    def _prepare_specific_context(self, context_data: Dict[str, Any]) -> str:
        """
        Format specific context data (e.g., from a search result)
        
        Args:
            context_data: Dictionary with information about a specific file
            
        Returns:
            Formatted context string
        """
        parts = []
        
        # Format file information
        file_name = context_data.get("file_name", "Unknown")
        file_path = context_data.get("file_path", "Unknown")
        file_type = context_data.get("file_type", "Unknown")
        content = context_data.get("content_preview", "")
        
        # Build context
        parts.append(f"Documento: {file_name}")
        parts.append(f"Ruta: {file_path}")
        parts.append(f"Tipo: {file_type}")
        parts.append(f"Contenido del archivo: {content}")
        
        return "\n".join(parts)