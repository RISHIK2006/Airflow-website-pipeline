"""
Airflow DAG for website pipeline.
Orchestrates the end-to-end pipeline: crawl → store_raw → extract_tag → transform_standard → aggregate
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
import sys
from pathlib import Path
from urllib.parse import urlparse

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.config import SAMPLE_WEBSITES
from src.crawler.crawl import crawl_websites
from src.extractor.extract import extract_from_pages
from src.transformer.model import transform_to_standardized_records
from src.aggregator.metrics import aggregate_all_records
from src.storage.local_s3 import LocalStorage
from src.utils.logger import setup_logger

logger = setup_logger("airflow_dag")

# Default arguments
default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

# DAG definition
dag = DAG(
    "website_pipeline",
    default_args=default_args,
    description="End-to-end website crawling and processing pipeline",
    schedule_interval=timedelta(days=1),  # Run daily
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["data_engineering", "web_scraping", "etl"],
)


def crawl_task(ti):
    """Crawl websites and store results in XCom."""
    logger.info("Starting crawl task")
    storage = LocalStorage()
    timestamp = datetime.now().timestamp()

    # ✅ generate run_id for your pipeline
    run_id = f"airflow_{ti.dag_id}_{ti.run_id}"

    all_crawled = {}
    for website in SAMPLE_WEBSITES:
        domain = urlparse(
            website if website.startswith("http") else f"https://{website}"
        ).netloc

        # Check if already exists
        existing = storage.load_raw_data(domain, timestamp)
        if existing:
            logger.info(f"Skipping crawl for {domain} - already exists")
            all_crawled[domain] = existing
            continue

        # ✅ FIX: Pass run_id
        pages = crawl_websites([website], run_id)

        if domain in pages:
            all_crawled[domain] = pages[domain]

    # Store in XCom for downstream tasks
    ti.xcom_push(key="crawled_data", value=all_crawled)
    ti.xcom_push(key="crawl_timestamp", value=timestamp)

    logger.info(f"Crawled {len(all_crawled)} websites")
    return all_crawled


def store_raw_task(ti):
    """Store raw HTML and metadata."""
    logger.info("Starting store_raw task")
    storage = LocalStorage()

    crawled_data = ti.xcom_pull(key="crawled_data", task_ids="crawl") or {}
    timestamp = ti.xcom_pull(key="crawl_timestamp", task_ids="crawl")

    if not crawled_data:
        logger.warning("No crawled data found in XCom")
        return []

    stored_domains = []
    for domain, pages_data in crawled_data.items():
        if not pages_data:
            logger.warning(f"No pages data for {domain}")
            continue

        existing = storage.load_raw_data(domain, timestamp)
        if existing:
            logger.info(f"Skipping storage for {domain} - already exists")
            continue

        success = storage.save_raw_data(domain, pages_data, timestamp)
        if success:
            stored_domains.append(domain)

    logger.info(f"Stored raw data for {len(stored_domains)} websites")
    return stored_domains


def extract_tag_task(ti):
    """Extract and tag content sections."""
    logger.info("Starting extract_tag task")

    crawled_data = ti.xcom_pull(key="crawled_data", task_ids="crawl") or {}

    if not crawled_data:
        logger.warning("No crawled data found in XCom")
        return {}

    extracted_data = {}
    for domain, pages_data in crawled_data.items():
        if not pages_data:
            logger.warning(f"No pages data for {domain}, skipping extraction")
            extracted_data[domain] = []
            continue

        try:
            extracted_sections = extract_from_pages(pages_data)
            extracted_data[domain] = extracted_sections
        except Exception as e:
            logger.error(f"Error extracting from {domain}: {str(e)}")
            extracted_data[domain] = []

    ti.xcom_push(key="extracted_data", value=extracted_data)

    logger.info(f"Extracted sections from {len(extracted_data)} websites")
    return extracted_data


def transform_standard_task(ti):
    """Transform to standardized records."""
    logger.info("Starting transform_standard task")

    extracted_data = ti.xcom_pull(key="extracted_data", task_ids="extract_tag") or {}
    crawled_data = ti.xcom_pull(key="crawled_data", task_ids="crawl") or {}
    timestamp = ti.xcom_pull(key="crawl_timestamp", task_ids="crawl")

    if not extracted_data:
        logger.warning("No extracted data found in XCom")
        return {}

    storage = LocalStorage()
    all_records = {}

    for domain, extracted_sections in extracted_data.items():
        if not extracted_sections:
            logger.warning(f"No extracted sections for {domain}, skipping transform")
            continue

        pages_data = crawled_data.get(domain, [])
        homepage_status = pages_data[0].get("http_status", 0) if pages_data else 0

        try:
            standardized_records = transform_to_standardized_records(
                domain, extracted_sections, homepage_status
            )

            existing = storage.load_processed_data(domain, timestamp)
            if existing:
                logger.info(f"Skipping transform save for {domain} - already exists")
                all_records[domain] = existing
            else:
                storage.save_processed_data(domain, standardized_records, timestamp)
                all_records[domain] = standardized_records

        except Exception as e:
            logger.error(f"Error transforming {domain}: {str(e)}")
            continue

    ti.xcom_push(key="standardized_records", value=all_records)

    logger.info(f"Transformed {len(all_records)} websites")
    return all_records


def aggregate_task(ti):
    """Compute aggregation metrics."""
    logger.info("Starting aggregate task")

    all_records = ti.xcom_pull(key="standardized_records", task_ids="transform_standard") or {}
    timestamp = ti.xcom_pull(key="crawl_timestamp", task_ids="crawl")

    if not all_records:
        logger.warning("No standardized records found in XCom")
        return {}

    storage = LocalStorage()

    existing_metrics = storage.load_aggregated_metrics(timestamp)
    if existing_metrics:
        logger.info("Skipping aggregation - already exists")
        return existing_metrics

    try:
        metrics = aggregate_all_records(all_records)
        storage.save_aggregated_metrics(metrics, timestamp)

        logger.info(
            f"Aggregation complete: {metrics.get('total_websites', 0)} websites processed"
        )
        return metrics
    except Exception as e:
        logger.error(f"Error computing metrics: {str(e)}")
        raise


# Define tasks
with dag:
    crawl = PythonOperator(
        task_id="crawl",
        python_callable=crawl_task,
    )

    store_raw = PythonOperator(
        task_id="store_raw",
        python_callable=store_raw_task,
    )

    extract_tag = PythonOperator(
        task_id="extract_tag",
        python_callable=extract_tag_task,
    )

    transform_standard = PythonOperator(
        task_id="transform_standard",
        python_callable=transform_standard_task,
    )

    aggregate = PythonOperator(
        task_id="aggregate",
        python_callable=aggregate_task,
    )

    crawl >> store_raw >> extract_tag >> transform_standard >> aggregate
