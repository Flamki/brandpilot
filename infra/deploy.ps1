param(
  [string]$StackName = "brandpilot-prod",
  [string]$Region = "us-east-1",
  [string]$Profile = "",
  [string]$EnvironmentName = "prod",
  [string]$AgentMode = "hybrid",
  [string]$BedrockEnabled = "true",
  [string]$BedrockModelId = "us.amazon.nova-2-lite-v1:0",
  [string]$CorsOrigins = "http://localhost:5173",
  [string]$NovaActApiKey = "",
  [string]$ApiKey = "",
  [string]$FrontendBaseUrl = "http://localhost:5173",
  [string]$OauthStateSecret = "",
  [string]$GoogleClientId = "",
  [string]$GoogleClientSecret = "",
  [string]$MetaClientId = "",
  [string]$MetaClientSecret = "",
  [string]$LinkedinClientId = "",
  [string]$LinkedinClientSecret = "",
  [string]$XClientId = "",
  [string]$XClientSecret = ""
)

$profileArgs = @()
if ($Profile -ne "") {
  $profileArgs = @("--profile", $Profile)
}

$paramOverrides = @(
  "EnvironmentName=$EnvironmentName",
  "AgentMode=$AgentMode",
  "BedrockEnabled=$BedrockEnabled",
  "BedrockModelId=$BedrockModelId",
  "CorsOrigins=$CorsOrigins",
  "FrontendBaseUrl=$FrontendBaseUrl"
)

if ($NovaActApiKey -ne "") {
  $paramOverrides += "NovaActApiKey=$NovaActApiKey"
}

if ($ApiKey -ne "") {
  $paramOverrides += "ApiKey=$ApiKey"
}
if ($OauthStateSecret -ne "") { $paramOverrides += "OauthStateSecret=$OauthStateSecret" }
if ($GoogleClientId -ne "") { $paramOverrides += "GoogleClientId=$GoogleClientId" }
if ($GoogleClientSecret -ne "") { $paramOverrides += "GoogleClientSecret=$GoogleClientSecret" }
if ($MetaClientId -ne "") { $paramOverrides += "MetaClientId=$MetaClientId" }
if ($MetaClientSecret -ne "") { $paramOverrides += "MetaClientSecret=$MetaClientSecret" }
if ($LinkedinClientId -ne "") { $paramOverrides += "LinkedinClientId=$LinkedinClientId" }
if ($LinkedinClientSecret -ne "") { $paramOverrides += "LinkedinClientSecret=$LinkedinClientSecret" }
if ($XClientId -ne "") { $paramOverrides += "XClientId=$XClientId" }
if ($XClientSecret -ne "") { $paramOverrides += "XClientSecret=$XClientSecret" }

$buildArgs = @(
  "build",
  "--template-file", "infra/template.yaml"
) + $profileArgs

& sam @buildArgs
if ($LASTEXITCODE -ne 0) {
  exit $LASTEXITCODE
}

$deployArgs = @(
  "deploy",
  "--template-file", ".aws-sam/build/template.yaml",
  "--stack-name", $StackName,
  "--resolve-s3",
  "--resolve-image-repos",
  "--capabilities", "CAPABILITY_IAM",
  "--region", $Region,
  "--no-confirm-changeset",
  "--no-fail-on-empty-changeset",
  "--parameter-overrides"
) + $paramOverrides + $profileArgs

& sam @deployArgs
exit $LASTEXITCODE
