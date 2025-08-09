import os
import time
import logging
import uuid
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel

from config import config, AppConfig, save_config_to_file
from core.scanner import FileScanner
from core.indexer import FileIndexer
from core.searcher import FileSearcher
from database.chroma_db import ChromaDBManager
from core.risk.ai_risk_analyzer import AIRiskAnalyzer
from api.rag import RAGSystem

logger = logging.getLogger("localsearch.api.routes")

# Define API models
class SearchQuery(BaseModel):
    query: str
    filters: Optional[Dict] = None
    limit: Optional[int] = None
    threshold: Optional[float] = None
    layer: Optional[int] = 1  # Default to layer 1 (quick search)

class ChatQuery(BaseModel):
    query: str
    conversation_id: Optional[str] = None
    session_id: Optional[str] = None  # For session-specific chats
    history: Optional[List[Dict[str, str]]] = None
    context: Optional[Dict[str, Any]] = None

class IndexRequest(BaseModel):
    folders: List[str]
    incremental: bool = True
    heuristic_only: bool = False  # For quick heuristic analysis

class ConfigUpdateRequest(BaseModel):
    config: Dict[str, Any]

class SearchSession(BaseModel):
    id: str
    title: str
    query: str
    results: List[Dict[str, Any]]
    created_at: float
    updated_at: float

# Initialize components
try:
    # First try to initialize with existing database
    db_manager = ChromaDBManager(reset_db=False)
    if db_manager.client is None:
        # If client initialization failed, try with a reset database
        logger.info("Database initialization failed. Trying with reset...")
        db_manager = ChromaDBManager(reset_db=True)
    
    # Initialize other components that depend on ChromaDB
    searcher = FileSearcher(db_manager)
    scanner = FileScanner()
    indexer = FileIndexer(db_manager)
    ai_analyzer = AIRiskAnalyzer()
    rag = RAGSystem(db_manager, searcher)
except Exception as e:
    # Final fallback to create a minimal working set of components
    logger.error(f"Complete initialization failed: {str(e)}")
    logger.warning("Creating minimal components for API to start")
    
    # Create minimal components that don't rely on advanced functionality
    db_manager = ChromaDBManager(reset_db=False)  # Already tries in-memory fallback
    searcher = FileSearcher(db_manager)
    scanner = FileScanner()
    indexer = FileIndexer(db_manager)
    ai_analyzer = AIRiskAnalyzer()
    rag = RAGSystem(db_manager, searcher)

# Create router
router = APIRouter(prefix="/api")

# Define dependencies
def get_db_manager():
    return db_manager

def get_searcher():
    return searcher

def get_indexer():
    return indexer

def get_scanner():
    return scanner

def get_rag():
    return rag

# Define routes
@router.get("/status")
async def get_status():
    """Get the application status."""
    try:
        stats = db_manager.get_collection_stats()
        return {
            "status": "ok",
            "version": "1.0.0",
            "index_stats": stats
        }
    except Exception as e:
        logger.error(f"Error getting status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/search")
async def search(query: SearchQuery, searcher: FileSearcher = Depends(get_searcher)):
    """Search for files based on query."""
    try:
        results = searcher.search(
            query=query.query,
            filters=query.filters,
            limit=query.limit,
            threshold=query.threshold
        )
        return {
            "query": query.query,
            "results": results,
            "count": len(results)
        }
    except Exception as e:
        logger.error(f"Error searching: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/quick-search")
async def quick_search(q: str = Query(...), limit: int = Query(5), 
                      searcher: FileSearcher = Depends(get_searcher)):
    """Quick search for autosuggestions."""
    try:
        results = searcher.quick_search(query=q, limit=limit)
        return {
            "query": q,
            "results": results,
            "count": len(results)
        }
    except Exception as e:
        logger.error(f"Error in quick search: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/chat")
async def chat(query: ChatQuery, rag_system: RAGSystem = Depends(get_rag)):
    """Chat with the AI about files."""
    try:
        response = rag_system.chat_with_files(
            query=query.query,
            conversation_id=query.conversation_id,
            history=query.history,
            context=query.context
        )
        return response
    except Exception as e:
        logger.error(f"Error in chat: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/index")
async def index_folders(request: IndexRequest, indexer: FileIndexer = Depends(get_indexer)):
    """Index folders for search."""
    try:
        count = indexer.index_folders(
            folders=request.folders,
            incremental=request.incremental
        )
        return {
            "message": f"Indexed {count} documents",
            "folders": request.folders,
            "incremental": request.incremental
        }
    except Exception as e:
        logger.error(f"Error indexing folders: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/folders")
