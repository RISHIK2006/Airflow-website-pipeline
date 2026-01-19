"""
Standalone pipeline runner script.
Runs the entire pipeline without Airflow/Docker.

Usage:
    python run_pipeline.py
"""

import sys
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.config import SAMPLE_WEBSITES
from src.crawler.crawl import crawl_websites
from src.extractor.extract import extract_sections
from src.transformer.model import transform_records
from src.aggregator.metrics import compute_metrics
from src.utils.logger import setup_logger

logger = setup_logger("pipeline_runner")


def main():
    """Main pipeline execution function."""
    print("=" * 80)
    print("Website Pipeline Runner")
    print("=" * 80)
    print()
    
    # Generate unique run ID
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"Run ID: {run_id}")
    print(f"Websites to process: {len(SAMPLE_WEBSITES)}")
    print()
    
    try:
        # Step 1: Crawl websites
        print("-" * 80)
        print("STEP 1: Crawling websites...")
        print("-" * 80)
        logger.info("Starting crawl step")
        
        raw_manifest = crawl_websites(SAMPLE_WEBSITES, run_id)
        
        crawled_count = sum(1 for pages in raw_manifest.values() if pages)
        total_pages = sum(len(pages) for pages in raw_manifest.values())
        
        print(f"✓ Crawled {crawled_count} websites ({total_pages} total pages)")
        print(f"  Raw HTML saved to: data/raw/<domain>/{run_id}/")
        print()
        
        # Step 2: Extract sections
        print("-" * 80)
        print("STEP 2: Extracting content sections...")
        print("-" * 80)
        logger.info("Starting extraction step")
        
        extracted_manifest = extract_sections(raw_manifest, run_id)
        
        extracted_count = sum(1 for sections in extracted_manifest.values() if sections)
        total_sections = sum(len(sections) for sections in extracted_manifest.values())
        
        print(f"✓ Extracted sections from {extracted_count} websites ({total_sections} total sections)")
        print()
        
        # Step 3: Transform to standardized records
        print("-" * 80)
        print("STEP 3: Transforming to standardized records...")
        print("-" * 80)
        logger.info("Starting transformation step")
        
        jsonl_path = transform_records(extracted_manifest, run_id)
        
        print(f"✓ Transformed records saved to: {jsonl_path}")
        print(f"  Per-domain records: data/processed/<domain>/{run_id}/records.jsonl")
        print()
        
        # Step 4: Compute aggregation metrics
        print("-" * 80)
        print("STEP 4: Computing aggregation metrics...")
        print("-" * 80)
        logger.info("Starting aggregation step")
        
        metrics_path = compute_metrics(jsonl_path, run_id)
        
        print(f"✓ Metrics computed and saved to: {metrics_path}")
        print()
        
        # Final summary
        print("=" * 80)
        print("PIPELINE EXECUTION COMPLETE")
        print("=" * 80)
        print()
        print("Output Summary:")
        print(f"  Raw Data:        data/raw/<domain>/{run_id}/")
        print(f"  Processed Data:  data/processed/<domain>/{run_id}/records.jsonl")
        print(f"  Combined JSONL:   {jsonl_path}")
        print(f"  Metrics:         {metrics_path}")
        print()
        print("=" * 80)
        
        logger.info("Pipeline execution completed successfully")
        return 0
    
    except Exception as e:
        print()
        print("=" * 80)
        print("ERROR: Pipeline execution failed")
        print("=" * 80)
        print(f"Error: {str(e)}")
        print()
        logger.error(f"Pipeline execution failed: {str(e)}", exc_info=True)
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

