# Avnet Content Comparison Tool

A Flask web application that compares content between live and test web pages to verify that staging/test environments match production.

## Features

- **Upload Excel File**: Select Excel files with SourceURL (Live) and TargetURL (Test) columns
- **Fetch HTML Content**: Automatically fetches content from both URLs
- **Extract Visible Text**: Removes scripts, styles, and extracts clean visible text
- **Normalize Text**: Lowercase conversion and extra space removal
- **Calculate Similarity**: Computes similarity percentage using sequence matching
- **Classify Results**: 
  - PASS (≥95%)
  - WARNING (≥80%)
  - FAIL (<80%)
  - ERROR (if fetch fails)
- **Batch Processing**: Process multiple URL pairs in one upload
- **Error Handling**: Continues processing even if individual URLs fail
- **Export Results**: Download results as Excel or CSV files
- **Summary Dashboard**: View pass/warning/fail/error counts at a glance
- **Avnet Branding**: Professional Avnet-branded UI with corporate colors and theme

## Requirements

- Python 3.8+
- Dependencies listed in requirements.txt

## Installation

1. Clone or download the project
2. Install dependencies: `pip install -r requirements.txt`
3. Run the app: `python app.py`

## Local Network Deployment

To make the app accessible to other users on your local network:

1. Run the app: `python app.py`
2. Find your machine's IP address: `ipconfig | findstr "IPv4 Address"`
3. Share the URL: `http://<YOUR_IP>:5000` (e.g., `http://172.16.157.186:5000`)

**Note**: Ensure your firewall allows incoming connections on port 5000. For Windows, you may need to add an inbound rule in Windows Firewall.

## Azure Cloud Deployment

To deploy to Azure for team-wide access:

### Quick Start

1. Login to Azure:
   ```bash
   az login
   ```

2. Create resource group:
   ```bash
   az group create --name "ContentCompareRG" --location "East US"
   ```

3. Create App Service Plan:
   ```bash
   az appservice plan create --name "contentcompare-plan" --resource-group "ContentCompareRG" --sku B1 --is-linux false
   ```

4. Create Web App:
   ```bash
   az webapp create --name "contentcompare-webapp" --resource-group "ContentCompareRG" --plan "contentcompare-plan" --runtime "PYTHON:3.9"
   ```

5. Configure startup:
   ```bash
   az webapp config set --name "contentcompare-webapp" --resource-group "ContentCompareRG" --startup-file "gunicorn --bind=0.0.0.0 --timeout 600 wsgi:app"
   ```

6. Deploy:
   ```bash
   az webapp up --name "contentcompare-webapp" --resource-group "ContentCompareRG" --location "East US"
   ```

After deployment, access at: `https://contentcompare-webapp.azurewebsites.net`

## Usage

1. Start the Flask app
2. Open http://localhost:5000 (or the network URL) in your browser
3. Upload an Excel file with columns: SourceURL, TargetURL
4. View the comparison results with similarity percentages and classifications
5. Download the results as Excel or CSV

## Excel File Format

The uploaded Excel file must have at least two columns:
- SourceURL: The live/production URL
- TargetURL: The test/staging URL

## Error Handling

- If a URL is unreachable, it records the error and continues processing
- HTTP status codes are captured
- Similarity is set to 0% for failed fetches
- Results are marked as ERROR if content cannot be fetched