import os
import time
import logging
import shutil
from typing import List, Dict, Any, Optional, Union, Tuple
import tempfile
import json

# Whoosh imports
from whoosh.index import create_in, open_dir, exists_in
from whoosh.fields import Schema, TEXT, ID, KEYWORD, STORED, DATETIME, NUMERIC
from whoosh.qparser import QueryParser, MultifieldParser, OrGroup
from whoosh.qparser.dateparse import DateParserPlugin
from whoosh.analysis import StemmingAnalyzer, StandardAnalyzer, LanguageAnalyzer
from whoosh.scoring import BM25F, TF_IDF
from whoosh.highlight import Highlighter, ContextFragmenter
from whoosh import query

# Import local modules
from config import config

logger = logging.getLogger("localsearch.database.whoosh")

class WhooshDBManager:
    """
    Manager for Whoosh search engine operations, providing a local full-text search index.
    """
    
    def __init__(self, reset_db=False):
        self.config = config.database
        self.whoosh_dir = os.path.join(self.config.persist_directory, "whoosh")
        
        # Reset DB if requested
        if reset_db and os.path.exists(self.whoosh_dir):
            logger.info(f"Resetting Whoosh index at {self.whoosh_dir}")
            try:
                shutil.rmtree(self.whoosh_dir)
                logger.info("Whoosh index reset complete")
            except Exception as e:
                logger.error(f"Error removing Whoosh index: {str(e)}")
                
        # Ensure directory exists
        os.makedirs(self.whoosh_dir, exist_ok=True)
        
        # Define schema with fields needed for search
        self.schema = Schema(
            id=ID(stored=True, unique=True),
            file_path=ID(stored=True),
            file_name=TEXT(stored=True, analyzer=StandardAnalyzer()),
            file_type=ID(stored=True, lowercase=True),
            content=TEXT(stored=True, analyzer=StemmingAnalyzer()),
            modified_time=NUMERIC(stored=True, sortable=True),
            indexed_time=NUMERIC(stored=True),
            file_size=NUMERIC(stored=True),
            chunk_index=NUMERIC(stored=True),
            metadata=STORED
        )
        
        # Initialize the index
        self._initialize_index()
        
    def _initialize_index(self):
        """Create or open the Whoosh index."""
        try:
            if not exists_in(self.whoosh_dir):
                logger.info(f"Creating new Whoosh index at {self.whoosh_dir}")
                self.index = create_in(self.whoosh_dir, self.schema)
            else:
                logger.info(f"Opening existing Whoosh index at {self.whoosh_dir}")
                self.index = open_dir(self.whoosh_dir)
                
            logger.info(f"Whoosh index initialized with {self.index.doc_count()} documents")
        except Exception as e:
            logger.error(f"Error initializing Whoosh index: {str(e)}")
            # Create a temporary index in memory if the disk index fails
            temp_dir = tempfile.mkdtemp()
            try:
                self.index = create_in(temp_dir, self.schema)
                logger.warning(f"Using temporary Whoosh index in {temp_dir}")
            except Exception as e2:
                logger.error(f"Failed to create temporary index: {str(e2)}")
                self.index = None
        
    def add_documents(self, documents: List[Dict]) -> None:
        """
        Add documents to the Whoosh index.
        
        Args:
            documents: List of document dictionaries with id, text, and metadata
        """
        if not documents:
            return
            
        if not self.index:
            logger.error("Cannot add documents: Whoosh index not available")
            return
            
        try:
            # Get a writer
            writer = self.index.writer()
            
            # Process each document
            for doc in documents:
                # Extract fields for indexing
                doc_id = doc["id"]
                content = doc["text"]
                metadata = doc["metadata"]
                
                # Create document for Whoosh
                whoosh_doc = {
                    "id": doc_id,
                    "file_path": metadata["file_path"],
                    "file_name": metadata["file_name"],
                    "file_type": metadata["file_type"],
                    "content": content,
                    "modified_time": metadata["modified_time"],
                    "indexed_time": metadata.get("indexed_time", time.time()),
                    "file_size": metadata["file_size"],
                    "chunk_index": metadata.get("chunk_index", 0),
                    "metadata": json.dumps(metadata)
                }
                
                # Add document to the index
                writer.add_document(**whoosh_doc)
                
            # Commit changes
            writer.commit()
            
            logger.info(f"Added {len(documents)} documents to Whoosh index")
            
        except Exception as e:
            logger.error(f"Error adding documents to Whoosh: {str(e)}")
            
    def delete_by_file_paths(self, file_paths: List[str]) -> int:
        """
        Delete documents from the index by file paths.
        
        Args:
            file_paths: List of file paths to delete
            
        Returns:
            Number of documents deleted
        """
        if not file_paths or not self.index:
            return 0
            
        try:
            count = 0
            writer = self.index.writer()
            
            for file_path in file_paths:
                # Create a term query for exact file path matching
                term_query = query.Term("file_path", file_path)
                writer.delete_by_query(term_query)
                count += 1
                
            writer.commit()
            
            logger.info(f"Deleted documents for {count} file paths from Whoosh index")
            return count
            
        except Exception as e:
            logger.error(f"Error deleting documents from Whoosh: {str(e)}")
            return 0
            
    def search(self, query_text: str, filters: Optional[Dict] = None, 
               limit: int = 10, sort_by: Optional[str] = None) -> List[Dict]:
        """
        Search the Whoosh index.
        
        Args:
            query_text: The search query string
            filters: Optional filters to apply (e.g., file_type, date_range)
            limit: Maximum number of results to return
            sort_by: Optional field to sort results by
            
        Returns:
            List of matching documents
        """
        if not self.index:
            logger.error("Cannot search: Whoosh index not available")
            return []
            
        try:
            # Create multi-field parser to search across content and file_name
            parser = MultifieldParser(["content", "file_name"], schema=self.index.schema, group=OrGroup)
            
            # Parse the query
            q = parser.parse(query_text)
            
            # Apply filters if provided
            if filters:
                q = self._apply_filters(q, filters)
            
            # Execute search
            with self.index.searcher() as searcher:
                # Set scoring algorithm - BM25F provides better relevance scoring
                searcher.weighting = BM25F()
                
                # Execute search with specified limit
                search_kwargs = {"limit": limit}
                
                # Add sorting if specified
                if sort_by:
                    if sort_by == "modified_time":
                        search_kwargs["sortedby"] = "modified_time"
                        search_kwargs["reverse"] = True  # Most recent first
                    elif sort_by == "relevance":
                        # Default sorting is already by relevance
                        pass
                        
                results = searcher.search(q, **search_kwargs)
                
                # Set up highlighter for context
                highlighter = Highlighter(fragmenter=ContextFragmenter(maxchars=100, surround=50))
                
                # Format results
                formatted_results = []
                
                for hit in results:
                    # Convert stored metadata from JSON string back to dict
                    metadata = json.loads(hit.get("metadata", "{}"))
                    
                    # Get highlighted fragment of content if available
                    if hit.get("content"):
                        content_preview = highlighter.highlight_hit(
                            hit, "content", text=hit["content"]
                        )
                    else:
                        content_preview = ""
                    
                    # Calculate normalized score (0-1)
                    score = hit.score
                    if results:
                        # Normalize score relative to top hit
                        score = hit.score / results[0].score
                        
                    # Format result
                    result = {
                        "id": hit["id"],
                        "file_path": hit["file_path"],
                        "file_name": hit["file_name"],
                        "file_type": hit["file_type"],
                        "score": score,
                        "content_preview": content_preview,
                        "modified_time": hit["modified_time"],
                        "size": hit["file_size"],
                        "metadata": metadata
                    }
                    
                    # Calculate visual relevance color
                    from utils.file_utils import FileContentExtractor
                    result["relevance_color"] = FileContentExtractor.get_relevance_color(score)
                    result["relevance_percentage"] = int(score * 100)
                    
                    formatted_results.append(result)
                
                return formatted_results
                
        except Exception as e:
            logger.error(f"Error searching Whoosh index: {str(e)}")
            return []
            
    def _apply_filters(self, q, filters: Dict):
        """
        Apply filters to a query.
        
        Args:
            q: The base query
            filters: Dictionary of filters to apply
            
        Returns:
            Combined query with filters
        """
        filter_queries = [q]
        
        # File type filter
        if "file_type" in filters:
            file_type = filters["file_type"]
            if isinstance(file_type, list):
                # Multiple file types using OR
                file_type_q = query.Or([query.Term("file_type", ft) for ft in file_type])
            else:
                # Single file type
                file_type_q = query.Term("file_type", file_type)
            filter_queries.append(file_type_q)
        
        # Date range filter
        if "date_range" in filters:
            date_range = filters["date_range"]
            date_queries = []
            
            if "start" in date_range:
                date_queries.append(query.NumericRange("modified_time", 
                                                      start=date_range["start"],
                                                      startexcl=False))
            if "end" in date_range:
                date_queries.append(query.NumericRange("modified_time", 
                                                      end=date_range["end"],
                                                      endexcl=False))
                
            if date_queries:
                if len(date_queries) > 1:
                    filter_queries.append(query.And(date_queries))
                else:
                    filter_queries.append(date_queries[0])
        
        # Combine all filters with AND
        if len(filter_queries) > 1:
            return query.And(filter_queries)
        else:
            return filter_queries[0]
            
    def search_by_file_name(self, query_str: str, limit: int = 5) -> List[Dict]:
        """
        Search specifically for file names.
        
        Args:
            query_str: Query string for file names
            limit: Maximum number of results
            
        Returns:
            List of matching files
        """
        if not self.index:
            logger.error("Cannot search: Whoosh index not available")
            return []
            
        try:
            # Create a parser specifically for file_name field
            parser = QueryParser("file_name", schema=self.index.schema)
            
            # Make the query more flexible by adding wildcards
            query_str = f"*{query_str}*"
            
            # Parse query
            q = parser.parse(query_str)
            
            # Execute search
            with self.index.searcher() as searcher:
                results = searcher.search(q, limit=limit)
                
                # Format results
                formatted_results = []
                
                for hit in results:
                    # Calculate score (0-1)
                    score = hit.score
                    if results:
                        # Normalize score relative to top hit
                        score = hit.score / results[0].score
                        
                    # Convert stored metadata
                    metadata = json.loads(hit.get("metadata", "{}"))
                    
                    # Create result
                    result = {
                        "file_path": hit["file_path"],
                        "file_name": hit["file_name"],
                        "file_type": hit["file_type"],
                        "score": score,
                        "metadata": metadata
                    }
                    
                    formatted_results.append(result)
                    
                return formatted_results
                
        except Exception as e:
            logger.error(f"Error searching Whoosh index by file name: {str(e)}")
            return []
            
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the index."""
        if not self.index:
            return {
                "total_documents": 0,
                "unique_files": 0,
                "file_types": {},
                "status": "unavailable"
            }
            
        try:
            # Get document count
            total_documents = self.index.doc_count()
            
            # Get stats about unique files and file types
            with self.index.searcher() as searcher:
                # Sample documents to get statistics
                # Whoosh doesn't have a direct way to get all unique values for a field
                results = searcher.search(query.Every(), limit=1000)
                
                file_paths = set()
                file_types = {}
                
                for hit in results:
                    file_path = hit.get("file_path")
                    if file_path:
                        file_paths.add(file_path)
                        
                    file_type = hit.get("file_type")
                    if file_type:
                        if file_type in file_types:
                            file_types[file_type] += 1
                        else:
                            file_types[file_type] = 1
                
                return {
                    "total_documents": total_documents,
                    "unique_files": len(file_paths),
                    "file_types": file_types,
                    "status": "available"
                }
                
        except Exception as e:
            logger.error(f"Error getting Whoosh index stats: {str(e)}")
            return {
                "total_documents": 0,
                "unique_files": 0, 
                "file_types": {},
                "status": "error",
                "error": str(e)
            }
            
    def get_last_indexed_time(self) -> Optional[float]:
        """Get the timestamp of the last indexed document."""
        if not self.index:
            return None
            
        try:
            with self.index.searcher() as searcher:
                # Search for all documents, sorted by indexed_time in descending order
                results = searcher.search(
                    query.Every(),
                    limit=1,
                    sortedby="indexed_time",
                    reverse=True
                )
                
                if results:
                    return results[0].get("indexed_time")
                    
                return None
                
        except Exception as e:
            logger.error(f"Error getting last indexed time: {str(e)}")
            return None
            
    def similarity_search(self, query: str, filters: Optional[Dict] = None,
                        k: int = 10, threshold: float = 0.3) -> List[Dict]:
        """
        Perform a similarity search on the index.
        This adapts the Whoosh search to match the ChromaDB interface.
        
        Args:
            query: The search query string
            filters: Optional filters to apply
            k: Maximum number of results
            threshold: Similarity threshold (0-1)
            
        Returns:
            List of documents with scores
        """
        # Use the standard search method
        results = self.search(query, filters=filters, limit=k)
        
        # Filter by threshold
        return [r for r in results if r.get("score", 0) >= threshold]