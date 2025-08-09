import os
import fnmatch
import logging
import time
from typing import List, Dict, Set, Generator, Optional, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

from config import config
from core.risk.ai_risk_analyzer import AIRiskAnalyzer

logger = logging.getLogger("localsearch.scanner")

class FileScanner:
    """
    Scanner that recursively scans directories for files to index.
    """
    
    def __init__(self):
        self.config = config.indexing
        self.excluded_folders = set(self.config.excluded_folders)
        self.excluded_files = self.config.excluded_files
        self.supported_extensions = set(self.config.supported_extensions)
        self.max_file_size = self.config.max_file_size_mb * 1024 * 1024  # Convert to bytes
        self.scan_hidden_files = self.config.scan_hidden_files
        
        
    def is_excluded_folder(self, folder_name: str) -> bool:
        """Check if a folder should be excluded from scanning."""
        if folder_name in self.excluded_folders:
            return True
        
        if not self.scan_hidden_files and folder_name.startswith("."):
            return True
            
        return False
    
    def is_excluded_file(self, file_name: str) -> bool:
        """Check if a file should be excluded from scanning."""
        # Check if file is hidden
        if not self.scan_hidden_files and file_name.startswith("."):
            return True
            
        # Check against excluded file patterns
        for pattern in self.excluded_files:
            if fnmatch.fnmatch(file_name, pattern):
                return True
                
        return False
    
    def is_supported_file(self, file_path: str) -> bool:
        """Check if the file type is supported for indexing."""
        _, ext = os.path.splitext(file_path)
        # Ensure extension has a dot prefix and normalize to lowercase
        if not ext.startswith('.'):
            ext = '.' + ext
        return ext.lower() in self.supported_extensions
    
    def is_valid_file(self, file_path: str) -> bool:
        """Check if a file is valid for indexing."""
        try:
            # Check file size
            file_size = os.path.getsize(file_path)
            if file_size > self.max_file_size:
                logger.debug(f"File too large: {file_path} ({file_size} bytes)")
                return False
                
            # Check if file exists and is readable
            if not os.path.isfile(file_path) or not os.access(file_path, os.R_OK):
                logger.debug(f"File not accessible: {file_path}")
                return False
                
            return True
        except (OSError, IOError) as e:
            logger.debug(f"Error checking file {file_path}: {str(e)}")
            return False
    
    def scan_directory(self, directory: str, show_progress: bool = True) -> List[Dict]:
        """
        Scan a directory recursively and return a list of file info.
        Each file info is a dict with path, name, size, modified_time, etc.
        """
        start_time = time.time()
        logger.info(f"Scanning directory: {directory}")
        
        all_files = []
        
        # Use ThreadPoolExecutor for parallelizing file validation
        with ThreadPoolExecutor() as executor:
            futures = {}
            
            # First, collect all files recursively
            for root, dirs, files in os.walk(directory, topdown=True):
                # Modify dirs in-place to exclude folders
                dirs[:] = [d for d in dirs if not self.is_excluded_folder(d)]
                
                for file in files:
                    file_path = os.path.join(root, file)
                    
                    if self.is_excluded_file(file):
                        continue
                        
                    if not self.is_supported_file(file_path):
                        continue
                        
                    # Submit file validation to thread pool
                    futures[executor.submit(self.validate_and_get_file_info, file_path)] = file_path
            
            # Process results as they complete
            total_files = len(futures)
            
            if show_progress and total_files > 0:
                with tqdm(total=total_files, desc="Scanning files") as pbar:
                    for future in as_completed(futures):
                        file_info = future.result()
                        if file_info:
                            all_files.append(file_info)
                        pbar.update(1)
            else:
                for future in as_completed(futures):
                    file_info = future.result()
                    if file_info:
                        all_files.append(file_info)
        
        duration = time.time() - start_time
        logger.info(f"Scan completed in {duration:.2f}s. Found {len(all_files)} files.")
        
        return all_files
    
    def validate_and_get_file_info(self, file_path: str) -> Optional[Dict]:
        """Validate a file and return its metadata if valid."""
        try:
            if not self.is_valid_file(file_path):
                return None
                
            file_name = os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            modified_time = os.path.getmtime(file_path)
            
            _, ext = os.path.splitext(file_path)
            file_type = ext.lower().lstrip(".")
            
            return {
                "path": file_path,
                "name": file_name,
                "size": file_size,
                "modified_time": modified_time,
                "type": file_type,
                "indexed_time": None
            }
        except Exception as e:
            logger.error(f"Error processing file {file_path}: {str(e)}")
            return None
    
    def scan_folders(self, folders: List[str], show_progress: bool = True) -> List[Dict]:
        """Scan multiple folders and return combined results."""
        all_files = []
        
        for folder in folders:
            if os.path.isdir(folder):
                files = self.scan_directory(folder, show_progress)
                all_files.extend(files)
            else:
                logger.warning(f"Skipping non-existent directory: {folder}")
        
        return all_files
                
    def get_modified_files(self, folders: List[str], last_indexed_time: float) -> List[Dict]:
        """Get files that have been modified since the last indexing."""
        all_files = self.scan_folders(folders)
        return [f for f in all_files if f["modified_time"] > last_indexed_time]
        
    def analyze_folders_heuristic(self, folders: List[str]) -> Dict[str, Any]:
        """
        Perform a quick heuristic analysis of folders without deep indexing.
        This provides immediate feedback about what kind of files are present.
        
        Args:
            folders: List of folder paths to scan
            
        Returns:
            Dictionary with analysis results (file counts, types, sizes, etc.)
        """
        start_time = time.time()
        logger.info(f"Performing heuristic analysis of folders: {folders}")
        
        # Collect basic file statistics
        all_files = self.scan_folders(folders, show_progress=False)
        
        # If no files found
        if not all_files:
            return {
                "total_files": 0,
                "duration": time.time() - start_time,
                "message": "No archivos encontrados para análisis"
            }
        
        # Calculate statistics
        file_count = len(all_files)
        file_types = {}
        total_size = 0
        largest_file = {"path": "", "size": 0}
        newest_file = {"path": "", "modified_time": 0}
        oldest_file = {"path": "", "modified_time": float('inf')}
        
        # Analyze files
        for file in all_files:
            # Count file types
            file_type = file["type"]
            if file_type in file_types:
                file_types[file_type] += 1
            else:
                file_types[file_type] = 1
                
            # Track size
            file_size = file["size"]
            total_size += file_size
            
            # Track largest file
            if file_size > largest_file["size"]:
                largest_file = {
                    "path": file["path"],
                    "name": file["name"],
                    "size": file_size
                }
                
            # Track newest file
            mod_time = file["modified_time"]
            if mod_time > newest_file["modified_time"]:
                newest_file = {
                    "path": file["path"],
                    "name": file["name"],
                    "modified_time": mod_time
                }
                
            # Track oldest file
            if mod_time < oldest_file["modified_time"]:
                oldest_file = {
                    "path": file["path"],
                    "name": file["name"],
                    "modified_time": mod_time
                }
        
        # Convert file types to sorted list
        file_types_list = [
            {"type": t, "count": c, "percentage": (c / file_count) * 100}
            for t, c in file_types.items()
        ]
        file_types_list.sort(key=lambda x: x["count"], reverse=True)
        
        # Format human-readable size
        def format_size(size_bytes):
            if size_bytes < 1024:
                return f"{size_bytes} B"
            elif size_bytes < 1024 * 1024:
                return f"{size_bytes/1024:.1f} KB"
            elif size_bytes < 1024 * 1024 * 1024:
                return f"{size_bytes/(1024*1024):.1f} MB"
            else:
                return f"{size_bytes/(1024*1024*1024):.1f} GB"
        
        # Format human-readable dates
        def format_time(timestamp):
            from datetime import datetime
            dt = datetime.fromtimestamp(timestamp)
            return dt.strftime("%d-%m-%Y %H:%M:%S")
            
        # Get deeper analysis using Hyperbolic AI's heuristic function
        try:
            ai_analysis = self.ai_risk_analyzer.analyze_files_heuristic(all_files)
            recommendations = ai_analysis.get("recommendations", [])
        except Exception as e:
            logger.error(f"Error getting AI analysis: {str(e)}")
            recommendations = []
            
            # Add some default recommendations if AI analysis failed
            if file_count > 1000:
                recommendations.append("Gran cantidad de archivos detectados. Considera usar términos de búsqueda específicos.")
            
            # Add recommendations based on the most common file types
            if file_types_list:
                top_type = file_types_list[0]["type"]
                if top_type == "py":
                    recommendations.append("Proyecto Python detectado. Busca por nombres de función o clase específicos.")
                elif top_type == "js" or top_type == "ts":
                    recommendations.append("Proyecto JavaScript/TypeScript detectado. Busca por nombres de componentes o funciones.")
                elif top_type == "java":
                    recommendations.append("Proyecto Java detectado. Busca por nombres de clase o paquete.")
            
            # Check for specific file types like .cube (LUTs)
            cube_files = [f for f in all_files if f["type"].lower() == "cube"]
            if cube_files:
                cube_count = len(cube_files)
                # Add a more specific recommendation for LUT files
                cube_names = ", ".join([os.path.basename(f["path"]) for f in cube_files[:5]])
                if len(cube_files) > 5:
                    cube_names += f" y {len(cube_files) - 5} más"
                recommendations.append(f"Se encontraron {cube_count} archivos LUT (.cube): {cube_names}. Puedes buscarlos con 'lut' o '.cube' o 'extension cube'.")
        
        # Return formatted results
        duration = time.time() - start_time
        
        return {
            "total_files": file_count,
            "total_size": total_size,
            "total_size_formatted": format_size(total_size),
            "average_size": total_size / file_count,
            "average_size_formatted": format_size(total_size / file_count),
            "file_types": file_types_list,
            "largest_file": {
                "path": largest_file["path"],
                "name": largest_file["name"],
                "size": largest_file["size"],
                "size_formatted": format_size(largest_file["size"])
            },
            "newest_file": {
                "path": newest_file["path"],
                "name": newest_file["name"],
                "modified_time": newest_file["modified_time"],
                "modified_time_formatted": format_time(newest_file["modified_time"])
            },
            "oldest_file": {
                "path": oldest_file["path"],
                "name": oldest_file["name"],
                "modified_time": oldest_file["modified_time"],
                "modified_time_formatted": format_time(oldest_file["modified_time"])
            },
            "folders": folders,
            "duration": duration,
            "message": f"Análisis rápido completado en {duration:.2f} segundos",
            "recommendations": recommendations
        }