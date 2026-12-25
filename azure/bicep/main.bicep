// Azure Food Order ETL - infrastructure template (cost-conscious defaults)
// Deploy into a NEW resource group you can delete in one click when done:
//   az group create --name rg-food-order-etl --location centralindia
//   az deployment group create --resource-group rg-food-order-etl \
//     --template-file main.bicep \
//     --parameters sqlAdminLogin=<your-admin-user> sqlAdminPassword=<strong-password>
// Nothing here has been deployed by the project author yet - see README.

@description('Azure region for all resources.')
param location string = resourceGroup().location

@description('Short prefix used in resource names (lowercase letters/numbers).')
param namePrefix string = 'foodetl'

@description('Azure SQL admin login name.')
param sqlAdminLogin string

@description('Azure SQL admin password. Pass at deploy time only; never commit it.')
@secure()
param sqlAdminPassword string

@description('Object ID of the user who may read Key Vault secrets (optional).')
param keyVaultAdminObjectId string = ''

// Storage account names must be globally unique, 3-24 chars, lowercase.
var storageAccountName = take('${namePrefix}${uniqueString(resourceGroup().id)}', 24)
var keyVaultName = take('${namePrefix}-kv-${uniqueString(resourceGroup().id)}', 24)

// ---------------------------------------------------------------------------
// ADLS Gen2 storage account (hierarchical namespace = Data Lake Gen2)
// Standard_LRS is the cheapest redundancy option - fine for a portfolio.
// ---------------------------------------------------------------------------
resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageAccountName
  location: location
  sku: {
    name: 'Standard_LRS'
  }
  kind: 'StorageV2'
  properties: {
    isHnsEnabled: true // this flag is what makes it ADLS Gen2
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

// Medallion containers: landing -> bronze -> silver -> gold (+ quarantine)
var containers = ['landing', 'bronze', 'silver', 'gold', 'quarantine']
resource containerResources 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = [for c in containers: {
  parent: blobService
  name: c
  properties: {
    publicAccess: 'None'
  }
}]

// ---------------------------------------------------------------------------
// Azure Data Factory with a system-assigned managed identity.
// After deployment, grant that identity "Storage Blob Data Contributor"
// on the storage account so ADF needs no storage keys.
// ---------------------------------------------------------------------------
resource dataFactory 'Microsoft.DataFactory/factories@2018-06-01' = {
  name: '${namePrefix}-adf'
  location: location
  identity: {
    type: 'SystemAssigned'
  }
}

// ---------------------------------------------------------------------------
// Azure SQL: Basic tier (5 DTU) is the cheapest always-on option and is
// plenty for this dataset size. Scale up only if queries get slow.
// ---------------------------------------------------------------------------
resource sqlServer 'Microsoft.Sql/servers@2023-08-01-preview' = {
  name: '${namePrefix}-sql-${uniqueString(resourceGroup().id)}'
  location: location
  properties: {
    administratorLogin: sqlAdminLogin
    administratorLoginPassword: sqlAdminPassword
    minimalTlsVersion: '1.2'
  }
}

resource sqlDatabase 'Microsoft.Sql/servers/databases@2023-08-01-preview' = {
  parent: sqlServer
  name: 'food_order_dw'
  location: location
  sku: {
    name: 'Basic'
    tier: 'Basic'
  }
  properties: {
    maxSizeBytes: 2147483648 // 2 GB cap keeps cost predictable
  }
}

// Allow other Azure services (ADF) to reach the SQL server.
// For your own laptop, add a firewall rule with your public IP in the portal.
resource sqlFirewallAzure 'Microsoft.Sql/servers/firewallRules@2023-08-01-preview' = {
  parent: sqlServer
  name: 'AllowAzureServices'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

// ---------------------------------------------------------------------------
// Key Vault for the SQL connection-string secret used by ADF linked service.
// ---------------------------------------------------------------------------
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: keyVaultName
  location: location
  properties: {
    sku: {
      family: 'A'
      name: 'standard'
    }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    softDeleteRetentionInDays: 7
  }
}

// ADF managed identity may read secrets (Key Vault Secrets User role).
resource adfKeyVaultAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: keyVault
  name: guid(keyVault.id, dataFactory.id, 'kv-secrets-user')
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6')
    principalId: dataFactory.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// Optional: let a named user manage secrets (Key Vault Secrets Officer role).
resource adminKeyVaultAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(keyVaultAdminObjectId)) {
  scope: keyVault
  name: guid(keyVault.id, keyVaultAdminObjectId, 'kv-secrets-officer')
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'b86a8fe4-437d-4948-bee5-89669b196e1e')
    principalId: keyVaultAdminObjectId
    principalType: 'User'
  }
}

output storageAccountName string = storage.name
output dataFactoryName string = dataFactory.name
output dataFactoryPrincipalId string = dataFactory.identity.principalId
output sqlServerFqdn string = sqlServer.properties.fullyQualifiedDomainName
output sqlDatabaseName string = sqlDatabase.name
output keyVaultName string = keyVault.name
