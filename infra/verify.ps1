param(
  [string]$StackName = "brandpilot-prod",
  [string]$Region = "us-east-1",
  [string]$ApiUrl = "",
  [string]$Profile = "",
  [string]$ApiKey = ""
)

$ErrorActionPreference = "Stop"

$profileArgs = @()
if ($Profile -ne "") {
  $profileArgs = @("--profile", $Profile)
}

$stackJson = & aws cloudformation describe-stacks `
  --stack-name $StackName `
  --region $Region `
  @profileArgs | ConvertFrom-Json

if ($LASTEXITCODE -ne 0) {
  Write-Error "Unable to read stack: $StackName"
  exit $LASTEXITCODE
}

$stack = $stackJson.Stacks[0]
$outputs = @{}
foreach ($output in $stack.Outputs) {
  $outputs[$output.OutputKey] = $output.OutputValue
}

if ($ApiUrl -eq "") {
  $ApiUrl = $outputs["ApiUrl"]
}

if ([string]::IsNullOrWhiteSpace($ApiUrl)) {
  Write-Error "ApiUrl is required and could not be resolved from stack outputs."
  exit 1
}

$headers = @{}
if ($ApiKey -ne "") {
  $headers["X-API-Key"] = $ApiKey
}

$health = Invoke-RestMethod -Method Get -Uri "$ApiUrl/health" -Headers $headers
$recentRunsBefore = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/runs?limit=1" -Headers $headers
$previousRunId = $null
if (@($recentRunsBefore).Count -gt 0) {
  $previousRunId = @($recentRunsBefore)[0].run_id
}

$run = Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/run" -Headers $headers -ContentType "application/json" -Body '{"include_optional": true}'
$system = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/system/status" -Headers $headers
$recentRuns = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/runs?limit=5" -Headers $headers
$integrations = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/integrations" -Headers $headers

$runtimeMode = ""
$digestSource = ""
$runDurationMs = ""
$snsSent = ""
$tasks = $null

if ($run.status -eq "completed" -and $run.execution) {
  $runtimeMode = $run.execution.agent_runtime.mode
  $digestSource = $run.execution.digest_source
  $runDurationMs = $run.execution.duration_ms
  $snsSent = $run.execution.notifications.sns_sent
  $tasks = $run.execution.agent_runtime.tasks
} else {
  $latestRunId = $previousRunId
  for ($i = 0; $i -lt 18; $i++) {
    Start-Sleep -Seconds 10
    $latestRuns = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/runs?limit=1" -Headers $headers
    if (@($latestRuns).Count -gt 0 -and @($latestRuns)[0].run_id -ne $previousRunId) {
      $latestRunId = @($latestRuns)[0].run_id
      break
    }
  }

  $dashboard = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/dashboard/smb" -Headers $headers
  if ($dashboard.metadata -and $dashboard.metadata.execution) {
    $runtimeMode = $dashboard.metadata.execution.agent_runtime.mode
    $digestSource = $dashboard.metadata.execution.digest_source
    $runDurationMs = $dashboard.metadata.execution.duration_ms
    $snsSent = $dashboard.metadata.execution.notifications.sns_sent
    $tasks = $dashboard.metadata.execution.agent_runtime.tasks
  }
}

$taskSources = @()
if ($tasks) {
  foreach ($name in $tasks.PSObject.Properties.Name) {
    $task = $tasks.$name
    $taskSources += "$name=$($task.source)"
  }
}

$oauthConfiguredCount = 0
$oauthTotalCount = 0
if ($system.oauth_providers_configured) {
  foreach ($name in $system.oauth_providers_configured.PSObject.Properties.Name) {
    $oauthTotalCount += 1
    if ($system.oauth_providers_configured.$name) {
      $oauthConfiguredCount += 1
    }
  }
}

$oauthConnectedCount = 0
if ($integrations.items) {
  $oauthConnectedCount = @($integrations.items | Where-Object { $_.connected -eq $true }).Count
}

$topicArn = $outputs["DigestTopicArn"]
$subscriptions = @()
if ($topicArn) {
  $subsJson = & aws sns list-subscriptions-by-topic `
    --topic-arn $topicArn `
    --region $Region `
    @profileArgs | ConvertFrom-Json
  if ($LASTEXITCODE -eq 0) {
    $subscriptions = @($subsJson.Subscriptions)
  }
}

$confirmedSubs = @($subscriptions | Where-Object { $_.SubscriptionArn -and $_.SubscriptionArn -ne "PendingConfirmation" }).Count
$pendingSubs = @($subscriptions | Where-Object { $_.SubscriptionArn -eq "PendingConfirmation" }).Count

$environmentName = (($stack.Parameters | Where-Object { $_.ParameterKey -eq "EnvironmentName" }).ParameterValue)
if (-not $environmentName) {
  $environmentName = "prod"
}
$ruleName = "brandpilot-weekly-run-$environmentName"
$ruleState = "UNKNOWN"
$ruleSchedule = ""
try {
  $rule = & aws events describe-rule --name $ruleName --region $Region @profileArgs | ConvertFrom-Json
  if ($LASTEXITCODE -eq 0 -and $rule) {
    $ruleState = $rule.State
    $ruleSchedule = $rule.ScheduleExpression
  }
} catch {
  $ruleState = "UNKNOWN"
}

$reportPath = "docs/hackathon_readiness_report.md"
$generatedAt = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")

$report = @(
  "# Hackathon Readiness Report",
  "",
  "- Generated at (UTC): $generatedAt",
  "- Stack: $StackName",
  "- Region: $Region",
  "- Stack status: $($stack.StackStatus)",
  "- API URL: $ApiUrl",
  "",
  "## Runtime",
  "",
  "- Health status: $($health.status)",
  "- API version: $($health.version)",
  "- Environment: $($system.environment)",
  "- Agent mode: $runtimeMode",
  "- Task sources: $($taskSources -join ', ')",
  "- Digest source: $digestSource",
  "- Run duration (ms): $runDurationMs",
  "- SNS publish in run: $snsSent",
  "",
  "## Infrastructure",
  "",
  "- Results bucket: $($outputs["ResultsBucketName"])",
  "- Digest topic ARN: $topicArn",
  "- SNS subscriptions (confirmed): $confirmedSubs",
  "- SNS subscriptions (pending): $pendingSubs",
  "- Bedrock enabled: $($system.bedrock_enabled)",
  "- Bedrock model: $($system.bedrock_model_id)",
  "- Local scheduler hook enabled: $($system.scheduler_enabled)",
  "- OAuth providers configured: $oauthConfiguredCount/$oauthTotalCount",
  "- OAuth providers connected: $oauthConnectedCount",
  "- EventBridge rule: $ruleName",
  "- EventBridge state: $ruleState",
  "- EventBridge schedule: $ruleSchedule",
  "- Recent runs available: $(@($recentRuns).Count)",
  "",
  "## Notes",
  "",
  "- If `pending` subscriptions are non-zero, confirm the SNS email link from inbox.",
  "- If OAuth configured count is 0, set provider client IDs/secrets in stack parameters and redeploy.",
  "- Live mode is supported with Nova Act SDK; if a task is `live_fallback`, inspect the task error field in dashboard metadata.",
  ""
)

Set-Content -Path $reportPath -Value $report -Encoding UTF8
Write-Output "Verification complete. Report: $reportPath"
