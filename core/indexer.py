import os
import time
import logging
import uuid
from typing import List, Dict, Optional, Any, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

from config import config
from utils.file_utils import FileContentExtractor, TextChunker
from core.scanner import FileScanner
from database.chroma_db import ChromaDBManager

# Import our new Whoosh search engine
try:
    from database.whoosh_db import WhooshDBManager
    WHOOSH_AVAILABLE = True
except ImportError:
    WHOOSH_AVAILABLE = False
    logging.warning("Whoosh search engine not available. Some indexing features will be limited.")

logger = logging.getLogger("localsearch.indexer")

class FileIndexer:
    """
    Enhanced indexer that processes files and stores them in multiple search engines:
    1. ChromaDB for vector-based semantic search
    2. Whoosh for traditional inverted index full-text search
    """
    
    def __init__(self, db_manager: ChromaDBManager):
        self.config = config.indexing
        self.scanner = FileScanner()
        self.db_manager = db_manager
        self.chunk_size = self.config.chunk_size
        self.chunk_overlap = self.config.chunk_overlap
        
        # Initialize Whoosh engine if available
        self.whoosh_db = None
        if WHOOSH_AVAILABLE:
            try:
                self.whoosh_db = WhooshDBManager(reset_db=False)
                logger.info("Whoosh search engine initialized for indexing")
            except Exception as e:
                logger.error(f"Error initializing Whoosh for indexing: {str(e)}")
                self.whoosh_db = None
        
    def index_file(self, file_info: Dict) -> List[Dict]:
        """Process a single file and return document chunks for indexing."""
        try:
            file_path = file_info["path"]
            logger.debug(f"Indexing file: {file_path}")
            
            # Extract text content from the file
            content = FileContentExtractor.extract_text_from_file(file_path)
            if not content:
                logger.warning(f"No content extracted from file: {file_path}")
                return []
            
            # Chunk the text into smaller segments
            chunks = TextChunker.chunk_text(
                content, 
                chunk_size=self.chunk_size, 
                chunk_overlap=self.chunk_overlap
            )
            
            if not chunks:
                logger.warning(f"No chunks created for file: {file_path}")
                return []
            
            # Create document objects for each chunk
            documents = []
            for i, chunk_text in enumerate(chunks):
                # Create a unique document ID
                doc_id = f"{file_info['path']}_{i}"
                
                # Create metadata for the chunk
                metadata = {
                    "file_path": file_info["path"],
                    "file_name": file_info["name"],
                    "file_type": file_info["type"],
                    "file_size": file_info["size"],
                    "modified_time": file_info["modified_time"],
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "indexed_time": time.time()
                }
                
                # Create document object
                document = {
                    "id": doc_id,
                    "text": chunk_text,
                    "metadata": metadata
                }
                
                documents.append(document)
            
            # Update file info with indexed time
            file_info["indexed_time"] = time.time()
            
            return documents
            
        except Exception as e:
            logger.error(f"Error indexing file {file_info['path']}: {str(e)}")
            return []
    
    def index_files(self, files: List[Dict], show_progress: bool = True) -> int:
        """
        Process and index multiple files.
        
        Args:
            files: List of file info dictionaries
            show_progress: Whether to show a progress bar
            
        Returns:
            Number of documents indexed
        """
        if not files:
            logger.info("No files to index")
            return 0
            
        start_time = time.time()
        logger.info(f"Indexing {len(files)} files")
        
        all_documents = []
        
        # Process files in parallel
        with ThreadPoolExecutor() as executor:
            futures = {executor.submit(self.index_file, file): file for file in files}
            
            if show_progress:
                with tqdm(total=len(files), desc="Indexing files") as pbar:
                    for future in as_completed(futures):
                        documents = future.result()
                        all_documents.extend(documents)
                        pbar.update(1)
            else:
                for future in as_completed(futures):
                    documents = future.result()
                    all_documents.extend(documents)
        
        # Add documents to the search engines
        if all_documents:
            # Step 1: Add to ChromaDB vector database
            chroma_start = time.time()
            self.db_manager.add_documents(all_documents)
            logger.info(f"Added {len(all_documents)} documents to ChromaDB in {time.time() - chroma_start:.2f}s")
            
            # Step 2: Add to Whoosh full-text search index if available
            if self.whoosh_db is not None:
                try:
                    whoosh_start = time.time()
                    self.whoosh_db.add_documents(all_documents)
                    logger.info(f"Added {len(all_documents)} documents to Whoosh in {time.time() - whoosh_start:.2f}s")
                except Exception as e:
                    logger.error(f"Error adding documents to Whoosh: {str(e)}")
            
        duration = time.time() - start_time
        logger.info(f"Indexing completed in {duration:.2f}s. Indexed {len(all_documents)} documents from {len(files)} files.")
        
        return len(all_documents)
    
    def index_folders(self, folders: List[str], incremental: bool = True) -> int:
        """
        Scan and index folders.
        
        Args:
            folders: List of folder paths to scan and index
            incremental: Whether to only process files modified since last indexing
            
        Returns:
            Number of documents indexed
        """
        # Scan folders for files
        files = self.scanner.scan_folders(folders)
        
        if incremental:
            # Get last indexed time from db
            last_indexed_time = self.db_manager.get_last_indexed_time()
            
            if last_indexed_time:
                # Filter files that have been modified since last indexing
                files = [f for f in files if not f.get("indexed_time") or f["modified_time"] > last_indexed_time]
                logger.info(f"Incremental indexing: {len(files)} files modified since last scan")
        
        # Index the files
        return self.index_files(files)
    
    def delete_files(self, file_paths: List[str]) -> int:
        """
        Remove files from all search indices.
        
        Args:
            file_paths: List of file paths to remove
            
        Returns:
            Number of documents removed
        """
        # Step 1: Remove from ChromaDB
        chroma_count = self.db_manager.delete_by_file_paths(file_paths)
        logger.info(f"Removed {chroma_count} documents from ChromaDB index")
        
        # Step 2: Remove from Whoosh if available
        whoosh_count = 0
        if self.whoosh_db is not None:
            try:
                whoosh_count = self.whoosh_db.delete_by_file_paths(file_paths)
                logger.info(f"Removed {whoosh_count} documents from Whoosh index")
            except Exception as e:
                logger.error(f"Error removing documents from Whoosh: {str(e)}")
        
        # Return the ChromaDB count as the primary result
        return chroma_count
    
    def get_index_stats(self) -> Dict[str, Any]:
        """Get statistics about the index."""
        return self.db_manager.get_collection_stats()