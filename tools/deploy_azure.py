"""ARM deployment of a separate v3 app. Secure token never printed."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
mapping={'appName':'APP_NAME','environmentName':'ACA_ENVIRONMENT','registryName':'ACR_NAME',
'imageTag':'GITHUB_SHA','identityName':'RUNTIME_IDENTITY','storageName':'STORAGE_NAME',
'cosmosName':'COSMOS_NAME','openaiEndpoint':'AZURE_OPENAI_ENDPOINT',
'openaiDeployment':'AZURE_OPENAI_DEPLOYMENT','labAccessToken':'LAB_ACCESS_TOKEN'}
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'parameters.json'
 params={k:{'value':os.environ[v]} for k,v in mapping.items()}
 # Optional explicit region: the resource group may sit in a region that a
 # subscription policy no longer allows for new resources.
 if os.environ.get('AZURE_LOCATION'): params['location']={'value':os.environ['AZURE_LOCATION']}
 p.write_text(json.dumps(params))
 subprocess.run(['az','deployment','group','create','--resource-group',os.environ['RESOURCE_GROUP'],
  '--name','photolab-v3','--template-file','infra/azure-v3.json','--parameters','@'+str(p),
  '--query','properties.outputs.url.value','--output','tsv','--only-show-errors'],check=True)
