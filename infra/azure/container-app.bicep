
@description('Azure region for the Container App.')
param location string = resourceGroup().location

@description('Azure Container Registry resource name. Assumes ACR is in the same resource group.')
param registryName string

@description('Globally unique Container Apps environment name.')
param environmentName string

@description('Container App name.')
param appName string = 'weather-mcp'

@description('Full container image reference, e.g. myregistry.azurecr.io/weather-mcp:v1.')
param containerImage string

@description('Container registry login server, e.g. myregistry.azurecr.io.')
param registryServer string

@secure()
@description('Bearer token used by the MCP HTTP endpoint.')
param mcpAuthToken string

@description('NWS contact email used in the User-Agent header.')
param nwsContactEmail string

// Log Analytics workspace
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: '${environmentName}-logs'
  location: location
  properties: {
    retentionInDays: 30
    features: {
      searchVersion: 1
    }
    sku: {
      name: 'PerGB2018'
    }
  }
}

// Container Apps environment
resource managedEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: environmentName
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

// Existing Azure Container Registry
resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: registryName
}

// User-assigned identity for pulling images from ACR
resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${appName}-pull'
  location: location
}

// Built-in AcrPull role
var acrPullRoleId = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '7f951dda-4ed3-4680-a7ca-43fe172d538d'
)

// Grant AcrPull permission to the managed identity
resource acrPullRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, pullIdentity.id, acrPullRoleId)
  scope: acr
  properties: {
    roleDefinitionId: acrPullRoleId
    principalId: pullIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Container App
resource containerApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: appName
  location: location

  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${pullIdentity.id}': {}
    }
  }

  properties: {
    managedEnvironmentId: managedEnvironment.id

    configuration: {
      activeRevisionsMode: 'Single'

      registries: [
        {
          server: registryServer
          identity: pullIdentity.id
        }
      ]

      secrets: [
        {
          name: 'mcp-auth-token'
          value: mcpAuthToken
        }
      ]

      ingress: {
        external: true
        targetPort: 8000
        transport: 'http'
        allowInsecure: false
      }
    }

    template: {
      containers: [
        {
          name: 'weather-mcp'
          image: containerImage

          env: [
            { name: 'MCP_HOST', value: '0.0.0.0' }
            { name: 'MCP_PORT', value: '8000' }
            { name: 'MCP_AUTH_TOKEN', secretRef: 'mcp-auth-token' }
            { name: 'NWS_CONTACT_EMAIL', value: nwsContactEmail }
            {
              name: 'MCP_ALLOWED_HOSTS'
              value: '${appName}.${managedEnvironment.properties.defaultDomain}'
            }
          ]

          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/healthz'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 10
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/healthz'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          ]

          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
        }
      ]

      scale: {
        minReplicas: 0
        maxReplicas: 1
      }
    }
  }

  // Ensure ACR permissions exist before the app attempts its image pull.
  dependsOn: [
    acrPullRoleAssignment
  ]
}

// Deployment outputs
output appFqdn string = containerApp.properties.configuration.ingress.fqdn

output mcpEndpoint string = 'https://${containerApp.properties.configuration.ingress.fqdn}/mcp'
