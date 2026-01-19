# Data Engineer Intern - Evaluation Task

A comprehensive end-to-end data pipeline for crawling websites, extracting content sections, transforming data into standardized records, and computing aggregation metrics. Orchestrated using Apache Airflow with idempotent operations and robust error handling.

## Project Overview

This pipeline implements a scalable web scraping and data processing system that:

1. **Crawls** 5-10 company websites (scalable to n websites)
2. **Stores** raw HTML and metadata in a local S3-like structure
3. **Extracts** and tags content into sections (navbar, homepage, footer, case_study)
4. **Transforms** extracted content into standardized records
5. **Aggregates** metrics across all websites
6. **Orchestrates** the entire process via an idempotent Airflow DAG

## Project Structure

```
project 091/
├── README.md
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── dags/
│   └── website_pipeline_dag.py
├── src/
│   ├── config.py
│   ├── utils/
│   │   └── logger.py
│   ├── crawler/
│   │   └── crawl.py
│   ├── extractor/
│   │   └── extract.py
│   ├── transformer/
│   │   └── model.py
│   ├── aggregator/
│   │   └── metrics.py
│   └── storage/
│       └── local_s3.py
└── data/
    ├── raw/<website_domain>/<crawl_timestamp>/
    ├── processed/<website_domain>/<crawl_timestamp>/
    └── aggregated/<crawl_timestamp>/
```

## Features

### 1. **Scalable Crawling**
- Crawls homepage and discovers internal pages
- Specifically targets navbar, footer, and case study pages
- Uses URL patterns and anchor text analysis
- Configurable max pages per site
- Respectful crawling with delays

### 2. **Intelligent Content Extraction**
- Uses HTML5 semantic tags (nav, footer, article, main)
- Falls back to class/id pattern matching
- URL pattern detection for case studies
- Clean text extraction with whitespace normalization

### 3. **Standardized Data Model**
- Consistent record format: `{website, section, content, crawl_timestamp, isActive}`
- One record per section per website
- JSONL format for processed data
- Easy to query and analyze

### 4. **Comprehensive Aggregations**
- Number of websites with case study content
- Active vs inactive website counts
- Content length statistics (min/max/avg) by section
- Extensible metric framework

### 5. **Idempotent Airflow DAG**
- Skips processing if data already exists for same timestamp
- Retry mechanism (2 retries with 5-minute delay)
- Task-level error handling
- XCom for data passing between tasks

### 6. **Robust Error Handling**
- Comprehensive logging at all stages
- Graceful failure handling
- Continues processing other websites if one fails
- Detailed error messages with context

## Installation & Setup

### Prerequisites

- Docker and Docker Compose installed
- Python 3.8+ (for local development)
- At least 4GB RAM and 2 CPUs recommended

### Step 1: Clone and Navigate

```bash
cd "project 091"
```

