function Resolve-BalboConfiguration {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $ConfigPath,

        [Parameter(Mandatory)]
        [ValidateSet('dev', 'stage')]
        [string] $Environment,

        [hashtable] $Overrides = @{}
    )

    if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
        throw "Config file '$ConfigPath' was not found."
    }

    try {
        $configuration = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json -ErrorAction Stop
    }
    catch {
        throw "Unable to read config file '$ConfigPath': $($_.Exception.Message)"
    }

    $environmentsProperty = $configuration.PSObject.Properties['environments']
    if ($null -eq $environmentsProperty -or $null -eq $environmentsProperty.Value) {
        throw "Config file '$ConfigPath' must contain an 'environments' object."
    }

    $environmentProperty = $environmentsProperty.Value.PSObject.Properties[$Environment]
    if ($null -eq $environmentProperty -or $null -eq $environmentProperty.Value) {
        throw "Environment '$Environment' is not defined in '$ConfigPath'."
    }

    $environmentSettings = $environmentProperty.Value
    $resolved = [ordered] @{}
    $requiredSettings = @('SubscriptionId', 'ResourceGroupName', 'WebAppName', 'SqlServerName')
    foreach ($settingName in @('SubscriptionId', 'TenantId', 'ResourceGroupName', 'WebAppName', 'SqlServerName')) {
        $settingProperty = $environmentSettings.PSObject.Properties[$settingName]
        $settingValue = if ($null -ne $settingProperty) { [string] $settingProperty.Value } else { $null }

        if ($Overrides.ContainsKey($settingName) -and -not [string]::IsNullOrWhiteSpace([string] $Overrides[$settingName])) {
            $settingValue = [string] $Overrides[$settingName]
        }

        if ($requiredSettings -contains $settingName -and
            ([string]::IsNullOrWhiteSpace($settingValue) -or $settingValue -like 'REPLACE_WITH_*')) {
            throw "Set '$settingName' in the selected environment configuration or provide it as a parameter."
        }
        if ($settingValue -like 'REPLACE_WITH_*') {
            throw "Replace the '$settingName' placeholder in the selected environment configuration."
        }

        $resolved[$settingName] = $settingValue
    }

    [PSCustomObject] $resolved
}

Export-ModuleMember -Function Resolve-BalboConfiguration
