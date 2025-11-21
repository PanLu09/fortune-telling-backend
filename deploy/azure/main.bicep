param dnsLabel string
param location string = resourceGroup().location
param image_url string
param port int

param acr_server string
param cpuCores int = 1
param memoryInGb int = 1
param resource_group string

@description('The behavior of Azure runtime if container has stopped.')
@allowed([
  'Always'
  'Never'
  'OnFailure'
])
param restartPolicy string = 'Always'

resource containerGroup 'Microsoft.ContainerInstance/containerGroups@2021-09-01' = {
  name: '{{PROJECT_NAME}}'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '/subscriptions/055f3cf7-2068-491f-bbf8-98f9140709c3/resourceGroups/${resource_group}/providers/Microsoft.ManagedIdentity/userAssignedIdentities/${resource_group}-identity': {}
      }
  }
  properties: {
    imageRegistryCredentials: [
      {
        server:acr_server
        identity:'/subscriptions/055f3cf7-2068-491f-bbf8-98f9140709c3/resourceGroups/${resource_group}/providers/Microsoft.ManagedIdentity/userAssignedIdentities/${resource_group}-identity'
      }
    ]
    containers: [
      {
        name: '{{PROJECT_NAME}}'
        properties: {
          image: image_url
          ports: [
            {
              port: port
              protocol: 'TCP'
            }
          ]
          environmentVariables: []
          resources: {
            requests: {
              cpu: cpuCores
              memoryInGB: memoryInGb
            }
          }
        }
      }
    ]
    osType: 'Linux'
    restartPolicy: restartPolicy
    ipAddress: {
      type: 'Public'
      dnsNameLabel: dnsLabel
      ports: [
        {
          port: port
          protocol: 'TCP'
        }
      ]
    }
  }
}

output containerIPv4Address string = containerGroup.properties.ipAddress.ip
output fqdn string = containerGroup.properties.ipAddress.fqdn
