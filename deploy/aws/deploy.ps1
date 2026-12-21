$ErrorActionPreference = "Stop"

Write-Host "=== CloudVault AWS Deployment ===" -ForegroundColor Cyan

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$TfDir = Join-Path $RepoRoot "infra\terraform"

# 1. Read Terraform outputs
Push-Location $TfDir
$CloudFrontUrl = (terraform output -raw cloudfront_url).Trim()
$DistId        = (terraform output -raw cloudfront_distribution_id).Trim()
$FrontendBucket = (terraform output -raw frontend_s3_bucket).Trim()
$Ec2Id         = (terraform output -raw ec2_instance_id).Trim()
Pop-Location

Write-Host "CloudFront URL    : $CloudFrontUrl"
Write-Host "Frontend Bucket   : $FrontendBucket"
Write-Host "EC2 Instance ID   : $Ec2Id"

# 2. Build Frontend SPA (uses relative /api/v1 behind unified CloudFront)
Push-Location (Join-Path $RepoRoot "frontend")
$env:VITE_API_BASE_URL = ""
$NpmBin = if (Get-Command npm.cmd -ErrorAction SilentlyContinue) { "npm.cmd" } else { "npm" }
& $NpmBin ci
& $NpmBin run build
Pop-Location

# 3. Sync built SPA to private S3 Frontend bucket
aws s3 sync (Join-Path $RepoRoot "frontend\dist") "s3://$FrontendBucket" --delete

# 4. Update EC2 backend code & FRONTEND_URL via AWS SSM (no SSH required)
$SsmScript = @"
cd /opt/cloudvault
git pull origin main
grep -q '^FRONTEND_URL=' .env.aws && sed -i 's|^FRONTEND_URL=.*|FRONTEND_URL=$CloudFrontUrl|' .env.aws || echo 'FRONTEND_URL=$CloudFrontUrl' >> .env.aws
grep -q '^CLOUD_BACKEND_URL=' .env.aws && sed -i 's|^CLOUD_BACKEND_URL=.*|CLOUD_BACKEND_URL=$CloudFrontUrl|' .env.aws || echo 'CLOUD_BACKEND_URL=$CloudFrontUrl' >> .env.aws
grep -q '^AWS_CLOUDFRONT_DISTRIBUTION_ID=' .env.aws && sed -i 's|^AWS_CLOUDFRONT_DISTRIBUTION_ID=.*|AWS_CLOUDFRONT_DISTRIBUTION_ID=$DistId|' .env.aws || echo 'AWS_CLOUDFRONT_DISTRIBUTION_ID=$DistId' >> .env.aws
docker compose -f docker-compose.aws.yml --env-file .env.aws up -d --build
"@

$CmdJson = @{ commands = @($SsmScript) } | ConvertTo-Json -Compress
aws ssm send-command `
  --instance-ids $Ec2Id `
  --document-name "AWS-RunShellScript" `
  --parameters $CmdJson `
  --output text | Out-Null

# 5. Invalidate CloudFront cache so latest frontend is live immediately
aws cloudfront create-invalidation --distribution-id $DistId --paths "/*" | Out-Null

Write-Host ""
Write-Host "Deployment triggered! CloudVault is available at: $CloudFrontUrl" -ForegroundColor Green
