# gui/widgets/system_monitor.py

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any, List, Callable, Optional
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import time
from datetime import datetime, timedelta
import threading
import queue
import psutil
import numpy as np

class StatusIndicator(ttk.Frame):
    """A simple status indicator with colored circle and label."""
    
    def __init__(self, parent, label_text: str = "Status"):
        super().__init__(parent)
        
        # Canvas for the status circle
        self.canvas = tk.Canvas(self, width=15, height=15, bg='#2E3440', highlightthickness=0)
        self.canvas.pack(side=tk.LEFT, padx=(0, 5))
        
        # Draw the initial circle (gray/unknown status)
        self.indicator = self.canvas.create_oval(2, 2, 13, 13, fill='#4C566A', outline='')
        
        # Label for the status text
        self.label = ttk.Label(self, text=label_text, style='TLabel')
        self.label.pack(side=tk.LEFT)
        
        # Status text (separate from the label)
        self.status_text = ttk.Label(self, text="Unknown", style='TLabel')
        self.status_text.pack(side=tk.LEFT, padx=(5, 0))
        
    def set_status(self, status: str, color: str):
        """Update the status indicator."""
        self.canvas.itemconfig(self.indicator, fill=color)
        self.status_text.config(text=status)


class ResourceMonitor(ttk.LabelFrame):
    """Monitor for system resources (CPU, memory, etc.)."""
    
    def __init__(self, parent):
        super().__init__(parent, text="System Resources", style='TLabelframe')
        
        # Container for resource displays
        self.resources_frame = ttk.Frame(self)
        self.resources_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # CPU usage display
        ttk.Label(self.resources_frame, text="CPU:", style='TLabel').grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.cpu_progress = ttk.Progressbar(self.resources_frame, length=150, mode='determinate', maximum=100)
        self.cpu_progress.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        self.cpu_label = ttk.Label(self.resources_frame, text="0%", style='TLabel', width=6)
        self.cpu_label.grid(row=0, column=2, sticky=tk.W, padx=5, pady=2)
        
        # Memory usage display
        ttk.Label(self.resources_frame, text="Memory:", style='TLabel').grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.memory_progress = ttk.Progressbar(self.resources_frame, length=150, mode='determinate', maximum=100)
        self.memory_progress.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        self.memory_label = ttk.Label(self.resources_frame, text="0%", style='TLabel', width=6)
        self.memory_label.grid(row=1, column=2, sticky=tk.W, padx=5, pady=2)
        
        # Disk usage display
        ttk.Label(self.resources_frame, text="Disk I/O:", style='TLabel').grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        self.disk_progress = ttk.Progressbar(self.resources_frame, length=150, mode='determinate', maximum=100)
        self.disk_progress.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        self.disk_label = ttk.Label(self.resources_frame, text="0%", style='TLabel', width=6)
        self.disk_label.grid(row=2, column=2, sticky=tk.W, padx=5, pady=2)
        
        # Network usage display
        ttk.Label(self.resources_frame, text="Network:", style='TLabel').grid(row=3, column=0, sticky=tk.W, padx=5, pady=2)
        self.network_progress = ttk.Progressbar(self.resources_frame, length=150, mode='determinate', maximum=100)
        self.network_progress.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        self.network_label = ttk.Label(self.resources_frame, text="0 KB/s", style='TLabel', width=6)
        self.network_label.grid(row=3, column=2, sticky=tk.W, padx=5, pady=2)
        
        # Column and row configuration
        self.resources_frame.columnconfigure(1, weight=1)
        
        # Store previous network stats for calculating rates
        self.prev_net_io = psutil.net_io_counters()
        self.prev_time = time.time()
        
    def update_resources(self):
        """Update the resource usage displays."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=None)
            self.cpu_progress['value'] = cpu_percent
            self.cpu_label.config(text=f"{cpu_percent:.1f}%")
            
            # Memory usage
            memory = psutil.virtual_memory()
            self.memory_progress['value'] = memory.percent
            self.memory_label.config(text=f"{memory.percent:.1f}%")
            
            # Disk I/O
            disk_io = psutil.disk_io_counters()
            # We'll use a simple scale for disk activity where 100% is arbitrary
            disk_activity = min(disk_io.read_count + disk_io.write_count % 100, 100)
            self.disk_progress['value'] = disk_activity
            self.disk_label.config(text=f"{disk_activity:.1f}%")
            
            # Network usage
            current_net_io = psutil.net_io_counters()
            current_time = time.time()
            
            time_delta = current_time - self.prev_time
            if time_delta > 0:
                # Calculate network activity rate in KB/s
                bytes_sent = current_net_io.bytes_sent - self.prev_net_io.bytes_sent
                bytes_recv = current_net_io.bytes_recv - self.prev_net_io.bytes_recv
                total_bytes = bytes_sent + bytes_recv
                kb_per_sec = (total_bytes / 1024) / time_delta
                
                # Update the progress bar (arbitrary scale where 100% is 1MB/s)
                net_percent = min(kb_per_sec / 1024 * 100, 100)
                self.network_progress['value'] = net_percent
                
                # Format the label based on size
                if kb_per_sec > 1024:
                    self.network_label.config(text=f"{kb_per_sec / 1024:.1f} MB/s")
                else:
                    self.network_label.config(text=f"{kb_per_sec:.1f} KB/s")
                
                # Update previous values for next calculation
                self.prev_net_io = current_net_io
                self.prev_time = current_time
                
        except Exception as e:
            print(f"Error updating resource monitor: {e}")


class SystemStatusPanel(ttk.LabelFrame):
    """Panel showing system status indicators."""
    
    def __init__(self, parent):
        super().__init__(parent, text="System Status", style='TLabelframe')
        
        # Container for status indicators
        status_frame = ttk.Frame(self)
        status_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Trading status
        self.trading_status = StatusIndicator(status_frame, "Trading Status:")
        self.trading_status.pack(anchor=tk.W, pady=2)
        
        # Exchange connection
        self.exchange_status = StatusIndicator(status_frame, "Exchange Connection:")
        self.exchange_status.pack(anchor=tk.W, pady=2)
        
        # Database connection
        self.database_status = StatusIndicator(status_frame, "Database Connection:")
        self.database_status.pack(anchor=tk.W, pady=2)
        
        # AI module status
        self.ai_status = StatusIndicator(status_frame, "AI Module:")
        self.ai_status.pack(anchor=tk.W, pady=2)
        
        # Risk manager status
        self.risk_status = StatusIndicator(status_frame, "Risk Manager:")
        self.risk_status.pack(anchor=tk.W, pady=2)
        
        # Order manager status
        self.order_status = StatusIndicator(status_frame, "Order Manager:")
        self.order_status.pack(anchor=tk.W, pady=2)
        
    def update_statuses(self, statuses: Dict[str, Dict[str, str]]):
        """Update all status indicators."""
        status_map = {
            'trading': self.trading_status,
            'exchange': self.exchange_status,
            'database': self.database_status,
            'ai': self.ai_status,
            'risk': self.risk_status,
            'order': self.order_status
        }
        
        color_map = {
            'OK': '#A3BE8C',
            'WARNING': '#EBCB8B',
            'ERROR': '#BF616A',
            'INACTIVE': '#4C566A',
            'UNKNOWN': '#4C566A'
        }
        
        for key, indicator in status_map.items():
            if key in statuses:
                status = statuses[key].get('status', 'UNKNOWN')
                message = statuses[key].get('message', status)
                color = color_map.get(status, '#4C566A')
                indicator.set_status(message, color)
            else:
                indicator.set_status('Unknown', '#4C566A')


class BotControlPanel(ttk.LabelFrame):
    """Control panel for starting/stopping the bot and changing settings."""
    
    def __init__(self, parent, start_callback: Callable, stop_callback: Callable, 
                reset_callback: Callable, settings_callback: Callable):
        super().__init__(parent, text="Bot Controls", style='TLabelframe')
        self.start_callback = start_callback
        self.stop_callback = stop_callback
        self.reset_callback = reset_callback
        self.settings_callback = settings_callback
        
        # Bot state
        self.is_running = False
        
        # Main container
        control_frame = ttk.Frame(self)
        control_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Start/Stop button
        self.start_button = ttk.Button(
            control_frame, 
            text="Start Bot", 
            command=self._toggle_bot,
            width=20
        )
        self.start_button.pack(pady=5)
        
        # Reset button
        self.reset_button = ttk.Button(
            control_frame, 
            text="Reset Bot",
            command=self._reset_bot,
            width=20
        )
        self.reset_button.pack(pady=5)
        
        # Settings button
        self.settings_button = ttk.Button(
            control_frame, 
            text="Settings",
            command=self._open_settings,
            width=20
        )
        self.settings_button.pack(pady=5)
        
        # Timestamp display
        timestamp_frame = ttk.Frame(control_frame)
        timestamp_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(timestamp_frame, text="Started:", style='TLabel').pack(side=tk.LEFT, padx=(0, 5))
        self.start_time_label = ttk.Label(timestamp_frame, text="Not started", style='TLabel')
        self.start_time_label.pack(side=tk.LEFT)
        
        # Uptime display
        uptime_frame = ttk.Frame(control_frame)
        uptime_frame.pack(fill=tk.X)
        
        ttk.Label(uptime_frame, text="Uptime:", style='TLabel').pack(side=tk.LEFT, padx=(0, 5))
        self.uptime_label = ttk.Label(uptime_frame, text="0:00:00", style='TLabel')
        self.uptime_label.pack(side=tk.LEFT)
        
        # State variables for time tracking
        self.start_time = None
        
    def _toggle_bot(self):
        """Toggle bot between running and stopped states."""
        if not self.is_running:
            # Start the bot
            try:
                self.start_callback()
                self.is_running = True
                self.start_button.config(text="Stop Bot")
                self.reset_button.config(state="disabled")
                
                # Record start time
                self.start_time = datetime.now()
                self.start_time_label.config(text=self.start_time.strftime("%Y-%m-%d %H:%M:%S"))
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to start bot: {str(e)}")
        else:
            # Stop the bot
            try:
                self.stop_callback()
                self.is_running = False
                self.start_button.config(text="Start Bot")
                self.reset_button.config(state="normal")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to stop bot: {str(e)}")
    
    def _reset_bot(self):
        """Reset the bot state."""
        if not self.is_running:
            try:
                self.reset_callback()
                # Reset the timestamp display
                self.start_time = None
                self.start_time_label.config(text="Not started")
                self.uptime_label.config(text="0:00:00")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to reset bot: {str(e)}")
        else:
            messagebox.showwarning("Warning", "Stop the bot before resetting.")
    
    def _open_settings(self):
        """Open the settings dialog."""
        self.settings_callback()
    
    def update_uptime(self):
        """Update the uptime display."""
        if self.is_running and self.start_time:
            uptime = datetime.now() - self.start_time
            hours = uptime.seconds // 3600
            minutes = (uptime.seconds % 3600) // 60
            seconds = uptime.seconds % 60
            
            uptime_text = f"{uptime.days}d {hours:02d}:{minutes:02d}:{seconds:02d}"
            self.uptime_label.config(text=uptime_text)


class LogViewer(ttk.LabelFrame):
    """Widget for displaying application logs."""
    
    def __init__(self, parent, max_lines: int = 100):
        super().__init__(parent, text="System Logs", style='TLabelframe')
        self.max_lines = max_lines
        
        # Create text widget with scrollbar
        self.log_text = tk.Text(self, wrap=tk.WORD, height=10, bg='#3B4252', fg='#D8DEE9')
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Define tags for different log levels
        self.log_text.tag_configure('INFO', foreground='#88C0D0')
        self.log_text.tag_configure('DEBUG', foreground='#81A1C1')
        self.log_text.tag_configure('WARNING', foreground='#EBCB8B')
        self.log_text.tag_configure('ERROR', foreground='#BF616A')
        self.log_text.tag_configure('CRITICAL', foreground='#BF616A', font=('Arial', 12, 'bold'))
        self.log_text.tag_configure('timestamp', foreground='#4C566A', font=('Arial', 9))
        
        # Disable editing
        self.log_text.configure(state='disabled')
        
        # Add log filter controls
        filter_frame = ttk.Frame(self)
        filter_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=5)
        
        ttk.Label(filter_frame, text="Show:", style='TLabel').pack(side=tk.LEFT, padx=5)
        
        # Filter checkboxes
        self.show_info = tk.BooleanVar(value=True)
        self.show_debug = tk.BooleanVar(value=False)
        self.show_warning = tk.BooleanVar(value=True)
        self.show_error = tk.BooleanVar(value=True)
        
        ttk.Checkbutton(filter_frame, text="INFO", variable=self.show_info, 
                        command=self._apply_filters).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(filter_frame, text="DEBUG", variable=self.show_debug, 
                        command=self._apply_filters).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(filter_frame, text="WARNING", variable=self.show_warning, 
                        command=self._apply_filters).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(filter_frame, text="ERROR", variable=self.show_error, 
                        command=self._apply_filters).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(filter_frame, text="Clear", command=self.clear_logs).pack(side=tk.RIGHT, padx=5)
        
        # Store log entries for filtering
        self.log_entries = []
        
    def add_log(self, message: str, level: str = 'INFO', timestamp: Optional[datetime] = None):
        """
        Add a new log entry.
        
        Args:
            message: The log message
            level: Log level (INFO, DEBUG, WARNING, ERROR, CRITICAL)
            timestamp: Optional timestamp (defaults to current time)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        # Format timestamp
        timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")
        
        # Store log entry for filtering
        self.log_entries.append({
            'timestamp': timestamp,
            'level': level,
            'message': message,
            'formatted': f"[{timestamp_str}] [{level}] {message}\n"
        })
        
        # Trim log entries if exceeded max
        if len(self.log_entries) > self.max_lines:
            self.log_entries = self.log_entries[-self.max_lines:]
        
        # Apply filters and update display
        self._apply_filters()
    
    def _apply_filters(self):
        """Apply log level filters and update the display."""
        self.log_text.configure(state='normal')
        self.log_text.delete('1.0', tk.END)
        
        # Get filter states
        show_levels = []
        if self.show_info.get():
            show_levels.append('INFO')
        if self.show_debug.get():
            show_levels.append('DEBUG')
        if self.show_warning.get():
            show_levels.append('WARNING')
        if self.show_error.get():
            show_levels.extend(['ERROR', 'CRITICAL'])
        
        # Filter and display log entries
        for entry in self.log_entries:
            if entry['level'] in show_levels:
                # Insert timestamp
                timestamp_str = entry['timestamp'].strftime("%H:%M:%S")
                self.log_text.insert(tk.END, f"[{timestamp_str}] ", 'timestamp')
                
                # Insert message with level tag
                self.log_text.insert(tk.END, f"[{entry['level']}] {entry['message']}\n", entry['level'])
        
        # Disable editing and scroll to end
        self.log_text.configure(state='disabled')
        self.log_text.see(tk.END)
    
    def clear_logs(self):
        """Clear all log entries."""
        self.log_entries = []
        self.log_text.configure(state='normal')
        self.log_text.delete('1.0', tk.END)
        self.log_text.configure(state='disabled')


