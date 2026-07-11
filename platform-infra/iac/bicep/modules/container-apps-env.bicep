param location string
param environmentName string
param logAnalyticsWorkspaceResourceId string
param tags object = {}

var logAnalyticsWorkspace = reference(logAnalyticsWorkspaceResourceId, '2022-10-01', 'Full')

resource managedEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: environmentName
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalyticsWorkspace.properties.customerId
        sharedKey: listKeys(logAnalyticsWorkspaceResourceId, '2022-10-01').primarySharedKey
      }
    }
  }
}

output environmentName string = managedEnvironment.name
