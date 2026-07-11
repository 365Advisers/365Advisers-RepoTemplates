targetScope = 'subscription'

@description('Primary Azure region for all resources')
param location string = 'eastus'

@description('Environment name')
@allowed([
  'dev'
  'test'
  'prod'
])
param environmentName string = 'dev'

@description('Short prefix for resource naming')
param prefix string = '365adv'

@description('Tags applied to all resources')
param tags object = {
  app: '365-advisers-platform'
  environment: 'dev'
  owner: '365Advisers'
  workload: 'microservices'
}

@description('Administrator login for Azure SQL Server')
param sqlAdministratorLogin string = 'sqladminuser'

@description('Azure region for the SQL Server resources')
param sqlLocation string = 'eastus2'

@secure()
@description('Administrator password for Azure SQL Server')
param sqlAdministratorPassword string

var normalizedPrefix = toLower(prefix)
var resourceSuffix = toLower('${normalizedPrefix}${environmentName}')
var resourceToken = take(replace(resourceSuffix, '-', ''), 12)
var platformRgName = 'rg-${resourceToken}-platform'
var dataRgName = 'rg-${resourceToken}-data'
var monitoringRgName = 'rg-${resourceToken}-monitoring'
var securityRgName = 'rg-${resourceToken}-security'
var logAnalyticsName = take('log-${resourceToken}-${uniqueString(subscription().subscriptionId, environmentName)}', 63)
var keyVaultName = take('kv-${resourceToken}-${uniqueString(subscription().subscriptionId, environmentName)}', 24)
var containerRegistryName = take(replace('cr${resourceToken}${uniqueString(subscription().subscriptionId, environmentName)}', '-', ''), 50)
var containerAppsEnvName = 'cae-${resourceToken}'
var sqlServerName = take('sql-${resourceToken}-${uniqueString(subscription().subscriptionId, environmentName, sqlLocation)}', 63)
var sqlDatabaseName = 'sqldb-${resourceToken}'

resource platformRg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: platformRgName
  location: location
  tags: union(tags, {
    service: 'platform'
  })
}

resource dataRg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: dataRgName
  location: location
  tags: union(tags, {
    service: 'data'
  })
}

resource monitoringRg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: monitoringRgName
  location: location
  tags: union(tags, {
    service: 'monitoring'
  })
}

resource securityRg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: securityRgName
  location: location
  tags: union(tags, {
    service: 'security'
  })
}

module monitoring './modules/log-analytics.bicep' = {
  name: 'monitoring'
  scope: monitoringRg
  params: {
    location: location
    workspaceName: logAnalyticsName
    tags: union(tags, {
      service: 'monitoring'
    })
  }
}

module keyVault './modules/key-vault.bicep' = {
  name: 'keyVault'
  scope: securityRg
  params: {
    location: location
    vaultName: keyVaultName
    tenantId: tenant().tenantId
    tags: union(tags, {
      service: 'security'
    })
  }
}

module acr './modules/container-registry.bicep' = {
  name: 'containerRegistry'
  scope: platformRg
  params: {
    location: location
    registryName: containerRegistryName
    tags: union(tags, {
      service: 'platform'
    })
  }
}

module containerAppsEnv './modules/container-apps-env.bicep' = {
  name: 'containerAppsEnvironment'
  scope: platformRg
  params: {
    location: location
    environmentName: containerAppsEnvName
    logAnalyticsWorkspaceResourceId: monitoring.outputs.workspaceResourceId
    tags: union(tags, {
      service: 'platform'
    })
  }
}

module sqlServer './modules/sql-server.bicep' = {
  name: 'sqlServer'
  scope: dataRg
  params: {
    location: sqlLocation
    serverName: sqlServerName
    administratorLogin: sqlAdministratorLogin
    administratorLoginPassword: sqlAdministratorPassword
    databaseName: sqlDatabaseName
    tags: union(tags, {
      service: 'data'
    })
  }
}

output platformResourceGroupName string = platformRg.name
output dataResourceGroupName string = dataRg.name
output monitoringResourceGroupName string = monitoringRg.name
output securityResourceGroupName string = securityRg.name
output logAnalyticsWorkspaceId string = monitoring.outputs.workspaceResourceId
output containerRegistryName string = acr.outputs.registryName
output containerAppsEnvironmentName string = containerAppsEnv.outputs.environmentName
output sqlServerFqdn string = sqlServer.outputs.serverFqdn
output sqlDatabaseName string = sqlServer.outputs.databaseName
