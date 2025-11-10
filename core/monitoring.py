"""
Monitoring and metrics collection
"""
from typing import Dict
from collections import defaultdict
import time
import logging

logger = logging.getLogger(__name__)


class Metrics:
    """Simple in-memory metrics collector"""
    
    def __init__(self):
        self.counters: Dict[str, int] = defaultdict(int)
        self.gauges: Dict[str, float] = {}
        self.histograms: Dict[str, list] = defaultdict(list)
        self.start_time = time.time()
    
    def startup(self):
        """Initialize metrics on startup"""
        self.start_time = time.time()
        logger.info("Metrics initialized")
    
    def shutdown(self):
        """Cleanup on shutdown"""
        logger.info("Metrics shutdown")
    
    def increment_counter(self, name: str, value: int = 1):
        """Increment a counter metric"""
        self.counters[name] += value
    
    def record_gauge(self, name: str, value: float):
        """Record a gauge value"""
        self.gauges[name] = value
    
    def record_histogram(self, name: str, value: float):
        """Record a histogram value"""
        self.histograms[name].append(value)
        
        # Keep only last 1000 values to prevent memory growth
        if len(self.histograms[name]) > 1000:
            self.histograms[name] = self.histograms[name][-1000:]
    
    def increment_error_counter(self, error_type: str):
        """Increment error counter"""
        self.increment_counter(f"errors.{error_type}")
    
    def get_metrics(self) -> Dict:
        """Get all metrics as dictionary"""
        uptime = time.time() - self.start_time
        
        return {
            "uptime_seconds": uptime,
            "counters": dict(self.counters),
            "gauges": dict(self.gauges),
            "histograms": {
                name: {
                    "count": len(values),
                    "mean": sum(values) / len(values) if values else 0,
                    "min": min(values) if values else 0,
                    "max": max(values) if values else 0
                }
                for name, values in self.histograms.items()
            }
        }


# Global metrics instance
metrics = Metrics()


def log_request_metrics(method: str, path: str, status_code: int, duration: float):
    """Log request metrics"""
    metrics.increment_counter(f"requests.{method}.{status_code}")
    metrics.record_histogram("request_duration", duration)
    
    if status_code >= 400:
        metrics.increment_counter("requests.errors")
