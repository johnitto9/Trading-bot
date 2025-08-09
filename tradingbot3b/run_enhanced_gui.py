#!/usr/bin/env python3
# run_enhanced_gui.py

"""
Launcher for the enhanced trading bot GUI.
This script initializes the configuration, database, and starts the enhanced GUI.
"""

import os
import sys
import tkinter as tk
import asyncio
import threading
from typing import Dict, Any, Optional

from gui.windows.enhanced_main_window import EnhancedTradingBotGUI
from gui.styles import apply_styles
from config.config import Config
from core.analysis.market_data.data_manager import MarketDataManager
from utils.logger.base_logger import setup_module_logger

def main():
    """
    Main entry point for the enhanced trading bot GUI.
    """
    # Set up logging
    logger = setup_module_logger('main')
    logger.info("Starting Enhanced Trading Bot GUI")
    
    try:
        # Load configuration
        config = Config()
        logger.info("Configuration loaded successfully")
        
        # Create database manager
        db_manager = MarketDataManager()
        logger.info("Database manager initialized")
        
        # Create the Tkinter root window
        root = EnhancedTradingBotGUI(config, db_manager)
        
        # Apply styles
        apply_styles(root)
        logger.info("GUI styles applied")
        
        # Start the GUI event loop
        logger.info("Starting GUI mainloop")
        root.mainloop()
        
        logger.info("GUI mainloop terminated")
        
    except Exception as e:
        logger.error(f"Error starting the application: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()