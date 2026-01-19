"""
Data transformation module.
Transforms extracted sections into standardized records.
"""

from typing import List, Dict
from urllib.parse import urlparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.utils.logger import setup_logger

logger = setup_logger("transformer")


def create_standardized_record(
    website: str,
    section: str,
    content: str,
    crawl_timestamp: float,
    is_active: bool
) -> Dict:
    """
    Create a standardized record.
    
    Args:
        website: Website domain
        section: Section name (navbar, footer, homepage, case_study)
        content: Section content
        crawl_timestamp: Timestamp of crawl
        is_active: Whether website is active (HTTP 200 on homepage)
    
    Returns:
        Standardized record dict
    """
    return {
        "website": website,
        "section": section,
        "content": content,
        "crawl_timestamp": crawl_timestamp,
        "isActive": is_active,
    }


def transform_to_standardized_records(
    website_domain: str,
    extracted_sections: List[Dict],
    homepage_status: int
) -> List[Dict]:
    """
    Transform extracted sections into standardized records.
    
    Args:
        website_domain: Domain name of the website
        extracted_sections: List of extracted section dicts
        homepage_status: HTTP status code of homepage
    
    Returns:
        List of standardized records
    """
    records = []
    is_active = homepage_status == 200
    
    # Get crawl timestamp from first page (should be consistent)
    crawl_timestamp = extracted_sections[0].get("crawl_timestamp", 0) if extracted_sections else 0
    
    # Create records for each section type
    section_types = ["navbar", "footer", "homepage", "case_study"]
    
    # Aggregate content by section type
    section_content = {section: "" for section in section_types}
    
    for extracted in extracted_sections:
        for section_type in section_types:
            content = extracted.get(section_type, "")
            if content and len(content) > len(section_content[section_type]):
                # Keep the longest content for each section
                section_content[section_type] = content
    
    # Create one record per section
    for section_type in section_types:
        content = section_content[section_type]
        record = create_standardized_record(
            website=website_domain,
            section=section_type,
            content=content,
            crawl_timestamp=crawl_timestamp,
            is_active=is_active
        )
        records.append(record)
    
    logger.info(f"Created {len(records)} standardized records for {website_domain}")
    return records


def transform_records(extracted_manifest: dict, run_id: str) -> str:
    """
    Clean function for standalone runner.
    Transforms extracted sections into standardized JSONL records.
    
    Args:
        extracted_manifest: Dict mapping website domain to list of extracted sections
        run_id: Unique run identifier (timestamp string)
    
    Returns:
        Path to the JSONL file containing all standardized records
    """
    from src.storage.local_s3 import LocalStorage
    from urllib.parse import urlparse
    from datetime import datetime
    import json
    from pathlib import Path
    
    logger.info(f"Starting transformation for run_id: {run_id}")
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
    
    # Collect all standardized records
    all_records = []
    
    # We need raw data to get homepage status
    # For now, we'll use the http_status from extracted sections
    for domain, extracted_sections in extracted_manifest.items():
        if not extracted_sections:
            logger.warning(f"No extracted sections for {domain}, skipping transform")
            continue
        
        # Get homepage status - look for homepage section or use first section's status
        homepage_status = 0
        for section in extracted_sections:
            url = section.get("url", "").lower()
            # Check if this looks like a homepage (no path or just /)
            from urllib.parse import urlparse as parse_url
            parsed = parse_url(section.get("url", ""))
            if not parsed.path or parsed.path == "/":
                homepage_status = section.get("http_status", 0)
                break
        
        # Fallback to first section's status if no homepage found
        if homepage_status == 0 and extracted_sections:
            homepage_status = extracted_sections[0].get("http_status", 0)
        
        try:
            standardized_records = transform_to_standardized_records(
                domain, extracted_sections, homepage_status
            )
            
            # Save per-domain records
            storage.save_processed_data(domain, standardized_records, timestamp)
            
            # Collect for combined JSONL
            all_records.extend(standardized_records)
            
            logger.info(f"Transformed {len(standardized_records)} records for {domain}")
        except Exception as e:
            logger.error(f"Error transforming {domain}: {str(e)}")
            continue
    
    # Save combined JSONL file
    timestamp_str = storage.get_timestamp_str(timestamp)
    combined_dir = Path(storage.processed_path) / "combined" / timestamp_str
    combined_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = combined_dir / "all_records.jsonl"
    
    with open(jsonl_path, 'w', encoding='utf-8') as f:
        for record in all_records:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    
    logger.info(f"Transformation complete: {len(all_records)} total records saved to {jsonl_path}")
    return str(jsonl_path)

