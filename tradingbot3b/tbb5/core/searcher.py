import os
import time
import logging
import re
from typing import List, Dict, Any, Optional, Tuple, Union
from collections import defaultdict

from config import config
from database.chroma_db import ChromaDBManager

# Import our new Whoosh search engine
try:
    from database.whoosh_db import WhooshDBManager
    WHOOSH_AVAILABLE = True
except ImportError:
    WHOOSH_AVAILABLE = False
    logging.warning("Whoosh search engine not available. Some search features will be limited.")

logger = logging.getLogger("localsearch.searcher")

class FileSearcher:
    """
    Enhanced searcher that combines multiple search engines for better results.
    Performs filename and content-based searches using both vector and traditional search.
    """
    
    def __init__(self, db_manager: ChromaDBManager):
        self.config = config.search
        self.db_manager = db_manager
        self.max_results = self.config.max_results
        self.similarity_threshold = self.config.similarity_threshold
        self.include_content = self.config.include_content
        self.include_metadata = self.config.include_metadata
        
        # Cache for recent searches
        self.search_cache = {}
        self.cache_limit = 20
        
        # Initialize Whoosh search engine if available
        self.whoosh_db = None
        if WHOOSH_AVAILABLE:
            try:
                self.whoosh_db = WhooshDBManager(reset_db=False)
                logger.info("Whoosh search engine initialized successfully")
            except Exception as e:
                logger.error(f"Error initializing Whoosh search engine: {str(e)}")
                self.whoosh_db = None
        
    def search(self, query: str, filters: Optional[Dict] = None,
               limit: Optional[int] = None, threshold: Optional[float] = None,
               shallow_only: bool = False) -> List[Dict]:
        """
        Perform a hybrid search combining filename and content searches.
        
        Args:
            query: The search query string
            filters: Optional filters to apply (file_type, date_range, etc.)
            limit: Maximum number of results (overrides config)
            threshold: Similarity threshold (overrides config)
            shallow_only: If True, only examine the beginning of documents (layer 2 search)
            
        Returns:
            List of search results with metadata and relevance scores
        """
        # Check cache first
        cache_key = f"{query}_{str(filters)}_{str(limit)}_{str(threshold)}_{shallow_only}"
        if cache_key in self.search_cache:
            logger.debug(f"Cache hit for query: {query}")
            return self.search_cache[cache_key]
        
        start_time = time.time()
        results = self._hybrid_search(query, filters, limit, threshold, shallow_only)
        duration = time.time() - start_time
        
        logger.info(f"Search completed in {duration:.4f}s for query: '{query}'")
        logger.info(f"Found {len(results)} results")
        
        # Update cache
        self.search_cache[cache_key] = results
        if len(self.search_cache) > self.cache_limit:
            # Remove oldest entry
            oldest_key = next(iter(self.search_cache))
            self.search_cache.pop(oldest_key)
        
        return results
    
    def _hybrid_search(self, query: str, filters: Optional[Dict] = None,
                       limit: Optional[int] = None, threshold: Optional[float] = None,
                       shallow_only: bool = False) -> List[Dict]:
        """
        Perform a hybrid search combining multiple search approaches:
        1. Vector database search (ChromaDB)
        2. Full-text search (Whoosh)
        3. Filename matching enhancements
        
        Args:
            query: The search query string
            filters: Optional filters to apply
            limit: Maximum number of results
            threshold: Similarity threshold
            shallow_only: If True, only examine the beginning of documents (layer 2 search)
        """
        limit = limit or self.max_results
        threshold = threshold or self.similarity_threshold
        start_time = time.time()
        
        # Step 1: Perform semantic search using ChromaDB
        semantic_results = self.db_manager.similarity_search(
            query=query,
            filters=filters,
            k=limit * 2,  # Get more results than needed for hybrid scoring
            threshold=threshold
        )
        logger.debug(f"ChromaDB search returned {len(semantic_results)} results in {time.time() - start_time:.4f}s")
        
        # Step 2: If Whoosh is available, perform full-text search as well
        whoosh_results = []
        if self.whoosh_db is not None:
            whoosh_start_time = time.time()
            try:
                # More results than needed for hybrid scoring
                whoosh_results = self.whoosh_db.search(
                    query_text=query,
                    filters=filters,
                    limit=limit * 2
                )
                logger.debug(f"Whoosh search returned {len(whoosh_results)} results in {time.time() - whoosh_start_time:.4f}s")
            except Exception as e:
                logger.error(f"Error in Whoosh search: {str(e)}")
        
        # Step 3: Combine results from both search engines
        combined_results = []
        
        # First, add all ChromaDB results
        combined_results.extend(semantic_results)
        
        # Then, add Whoosh results that aren't already in the combined results
        if whoosh_results:
            # Track paths we've already seen
            seen_paths = {result["metadata"]["file_path"] for result in semantic_results}
            
            for result in whoosh_results:
                file_path = result["file_path"]
                # Only add if not already in results
                if file_path not in seen_paths:
                    # Convert Whoosh format to ChromaDB format for compatibility
                    combined_results.append({
                        "text": result.get("content_preview", ""),
                        "metadata": {
                            "file_path": file_path,
                            "file_name": result["file_name"],
                            "file_type": result["file_type"],
                            "file_size": result["size"],
                            "modified_time": result["modified_time"]
                        },
                        "score": result["score"]
                    })
                    seen_paths.add(file_path)
        
        # Step 4: Process and enhance the combined results
        results = self._process_search_results(query, combined_results, filters, limit, shallow_only)
        
        logger.debug(f"Total hybrid search took {time.time() - start_time:.4f}s with {len(results)} final results")
        return results
    
    def _process_search_results(self, query: str, semantic_results: List[Dict], 
                               filters: Optional[Dict], limit: int, 
                               shallow_only: bool = False) -> List[Dict]:
        """
        Process and organize search results.
        - Group by file
        - Sort by relevance
        - Apply file name matching boost
        - Format results
        
        Args:
            query: The search query string
            semantic_results: Raw semantic search results
            filters: Any filters to apply
            limit: Maximum number of results
            shallow_only: If True, only examine the beginning of documents (layer 2 search)
        """
        # Group results by file
        file_groups = defaultdict(list)
        for result in semantic_results:
            file_path = result["metadata"]["file_path"]
            file_groups[file_path].append(result)
        
        # Score each file based on chunks and filename matching
        file_scores = []
        
        for file_path, chunks in file_groups.items():
            file_name = os.path.basename(file_path)
            
            # Calculate average chunk score
            avg_score = sum(chunk.get("score", 0) for chunk in chunks) / len(chunks)
            
            # Check for filename match and boost score
            name_match_score = self._calculate_name_match_score(query, file_name)
            
            # Combine scores with appropriate weighting
            # For shallow search, give more weight to filename matches
            if shallow_only:
                combined_score = (avg_score * 0.5) + (name_match_score * 0.5)
            else:
                combined_score = (avg_score * 0.7) + (name_match_score * 0.3)
            
            # Get the most relevant chunk
            best_chunk = max(chunks, key=lambda x: x.get("score", 0))
            
            # Get file extension for metadata and color assignment
            file_ext = best_chunk["metadata"]["file_type"].lower()
            
            # Determine the relevance weight and color from the glosario
            from utils.file_utils import FILE_EXTENSIONS_GLOSARIO, FileContentExtractor
            
            # Base relevance weight on file type (default to 0.5 if not found)
            type_weight = 0.5
            if file_ext in FILE_EXTENSIONS_GLOSARIO:
                type_weight = FILE_EXTENSIONS_GLOSARIO[file_ext].get("relevance_weight", 0.5)
            
            # Calculate final score considering both match quality and file type relevance
            final_score = combined_score * 0.8 + type_weight * 0.2
            
            # Get the color corresponding to this relevance score
            relevance_color = FileContentExtractor.get_relevance_color(final_score)
            
            # Create result object with enhanced relevance information
            result = {
                "file_path": file_path,
                "file_name": file_name,
                "file_type": best_chunk["metadata"]["file_type"],
                "score": final_score,  # Use enhanced score
                "matches": len(chunks),
                "modified_time": best_chunk["metadata"]["modified_time"],
                "size": best_chunk["metadata"]["file_size"],
                "search_layer": 2 if shallow_only else 3,  # Indicate search layer in result
                "relevance_color": relevance_color,  # Add color for frontend display
                "relevance_percentage": int(final_score * 100)  # Convert to percentage for display
            }
            
            # Include content preview if requested
            if self.include_content:
                # For shallow search, only include the beginning of the text
                if shallow_only:
                    result["content_preview"] = best_chunk["text"][:150] + "..."
                else:
                    result["content_preview"] = best_chunk["text"][:200] + "..."
            
            # Include metadata if requested
            if self.include_metadata:
                result["metadata"] = best_chunk["metadata"]
            
            file_scores.append(result)
        
        # Sort results by score and apply limit
        file_scores.sort(key=lambda x: x["score"], reverse=True)
        return file_scores[:limit]
    
    def _calculate_name_match_score(self, query: str, file_name: str) -> float:
        """
        Calculate a score for how well the file name matches the query.
        
        Enhanced scoring system that integrates with the extension glosario:
        - Exact match on full filename: 1.0
        - Exact match on name part (without extension): 0.95
        - Exact match on extension: 0.9
        - Exact name match with "extension" keyword in query: 0.97
        - Contains all query terms: 0.6-0.8
        - Contains some query terms: 0.2-0.5
        - No match: 0.0
        
        Includes enhanced handling for Spanish language patterns like:
        - "Archivo de nombre X con extension Y"
        - "Buscar archivos tipo Y"
        - "Archivos con extension Y"
        - "main.py" (direct file name match)
        """
        # Import glosario here to avoid circular imports
        from utils.file_utils import FILE_EXTENSIONS_GLOSARIO
        
        # Normalize for comparison
        query_norm = query.lower().strip()
        file_name_norm = file_name.lower().strip()
        
        # Perfect match handling (highest priority)
        # Exact filename match - should always be 1.0 (100% relevance)
        if query_norm == file_name_norm:
            return 1.0
            
        # Check if the query is a direct file reference (e.g. main.py)
        if '.' in query_norm and not query_norm.startswith('.') and not query_norm.endswith('.'):
            # This looks like a filename with extension
            if query_norm == file_name_norm:
                return 1.0
                
        # Get file name without extension and extension separately
        file_base, file_ext = os.path.splitext(file_name_norm)
        file_ext = file_ext.lstrip('.')
        
        # Check if this extension is in our glosario
        extension_in_glosario = file_ext.lower() in FILE_EXTENSIONS_GLOSARIO
        
        # Score boost for recognized extensions
        extension_boost = 0.15 if extension_in_glosario else 0.0
        
        # Check for specific natural language patterns with higher precision
        # Pattern: "Archivo de nombre X con extension Y"
        name_match = re.search(r'(?:archivo|fichero)(?:\s+de)?\s+(?:nombre|llamado)\s+([a-zA-Z0-9_-]+)', query_norm)
        ext_match = re.search(r'(?:con\s+)?extension\s+(?:de\s+)?(?:tipo\s+)?([a-zA-Z0-9]+)', query_norm)
        
        if name_match and ext_match:
            name_term = name_match.group(1).lower()
            ext_term = ext_match.group(1).lower().lstrip('.')
            
            # Both name and extension match exactly - perfect match
            if name_term == file_base and ext_term == file_ext:
                return 1.0
            # Exact name match but extension doesn't match
            elif name_term == file_base:
                return 0.95
            # Exact extension match and name is partially contained
            elif ext_term == file_ext and name_term in file_base:
                return 0.9
            # Only extension matches
            elif ext_term == file_ext:
                return 0.85
            # Only name matches
            elif name_term == file_base:
                return 0.9
        # Handle single term natural language patterns
        elif name_match:
            name_term = name_match.group(1).lower()
            # Exact name match without extension specified
            if name_term == file_base:
                return 0.95
            # Name is part of the file base
            elif name_term in file_base:
                # Calculate match ratio by length
                name_ratio = len(name_term) / len(file_base)
                return 0.7 + (0.2 * name_ratio)
        elif ext_match:
            ext_term = ext_match.group(1).lower().lstrip('.')
            # Exact extension match
            if ext_term == file_ext:
                return 0.9
        
        # Check for Spanish patterns for extension-focused searches
        ext_patterns = [
            r'archivos?\s+(?:de\s+)?tipo\s+(\w+)',
            r'archivos?\s+con\s+extension\s+(\w+)',
            r'archivos?\s+extension\s+(\w+)',
            r'archivos?\s+\.(\w+)',
            r'buscar\s+archivos?\s+(\w+)',
            r'buscar\s+\.(\w+)',
            r'luts?\s+\.?(\w+)',
            r'extension\s+\.?(\w+)'
        ]
        
        for pattern in ext_patterns:
            ext_pattern_match = re.search(pattern, query_norm)
            if ext_pattern_match and ext_pattern_match.group(1).lower() == file_ext.lower():
                # Higher score for explicit extension match in natural language
                return 0.9 + extension_boost
        
        # Direct extension checks (e.g. ".py" in the query)
        if f".{file_ext}" in query_norm:
            return 0.85 + extension_boost
            
        # Split query into words for more general matching
        query_words = re.findall(r'\w+', query_norm)
        if not query_words:
            return 0.0
            
        # Calculate word-based matching scores
        file_words = re.findall(r'\w+', file_name_norm)
        
        # Count exact word matches
        exact_matches = sum(1 for word in query_words if word in file_words)
        
        # Count partial word matches (substrings)
        file_name_joined = ''.join(file_words)
        partial_matches = sum(1 for word in query_words if word in file_name_joined)
        
        # Calculate weighted match score
        if len(query_words) > 0:
            exact_ratio = exact_matches / len(query_words)
            partial_ratio = partial_matches / len(query_words)
            
            # Weight exact matches more heavily
            weighted_score = (exact_ratio * 0.7) + (partial_ratio * 0.3)
            basic_score = weighted_score * 0.8  # Scale to leave room for boosts
        else:
            basic_score = 0.0
        
        # Boost score for specific high-value matches
        
        # Extension matches
        if file_ext and (f"extension {file_ext}" in query_norm or f".{file_ext}" in query_norm):
            basic_score += 0.3
            
        # Check for direct name mentions
        for part in file_base.split('_'):
            if part and (f"nombre {part}" in query_norm or part in query_words):
                basic_score += 0.25
                break
                
        # Apply extension boost from glosario
        basic_score += extension_boost
        
        # Special case for very short filenames that match exactly (like "main.py")
        if len(file_name_norm) <= 10 and file_name_norm in query_norm:
            basic_score = max(basic_score, 0.95)  # Boost to near perfect match
            
        # Handle multi-word file names by checking consecutive words in query
        file_name_parts = file_name_norm.split()
        if len(file_name_parts) > 1:
            query_joined = ' '.join(query_words)
            for i in range(len(file_name_parts) - 1):
                two_parts = ' '.join(file_name_parts[i:i+2])
                if two_parts in query_joined:
                    basic_score += 0.15  # Bonus for consecutive parts matching
                    break
        
        # Return final score, capped appropriately
        return min(basic_score, 0.98)  # Cap non-exact matches at 0.98 to preserve perfect match distinction
    
    def quick_search(self, query: str, limit: int = 5) -> List[Dict]:
        """
        Perform a quick search optimized for autosuggestions.
        
        Args:
            query: Search query string
            limit: Maximum number of results
            
        Returns:
            Limited list of search results with minimal info
        """
        # Focus on file name matching for quick results
        results = self.db_manager.search_by_file_name(query, limit=limit)
        
        # Format for quick display
        quick_results = []
        for result in results:
            quick_results.append({
                "file_path": result["metadata"]["file_path"],
                "file_name": result["metadata"]["file_name"],
                "file_type": result["metadata"]["file_type"]
            })
            
        return quick_results