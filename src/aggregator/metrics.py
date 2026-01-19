"""
Aggregation metrics module.
Computes aggregation metrics from standardized records.
"""

from typing import List, Dict
from collections import defaultdict
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.utils.logger import setup_logger

logger = setup_logger("aggregator")


def _compute_metrics_internal(standardized_records: List[Dict]) -> Dict:
    """
    Internal function to compute aggregation metrics from standardized records.
    
    Args:
        standardized_records: List of standardized record dicts
    
    Returns:
        Dict with computed metrics
    """
    metrics = {
        "total_websites": 0,
        "websites_with_case_study": 0,
        "active_websites": 0,
        "inactive_websites": 0,
        "content_length_stats": {},
    }
    
    # Group records by website
    websites = defaultdict(dict)
    for record in standardized_records:
        website = record["website"]
        section = record["section"]
        websites[website][section] = {
            "content": record["content"],
            "isActive": record["isActive"],
            "crawl_timestamp": record["crawl_timestamp"],
        }
    
    metrics["total_websites"] = len(websites)
    
    # Count websites with case study content
    for website, sections in websites.items():
        case_study_content = sections.get("case_study", {}).get("content", "")
        if case_study_content and len(case_study_content.strip()) > 0:
            metrics["websites_with_case_study"] += 1
        
        # Count active/inactive
        is_active = sections.get("homepage", {}).get("isActive", False)
        if is_active:
            metrics["active_websites"] += 1
        else:
            metrics["inactive_websites"] += 1
    
    # Compute content length stats by section
    section_lengths = defaultdict(list)
    for record in standardized_records:
        section = record["section"]
        content_length = len(record["content"])
        section_lengths[section].append(content_length)
    
    for section, lengths in section_lengths.items():
        if lengths:
            metrics["content_length_stats"][section] = {
                "min": min(lengths),
                "max": max(lengths),
                "avg": sum(lengths) / len(lengths),
                "count": len(lengths),
            }
        else:
            metrics["content_length_stats"][section] = {
                "min": 0,
                "max": 0,
                "avg": 0,
                "count": 0,
            }
    
    logger.info(f"Computed metrics for {metrics['total_websites']} websites")
    return metrics


# Alias for backward compatibility
compute_metrics_from_records = _compute_metrics_internal


def aggregate_all_records(all_records: Dict[str, List[Dict]]) -> Dict:
    """
    Aggregate metrics from all websites' records.
    
    Args:
        all_records: Dict mapping website domain to list of standardized records
    
    Returns:
        Aggregated metrics dict
    """
    # Flatten all records
    all_standardized_records = []
    for records in all_records.values():
        all_standardized_records.extend(records)
    
    return _compute_metrics_internal(all_standardized_records)


def compute_metrics(transformed_path: str, run_id: str) -> str:
    """
    Clean function for standalone runner.
    Computes aggregation metrics from transformed JSONL file.
    
    Args:
        transformed_path: Path to JSONL file with standardized records
        run_id: Unique run identifier (timestamp string)
    
    Returns:
        Path to metrics.json file
    """
    import json
    from pathlib import Path
    from src.storage.local_s3 import LocalStorage
    from datetime import datetime
    
    logger.info(f"Starting metrics computation for run_id: {run_id}")
    
    # Load records from JSONL
    records = []
    jsonl_file = Path(transformed_path)
    
    if not jsonl_file.exists():
        raise FileNotFoundError(f"Transformed file not found: {transformed_path}")
    
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    
    logger.info(f"Loaded {len(records)} records from {transformed_path}")
    
    # Compute metrics using the internal function
    metrics = _compute_metrics_internal(records)
    
    # Save metrics
    storage = LocalStorage()
    
    # Convert run_id to timestamp if it's a string
    if isinstance(run_id, str):
        try:
            dt = datetime.strptime(run_id, "%Y%m%d_%H%M%S")
            timestamp = dt.timestamp()
        except:
            timestamp = datetime.now().timestamp()
    else:
        timestamp = run_id
    
    storage.save_aggregated_metrics(metrics, timestamp)
    
    timestamp_str = storage.get_timestamp_str(timestamp)
    metrics_path = storage.aggregated_path / timestamp_str / "metrics.json"
    
    logger.info(f"Metrics computation complete: saved to {metrics_path}")
    return str(metrics_path)

