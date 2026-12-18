BeforeAll {
    Import-Module (Join-Path $PSScriptRoot '../Balbo.AzureFirewall.Config.psm1') -Force

    $configPath = Join-Path $TestDrive 'config.json'
    function Write-TestConfiguration {
        param(
            [switch] $WithoutStage,
            [string] $DevSqlServerName = 'dev-sql'
        )

        $environments = [ordered] @{
            dev = @{
                tenantId = '11111111-1111-1111-1111-111111111111'
                subscriptionId = '22222222-2222-2222-2222-222222222222'
                resourceGroupName = 'dev-resources'
                webAppName = 'dev-web'
                sqlServerName = $DevSqlServerName
            }
        }
        if (-not $WithoutStage) {
            $environments.stage = @{
                tenantId = '33333333-3333-3333-3333-333333333333'
                subscriptionId = '44444444-4444-4444-4444-444444444444'
                resourceGroupName = 'stage-resources'
                webAppName = 'stage-web'
                sqlServerName = 'stage-sql'
            }
        }

        @{ environments = $environments } |
            ConvertTo-Json -Depth 5 |
            Set-Content -LiteralPath $configPath
    }
}

Describe 'Resolve-BalboConfiguration' {
    BeforeEach {
        Write-TestConfiguration
    }

    It 'loads values from the selected environment' {
        $settings = Resolve-BalboConfiguration -ConfigPath $configPath -Environment stage

        $settings.TenantId | Should -Be '33333333-3333-3333-3333-333333333333'
        $settings.SubscriptionId | Should -Be '44444444-4444-4444-4444-444444444444'
        $settings.ResourceGroupName | Should -Be 'stage-resources'
    }

    It 'lets explicit parameters override the selected environment' {
        $settings = Resolve-BalboConfiguration -ConfigPath $configPath -Environment dev -Overrides @{
            WebAppName = 'override-web'
        }

        $settings.WebAppName | Should -Be 'override-web'
        $settings.SqlServerName | Should -Be 'dev-sql'
    }

    It 'rejects a selected environment that is not configured' {
        Write-TestConfiguration -WithoutStage

        {
            Resolve-BalboConfiguration -ConfigPath $configPath -Environment stage
        } | Should -Throw "*Environment 'stage' is not defined*"
    }

    It 'rejects missing required values instead of using placeholders' {
        Write-TestConfiguration -DevSqlServerName 'REPLACE_WITH_DEV_SQL_SERVER'

        {
            Resolve-BalboConfiguration -ConfigPath $configPath -Environment dev
        } | Should -Throw "*Set 'SqlServerName'*"
    }

    It 'rejects malformed configuration JSON with a useful error' {
        '{ invalid json' | Set-Content -LiteralPath $configPath

        { Resolve-BalboConfiguration -ConfigPath $configPath -Environment dev } |
            Should -Throw "*Unable to read config file*"
    }
}
