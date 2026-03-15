param(
  [string]$StackName = "brandpilot-prod",
  [string]$Region = "us-east-1",
  [string]$Profile = "",
  [string]$NovaActApiKey,
  [string]$AgentMode = "live",
  [string]$NotificationEmail = ""
)

if ([string]::IsNullOrWhiteSpace($NovaActApiKey)) {
  Write-Error "NovaActApiKey is required. Use a key from https://nova.amazon.com/dev-apis."
  exit 1
}

$profileArgs = @()
if ($Profile -ne "") {
  $profileArgs = @("--profile", $Profile)
}

$stackJson = & aws cloudformation describe-stacks `
  --stack-name $StackName `
  --region $Region `
  @profileArgs | ConvertFrom-Json

if ($LASTEXITCODE -ne 0) {
  exit $LASTEXITCODE
}

$stack = $stackJson.Stacks[0]

$params = @(
  "ParameterKey=EnvironmentName,UsePreviousValue=true",
  "ParameterKey=SchedulerExpression,UsePreviousValue=true",
  "ParameterKey=BedrockEnabled,UsePreviousValue=true",
  "ParameterKey=BedrockModelId,UsePreviousValue=true",
  "ParameterKey=CorsOrigins,UsePreviousValue=true",
  "ParameterKey=ApiKey,UsePreviousValue=true",
  "ParameterKey=FrontendBaseUrl,UsePreviousValue=true",
  "ParameterKey=OauthStateSecret,UsePreviousValue=true",
  "ParameterKey=GoogleClientId,UsePreviousValue=true",
  "ParameterKey=GoogleClientSecret,UsePreviousValue=true",
  "ParameterKey=MetaClientId,UsePreviousValue=true",
  "ParameterKey=MetaClientSecret,UsePreviousValue=true",
  "ParameterKey=LinkedinClientId,UsePreviousValue=true",
  "ParameterKey=LinkedinClientSecret,UsePreviousValue=true",
  "ParameterKey=XClientId,UsePreviousValue=true",
  "ParameterKey=XClientSecret,UsePreviousValue=true",
  "ParameterKey=AgentMode,ParameterValue=$AgentMode",
  "ParameterKey=NovaActApiKey,ParameterValue=$NovaActApiKey"
)

& aws cloudformation update-stack `
  --stack-name $StackName `
  --use-previous-template `
  --capabilities CAPABILITY_IAM `
  --parameters $params `
  --region $Region `
  @profileArgs

if ($LASTEXITCODE -ne 0) {
  Write-Error "CloudFormation update-stack failed."
  exit $LASTEXITCODE
}

& aws cloudformation wait stack-update-complete `
  --stack-name $StackName `
  --region $Region `
  @profileArgs

if ($LASTEXITCODE -ne 0) {
  Write-Error "Stack update did not complete successfully."
  exit $LASTEXITCODE
}

$digestTopicArn = ($stack.Outputs | Where-Object { $_.OutputKey -eq "DigestTopicArn" }).OutputValue
$apiUrl = ($stack.Outputs | Where-Object { $_.OutputKey -eq "ApiUrl" }).OutputValue

if (($NotificationEmail -ne "") -and ($digestTopicArn -ne "")) {
  & aws sns subscribe `
    --topic-arn $digestTopicArn `
    --protocol email `
    --notification-endpoint $NotificationEmail `
    --region $Region `
    @profileArgs
}

if ($apiUrl -ne "") {
  try {
    $health = Invoke-WebRequest -UseBasicParsing "$apiUrl/health"
    Write-Output "Health: $($health.Content)"
  } catch {
    Write-Warning "Health check failed: $($_.Exception.Message)"
  }
}

Write-Output "Nova key and runtime mode updated. If email was provided, confirm the SNS subscription from your inbox."
