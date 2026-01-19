"""
Local storage module simulating S3.
Handles saving and loading of raw HTML, processed data, and aggregated metrics.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.config import RAW_DATA_PATH, PROCESSED_DATA_PATH, AGGREGATED_DATA_PATH
from src.utils.logger import setup_logger

logger = setup_logger("storage")


class LocalStorage:
    """Local storage simulating S3 bucket structure."""
    
    def __init__(self):
        self.raw_path = Path(RAW_DATA_PATH)
        self.processed_path = Path(PROCESSED_DATA_PATH)
        self.aggregated_path = Path(AGGREGATED_DATA_PATH)
        
        # Create directories
        self.raw_path.mkdir(parents=True, exist_ok=True)
        self.processed_path.mkdir(parents=True, exist_ok=True)
        self.aggregated_path.mkdir(parents=True, exist_ok=True)
    
    def get_timestamp_str(self, timestamp: Optional[float] = None) -> str:
        """
        Get timestamp string for directory naming.
        
        Args:
            timestamp: Unix timestamp (defaults to now)
        
        Returns:
            Timestamp string in format YYYYMMDD_HHMMSS
        """
        if timestamp:
            dt = datetime.fromtimestamp(timestamp)
        else:
            dt = datetime.now()
        return dt.strftime("%Y%m%d_%H%M%S")
    
    def save_raw_data(
        self,
        website_domain: str,
        pages_data: List[Dict],
        timestamp: float
    ) -> bool:
        """
        Save raw HTML and metadata for a website.
        
        Args:
            website_domain: Website domain name
            pages_data: List of page data dicts
            timestamp: Crawl timestamp
        
        Returns:
            True if successful, False otherwise
        """
        try:
            timestamp_str = self.get_timestamp_str(timestamp)
            website_dir = self.raw_path / website_domain / timestamp_str
            website_dir.mkdir(parents=True, exist_ok=True)
            
            # Save metadata.json
            metadata = {
                "website": website_domain,
                "timestamp": timestamp,
                "crawl_time": datetime.fromtimestamp(timestamp).isoformat(),
                "pages_count": len(pages_data),
                "pages": [
                    {
                        "url": page.get("url", ""),
                        "http_status": page.get("http_status", 0),
                        "crawl_time": page.get("crawl_time", ""),
                    }
                    for page in pages_data
                ],
            }
            
            metadata_path = website_dir / "metadata.json"
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2)
            
            # Save HTML files
            for idx, page in enumerate(pages_data):
                html_path = website_dir / f"page_{idx + 1}.html"
                with open(html_path, 'w', encoding='utf-8') as f:
                    f.write(page.get("html", ""))
            
            logger.info(f"Saved raw data for {website_domain} to {website_dir}")
            return True
        
        except Exception as e:
            logger.error(f"Error saving raw data for {website_domain}: {str(e)}")
            return False
    
    def load_raw_data(
        self,
        website_domain: str,
        timestamp: float
    ) -> Optional[List[Dict]]:
        """
        Load raw data for a website (for idempotency checks).
        
        Args:
            website_domain: Website domain name
            timestamp: Crawl timestamp
        
        Returns:
            List of page data dicts or None if not found
        """
        try:
            timestamp_str = self.get_timestamp_str(timestamp)
            website_dir = self.raw_path / website_domain / timestamp_str
            
            if not website_dir.exists():
                return None
            
            metadata_path = website_dir / "metadata.json"
            if not metadata_path.exists():
                return None
            
            # Load metadata
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            # Load HTML files
            pages_data = []
            for idx in range(metadata["pages_count"]):
                html_path = website_dir / f"page_{idx + 1}.html"
                if html_path.exists():
                    with open(html_path, 'r', encoding='utf-8') as f:
                        html = f.read()
                    
                    page_info = metadata["pages"][idx]
                    pages_data.append({
                        "url": page_info["url"],
                        "html": html,
                        "http_status": page_info["http_status"],
                        "crawl_time": page_info["crawl_time"],
                        "timestamp": timestamp,
                    })
            
            return pages_data
        
        except Exception as e:
            logger.error(f"Error loading raw data for {website_domain}: {str(e)}")
            return None
    
    def save_processed_data(
        self,
        website_domain: str,
        standardized_records: List[Dict],
        timestamp: float
    ) -> bool:
        """
        Save processed standardized records as JSONL.
        
        Args:
            website_domain: Website domain name
            standardized_records: List of standardized record dicts
            timestamp: Crawl timestamp
        
        Returns:
            True if successful, False otherwise
        """
        try:
            timestamp_str = self.get_timestamp_str(timestamp)
            website_dir = self.processed_path / website_domain / timestamp_str
            website_dir.mkdir(parents=True, exist_ok=True)
            
            jsonl_path = website_dir / "records.jsonl"
            with open(jsonl_path, 'w', encoding='utf-8') as f:
                for record in standardized_records:
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
            
            logger.info(f"Saved processed data for {website_domain} to {jsonl_path}")
            return True
        
        except Exception as e:
            logger.error(f"Error saving processed data for {website_domain}: {str(e)}")
            return False
    
    def load_processed_data(
        self,
        website_domain: str,
        timestamp: float
    ) -> Optional[List[Dict]]:
        """
        Load processed data (for idempotency checks).
        
        Args:
            website_domain: Website domain name
            timestamp: Crawl timestamp
        
        Returns:
            List of standardized records or None if not found
        """
        try:
            timestamp_str = self.get_timestamp_str(timestamp)
            website_dir = self.processed_path / website_domain / timestamp_str
            jsonl_path = website_dir / "records.jsonl"
            
            if not jsonl_path.exists():
                return None
            
            records = []
            with open(jsonl_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        records.append(json.loads(line))
            
            return records
        
        except Exception as e:
            logger.error(f"Error loading processed data for {website_domain}: {str(e)}")
            return None
    
    def save_aggregated_metrics(
        self,
        metrics: Dict,
        timestamp: float
    ) -> bool:
        """
        Save aggregated metrics.
        
        Args:
            metrics: Metrics dict
            timestamp: Aggregation timestamp
        
        Returns:
            True if successful, False otherwise
        """
        try:
            timestamp_str = self.get_timestamp_str(timestamp)
            metrics_path = self.aggregated_path / timestamp_str / "metrics.json"
            metrics_path.parent.mkdir(parents=True, exist_ok=True)
            
            metrics_with_timestamp = {
                "timestamp": timestamp,
                "aggregation_time": datetime.fromtimestamp(timestamp).isoformat(),
                **metrics,
            }
            
            with open(metrics_path, 'w', encoding='utf-8') as f:
                json.dump(metrics_with_timestamp, f, indent=2)
            
            logger.info(f"Saved aggregated metrics to {metrics_path}")
            return True
        
        except Exception as e:
            logger.error(f"Error saving aggregated metrics: {str(e)}")
            return False
    
    def load_aggregated_metrics(
        self,
        timestamp: float
    ) -> Optional[Dict]:
        """
        Load aggregated metrics (for idempotency checks).
        
        Args:
            timestamp: Aggregation timestamp
        
        Returns:
            Metrics dict or None if not found
        """
        try:
            timestamp_str = self.get_timestamp_str(timestamp)
            metrics_path = self.aggregated_path / timestamp_str / "metrics.json"
            
            if not metrics_path.exists():
                return None
            
            with open(metrics_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        except Exception as e:
            logger.error(f"Error loading aggregated metrics: {str(e)}")
            return None

