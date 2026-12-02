# Azure: first manual step

We need a CPU VM for official-engine games, not another GPU yet. No VM has been created. This first check only reads quota/size information.

1. Open  and select the subscription with your $100 credit.
2. Open Cloud Shell (`>_` in the top toolbar), select Bash. If offered a choice, use **No storage account required** (ephemeral session). Do not create a VM or upgrade billing for this check.
3. Run the following commands. `uksouth` is an initial region to inspect, not a claim your subscription permits it.

```bash
az account show --query '{subscription:name,state:state}' --output table
az vm list-usage --location uksouth --query "[?contains(name.value, 'cores') || contains(name.value, 'standardD')].{Quota:name.localizedValue,Used:currentValue,Limit:limit}" --output table
az vm list-skus --location uksouth --resource-type virtualMachines --size Standard_D --all --query "[?name=='Standard_D4as_v5' || name=='Standard_D4s_v5' || name=='Standard_D8as_v5' || name=='Standard_D8s_v5'].{Size:name,Restrictions:restrictions}" --output json
```

4. Send the subscription name/type, quota and size results. Do not send access tokens, credentials or subscription IDs. If the CLI reports an error, send its error text. An empty result is useful information, not a reason to upgrade.
5. For an eligible size, check the Azure VM creation page using Ubuntu Server 24.04 LTS **x64**, and send the displayed price before creating it. CPU target: non-burstable 4–8 vCPU, 16–32 GB RAM. The final choice depends on actual quota, region restrictions and price. No guarantee of capacity from a SKU listing.

We will then provide the precise VM creation choices, SSH setup, bounded worker commands and shutdown instructions. Credit runtime is `(remaining credit minus storage/network reserve) / actual hourly compute price`; prices and access are not assumed. A budget alert is not a hard spending cap. When a VM is used, stop/deallocate it through Azure; stopping only inside Linux can leave compute billed. Disks may remain billed after deallocation.

Official references: https://learn.microsoft.com/en-us/azure/cloud-shell/get-started/ephemeral and https://learn.microsoft.com/en-us/cli/azure/vm