async def get_watched_folders():
    """Get the list of folders being watched."""
    return {
        "folders": config.watched_folders
    }

@router.post("/folders")
async def update_watched_folders(folders: List[str] = Body(...)):
    """Update the list of watched folders."""
    try:
        # Update config
        config.watched_folders = folders
        
        # Save to config file
        config_file = os.path.join(os.path.expanduser("~"), ".localsearch", "config.json")
        save_config_to_file(config, config_file)
        
        return {
            "message": "Folders updated successfully",
            "folders": folders
        }
    except Exception as e:
        logger.error(f"Error updating folders: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/config")
async def get_config():
    """Get the current configuration."""
    # Convert config to dict for JSON serialization
    return config.dict()

@router.post("/config")
async def update_config(request: ConfigUpdateRequest):
    """Update configuration settings."""
    try:
        # Update config
        for key, value in request.config.items():
            if hasattr(config, key):
                setattr(config, key, value)
        
        # Save to config file
        config_file = os.path.join(os.path.expanduser("~"), ".localsearch", "config.json")
        save_config_to_file(config, config_file)
        
        return {
            "message": "Configuration updated successfully",
            "config": config.dict()
        }
    except Exception as e:
        logger.error(f"Error updating config: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# New endpoints for search sessions
@router.post("/sessions")
async def create_session(query: SearchQuery, searcher: FileSearcher = Depends(get_searcher)):
    """Create a new search session with automatic layered search."""
    try:
        session_id = str(uuid.uuid4())
        current_time = time.time()
        
        # Create a temporary loading session to indicate progress
        loading_session = {
            "id": session_id,
            "title": query.query,
            "query": query.query,
            "results": [],
            "created_at": current_time,
            "updated_at": current_time,
            "status": "loading",
            "message": "Analizando archivos...",
            "layer": 0,
            "auto_progress": True
        }
        
        # Ensure the sessions list exists in config
        if not hasattr(config, 'search_sessions'):
            config.search_sessions = []
        
        # Add the loading session to the list
        config.search_sessions.append(loading_session)
        
        # Execute all three layers in sequence, automatically progressing
        logger.info(f"Starting layered search for query: {query.query}")
        
        # Layer 1: Quick file name search
        layer1_results = searcher.quick_search(
            query=query.query,
            limit=query.limit or 30  # Get more results for better coverage
        )
        logger.info(f"Layer 1 search completed with {len(layer1_results)} results")
        
        # Update loading message
        for s in config.search_sessions:
            if s["id"] == session_id:
                s["message"] = "Examinando archivos (primera capa)..."
                s["layer"] = 1
                break
        
        # Layer 2: Examine the first few tokens of matching files
        layer2_results = searcher.search(
            query=query.query,
            filters=query.filters,
            limit=query.limit or 30,  # Get more results for better coverage
            threshold=query.threshold or 0.2,  # Lower threshold for better recall
            shallow_only=True  # Only examine beginnings of files
        )
        logger.info(f"Layer 2 search completed with {len(layer2_results)} results")
        
        # Update loading message
        for s in config.search_sessions:
            if s["id"] == session_id:
                s["message"] = "Examinando archivos (segunda capa)..."
                s["layer"] = 2
                break
        
        # Layer 3: Full semantic search
        layer3_results = searcher.search(
            query=query.query,
            filters=query.filters,
            limit=query.limit or 30,  # Get more results for better coverage
            threshold=query.threshold or 0.3
        )
        logger.info(f"Layer 3 search completed with {len(layer3_results)} results")
        
        # Combine results from all layers, removing duplicates
        combined_results = []
        file_paths = set()
        
        # Process results from all layers, prioritizing by layer
        for result in layer3_results + layer2_results + layer1_results:  # Process higher-quality results first
            file_path = result.get("file_path", "")
            if not file_path or file_path in file_paths:
                continue
                
            # Use the highest score if the same file appears in multiple layers
            existing_idx = -1
            for idx, existing in enumerate(combined_results):
                if existing["file_path"] == file_path:
                    existing_idx = idx
                    break
            
            if existing_idx >= 0:
                # Keep the higher score
                if result.get("score", 0) > combined_results[existing_idx].get("score", 0):
                    combined_results[existing_idx] = result
            else:
                combined_results.append(result)
                file_paths.add(file_path)
        
        # Make sure all results have a score, providing higher default scores for exact matches
        for result in combined_results:
            if "score" not in result or result["score"] is None:
                file_name = os.path.basename(result.get("file_path", ""))
                if file_name and file_name.lower() == query.query.lower():
                    result["score"] = 0.9  # High default score for exact name matches
                else:
                    result["score"] = 0.1  # Low default score for other matches
        
        # Sort results by relevance score
        combined_results.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        # Create final session with combined results from all layers
        session = {
            "id": session_id,
            "title": query.query,
            "query": query.query,
            "results": combined_results,
            "created_at": current_time,
            "updated_at": time.time(),  # Update the time to show actual completion time
            "status": "completed",
            "layer": 3,  # Always mark as full search
            "auto_progress": True,
            "total_results": len(combined_results),
            "search_duration": time.time() - current_time
        }
        
        # Replace the loading session with the completed session
        for i, s in enumerate(config.search_sessions):
            if s["id"] == session_id:
                config.search_sessions[i] = session
                break
        
        # Return the completed session
        return session
    except Exception as e:
        logger.error(f"Error creating session: {str(e)}")
        # Update the session to show error
        for s in config.search_sessions:
            if s["id"] == session_id:
                s["status"] = "error"
                s["message"] = f"Error: {str(e)}"
                break
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions")
async def get_sessions():
    """Get all search sessions."""
    try:
        # Return sessions from memory storage
        if not hasattr(config, 'search_sessions'):
            config.search_sessions = []
        
        return config.search_sessions
    except Exception as e:
        logger.error(f"Error getting sessions: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """Get a specific search session."""
    try:
        if not hasattr(config, 'search_sessions'):
            config.search_sessions = []
            
        session = next((s for s in config.search_sessions if s["id"] == session_id), None)
        
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
            
        return session
    except Exception as e:
        logger.error(f"Error getting session: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a search session."""
    try:
        if not hasattr(config, 'search_sessions'):
            config.search_sessions = []
            
        config.search_sessions = [s for s in config.search_sessions if s["id"] != session_id]
        
        return {"message": "Session deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting session: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/heuristic-analysis")
async def perform_heuristic_analysis(request: IndexRequest, scanner: FileScanner = Depends(get_scanner)):
    """Perform a quick heuristic analysis of folders without full indexing."""
    try:
        logger.info(f"Starting heuristic analysis for folders: {request.folders}")
        
        # Ensure .cube extension is in supported extensions
        if ".cube" not in scanner.supported_extensions:
            scanner.supported_extensions.add(".cube")
            logger.info("Added .cube to supported extensions")
        
        # Perform quick file scan with enhanced detection for .cube files
        results = scanner.analyze_folders_heuristic(request.folders)
        
        # Additional check specifically for .cube files
        all_files = scanner.scan_folders(request.folders, show_progress=False)
        cube_files = [f for f in all_files if os.path.splitext(f["path"])[1].lower() == ".cube"]
        
        if cube_files and results.get("total_files", 0) == 0:
            # If we found .cube files but they weren't included in the results, fix it
            logger.info(f"Detected {len(cube_files)} .cube files that were missing from the analysis")
            
            # Update results with the cube files
            results["total_files"] = len(cube_files)
            results["file_types"] = [{"type": "cube", "count": len(cube_files), "percentage": 100.0}]
            
            # Add recommendations for the cube files
            cube_names = ", ".join([os.path.basename(f["path"]) for f in cube_files[:5]])
            if len(cube_files) > 5:
                cube_names += f" y {len(cube_files) - 5} más"
                
            # Make sure recommendations exist
            if "recommendations" not in results:
                results["recommendations"] = []
                
            results["recommendations"].append(f"Se encontraron {len(cube_files)} archivos LUT (.cube): {cube_names}. Puedes buscarlos con 'lut' o '.cube' o 'extension cube'.")
            
            # Update file types
            file_types = {}
            for f in cube_files:
                file_type = os.path.splitext(f["path"])[1].lower().lstrip(".")
                if file_type in file_types:
                    file_types[file_type] += 1
                else:
                    file_types[file_type] = 1
                    
            # Convert to the format used in results
            results["file_types"] = [
                {"type": t, "count": c, "percentage": (c / len(cube_files)) * 100}
                for t, c in file_types.items()
            ]
        
        # Add folder data to watched folders if not already present
        current_folders = config.watched_folders
        new_folders = []
        for folder in request.folders:
            if folder not in current_folders:
                new_folders.append(folder)
        
        if new_folders:
            config.watched_folders = current_folders + new_folders
            # Save to config file
            config_file = os.path.join(os.path.expanduser("~"), ".localsearch", "config.json")
            save_config_to_file(config, config_file)
            logger.info(f"Added {len(new_folders)} new folders to watched folders")
        
        return results
    except Exception as e:
        logger.error(f"Error in heuristic analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))