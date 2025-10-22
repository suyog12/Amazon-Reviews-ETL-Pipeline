# Amazon Reviews ETL Pipeline

A comprehensive Python-based ETL (Extract, Transform, Load) system for processing and analyzing Amazon product reviews data. This pipeline includes data cleaning, PostgreSQL database management, and automated product validation through web scraping.

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [Data Pipeline](#data-pipeline)
- [Product Validation](#product-validation)
- [Database Schema](#database-schema)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

## Features

### Data Processing
- **Automated CSV cleaning and normalization** with duplicate detection
- **Dynamic schema inference** from CSV files
- **Chunked data loading** for memory-efficient processing of large datasets
- **Helpfulness ratio calculation** for review quality metrics
- **Timestamp parsing** with Year/Month/Day extraction

### Database Management
- **Secure PostgreSQL connection** with SSL support
- **Automatic table creation** based on inferred schemas
- **Incremental data loading** with conflict resolution
- **Temporary staging tables** for safe data merging

### Product Validation
- **Automated web scraping** of Amazon product pages
- **Anti-bot detection and retry logic** with exponential backoff
- **Product availability tracking** (in stock/out of stock)
- **Distributed scraping** across multiple browser engines (Chromium, Firefox)
- **Human-like interaction patterns** to avoid detection
- **Batch processing** with configurable cooldown periods

## Architecture

The project follows a modular architecture with clear separation of concerns:
```
┌─────────────────┐
│   Raw CSV Data  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Data Cleaning  │ (clean_data.py)
│  & Validation   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Schema Infer   │ (schema_infer.py)
│  & DDL Gen      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Table Manager   │ (table_manager.py)
│  & Creation     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Data Loader    │ (data_loader.py)
│  (Chunked)      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   PostgreSQL    │
│    Database     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    Product      │ (product_validator.py)
│   Validation    │
└─────────────────┘
```

## Prerequisites

- Python 3.8 or higher
- PostgreSQL 12+ database
- Internet connection for product validation
- Sufficient RAM for processing large CSV files (recommended: 8GB+)

### Required Python Packages
```
pandas>=1.5.0
numpy>=1.24.0
psycopg2-binary>=2.9.0
python-dotenv>=1.0.0
playwright>=1.40.0
```

## Installation

1. **Clone the repository:**
```bash
git clone <repository-url>
cd amazon-reviews-etl
```

2. **Create a virtual environment:**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies:**
```bash
pip install -r requirements.txt
```

4. **Install Playwright browsers:**
```bash
playwright install chromium firefox
```

5. **Set up SSL certificate (if required):**
   - Place your `ca.pem` file in the project root directory
   - Update the path in `.env` if using a different location

## Configuration

Create a `.env` file in the project root with the following variables:
```env
# PostgreSQL Connection
PG_HOST=your-database-host.com
PG_PORT=5432
PG_DATABASE=your_database_name
PG_USER=your_username
PG_PASSWORD=your_password
PG_SSLMODE=require
PG_SSLROOTCERT=ca.pem

# Product Validator Settings (Optional)
BATCH_SIZE=50
COOLDOWN_SECONDS=180
MAX_RETRIES=3
HEADLESS=true
PLAYWRIGHT_PROXY=  # Leave empty or specify proxy URL
```

### Configuration Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `BATCH_SIZE` | Number of products to process before cooldown | 50 |
| `COOLDOWN_SECONDS` | Delay between batches (seconds) | 180 |
| `MAX_RETRIES` | Maximum retry attempts for failed requests | 3 |
| `HEADLESS` | Run browser in headless mode | true |

## Usage

### 1. Data Cleaning

First, clean your raw Amazon reviews CSV:
```bash
python clean_data.py
```

**Input:** `amazon/Reviews.csv`  
**Output:** `amazon/Reviews_cleaned.csv`

This step performs:
- Column normalization
- Duplicate removal
- Numeric validation (Score 1-5)
- Timestamp conversion
- Text field cleaning
- Helpfulness ratio calculation

### 2. ETL Pipeline

Load the cleaned data into PostgreSQL:
```bash
python main.py
```

Follow the interactive prompts:
```
Enter full CSV path: amazon/Reviews_cleaned.csv
Enter desired table name: amazon_reviews_etl
```

The pipeline will:
- Infer schema from CSV structure
- Create table (or stage if exists)
- Load data in chunks
- Merge staged data (if applicable)

### 3. Product Validation

Validate product availability and extract metadata:
```bash
python product_validator.py
```

This will:
- Extract unique product IDs from the reviews table
- Scrape Amazon product pages
- Store product names and availability
- Handle anti-bot measures automatically
- Resume from last checkpoint on interruption

## Project Structure
```
amazon-reviews-etl/
│
├── config/
│   ├── __init__.py
│   └── db_config.py           # Database configuration and connection
│
├── core/
│   ├── __init__.py
│   ├── schema_infer.py        # Schema inference from CSV
│   ├── table_manager.py       # Table operations (create, merge)
│   └── data_loader.py         # Chunked data loading
│
├── amazon/
│   ├── Reviews.csv            # Raw data (user-provided)
│   └── Reviews_cleaned.csv    # Cleaned output
│
├── clean_data.py              # Data cleaning script
├── main.py                    # ETL pipeline orchestrator
├── product_validator.py       # Product validation scraper
├── .env                       # Environment variables (not in repo)
├── ca.pem                     # SSL certificate (not in repo)
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

## 🔄 Data Pipeline

### Data Cleaning Process

1. **Load raw CSV** with error handling for malformed lines
2. **Normalize column names** (strip spaces, lowercase, replace separators)
3. **Remove duplicates** based on UserId, ProductId, Summary, Text
4. **Validate numeric fields** (Score must be 1-5)
5. **Parse Unix timestamps** to Year/Month/Day
6. **Clean text fields** (remove line breaks, normalize quotes)
7. **Calculate metrics** (HelpfulnessRatio)
8. **Export cleaned data** to new CSV

### ETL Flow

1. **Connect** to PostgreSQL with SSL
2. **Infer schema** by analyzing first 1000 rows
3. **Check table existence**:
   - If exists: Create temporary staging table
   - If new: Create main table directly
4. **Load data** in configurable chunks (default: 5000 rows)
5. **Merge or commit** data with conflict resolution
6. **Close connection** gracefully

### Type Inference

The schema inference engine maps pandas dtypes to PostgreSQL types:

| Pandas Type | PostgreSQL Type |
|-------------|-----------------|
| int64 | BIGINT |
| float64 | DOUBLE PRECISION |
| bool | BOOLEAN |
| datetime64 | TIMESTAMP |
| object | TEXT |

## Product Validation

### Anti-Bot Mitigation

The product validator implements sophisticated anti-detection measures:

- **Rotating user agents** across different browsers
- **Random viewport sizes** to simulate real users
- **Human-like mouse movements** and scroll patterns
- **Variable delays** between requests (300-1200ms)
- **Batch processing** with long cooldown periods
- **Browser engine rotation** (Chromium ↔ Firefox)
- **Timezone randomization**
- **Cookie injection** for locale preferences

### Error Handling

The validator distinguishes between:

1. **Genuine 404s** - Product no longer exists
2. **Anti-bot blocks** - CAPTCHA or "unusual traffic" pages
3. **Network errors** - Connection timeouts or failures

Failed products are automatically retried with exponential backoff.

### Database Schema

The validator creates the `product_catalog` table:
```sql
CREATE TABLE product_catalog (
    product_id TEXT PRIMARY KEY,
    product_name TEXT,
    in_stock BOOLEAN,
    product_found BOOLEAN,
    bot_blocked BOOLEAN DEFAULT FALSE,
    last_checked TIMESTAMP DEFAULT NOW()
);
```

## 🔧 Troubleshooting

### Common Issues

**Issue:** Connection timeout to PostgreSQL  
**Solution:** Verify firewall rules, check SSL certificate path, confirm credentials

**Issue:** "Too many requests" or CAPTCHA challenges  
**Solution:** Increase `COOLDOWN_SECONDS`, reduce `BATCH_SIZE`, enable `HEADLESS=false` to monitor

**Issue:** Memory errors during CSV processing  
**Solution:** Reduce chunk size in `data_loader.py` (default: 5000)

**Issue:** Duplicate key violations  
**Solution:** Ensure proper conflict resolution in table_manager.py's merge logic

### Logging

All components include comprehensive logging:

- **clean_data.py**: Prints row counts at each stage
- **main.py**: Logs table operations and row counts
- **product_validator.py**: Detailed request/response logging with timestamps

## Contributing

Contributions are welcome! Please follow these guidelines:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## License

This project is provided as-is for educational and research purposes. Please ensure compliance with Amazon's Terms of Service and robots.txt when scraping product data.

## Legal Disclaimer

This tool is intended for personal data analysis and research purposes only. Users are responsible for:

- Complying with Amazon's Terms of Service
- Respecting rate limits and robots.txt
- Not using data for unauthorized commercial purposes
- Ensuring data privacy and security

The authors assume no liability for misuse of this software.

## Support

For questions, issues, or feature requests, please open an issue on the project repository.

---