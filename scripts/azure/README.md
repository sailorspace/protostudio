# Azure SQL Firewall IP Sync

`Sync-AzureSqlFirewallFromWebApp.ps1` syncs an Azure App Service's outbound
IPv4 addresses to one Azure SQL server's firewall. It is preview-only unless
`-Apply` is supplied. The script does not change App Service, storage, NSG, or
other network policies.

## Requirements

- Windows PowerShell 5.1 or PowerShell 7+
- Azure access with permission to read the App Service and SQL firewall rules;
  applying changes also requires permission to manage SQL firewall rules
- Azure PowerShell modules:

```powershell
Install-Module Az.Accounts, Az.Websites, Az.Sql -Scope CurrentUser
```

## Configure Dev and Stage

From the repository root, copy the example and edit the local copy:

```powershell
Copy-Item scripts/azure/config.example.json scripts/azure/config.json
notepad scripts/azure/config.json
```

Replace each `REPLACE_WITH_...` value with the tenant, subscription, resource
group, web app, and SQL server for that environment. Keep the two environments
separate and confirm each resource name before applying. `config.json` is
gitignored; do not commit it.

## Sign in and preview

Sign in interactively (the account needs access to the selected subscription):

```powershell
Connect-AzAccount -Tenant "YOUR_TENANT_GUID"
```

Then preview Dev:

```powershell
./scripts/azure/Sync-AzureSqlFirewallFromWebApp.ps1 `
  -ConfigPath ./scripts/azure/config.json `
  -Environment dev
```

Inspect the JSON report in `artifacts/azure-ip-sync/`. It records the target,
current outbound IPs, existing SQL firewall rules, current App Service IP
restrictions, and planned additions/removals. It does not contain Azure
credentials.

## Apply changes

Only after reviewing the Dev preview, run:

```powershell
./scripts/azure/Sync-AzureSqlFirewallFromWebApp.ps1 `
  -ConfigPath ./scripts/azure/config.json `
  -Environment dev `
  -Apply
```

PowerShell prompts before each firewall change. `-WhatIf` can be added with
`-Apply` to see the mutation operations without applying them. Review the
resulting report, validate the application-to-SQL connection, then repeat the
preview/apply sequence with `-Environment stage`.

The script creates exact-IP rules for the App Service's current and additional
outbound IPs. It only removes stale rules with its own unique
`balbo-<app>-<hash>-` prefix; it leaves manually managed SQL firewall rules
untouched.

## Credentials and keys

This task uses Azure Resource Manager APIs through the Az PowerShell modules;
it needs an authenticated Azure account, not a storage account key or SQL
password. The script reuses the active Az context or starts an interactive
Azure sign-in. Do not put passwords, client secrets, access keys, connection
strings, or tokens in `config.json`, command-line arguments, or source files.

For automation, use a managed identity or a federated workload identity with
the minimum required Azure role assignments, then establish the Az context in
the runner before invoking this script. If a separate workflow later needs
storage access, prefer managed identity; otherwise retrieve the secret from
Azure Key Vault at runtime rather than storing it in this repository.

## Direct parameters

Instead of a JSON file, all resource values can be passed explicitly:

```powershell
./scripts/azure/Sync-AzureSqlFirewallFromWebApp.ps1 `
  -SubscriptionId "YOUR_SUBSCRIPTION_GUID" `
  -TenantId "YOUR_TENANT_GUID" `
  -ResourceGroupName "YOUR_RESOURCE_GROUP" `
  -WebAppName "YOUR_WEB_APP" `
  -SqlServerName "YOUR_SQL_SERVER"
```

## Configuration tests

The configuration loader is kept separate from Azure operations so its
environment selection and parameter-override behavior can be tested without an
Azure login:

```powershell
Invoke-Pester ./scripts/azure/tests
```