class SystemMonitor(ttk.Frame):
    """
    Main system monitoring panel combining all monitoring components.
    """
    
    def __init__(self, parent, start_callback: Callable, stop_callback: Callable, 
                reset_callback: Callable, settings_callback: Callable):
        super().__init__(parent, style='TFrame')
        
        # Create layout frames
        top_frame = ttk.Frame(self, style='TFrame')
        top_frame.pack(fill=tk.X, padx=5, pady=5)
        
        bottom_frame = ttk.Frame(self, style='TFrame')
        bottom_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        left_frame = ttk.Frame(top_frame, style='TFrame')
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        right_frame = ttk.Frame(top_frame, style='TFrame')
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        # Create components
        self.system_status = SystemStatusPanel(left_frame)
        self.system_status.pack(fill=tk.BOTH, expand=True)
        
        self.resource_monitor = ResourceMonitor(right_frame)
        self.resource_monitor.pack(fill=tk.BOTH, expand=True)
        
        self.bot_control = BotControlPanel(right_frame, start_callback, stop_callback, 
                                          reset_callback, settings_callback)
        self.bot_control.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        self.log_viewer = LogViewer(bottom_frame)
        self.log_viewer.pack(fill=tk.BOTH, expand=True)
        
        # Queue for log messages
        self.log_queue = queue.Queue()
        
        # Start update timers
        self._start_update_timers()
        
    def _start_update_timers(self):
        """Start all update timers for dynamic components."""
        # Update resources every 2 seconds
        self.after(2000, self._update_resources)
        
        # Update uptime every second
        self.after(1000, self._update_uptime)
        
        # Check log queue every 100ms
        self.after(100, self._process_log_queue)
        
    def _update_resources(self):
        """Update resource monitor and schedule next update."""
        self.resource_monitor.update_resources()
        self.after(2000, self._update_resources)
        
    def _update_uptime(self):
        """Update bot uptime display and schedule next update."""
        self.bot_control.update_uptime()
        self.after(1000, self._update_uptime)
        
    def _process_log_queue(self):
        """Process any pending log messages in the queue."""
        try:
            while True:
                log = self.log_queue.get_nowait()
                self.log_viewer.add_log(
                    message=log.get('message', ''),
                    level=log.get('level', 'INFO'),
                    timestamp=log.get('timestamp')
                )
        except queue.Empty:
            pass
        
        # Schedule next check
        self.after(100, self._process_log_queue)
        
    def update_system_status(self, statuses: Dict[str, Dict[str, str]]):
        """Update the system status indicators."""
        self.system_status.update_statuses(statuses)
        
    def add_log(self, message: str, level: str = 'INFO'):
        """Add a log message to the queue."""
        self.log_queue.put({
            'message': message,
            'level': level,
            'timestamp': datetime.now()
        })