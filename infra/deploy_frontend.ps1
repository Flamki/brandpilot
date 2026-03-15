param(
  [string]$StackName = "brandpilot-prod",
  [string]$Region = "us-east-1",
  [string]$Profile = "",
  [string]$BucketName = "",
  [string]$ApiUrl = ""
)

$ErrorActionPreference = "Stop"

function Invoke-CheckedCommand {
  param(
    [Parameter(Mandatory = $true)]
    [scriptblock]$Command,
    [string]$FailureMessage = "Command failed."
  )

  & $Command
  if ($LASTEXITCODE -ne 0) {
    throw $FailureMessage
  }
}

$profileArgs = @()
if ($Profile -ne "") {
  $profileArgs = @("--profile", $Profile)
}

if ([string]::IsNullOrWhiteSpace($ApiUrl)) {
  $ApiUrl = (& aws cloudformation describe-stacks `
    --stack-name $StackName `
    --region $Region `
    --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue | [0]" `
    --output text `
    @profileArgs).Trim()
}

if ([string]::IsNullOrWhiteSpace($ApiUrl) -or $ApiUrl -eq "None") {
  throw "Unable to resolve API URL. Pass -ApiUrl explicitly."
}

$accountId = (& aws sts get-caller-identity --query "Account" --output text @profileArgs).Trim()
if ([string]::IsNullOrWhiteSpace($accountId)) {
  throw "Unable to resolve AWS account id."
}

if ([string]::IsNullOrWhiteSpace($BucketName)) {
  $BucketName = "brandpilot-web-$accountId-$Region"
}
$BucketName = $BucketName.ToLower()

$bucketExists = $false
try {
  & aws s3api head-bucket --bucket $BucketName @profileArgs 2>$null
  if ($LASTEXITCODE -eq 0) {
    $bucketExists = $true
  }
} catch {
  $bucketExists = $false
}

if (-not $bucketExists) {
  if ($Region -eq "us-east-1") {
    Invoke-CheckedCommand -FailureMessage "Unable to create S3 bucket $BucketName." -Command {
      aws s3api create-bucket --bucket $BucketName --region $Region @profileArgs | Out-Null
    }
  } else {
    Invoke-CheckedCommand -FailureMessage "Unable to create S3 bucket $BucketName." -Command {
      aws s3api create-bucket `
        --bucket $BucketName `
        --region $Region `
        --create-bucket-configuration LocationConstraint=$Region `
        @profileArgs | Out-Null
    }
  }
}

Invoke-CheckedCommand -FailureMessage "Unable to configure bucket public access block settings." -Command {
  aws s3api put-public-access-block `
    --bucket $BucketName `
    --public-access-block-configuration BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false `
    @profileArgs | Out-Null
}

$websitePath = Join-Path $env:TEMP "brandpilot-frontend-website-config.json"
$websiteObject = @{
  IndexDocument = @{ Suffix = "index.html" }
  ErrorDocument = @{ Key = "index.html" }
}
$websiteObject | ConvertTo-Json -Compress | Out-File -Encoding ascii -FilePath $websitePath
Invoke-CheckedCommand -FailureMessage "Unable to configure S3 website hosting." -Command {
  aws s3api put-bucket-website --bucket $BucketName --website-configuration "file://$websitePath" @profileArgs | Out-Null
}

$policyObject = @{
  Version = "2012-10-17"
  Statement = @(
    @{
      Sid = "PublicReadGetObject"
      Effect = "Allow"
      Principal = "*"
      Action = "s3:GetObject"
      Resource = "arn:aws:s3:::$BucketName/*"
    }
  )
}
$policyPath = Join-Path $env:TEMP "brandpilot-frontend-bucket-policy.json"
$policyObject | ConvertTo-Json -Depth 6 -Compress | Out-File -Encoding ascii -FilePath $policyPath
Invoke-CheckedCommand -FailureMessage "Unable to set bucket policy for public read." -Command {
  aws s3api put-bucket-policy --bucket $BucketName --policy "file://$policyPath" @profileArgs | Out-Null
}

$frontendPath = (Resolve-Path (Join-Path $PSScriptRoot "..\frontend")).Path
Push-Location $frontendPath
try {
  $env:VITE_API_BASE_URL = $ApiUrl
  $env:VITE_API_KEY = ""
  Invoke-CheckedCommand -FailureMessage "npm install failed" -Command {
    npm install
  }

  Invoke-CheckedCommand -FailureMessage "npm run build failed" -Command {
    npm run build
  }
} finally {
  Pop-Location
}

$distPath = Join-Path $frontendPath "dist"
if (-not (Test-Path $distPath)) {
  throw "Frontend build output not found at $distPath"
}

Invoke-CheckedCommand -FailureMessage "Unable to sync frontend build to S3." -Command {
  aws s3 sync $distPath "s3://$BucketName" --delete @profileArgs | Out-Null
}

$indexPath = Join-Path $distPath "index.html"
if (Test-Path $indexPath) {
  Invoke-CheckedCommand -FailureMessage "Unable to upload index.html cache settings." -Command {
    aws s3 cp $indexPath "s3://$BucketName/index.html" `
      --cache-control "no-cache, no-store, must-revalidate" `
      --content-type "text/html; charset=utf-8" `
      @profileArgs | Out-Null
  }
}

$assetsPath = Join-Path $distPath "assets"
if (Test-Path $assetsPath) {
  Invoke-CheckedCommand -FailureMessage "Unable to upload immutable cache headers for assets." -Command {
    aws s3 cp $assetsPath "s3://$BucketName/assets" `
      --recursive `
      --cache-control "public, max-age=31536000, immutable" `
      @profileArgs | Out-Null
  }
}

$siteUrl = "http://$BucketName.s3-website-$Region.amazonaws.com"
Write-Output "Frontend deployment complete."
Write-Output "Website URL: $siteUrl"
Write-Output "API URL: $ApiUrl"
