[CmdletBinding()]
param(
	[string] $TenantId,
	[string] $SubscriptionId
)

$ErrorActionPreference = 'Stop'

# Install the Azure PowerShell module for the current user if needed.
if (-not (Get-Module -ListAvailable -Name Az.Accounts)) {
	Install-Module -Name Az -Scope CurrentUser -Repository PSGallery
}

Import-Module Az.Accounts

# Sign in interactively. Az keeps the selected context for later commands.
$connectParams = @{}
if ($TenantId) {
	$connectParams.Tenant = $TenantId
}
Connect-AzAccount @connectParams | Out-Null

if ($SubscriptionId) {
	Set-AzContext -Subscription $SubscriptionId | Out-Null
}

$context = Get-AzContext
if (-not $context) {
	throw 'Azure sign-in completed, but no active context was found.'
}

Write-Host "Connected account: $($context.Account.Id)"
Write-Host "Tenant: $($context.Tenant.Id)"
Write-Host "Subscription: $($context.Subscription.Name) ($($context.Subscription.Id))"

