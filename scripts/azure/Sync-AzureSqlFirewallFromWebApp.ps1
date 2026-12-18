[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param(
    [string] $ConfigPath,

    [ValidateSet('dev', 'stage')]
    [string] $Environment = 'dev',

    [string] $SubscriptionId,

    [string] $ResourceGroupName,

    [string] $WebAppName,

    [string] $SqlServerName,

    [string] $TenantId,

    [string] $ReportDirectory = (Join-Path (Get-Location).Path 'artifacts/azure-ip-sync'),

    [switch] $Apply
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if ($ConfigPath) {
    if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
        throw "Config file '$ConfigPath' was not found."
    }

    $configuration = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
    $environmentProperty = $configuration.environments.PSObject.Properties[$Environment]
    if ($null -eq $environmentProperty) {
        throw "Environment '$Environment' is not defined in '$ConfigPath'."
    }

    $environmentSettings = $environmentProperty.Value
    foreach ($settingName in @('SubscriptionId', 'TenantId', 'ResourceGroupName', 'WebAppName', 'SqlServerName')) {
        $parameterValue = Get-Variable -Name $settingName -ValueOnly
        $settingProperty = $environmentSettings.PSObject.Properties[$settingName]
        if (-not $parameterValue -and $null -ne $settingProperty) {
            Set-Variable -Name $settingName -Value $settingProperty.Value
        }
    }
}

foreach ($settingName in @('SubscriptionId', 'ResourceGroupName', 'WebAppName', 'SqlServerName')) {
    $settingValue = Get-Variable -Name $settingName -ValueOnly
    if ([string]::IsNullOrWhiteSpace($settingValue) -or $settingValue -like 'REPLACE_WITH_*') {
        throw "Set '$settingName' in the selected environment configuration or provide it as a parameter."
    }
}

try {
    $SubscriptionId = ([Guid] $SubscriptionId).ToString()
}
catch {
    throw "SubscriptionId '$SubscriptionId' is not a valid GUID."
}
if ($TenantId -like 'REPLACE_WITH_*') {
    throw "Replace the TenantId placeholder in the selected environment configuration."
}
if ($TenantId) {
    try {
        $TenantId = ([Guid] $TenantId).ToString()
    }
    catch {
        throw "TenantId '$TenantId' is not a valid GUID."
    }
}

foreach ($moduleName in @('Az.Accounts', 'Az.Websites', 'Az.Sql')) {
    if (-not (Get-Module -ListAvailable -Name $moduleName)) {
        throw "Required module '$moduleName' is missing. Install it with: Install-Module $moduleName -Scope CurrentUser"
    }

    Import-Module $moduleName -ErrorAction Stop
}

$context = Get-AzContext
$contextMatches = $null -ne $context `
    -and $null -ne $context.Subscription `
    -and $context.Subscription.Id -eq $SubscriptionId `
    -and (-not $TenantId -or $context.Tenant.Id -eq $TenantId)

if (-not $contextMatches) {
    $connectParameters = @{
        Subscription = $SubscriptionId
    }
    if ($TenantId) {
        $connectParameters.Tenant = $TenantId
    }
    Connect-AzAccount @connectParameters | Out-Null
}

$setContextParameters = @{
    SubscriptionId = $SubscriptionId
}
if ($TenantId) {
    $setContextParameters.TenantId = $TenantId
}
Set-AzContext @setContextParameters | Out-Null

$context = Get-AzContext
if ($context.Subscription.Id -ne $SubscriptionId) {
    throw "Active Azure subscription '$($context.Subscription.Id)' does not match requested subscription '$SubscriptionId'."
}
if ($TenantId -and $context.Tenant.Id -ne $TenantId) {
    throw "Active Azure tenant '$($context.Tenant.Id)' does not match requested tenant '$TenantId'."
}

$webApp = Get-AzWebApp -ResourceGroupName $ResourceGroupName -Name $WebAppName
$rawOutboundIps = @()
foreach ($propertyName in @('OutboundIpAddresses', 'AdditionalOutboundIpAddresses')) {
    $property = $webApp.PSObject.Properties[$propertyName]
    if ($null -ne $property -and $property.Value) {
        $rawOutboundIps += $property.Value -split ','
    }
}

$outboundIpSet = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
foreach ($candidate in $rawOutboundIps) {
    $candidate = ([string] $candidate).Trim()
    if (-not $candidate) {
        continue
    }

    try {
        $parsedIp = [System.Net.IPAddress]::Parse($candidate)
    }
    catch {
        throw "App Service returned an invalid outbound IP address: '$candidate'."
    }

    if ($parsedIp.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) {
        throw "App Service returned a non-IPv4 outbound address: '$candidate'. Azure SQL firewall rules require IPv4 addresses."
    }
    [void] $outboundIpSet.Add($parsedIp.ToString())
}

if ($outboundIpSet.Count -eq 0) {
    throw "No outbound IPv4 addresses were returned for App Service '$WebAppName'; no firewall changes were planned."
}

$outboundIps = @($outboundIpSet | Sort-Object)
$sqlRules = @(Get-AzSqlServerFirewallRule -ResourceGroupName $ResourceGroupName -ServerName $SqlServerName)

$normalizedWebAppName = ($WebAppName.ToLowerInvariant() -replace '[^a-z0-9-]', '-').Trim('-')
if (-not $normalizedWebAppName) {
    $normalizedWebAppName = 'app'
}
if ($normalizedWebAppName.Length -gt 40) {
    $normalizedWebAppName = $normalizedWebAppName.Substring(0, 40).TrimEnd('-')
}

$hashProvider = [System.Security.Cryptography.SHA256]::Create()
try {
    $identityBytes = [System.Text.Encoding]::UTF8.GetBytes("$ResourceGroupName/$WebAppName".ToLowerInvariant())
    $identityHash = [System.BitConverter]::ToString($hashProvider.ComputeHash($identityBytes)).Replace('-', '').Substring(0, 8).ToLowerInvariant()
}
finally {
    $hashProvider.Dispose()
}
$managedRulePrefix = "balbo-$normalizedWebAppName-$identityHash-"

$desiredRules = @(
    foreach ($ip in $outboundIps) {
        [PSCustomObject] @{
            Name = $managedRulePrefix + $ip.Replace('.', '-')
            IpAddress = $ip
        }
    }
)
$desiredRuleNames = @{}
foreach ($rule in $desiredRules) {
    $desiredRuleNames[$rule.Name] = $true
}

$managedRules = @(
    $sqlRules | Where-Object {
        $_.FirewallRuleName.StartsWith($managedRulePrefix, [System.StringComparison]::OrdinalIgnoreCase)
    }
)
$actions = @()

foreach ($desiredRule in $desiredRules) {
    $alreadyExists = $sqlRules | Where-Object {
        $_.StartIpAddress -eq $desiredRule.IpAddress -and $_.EndIpAddress -eq $desiredRule.IpAddress
    } | Select-Object -First 1

    if ($null -eq $alreadyExists) {
        $actions += [PSCustomObject] @{
            Operation = 'Create'
            RuleName = $desiredRule.Name
            StartIpAddress = $desiredRule.IpAddress
            EndIpAddress = $desiredRule.IpAddress
            Status = 'Planned'
        }
    }
}

foreach ($managedRule in $managedRules) {
    if (-not $desiredRuleNames.ContainsKey($managedRule.FirewallRuleName)) {
        $actions += [PSCustomObject] @{
            Operation = 'Remove'
            RuleName = $managedRule.FirewallRuleName
            StartIpAddress = $managedRule.StartIpAddress
            EndIpAddress = $managedRule.EndIpAddress
            Status = 'Planned'
        }
    }
}

$ipRestrictions = @()
$siteConfigProperty = $webApp.PSObject.Properties['SiteConfig']
if ($null -ne $siteConfigProperty -and $null -ne $siteConfigProperty.Value) {
    $restrictionsProperty = $siteConfigProperty.Value.PSObject.Properties['IpSecurityRestrictions']
    if ($null -ne $restrictionsProperty) {
        $ipRestrictions = @(
            foreach ($restriction in $restrictionsProperty.Value) {
                [PSCustomObject] @{
                    Name = $restriction.Name
                    IpAddress = $restriction.IpAddress
                    Action = $restriction.Action
                    Priority = $restriction.Priority
                    Tag = $restriction.Tag
                }
            }
        )
    }
}

$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$reportPath = Join-Path $ReportDirectory "sql-firewall-$timestamp.json"
$mode = 'Preview'
if ($Apply) {
    $mode = 'ApplyRequested'
}

$existingSqlFirewallRules = @(
    foreach ($rule in $sqlRules) {
        [PSCustomObject] @{
            Name = $rule.FirewallRuleName
            StartIpAddress = $rule.StartIpAddress
            EndIpAddress = $rule.EndIpAddress
        }
    }
)
$report = [ordered] @{
    ScriptVersion = '1.0.0'
    GeneratedAtUtc = [DateTime]::UtcNow.ToString('o')
    Mode = $mode
    TenantId = $context.Tenant.Id
    SubscriptionId = $context.Subscription.Id
    ResourceGroupName = $ResourceGroupName
    WebAppName = $WebAppName
    SqlServerName = $SqlServerName
    WebAppIpRestrictions = $ipRestrictions
    DesiredOutboundIps = $outboundIps
    ExistingSqlFirewallRules = $existingSqlFirewallRules
    ManagedRulePrefix = $managedRulePrefix
    Actions = $actions
}

New-Item -ItemType Directory -Path $ReportDirectory -Force | Out-Null
$report | ConvertTo-Json -Depth 8 | Set-Content -Path $reportPath -Encoding utf8

if ($Apply) {
    try {
        foreach ($action in $actions) {
            $target = "$SqlServerName/$($action.RuleName)"
            if ($action.Operation -eq 'Create') {
                $description = "Create SQL firewall rule for $($action.StartIpAddress)"
                if ($PSCmdlet.ShouldProcess($target, $description)) {
                    New-AzSqlServerFirewallRule `
                        -ResourceGroupName $ResourceGroupName `
                        -ServerName $SqlServerName `
                        -FirewallRuleName $action.RuleName `
                        -StartIpAddress $action.StartIpAddress `
                        -EndIpAddress $action.EndIpAddress | Out-Null
                    $action.Status = 'Applied'
                }
                else {
                    $action.Status = 'NotApplied'
                }
            }
            else {
                $description = "Remove stale script-managed SQL firewall rule ($($action.StartIpAddress)-$($action.EndIpAddress))"
                if ($PSCmdlet.ShouldProcess($target, $description)) {
                    Remove-AzSqlServerFirewallRule `
                        -ResourceGroupName $ResourceGroupName `
                        -ServerName $SqlServerName `
                        -FirewallRuleName $action.RuleName | Out-Null
                    $action.Status = 'Applied'
                }
                else {
                    $action.Status = 'NotApplied'
                }
            }
        }
    }
    finally {
        $report.Actions = $actions
        $report.CompletedAtUtc = [DateTime]::UtcNow.ToString('o')
        $report | ConvertTo-Json -Depth 8 | Set-Content -Path $reportPath -Encoding utf8
    }
}

Write-Host "Outbound IPv4 addresses: $($outboundIps -join ', ')"
if ($actions.Count -eq 0) {
    Write-Host 'No SQL firewall changes are required.'
}
else {
    $actions | Format-Table Operation, RuleName, StartIpAddress, EndIpAddress, Status -AutoSize | Out-Host
}
Write-Host "Report: $reportPath"
if (-not $Apply) {
    Write-Host 'Preview only. Re-run with -Apply to make the listed SQL firewall changes.'
}
