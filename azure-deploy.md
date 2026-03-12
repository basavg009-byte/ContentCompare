# Azure Deployment Instructions for Avnet Content Comparison Tool

## Prerequisites
- Azure CLI installed and authenticated
- Proper permissions (Owner or Contributor role) on your Azure subscription
- Your application code in the repository

## Deployment Steps

### 1. Create Resource Group
```powershell
az group create --name ContentCompareRG --location eastus
```

### 2. Create App Service Plan
```powershell
az appservice plan create --name ContentComparePlan --resource-group ContentCompareRG --sku B1 --is-linux
```

### 3. Create Web App (Python Runtime)
```powershell
az webapp create --resource-group ContentCompareRG --plan ContentComparePlan --name avnet-content-compare --runtime "PYTHON|3.12"
```

### 4. Configure Deployment
```powershell
# Set startup command
az webapp config set --resource-group ContentCompareRG --name avnet-content-compare --startup-file "gunicorn --bind=0.0.0.0 --workers=4 wsgi:app"

# Enable local git deployment
az webapp deployment source config-local-git --resource-group ContentCompareRG --name avnet-content-compare
```

### 5. Configure App Settings
```powershell
az webapp config appsettings set --resource-group ContentCompareRG --name avnet-content-compare --settings WEBSITES_PORT=8000 SCM_DO_BUILD_DURING_DEPLOYMENT=true
```

### 6. Deploy Application
```powershell
# Add Azure remote to your git repository
git remote add azure <deployment-url-from-step-4>

# Push to Azure (this will trigger deployment)
git push azure main
```

## Accessing the Application
Once deployed, access your application at:
```
https://avnet-content-compare.azurewebsites.net
```

## Troubleshooting
View deployment logs:
```powershell
az webapp log tail --resource-group ContentCompareRG --name avnet-content-compare
```

## Cost Notes
- App Service Plan B1: ~$50-60/month
- Storage: Minimal cost for temporary file uploads
- Bandwidth: Standard Azure egress charges

## Security Recommendations
1. Enable HTTPS (automatically enabled by Azure)
2. Configure IP restrictions if needed
3. Set up monitoring and alerting
4. Regularly review access logs
