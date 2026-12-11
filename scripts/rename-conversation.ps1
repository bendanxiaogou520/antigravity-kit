param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Title
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$cid = $env:ANTIGRAVITY_CONVERSATION_ID
$addr = $env:ANTIGRAVITY_LS_ADDRESS
$csrf = $env:ANTIGRAVITY_CSRF_TOKEN

if ([string]::IsNullOrWhiteSpace($cid) -or [string]::IsNullOrWhiteSpace($addr) -or [string]::IsNullOrWhiteSpace($csrf)) {
    Write-Error "Missing Antigravity environment variables (ANTIGRAVITY_CONVERSATION_ID / ANTIGRAVITY_LS_ADDRESS / ANTIGRAVITY_CSRF_TOKEN)."
    exit 1
}

$baseUrl = if ($addr -match '^https?://') { $addr.TrimEnd('/') } else { "http://$addr" }
$uri = "$baseUrl/product.v1.ConversationService/UpdateConversation"

$headers = @{
    'Content-Type'             = 'application/json; charset=utf-8'
    'Connect-Protocol-Version' = '1'
    'x-antigravity-csrf-token' = $csrf
}

$payloadObj = @{
    conversationId = $cid
    annotations    = @{
        title = $Title
    }
}
$json = $payloadObj | ConvertTo-Json -Depth 4 -Compress
$bodyBytes = [System.Text.Encoding]::UTF8.GetBytes($json)

$webResp = Invoke-WebRequest -UseBasicParsing -Method Post -Uri $uri -Headers $headers -Body $bodyBytes
$ms = New-Object System.IO.MemoryStream
$webResp.RawContentStream.Position = 0
$webResp.RawContentStream.CopyTo($ms)
$respText = [System.Text.Encoding]::UTF8.GetString($ms.ToArray())
$respObj = $respText | ConvertFrom-Json

$actualTitle = $respObj.annotations.title
if ($actualTitle -ne $Title) {
    Write-Error "Title verification failed. Expected: [$Title], Actual: [$actualTitle]"
    exit 1
}

Write-Output "OK: $actualTitle"
