import os
import time
import logging
import json
import shutil
import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions
from typing import List, Dict, Any, Optional, Union, Tuple

from config import config

logger = logging.getLogger("localsearch.database")

class ChromaDBManager:
    """
    Manager for ChromaDB operations, handling the vector database for file content and metadata.
    """
    
    def __init__(self, reset_db=False):
        self.config = config.database
        self.deepseek_config = config.deepseek
        
        # Reset DB if requested
        if reset_db and os.path.exists(self.config.persist_directory):
            logger.info(f"Resetting ChromaDB at {self.config.persist_directory}")
            try:
                # Try to delete ChromaDB directory
                for root, dirs, files in os.walk(self.config.persist_directory):
                    for file in files:
                        try:
                            file_path = os.path.join(root, file)
                            os.chmod(file_path, 0o777)  # Give full permissions
                            os.unlink(file_path)
                        except Exception as e:
                            logger.error(f"Error removing file {file_path}: {str(e)}")
                
                # Try to remove the directory itself
                try:
                    shutil.rmtree(self.config.persist_directory)
                except Exception as e:
                    logger.error(f"Error removing directory: {str(e)}")
            except Exception as e:
                logger.error(f"Error removing ChromaDB directory: {str(e)}")
        
        # Ensure persistence directory exists
        try:
            os.makedirs(self.config.persist_directory, exist_ok=True)
        except Exception as e:
            logger.error(f"Error creating directory: {str(e)}")
        
        # Use in-memory database if persistence fails
        try:
            # Initialize ChromaDB client
            try:
                self.client = chromadb.PersistentClient(
                    path=self.config.persist_directory,
                    settings=Settings(
                        anonymized_telemetry=False
                    )
                )
            except Exception as e:
                logger.error(f"Error creating persistent client: {str(e)}")
                logger.info("Falling back to in-memory database")
                self.client = chromadb.Client(
                    settings=Settings(
                        anonymized_telemetry=False
                    )
                )
            
            # Set up embedding function
            self._setup_embedding_function()
            
            # Get or create collection
            self._setup_collection()
            
            logger.info(f"ChromaDB initialized successfully")
        except Exception as e:
            logger.error(f"Error initializing ChromaDB: {str(e)}")
            # Create a minimal working instance with empty collection
            self.client = None
            self.collection = None
            self.embedding_function = None
            logger.warning("Running with limited functionality due to database initialization failure")
    
    def _setup_embedding_function(self):
        """Set up the embedding function for ChromaDB."""
        # For now, we'll use default embeddings since we can't directly use DeepSeek in this context
        # Later, we can implement a custom embedding function that uses the DeepSeek API
        self.embedding_function = embedding_functions.DefaultEmbeddingFunction()
        
        logger.info(f"Using embedding function: {self.config.embedding_function_name}")
    
    def _setup_collection(self):
        """Get or create the ChromaDB collection."""
        try:
            # Check if collection exists
            self.collection = self.client.get_collection(
                name=self.config.collection_name,
                embedding_function=self.embedding_function
            )
            logger.info(f"Connected to existing collection: {self.config.collection_name}")
        except (ValueError, Exception) as e:
            # Create new collection if it doesn't exist
            logger.info(f"Collection not found. Creating new collection: {self.config.collection_name}")
            self.collection = self.client.create_collection(
                name=self.config.collection_name,
                embedding_function=self.embedding_function,
                metadata={"created_at": time.time()}
            )
            logger.info(f"Created new collection: {self.config.collection_name}")
    
    def add_documents(self, documents: List[Dict]) -> None:
        """
        Add documents to the ChromaDB collection.
        
        Args:
            documents: List of document dictionaries with id, text, and metadata
        """
        if not documents:
            return
            
        # Skip if collection is not available
        if self.collection is None or self.client is None:
            logger.warning("Cannot add documents: ChromaDB collection not available")
            return
            
        try:
            # Prepare data for ChromaDB format
            ids = [doc["id"] for doc in documents]
            texts = [doc["text"] for doc in documents]
            metadatas = [doc["metadata"] for doc in documents]
            
            # Add to collection in batches
            batch_size = 100
            for i in range(0, len(ids), batch_size):
                batch_ids = ids[i:i+batch_size]
                batch_texts = texts[i:i+batch_size]
                batch_metadatas = metadatas[i:i+batch_size]
                
                self.collection.add(
                    ids=batch_ids,
                    documents=batch_texts,
                    metadatas=batch_metadatas
                )
                
            logger.info(f"Added {len(documents)} documents to ChromaDB")
        except Exception as e:
            logger.error(f"Error adding documents to ChromaDB: {str(e)}")
    
    def delete_by_file_paths(self, file_paths: List[str]) -> int:
        """
        Delete documents from the collection by file paths.
        
        Args:
            file_paths: List of file paths to delete
            
        Returns:
            Number of documents deleted
        """
        if not file_paths:
            return 0
        
        # Skip if collection is not available
        if self.collection is None or self.client is None:
            logger.warning("Cannot delete documents: ChromaDB collection not available")
            return 0
            
        try:
            count = 0
            for file_path in file_paths:
                # Query to get document IDs for this file path
                results = self.collection.get(
                    where={"file_path": file_path}
                )
                
                if results and results["ids"]:
                    # Delete documents by IDs
                    self.collection.delete(
                        ids=results["ids"]
                    )
                    count += len(results["ids"])
                    
            logger.info(f"Deleted {count} documents from ChromaDB")
            return count
        except Exception as e:
            logger.error(f"Error deleting documents from ChromaDB: {str(e)}")
            return 0
    
    def similarity_search(self, query: str, filters: Optional[Dict] = None,
                          k: int = 10, threshold: float = 0.3) -> List[Dict]:
        """
        Perform a similarity search on the vector database.
        
        Args:
            query: The search query string
            filters: Optional filters to apply (e.g., file_type)
            k: Maximum number of results to return
            threshold: Similarity threshold (0-1)
            
        Returns:
            List of matching documents with scores
        """
        # If we have no valid collection, return empty results
        if self.collection is None or self.client is None:
            return []
            
        try:
            # Convert filters to ChromaDB where clause
            where_clause = self._build_where_clause(filters) if filters else None
            
            # Perform query
            results = self.collection.query(
                query_texts=[query],
                n_results=k,
                where=where_clause
            )
            
            # Format results
            documents = []
            if results and results["documents"] and results["documents"][0]:
                for i, doc in enumerate(results["documents"][0]):
                    # Get metadata and distance (score)
                    metadata = results["metadatas"][0][i]
                    distance = results["distances"][0][i] if "distances" in results else 0.0
                    
                    # Convert distance to similarity score (1.0 - distance)
                    # ChromaDB returns cosine distance, so 0.0 is perfect match
                    score = 1.0 - distance
                    
                    # Only include results above threshold
                    if score >= threshold:
                        documents.append({
                            "text": doc,
                            "metadata": metadata,
                            "score": score
                        })
                        
            return documents
        except Exception as e:
            logger.error(f"Error performing similarity search: {str(e)}")
            return []
    
    def search_by_file_name(self, query: str, limit: int = 5) -> List[Dict]:
        """
        Search for files by name pattern.
        
        Args:
            query: The search query string for file names
            limit: Maximum number of results
            
        Returns:
            List of matching file documents
        """
        # Skip if collection is not available
        if self.collection is None or self.client is None:
            logger.warning("Cannot search by file name: ChromaDB collection not available")
            return []
            
        try:
            # For simple file name search, we query metadata
            # Using a built-in query method that supports text comparison
            
            # Parse the query to identify specific patterns like extension or exact name
            query_parts = query.lower().split()
            extension_pattern = None
            name_pattern = None
            
            for part in query_parts:
                if part.startswith('extension:') or part.startswith('ext:'):
                    ext = part.split(':', 1)[1].strip()
                    if ext.startswith('.'):
                        extension_pattern = ext
                    else:
                        extension_pattern = f".{ext}"
                elif part.startswith('name:'):
                    name_pattern = part.split(':', 1)[1].strip()
            
            # Get all documents first (this is inefficient but necessary without $contains)
            # In a production environment, we'd use a proper text search index
            results = self.collection.get(
                limit=1000,  # Set a reasonable limit to avoid memory issues
            )
            
            # Filter documents by file name (client-side)
            filtered_docs = []
            if results and results["metadatas"]:
                for i, metadata in enumerate(results["metadatas"]):
                    file_name = metadata.get("file_name", "").lower()
                    file_path = metadata.get("file_path", "").lower()
                    
                    # If no specific patterns found, do a general search
                    if not extension_pattern and not name_pattern:
                        # Check if any word from the query is in the filename
                        matches = False
                        for word in query_parts:
                            if word in file_name or word in os.path.basename(file_path):
                                matches = True
                                break
                        
                        if matches:
                            filtered_docs.append({
                                "text": results["documents"][i],
                                "metadata": metadata
                            })
                    else:
                        # Apply specific patterns
                        matches = True
                        
                        if extension_pattern and not file_name.endswith(extension_pattern):
                            matches = False
                            
                        if name_pattern and name_pattern not in file_name:
                            matches = False
                            
                        if matches:
                            filtered_docs.append({
                                "text": results["documents"][i],
                                "metadata": metadata
                            })
            
            # Calculate relevance scores with improved algorithm
            for doc in filtered_docs:
                file_name = doc["metadata"]["file_name"].lower()
                file_path = doc["metadata"]["file_path"].lower()
                file_ext = os.path.splitext(file_name)[1].lower()
                
                # Start with base score
                score = 0.0
                
                # Check for exact matches
                if file_name == query.lower():
                    score = 1.0
                else:
                    # Extract file name without extension for comparison
                    name_without_ext = os.path.splitext(file_name)[0].lower()
                    
                    # Calculate exact extension matching
                    if extension_pattern and file_ext == extension_pattern:
                        score += 0.4
                        
                    # Calculate name matching for specific search patterns
                    if name_pattern:
                        if name_pattern == name_without_ext:
                            score += 0.6
                        elif name_pattern in name_without_ext:
                            name_match_ratio = len(name_pattern) / len(name_without_ext)
                            score += 0.3 + (0.3 * name_match_ratio)
                    else:
                        # For regular word matching
                        total_words = len(query_parts)
                        if total_words > 0:
                            # Count matching words in filename
                            filename_matches = sum(1 for word in query_parts if word in file_name)
                            # Weight more for words that match the name without extension
                            name_matches = sum(1 for word in query_parts if word in name_without_ext)
                            
                            # Calculate weighted score
                            if filename_matches > 0:
                                word_score = 0.5 * (filename_matches / total_words) + 0.3 * (name_matches / total_words)
                                score += min(0.8, word_score)
                
                # Handle natural language queries about files
                natural_language_patterns = [
                    ("main", "py"), ("lut", "cube"), 
                    ("archivo", "main"), ("llamado", "main")
                ]
                
                for pattern in natural_language_patterns:
                    if all(p in query.lower() for p in pattern):
                        if all(p in file_name.lower() for p in pattern):
                            score += 0.2
                
                # Ensure minimum score for matching basic criteria
                if score > 0:
                    score = max(0.1, score)
                else:
                    # Give tiny score to any result that made it through filters
                    score = 0.01
                
                # Cap at 1.0
                score = min(1.0, score)
                
                # Set the score in the document
                doc["score"] = score
            
            # Sort results by relevance score and then by modified time
            filtered_docs.sort(key=lambda x: (
                -x.get("score", 0),  # Higher score first
                -x["metadata"]["modified_time"]  # Newer files first
            ))
            
            # Apply limit
            return filtered_docs[:limit]
        except Exception as e:
            logger.error(f"Error searching by file name: {str(e)}")
            return []
    
    def _build_where_clause(self, filters: Dict) -> Dict:
        """
        Build a ChromaDB where clause from filter parameters.
        
        Args:
            filters: Dictionary of filter parameters
            
        Returns:
            ChromaDB where clause dictionary
        """
        where_clause = {}
        
        # Process file type filter
        if "file_type" in filters:
            file_type = filters["file_type"]
            if isinstance(file_type, list):
                where_clause["file_type"] = {"$in": file_type}
            else:
                where_clause["file_type"] = file_type
                
        # Process date range filter
        if "date_range" in filters:
            date_range = filters["date_range"]
            if "start" in date_range:
                where_clause["modified_time"] = {"$gte": date_range["start"]}
            if "end" in date_range:
                if "modified_time" not in where_clause:
                    where_clause["modified_time"] = {}
                where_clause["modified_time"]["$lte"] = date_range["end"]
                
        # Add any other custom filters
        for key, value in filters.items():
            if key not in ["file_type", "date_range"]:
                where_clause[key] = value
                
        return where_clause
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the collection."""
        # Return empty stats if collection is not available
        if self.collection is None or self.client is None:
            return {
                "total_documents": 0,
                "unique_files": 0,
                "file_types": {},
                "status": "unavailable"
            }
            
        try:
            # Get count of documents
            count = self.collection.count()
            
            # Get unique file paths (sample to avoid performance issues)
            results = self.collection.get(limit=1000)
            unique_files = set()
            if results and results["metadatas"]:
                for metadata in results["metadatas"]:
                    if "file_path" in metadata:
                        unique_files.add(metadata["file_path"])
            
            # Get file types
            file_types = {}
            if results and results["metadatas"]:
                for metadata in results["metadatas"]:
                    if "file_type" in metadata:
                        file_type = metadata["file_type"]
                        if file_type in file_types:
                            file_types[file_type] += 1
                        else:
                            file_types[file_type] = 1
            
            return {
                "total_documents": count,
                "unique_files": len(unique_files),
                "file_types": file_types,
                "status": "available"
            }
        except Exception as e:
            logger.error(f"Error getting collection stats: {str(e)}")
            return {
                "total_documents": 0,
                "unique_files": 0,
                "file_types": {},
                "status": "error",
                "error": str(e)
            }
    
    def get_last_indexed_time(self) -> Optional[float]:
        """Get the timestamp of the last indexed document."""
        # Return None if collection is not available
        if self.collection is None or self.client is None:
            return None
            
        try:
            # Query documents sorted by indexed_time (descending)
            results = self.collection.get(
                limit=1,
                where={"indexed_time": {"$exists": True}},
                order_by=[("indexed_time", "desc")]
            )
            
            if results and results["metadatas"] and results["metadatas"]:
                return results["metadatas"][0].get("indexed_time")
                
            return None
        except Exception as e:
            logger.error(f"Error getting last indexed time: {str(e)}")
            return None