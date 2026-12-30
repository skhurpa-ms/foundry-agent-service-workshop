// Fabric capacity for the optional Microsoft IQ add-on. Setup creates it only when
// WORKSHOP_DEPLOY_FABRIC_IQ is true and no shared capacity or workspace is set.
// A running capacity bills every hour, so the clean-up lab pauses or deletes it.
param location string
param capacityName string
@allowed([
  'F2'
  'F4'
  'F8'
])
param sku string = 'F2'
@description('User principal names (or service principal object IDs) that administer the capacity.')
param admins array
param ownerToken string
param deploymentId string

@onlyIfNotExists()
resource capacity 'Microsoft.Fabric/capacities@2023-11-01' = {
  name: capacityName
  location: location
  tags: {
    'workshop-setup-owner': ownerToken
    'workshop-setup-run': deploymentId
  }
  sku: {
    name: sku
    tier: 'Fabric'
  }
  properties: {
    administration: {
      members: admins
    }
  }
}

output id string = capacity.id
output name string = capacity.name