### Step 2: Set Up Environment

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` if needed (defaults should work).

### Step 3: Initialize Airflow

Set the Airflow user ID (Linux/Mac):

```bash
echo -e "AIRFLOW_UID=$(id -u)" > .env
```

On Windows, the default UID (50000) should work.

### Step 4: Start Services

```bash
docker-compose up -d
```

This will:
- Build the Airflow image with dependencies
- Start PostgreSQL database
- Initialize Airflow database
- Start Airflow webserver (port 8080)
- Start Airflow scheduler

### Step 5: Access Airflow UI

Open your browser and navigate to:
```
http://localhost:8080
```

Default credentials:
- Username: `airflow`
- Password: `airflow`

## Usage

### Running the Pipeline

1. **Via Airflow UI:**
   - Navigate to the DAGs page
   - Find `website_pipeline` DAG
   - Toggle it ON (if paused)
   - Click "Trigger DAG" to run manually
   - Or wait for scheduled execution (daily)

2. **Monitor Execution:**
   - Click on the DAG name
   - View Graph/Tree view to see task status
   - Click on individual tasks to see logs
   - Check XCom values for intermediate data

### Pipeline Tasks

The DAG consists of 5 sequential tasks:

1. **crawl**: Fetches websites and discovers pages
2. **store_raw**: Saves raw HTML and metadata
3. **extract_tag**: Extracts and tags content sections
4. **transform_standard**: Creates standardized records
5. **aggregate**: Computes aggregation metrics

### Viewing Results

**Raw Data:**
```
data/raw/<website_domain>/<timestamp>/
├── metadata.json
├── page_1.html
├── page_2.html
└── ...
```

**Processed Data:**
```
data/processed/<website_domain>/<timestamp>/
└── records.jsonl
```

**Aggregated Metrics:**
```
data/aggregated/<timestamp>/
└── metrics.json
```

### Sample Metrics Output

```json
{
  "timestamp": 1704067200.0,
  "aggregation_time": "2024-01-01T00:00:00",
  "total_websites": 8,
  "websites_with_case_study": 5,
  "active_websites": 7,
  "inactive_websites": 1,
  "content_length_stats": {
    "navbar": {
      "min": 50,
      "max": 500,
      "avg": 250,
      "count": 8
    },
    "footer": {
      "min": 100,
      "max": 1000,
      "avg": 500,
      "count": 8
    },
    ...
  }
}
```

## Configuration

### Adding Websites

Edit `src/config.py`:

```python
SAMPLE_WEBSITES = [
    "https://www.example.com",
    "https://www.another-site.com",
    # Add more websites here
]
```

### Adjusting Pipeline Settings

Modify `PIPELINE_CONFIG` in `src/config.py`:

```python
PIPELINE_CONFIG = {
    "max_pages_per_site": 10,  # Increase for more pages
    "timeout": 30,  # Request timeout
    "retry_attempts": 3,
    "retry_delay": 5,
}
```

### Customizing Section Detection

Update `SECTION_KEYWORDS` in `src/config.py` to add more patterns for section detection.

## Design Decisions

### 1. **Idempotency**
- Each task checks if output already exists before processing
- Uses timestamp-based directory structure
- Prevents duplicate work on re-runs
- Enables safe task retries

### 2. **Scalability**
- Modular design allows easy extension
- Website list is configurable (not hardcoded)
- Can scale horizontally by adding more Airflow workers
- Storage structure supports partitioning by domain/date

### 3. **Error Handling**
- Task-level try-catch blocks
- Continues processing other websites if one fails
- Detailed logging for debugging
- Airflow retry mechanism for transient failures

### 4. **Storage Design**
- Local filesystem simulates S3 structure
- Easy to migrate to actual S3
- Organized by domain and timestamp
- JSONL format for efficient processing

### 5. **Content Extraction**
- Multiple fallback strategies
- Semantic HTML5 tags prioritized
- Pattern matching for robustness
- Handles missing sections gracefully

## Failure Handling

### Task Failures

- **Retry Logic**: Each task retries up to 2 times with 5-minute delays
- **Partial Failures**: If one website fails, others continue processing
- **Logging**: All errors logged with context for debugging

### Common Issues & Solutions

1. **Website Unreachable**
   - Task logs the error and continues
   - Website marked as inactive in metrics

2. **Missing Sections**
   - Empty strings stored for missing sections
   - Aggregations handle missing data

3. **Airflow Connection Issues**
   - Check Docker containers: `docker-compose ps`
   - Restart services: `docker-compose restart`
   - Check logs: `docker-compose logs airflow-scheduler`

4. **Permission Errors**
   - Ensure AIRFLOW_UID is set correctly
   - Check file permissions in data/ directory

## Scaling Considerations

### Horizontal Scaling

1. **Add More Workers:**
   ```yaml
   # In docker-compose.yml, add:
   airflow-worker:
     <<: *airflow-common
     command: celery worker
   ```

2. **Use CeleryExecutor:**
   - Change executor in docker-compose.yml
   - Add Redis/RabbitMQ service

### Vertical Scaling

1. **Increase Resources:**
   - Allocate more CPU/memory to Docker
   - Adjust `max_pages_per_site` in config

2. **Parallel Processing:**
   - Use TaskGroups for parallel website processing
   - Implement dynamic task mapping (Airflow 2.3+)

### Storage Scaling

1. **Migrate to S3:**
   - Replace `local_s3.py` with boto3 S3 client
   - Update paths in config.py

2. **Database Storage:**
   - Store records in PostgreSQL/MySQL
   - Use Airflow connections for database access

## Development

### Local Development (Without Docker)

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Set up Airflow:
   ```bash
   export AIRFLOW_HOME=$(pwd)/airflow_home
   airflow db init
   airflow users create --username admin --password admin --firstname Admin --lastname User --role Admin --email admin@example.com
   ```

3. Run DAG:
   ```bash
   airflow scheduler &
   airflow webserver
   ```

### Testing Individual Components

```python
from src.crawler.crawl import crawl_websites
from src.config import SAMPLE_WEBSITES

# Test crawler
results = crawl_websites(SAMPLE_WEBSITES[:2])
print(results)
```

## Logging

Logs are stored in:
- **Airflow logs**: `logs/` directory (visible in UI)
- **Application logs**: `logs/pipeline_YYYYMMDD.log`

Log levels:
- **DEBUG**: Detailed debugging information
- **INFO**: General informational messages
- **WARNING**: Warning messages
- **ERROR**: Error messages

## Monitoring

### Airflow UI Features

- **DAG Runs**: View execution history
- **Task Logs**: Real-time log viewing
- **XCom**: Inspect data passed between tasks
- **Graph View**: Visualize task dependencies
- **Gantt Chart**: Analyze task durations

### Metrics to Monitor

- Task success/failure rates
- Average execution time per task
- Number of websites processed
- Content extraction success rate
- Storage usage

## Troubleshooting

### DAG Not Appearing

- Check DAG file syntax: `python dags/website_pipeline_dag.py`
- Verify DAG is in correct directory
- Check Airflow logs for parsing errors

### Tasks Failing

- Check task logs in Airflow UI
- Verify network connectivity for crawling
- Check disk space: `df -h`
- Verify Python dependencies are installed

### Performance Issues

- Reduce `max_pages_per_site` in config
- Increase Docker resources
- Use parallel task execution
- Optimize extraction logic

## Future Enhancements

1. **Database Integration**: Store records in PostgreSQL
2. **Real S3 Storage**: Migrate from local filesystem
3. **Incremental Processing**: Only process changed pages
4. **Content Change Detection**: Alert on significant changes
5. **API Endpoints**: Expose metrics via REST API
6. **Data Quality Checks**: Validate extracted content
7. **Machine Learning**: Classify content automatically
8. **Dashboard**: Visualize metrics in real-time

## License

This project is created for evaluation purposes.

## Contact

For questions or issues, please refer to the project documentation or contact the development team.

