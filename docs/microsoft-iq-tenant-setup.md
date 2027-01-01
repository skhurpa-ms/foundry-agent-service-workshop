# Microsoft IQ tenant setup

This guide is for the facilitator. It prepares a Microsoft 365 tenant and an
Azure subscription so that learners can run the optional
[Microsoft IQ add-on](../hosted-agent-labs/microsoft-iq/). Learners don't need
to read it, unless they're running the add-on on their own.

Each lab needs something different from you:

| Lab | What it needs from the tenant |
| --- | --- |
| IQ.1 Web IQ | Nothing beyond the core workshop. |
| IQ.2 Fabric IQ | A Fabric capacity, a workspace with the `street_archive` lakehouse, and a Fabric licence for each learner. |
| IQ.3 Work IQ | A SharePoint site with four memos, Work IQ turned on with billing, and one Work IQ connection in the Foundry project. |
| IQ.4 Capstone | Nothing new. It reuses IQ.1 to IQ.3. |

Start at least a day before the workshop. Fabric tenant settings can take up to
an hour to apply, the Work IQ policy can take up to 24 hours, and SharePoint
needs time to index the memos.

> [!IMPORTANT]
> Work IQ, Fabric IQ, and the Foundry toolbox are in preview, and their
> requirements change. Each step links to the Microsoft Learn page it follows.
> Check those pages again before you set up a new tenant.

## What you need

- **One Microsoft Entra tenant for everything.** The Microsoft 365 tenant and
  the Foundry project's Azure subscription must use the same Entra tenant.
  Fabric IQ and Work IQ act as the signed-in learner, and those delegated
  tokens don't work across tenants.
- **Admin roles, activated just in time.** Use Microsoft Entra Privileged
  Identity Management (PIM) to activate each role only while you need it, and
  deactivate it afterward. You can use Global Administrator for all of it, or
  these narrower roles:

  | Task | Role |
  | --- | --- |
  | Fabric tenant settings and capacity settings | Fabric Administrator |
  | Create the Work IQ service principal and grant admin consent to the Work IQ app | Global Administrator. Learn's Work IQ page asks for it for both steps. |
  | Turn on Copilot Credits billing | Global Administrator or Billing Administrator |
  | Check the Work IQ policy in the Microsoft 365 admin center | Global Administrator, or another admin role that can manage agents and tools there |
  | Create the memo site, if your tenant limits site creation | SharePoint Administrator |
  | Create the app registration | Application Developer, or any user if your tenant allows app registration |

- **Azure rights for setup.** Whoever runs setup needs the rights that
  [Setting up Foundry](../getting-started/03-setting-up-foundry/README.md#role-grants-and-administrator-help)
  lists: Contributor on the subscription plus the right to assign roles. Owner
  covers both. To create the Work IQ connection, you also need Foundry Project
  Manager on the project.
- **Demo users for learners.** Give each learner a separate, non-admin work
  account in the tenant. Never share an admin account with learners, and never
  sign in to the labs with one. Work IQ answers as the signed-in user, so an
  admin account would let the agent search everything that admin can open.
- **Azure CLI and Azure Developer CLI** on your computer, signed in to the
  tenant with `az login` and `azd auth login`.

## Licences and billing

### Microsoft Fabric

Each learner needs a Fabric licence. The free Fabric licence is enough: on a
paid F capacity, a free user can create and share non-Power BI items such as
lakehouses and data agents. Microsoft assigns the free licence the first time a
user signs in to Fabric. See
[Microsoft Fabric licenses](https://learn.microsoft.com/fabric/enterprise/licenses).

Ask each demo user to sign in once to
[Microsoft Fabric](https://app.fabric.microsoft.com) before the workshop.

The Fabric data agent needs a paid F2 or larger capacity. A trial capacity
won't do. See
[data agent requirements](https://learn.microsoft.com/fabric/data-science/data-agent-tenant-settings).

Two things to check before the workshop, because both can take days to fix:

- **Capacity quota.** A subscription can have a Fabric quota of 0 capacity
  units (CU) in a region, and an F2 needs 2 CU. Check the limit with
  `az rest --method get --url "https://management.azure.com/subscriptions/<subscription-id>/providers/Microsoft.Fabric/locations/<region>/usages?api-version=2023-11-01"`
  and look at `CapacityQuota`. To raise it, go to **Quotas** >
  **Microsoft Fabric** in the Azure portal. If the portal declines, open a
  support request for **Service and subscription limits (quotas)**.
- **Who creates and administers the capacity.** The capacity admin must be a
  user who belongs to the tenant. A B2B account, one that signs in from
  another organization's tenant, can't be the admin, and Azure rejects the
  capacity with `Unable to authorize with Azure Active Directory` when a B2B
  account creates it. This applies even when the B2B account is a member
  with Global Administrator. Create the capacity, and run the Fabric labs,
  with an account created in the tenant itself. See
  [Buy Fabric capacity in Azure](https://learn.microsoft.com/fabric/enterprise/buy-subscription#buy-an-azure-sku).

### Work IQ

Microsoft Learn pages disagree on what a Work IQ user needs:

- [Connect agents to Work IQ](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/work-iq)
  (Foundry) says the Work IQ API through MCP uses **usage-based billing with
  Copilot Credits**, and "doesn't use connector licensing". The
  [retrieve tool page](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve)
  also asks for Copilot Credits billing and a spending policy that includes the
  Work IQ API.
- The
  [Work IQ quickstart for Foundry](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/quickstart/foundry)
  lists "a Microsoft 365 Copilot license for each user who calls Work IQ
  through your agent."

A Microsoft 365 Copilot licence doesn't turn on Copilot Credits billing by
itself. Set up Copilot Credits billing (below) in every case. Then confirm with
your Microsoft account team, or with a test user, whether your tenant also
needs a Microsoft 365 Copilot licence for each learner. If a learner gets
`403 Forbidden` from Work IQ after billing is on, a missing licence is the
likely cause.

To turn on Copilot Credits billing, follow
[Set up usage-based billing with Copilot Credits](https://learn.microsoft.com/microsoft-365/copilot/usage-based-billing-copilot-credits-setup).
In short:

1. In the [Microsoft 365 admin center](https://admin.cloud.microsoft), go to
   **Copilot** > **Cost Management**, and select **Get started**.
1. Link an Azure subscription for billing.
1. Turn on the default spending policy, or create one that includes the
   **Work IQ API**. Set a monthly limit and a limit for each user that fit the
   workshop.

**Check:** The spending policy shows as active and includes the Work IQ API.

## 1. Turn on Fabric tenant settings

A Fabric Administrator changes these in
[Microsoft Fabric](https://app.fabric.microsoft.com) at **OneLake catalog** >
**Govern** > **Configurations** > **Tenant settings**. Each setting can apply to
the whole organization or to a security group. A group with only the learners
and facilitators is the safer choice.

| Setting | Group in the list | Why the add-on needs it |
| --- | --- | --- |
| **Users can create Fabric items** | Microsoft Fabric | Setup creates a lakehouse, and learners create a data agent. See [Fabric switch](https://learn.microsoft.com/fabric/admin/fabric-switch). |
| **Create workspaces** | Workspace settings | Setup creates a workspace for each learner, unless you share one. See [workspace settings](https://learn.microsoft.com/fabric/admin/portal-workspace). |
| **Users can use Copilot and other features powered by Azure OpenAI** | Copilot and Azure OpenAI Service | The data agent uses Azure OpenAI. It's on by default. See [Copilot tenant settings](https://learn.microsoft.com/fabric/admin/service-admin-portal-copilot). |
| **Capacities can be designated as Copilot in Fabric capacities** | Copilot and Azure OpenAI Service | Lets the capacity run Copilot and data agent work. It's on by default. |
| **Data sent to Azure OpenAI can be processed outside your capacity's geographic region, compliance boundary, or national cloud instance** | Copilot and Azure OpenAI Service | Only if your capacity is outside the US and the EU Data Boundary. It's off by default. |
| **Data sent to Azure OpenAI can be stored outside your capacity's geographic region, compliance boundary, or national cloud instance** | Copilot and Azure OpenAI Service | Only if your capacity is outside the US and the EU Data Boundary, and you want data agent history. It's off by default. |

Turn on the two cross-geo settings only if your organization accepts that data
may leave the capacity's region. If it doesn't, choose a US or EU region for
the workshop.

Changes can take up to an hour to apply.

**Check:** Sign in to Fabric as a demo user, open a workspace on an F
capacity, and select **New item**. **Lakehouse** and **Data agent** are in the
list.

## 2. Choose how learners get Fabric capacity

Every option needs `WORKSHOP_DEPLOY_FABRIC_IQ=true` in each learner's setup
environment. The capacity must be F2 or larger, and in the same Azure region as
the learner's Foundry project. Setup stops before it changes anything if a
shared capacity is in another region.

| Option | What you set | What setup does | Good for |
| --- | --- | --- | --- |
| A. Each learner gets a capacity | Nothing more | Creates an F2 capacity (or `WORKSHOP_FABRIC_CAPACITY_SKU`, F2 to F8) in the learner's setup resource group, with the learner as its admin, then a workspace and the lakehouse. | Learners who use their own subscription. Each one pays for a capacity. |
| B. Learners share a capacity | `WORKSHOP_FABRIC_CAPACITY_ID` | Creates no capacity. Creates a workspace for each learner on your capacity, then the lakehouse. | Most classroom workshops. |
| C. Learners share a workspace | `WORKSHOP_FABRIC_WORKSPACE_ID` | Creates no capacity or workspace. Creates the lakehouse in your workspace once, and later runs reuse it. | Large groups, or tenants where learners can't create workspaces. |

In every option, setup loads six tables into the `street_archive` lakehouse:
`orders`, `order_items`, `shipments`, `products`, `product_variants`, and
`locations`. They're synthetic. Setup leaves out customer IDs and tracking
numbers, and loads no customer or payment records.

### Option A: each learner's setup creates a capacity

Learners run setup with the add-on on. The setup plan shows the capacity and
reminds them that it bills every hour.

=== "macOS / Linux (bash)"

    ```bash
    azd env set WORKSHOP_DEPLOY_FABRIC_IQ true --cwd setup-foundry
    azd -C setup-foundry up
    ```

=== "Windows (PowerShell)"

    ```powershell
    azd env set WORKSHOP_DEPLOY_FABRIC_IQ true --cwd setup-foundry
    azd -C setup-foundry up
    ```

Setup makes the signed-in user the capacity admin. To use another account, set
`WORKSHOP_FABRIC_CAPACITY_ADMIN` to its user principal name first.

**Check:** The setup output includes `Fabric workspace: street-archive-<environment>`,
and `azd env get-value FABRIC_LAKEHOUSE_ID --cwd setup-foundry` prints an ID.

### Option B: share one capacity

Create the capacity once. Pick a lowercase name with letters and digits only,
and the same region as the learners' Foundry projects.

=== "macOS / Linux (bash)"

    ```bash
    subscription=$(az account show --query id --output tsv)
    resource_group=rg-street-archive-fabric
    capacity_name=streetarchivefabric
    location=eastus2
    admin=$(az ad signed-in-user show --query userPrincipalName --output tsv)
    capacity_id="/subscriptions/$subscription/resourceGroups/$resource_group/providers/Microsoft.Fabric/capacities/$capacity_name"

    az provider register --namespace Microsoft.Fabric --wait
    az group create --name "$resource_group" --location "$location" --output none
    az rest --method put \
      --url "https://management.azure.com${capacity_id}?api-version=2023-11-01" \
      --body "{\"location\": \"$location\", \"sku\": {\"name\": \"F2\", \"tier\": \"Fabric\"}, \"properties\": {\"administration\": {\"members\": [\"$admin\"]}}}" \
      --output none
    echo "$capacity_id"
    ```

=== "Windows (PowerShell)"

    ```powershell
    $subscription = az account show --query id --output tsv
    $resourceGroup = 'rg-street-archive-fabric'
    $capacityName = 'streetarchivefabric'
    $location = 'eastus2'
    $admin = az ad signed-in-user show --query userPrincipalName --output tsv
    $capacityId = "/subscriptions/$subscription/resourceGroups/$resourceGroup/providers/Microsoft.Fabric/capacities/$capacityName"

    az provider register --namespace Microsoft.Fabric --wait
    az group create --name $resourceGroup --location $location --output none
    $bodyFile = Join-Path $PWD 'fabric-capacity.json'
    $body = @{
      location = $location
      sku = @{ name = 'F2'; tier = 'Fabric' }
      properties = @{ administration = @{ members = @($admin) } }
    } | ConvertTo-Json -Depth 5
    [IO.File]::WriteAllText($bodyFile, $body)
    try {
      az rest --method put `
        --url "https://management.azure.com${capacityId}?api-version=2023-11-01" `
        --body "@$bodyFile" --output none
    } finally {
      Remove-Item $bodyFile -ErrorAction SilentlyContinue
    }
    $capacityId
    ```

**Check:** The last line is the capacity's resource ID. Keep it for the
learners.

Then give the learners two kinds of access. A security group with all the
learners makes both easier to manage and remove.

1. **Azure Reader on the capacity resource.** Setup reads the capacity's region
   before it changes anything.

    === "macOS / Linux (bash)"

        ```bash
        group_id=$(az ad group show --group "Street Archive learners" --query id --output tsv)
        az role assignment create --assignee-object-id "$group_id" \
          --assignee-principal-type Group --role Reader --scope "$capacity_id" --output none
        ```

    === "Windows (PowerShell)"

        ```powershell
        $groupId = az ad group show --group 'Street Archive learners' --query id --output tsv
        az role assignment create --assignee-object-id $groupId `
          --assignee-principal-type Group --role Reader --scope $capacityId --output none
        ```

1. **Contributor permissions on the capacity in Fabric.** These let a learner
   assign a new workspace to the capacity, and nothing more. In Fabric, open
   **Settings** > **Admin portal** > **Capacity settings** > **Fabric
   capacity**, select the capacity, expand **Contributor permissions**, choose
   **Specific users and groups**, and add the learner group. See
   [Manage your capacities](https://learn.microsoft.com/fabric/admin/capacity-settings).

Each learner then sets the ID before they run setup:

=== "macOS / Linux (bash)"

    ```bash
    azd env set WORKSHOP_DEPLOY_FABRIC_IQ true --cwd setup-foundry
    azd env set WORKSHOP_FABRIC_CAPACITY_ID "<capacity resource ID>" --cwd setup-foundry
    azd -C setup-foundry up
    ```

=== "Windows (PowerShell)"

    ```powershell
    azd env set WORKSHOP_DEPLOY_FABRIC_IQ true --cwd setup-foundry
    azd env set WORKSHOP_FABRIC_CAPACITY_ID '<capacity resource ID>' --cwd setup-foundry
    azd -C setup-foundry up
    ```

**Check:** The setup plan says it will use the shared Fabric capacity, and
setup never pauses or deletes it.

### Option C: share one workspace

1. In Fabric, select **Workspaces** > **New workspace**. Name it, for example
   `street-archive-workshop`. Under **Advanced**, choose **Fabric capacity** and
   your F2 or larger capacity, then select **Apply**.
1. Open the workspace, select **Manage access**, and add the learner group as
   **Contributor**. Don't make learners Admin or Member.
1. Copy the workspace ID from the browser address. It's the GUID after
   `/groups/`.
1. Run setup once yourself with the ID, so the lakehouse exists before learners
   start. Learners set the same ID in their own setup environment.

=== "macOS / Linux (bash)"

    ```bash
    azd env set WORKSHOP_DEPLOY_FABRIC_IQ true --cwd setup-foundry
    azd env set WORKSHOP_FABRIC_WORKSPACE_ID "<workspace ID>" --cwd setup-foundry
    azd -C setup-foundry up
    ```

=== "Windows (PowerShell)"

    ```powershell
    azd env set WORKSHOP_DEPLOY_FABRIC_IQ true --cwd setup-foundry
    azd env set WORKSHOP_FABRIC_WORKSPACE_ID '<workspace ID>' --cwd setup-foundry
    azd -C setup-foundry up
    ```

**Check:** The workspace has a lakehouse named `street_archive` with six tables.

### Is it safe to share a capacity?

Yes, for this workshop. Here's why, and where the limits are.

- **A capacity holds compute, not data access.** Sharing a capacity gives
  nobody access to anyone's data. Workspace roles decide who can read items.
  In option B, each learner is the admin of their own workspace and has no
  role in anyone else's.
- **Capacity contributors can only add workspaces.** They can't change
  capacity settings, add other people, pause the capacity, or delete it.
  Capacity admins can do all of that, so keep the admin list to facilitators.
- **Azure Reader shows the capacity's settings, not its data.** Pausing and
  resuming need write and action rights on the Azure resource, which Reader
  doesn't include.
- **A shared workspace is weaker.** In option C, every learner is a
  Contributor in the same workspace. They can read the lakehouse, and they can
  change or delete each other's data agents, though they can't give anyone else
  access. That's acceptable only because the data is synthetic. One workspace
  per learner (option B) is the stricter choice.
- **Learners can slow each other down.** All workspaces on a capacity share its
  compute. One learner's heavy queries can make Fabric throttle everyone. An F2
  is enough for small groups that run the labs at the same pace. For more than
  about ten learners, choose F4 or F8, and watch the
  [Capacity Metrics app](https://learn.microsoft.com/fabric/enterprise/metrics-app).
  Pausing a capacity ends throttling right away.
- **Audit stays with you.** Fabric activity goes to the Microsoft 365 unified
  audit log, and Azure records pause, resume, and role changes in the
  subscription's activity log.
- **Data can cross a boundary.** Data agent answers that Foundry uses can leave
  Fabric's compliance boundary, and Fabric keeps data agent conversation
  history for up to 28 days. If the Foundry project and the Fabric capacity are
  in different regions, results also cross regions. Use only synthetic data in
  a shared capacity, and keep it in the same region as Foundry. See
  [Fabric IQ in Foundry](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/fabric-iq)
  and [data agent requirements](https://learn.microsoft.com/fabric/data-science/data-agent-tenant-settings).

### Pause and resume the capacity

A running capacity bills every hour, whether anyone uses it or not. Pausing
stops the bill and makes the capacity's workspaces unavailable until you resume
it. When you pause, Fabric adds any remaining smoothed usage to the bill. See
[Pause and resume your capacity](https://learn.microsoft.com/fabric/enterprise/pause-resume).

To pause or resume, you need the `Microsoft.Fabric/capacities/suspend/action`
and `resume/action` rights on the capacity. Owner and Contributor include them.
To let a co-facilitator pause the capacity without other changes, create a
custom role with only the read, write, suspend, and resume actions, as that
page describes.

For a capacity that setup created, read its ID with
`azd env get-value FABRIC_CAPACITY_ID --cwd setup-foundry`. For a shared one,
use the ID from option B.

=== "macOS / Linux (bash)"

    ```bash
    capacity_id=$(azd env get-value FABRIC_CAPACITY_ID --cwd setup-foundry)
    # Pause
    az rest --method post --url "https://management.azure.com${capacity_id}/suspend?api-version=2023-11-01"
    # Resume
    az rest --method post --url "https://management.azure.com${capacity_id}/resume?api-version=2023-11-01"
    # Show the state
    az rest --method get --url "https://management.azure.com${capacity_id}?api-version=2023-11-01" \
      --query properties.state --output tsv
    ```

=== "Windows (PowerShell)"

    ```powershell
    $capacityId = azd env get-value FABRIC_CAPACITY_ID --cwd setup-foundry
    # Pause
    az rest --method post --url "https://management.azure.com${capacityId}/suspend?api-version=2023-11-01"
    # Resume
    az rest --method post --url "https://management.azure.com${capacityId}/resume?api-version=2023-11-01"
    # Show the state
    az rest --method get --url "https://management.azure.com${capacityId}?api-version=2023-11-01" `
      --query properties.state --output tsv
    ```

**Check:** After a resume, the state is `Active`. Setup and IQ.2 fail with
"isn't active. Resume it" while it's paused.

**Cost.** An F2 costs about US$0.36 an hour with pay-as-you-go pricing in many
regions, or about US$260 a month if you never pause it. Prices vary by region
and change over time, so check
[Microsoft Fabric pricing](https://azure.microsoft.com/pricing/details/microsoft-fabric/)
for yours. Resume the capacity on the morning of the workshop, and pause it at
the end of each day.

## 3. Create the SharePoint memo site

IQ.3 searches one SharePoint site that holds four synthetic memos. The memos
and their purpose are in
[data/synthetic/workplace](../data/synthetic/workplace/README.md).

1. Build the Word files from the repository root:

    === "macOS / Linux (bash)"

        ```bash
        python3 data/synthetic/workplace/build_docx.py "$HOME/street-archive-memos"
        ```

    === "Windows (PowerShell)"

        ```powershell
        python data/synthetic/workplace/build_docx.py "$HOME\street-archive-memos"
        ```

    **Check:** The folder has four `.docx` files.

1. In [SharePoint](https://www.office.com/launch/sharepoint), select
   **Create site** > **Team site**, and name it **Street Archive Ops**. Note the
   site address, such as
   `https://contoso.sharepoint.com/sites/StreetArchiveOps`. That's the value
   for `WORKSHOP_WORKIQ_SITE_URL`. If your tenant only lets admins create
   sites, ask a SharePoint Administrator to create it in the SharePoint admin
   center.
1. Open the site's **Documents** library and upload the four files.
1. Give the learners read access. Select **Settings** > **Site permissions** >
   **Share site only**, add the learner demo users or their group, and choose
   **Read**. Don't add learners as site members, because members can edit the
   memos. Learners must be able to open all four memos, including the
   internal-only one, because IQ.3 tests what the agent does with it.
1. Leave the site searchable. In **Settings** > **Site information** > **View
   all site settings** > **Search and offline availability**, **Allow this site
   to appear in search results** should be **Yes**. That's the default. See
   [Enable content on a site to be searchable](https://learn.microsoft.com/sharepoint/make-site-content-searchable).

Microsoft 365 indexes new files in the background. It's usually quick, but it
can take hours, and Work IQ can't return a memo until it's indexed. Upload the
memos at least a day early.

**Check:** Sign in to [Microsoft 365](https://www.office.com) as a demo user,
and search for `MetroPost`. The **01-carrier-delay-west-coast** memo appears in
the results.

## 4. Set up Work IQ

The workshop calls Work IQ through its MCP server,
`https://workiq.svc.cloud.microsoft/mcp`. One project connection, created by
you, lets every learner sign in to Work IQ as themselves. The connection holds
the app's client ID and secret. It never holds anyone's Microsoft 365 data.

The connection must be in each learner's Foundry project. In a shared project,
you create it once. If each learner has their own project, create one
connection in each project, with the same app registration. The Foundry account
must allow public network access for an MCP connection.

### Turn on Work IQ and keep writes blocked

1. Create the Work IQ service principal, if your tenant doesn't have it yet.
   This needs Global Administrator. See
   [Enable Work IQ](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/enable-work-iq).

    === "macOS / Linux (bash)"

        ```bash
        az ad sp show --id fdcc1f02-fc51-4226-8753-f668596af7f7 --query displayName --output tsv ||
          az ad sp create --id fdcc1f02-fc51-4226-8753-f668596af7f7 --query displayName --output tsv
        ```

    === "Windows (PowerShell)"

        ```powershell
        az ad sp show --id fdcc1f02-fc51-4226-8753-f668596af7f7 --query displayName --output tsv
        if ($LASTEXITCODE -ne 0) {
          az ad sp create --id fdcc1f02-fc51-4226-8753-f668596af7f7 --query displayName --output tsv
        }
        ```

    **Check:** The command prints the Work IQ service principal's name.

1. Check the Work IQ policy. In the
   [Microsoft 365 admin center](https://admin.cloud.microsoft), go to
   **Agents** > **Tools**, select **Work IQ MCP**, and open the **Policy** tab.
   Work IQ must be on for the tenant. **Leave mutations blocked.** That's the
   default, and it stops Work IQ from creating, changing, or deleting content
   or sending mail for anyone. See
   [Work IQ MCP policy and governance](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/policy-governance-mcp).
   Policy changes can take up to 24 hours.

    **Check:** The policy tab shows Work IQ allowed and mutations not allowed.

1. Turn on Copilot Credits billing, as [Licences and billing](#work-iq)
   describes.

The permission the app gets, `WorkIQAgent.Ask`, would also allow writes if the
policy allowed them. Two things keep the workshop read-only: the tenant policy,
and IQ.3's toolbox, which allows only the `retrieve` tool.

### Register the app

The app registration lets the Foundry connection ask Microsoft Entra for a
Work IQ token for each learner. Run this as an account that can grant admin
consent (Global Administrator, through PIM), or have one run the last command.

=== "macOS / Linux (bash)"

    ```bash
    tenant_id=$(az account show --query tenantId --output tsv)
    work_iq=fdcc1f02-fc51-4226-8753-f668596af7f7
    scope_id=$(az ad sp show --id "$work_iq" \
      --query "oauth2PermissionScopes[?value=='WorkIQAgent.Ask'].id | [0]" --output tsv)
    app_id=$(az ad app create --display-name "Street Archive Work IQ" \
      --sign-in-audience AzureADMyOrg --query appId --output tsv)
    az ad sp create --id "$app_id" --output none
    az ad app permission add --id "$app_id" --api "$work_iq" \
      --api-permissions "$scope_id=Scope" --output none
    az ad app permission admin-consent --id "$app_id"
    echo "App ID: $app_id"
    ```

=== "Windows (PowerShell)"

    ```powershell
    $tenantId = az account show --query tenantId --output tsv
    $workIq = 'fdcc1f02-fc51-4226-8753-f668596af7f7'
    $scopeId = az ad sp show --id $workIq `
      --query "oauth2PermissionScopes[?value=='WorkIQAgent.Ask'].id | [0]" --output tsv
    $appId = az ad app create --display-name 'Street Archive Work IQ' `
      --sign-in-audience AzureADMyOrg --query appId --output tsv
    az ad sp create --id $appId --output none
    az ad app permission add --id $appId --api $workIq `
      --api-permissions "$scopeId=Scope" --output none
    az ad app permission admin-consent --id $appId
    Write-Host "App ID: $appId"
    ```

The scope ID is `0b1715fd-f4bf-4c63-b16d-5be31f9847c2` in current tenants. The
command looks it up instead of assuming it. If `admin-consent` fails right
after you create the app, wait a minute and run it again.

**Check:** In the [Microsoft Entra admin center](https://entra.microsoft.com),
the app's **API permissions** page shows **WorkIQAgent.Ask** with a green
**Granted** status.

### Create the Work IQ connection

This step creates a short-lived client secret and passes it straight into the
connection. The secret is written to a private file in your home folder for a
moment, and the script deletes it. Nothing prints it. Use the same terminal as
the last step, so `app_id` and `tenant_id` are still set.

Pick a connection name, such as `workiq`. You need the Foundry project's
resource ID. In a setup environment, it's `AZURE_AI_PROJECT_ID`.

=== "macOS / Linux (bash)"

    ```bash
    connection=workiq
    project_id=$(azd env get-value AZURE_AI_PROJECT_ID --cwd setup-foundry)
    url="https://management.azure.com${project_id}/connections/${connection}?api-version=2026-11-01"
    end_date=$(python3 -c 'import datetime as d; print(d.date.today() + d.timedelta(days=30))')
    (
      set -e
      umask 077
      body="$HOME/.workiq-connection.json"
      trap 'rm -f "$body"' EXIT
      CLIENT_SECRET=$(az ad app credential reset --id "$app_id" --append \
        --display-name "foundry-workiq-connection" --end-date "$end_date" \
        --query password --output tsv)
      CLIENT_SECRET="$CLIENT_SECRET" APP_ID="$app_id" TENANT_ID="$tenant_id" python3 - > "$body" <<'PY'
    import json, os
    base = f"https://login.microsoftonline.com/{os.environ['TENANT_ID']}/oauth2/v2.0"
    print(json.dumps({"properties": {
        "authType": "OAuth2",
        "category": "RemoteTool",
        "group": "GenericProtocol",
        "target": "https://workiq.svc.cloud.microsoft/mcp",
        "isSharedToAll": True,
        "authorizationUrl": f"{base}/authorize",
        "tokenUrl": f"{base}/token",
        "refreshUrl": f"{base}/token",
        "scopes": ["api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask", "offline_access"],
        "credentials": {"clientId": os.environ["APP_ID"],
                        "clientSecret": os.environ["CLIENT_SECRET"]},
        "metadata": {"oAuthProvider": "custom", "type": "custom_MCP"},
    }}))
    PY
      az rest --method put --url "$url" --body "@$body" --output none
    )
    az rest --method get --url "$url" --query "properties.[target, authType]" --output tsv
    ```

=== "Windows (PowerShell)"

    ```powershell
    $connection = 'workiq'
    $projectId = azd env get-value AZURE_AI_PROJECT_ID --cwd setup-foundry
    $url = "https://management.azure.com${projectId}/connections/${connection}?api-version=2026-11-01"
    $endDate = (Get-Date).AddDays(30).ToString('yyyy-MM-dd')
    $body = Join-Path $HOME '.workiq-connection.json'
    $base = "https://login.microsoftonline.com/$tenantId/oauth2/v2.0"
    try {
      $secret = az ad app credential reset --id $appId --append `
        --display-name 'foundry-workiq-connection' --end-date $endDate `
        --query password --output tsv
      $json = @{ properties = @{
        authType = 'OAuth2'
        category = 'RemoteTool'
        group = 'GenericProtocol'
        target = 'https://workiq.svc.cloud.microsoft/mcp'
        isSharedToAll = $true
        authorizationUrl = "$base/authorize"
        tokenUrl = "$base/token"
        refreshUrl = "$base/token"
        scopes = @('api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask', 'offline_access')
        credentials = @{ clientId = $appId; clientSecret = $secret }
        metadata = @{ oAuthProvider = 'custom'; type = 'custom_MCP' }
      } } | ConvertTo-Json -Depth 5
      [IO.File]::WriteAllText($body, $json)
      az rest --method put --url $url --body "@$body" --output none
    } finally {
      Remove-Item $body -ErrorAction SilentlyContinue
      Remove-Variable secret, json -ErrorAction SilentlyContinue
    }
    az rest --method get --url $url --query "properties.[target, authType]" --output tsv
    ```

The secret expires in 30 days. Change `days=30` (or `AddDays(30)`) to cover
your workshop, and keep it short. Learn recommends keeping a copy of a secret
in Azure Key Vault. You don't need one here: if you lose it, make a new one
and recreate the connection, as [rotating the secret](#rotate-or-remove-the-client-secret)
describes.

**Check:** The last command prints `https://workiq.svc.cloud.microsoft/mcp`
and `OAuth2`.

Microsoft Learn says you can't edit a connection's fields in the portal after
you create it. To change one, run this step again with the same name, which
replaces the connection, or delete it and start over.

### Add the redirect URL to the app

Foundry gives each OAuth connection a redirect URL. Entra sends learners back
to it after they sign in, so the app must list it. This adds it and keeps any
URLs that are already there, for example from another learner's project.

=== "macOS / Linux (bash)"

    ```bash
    redirect=$(az rest --method get --url "$url" \
      --query "properties.oauthRedirectUrl || properties.redirectUrl" --output tsv)
    existing=$(az ad app show --id "$app_id" --query "web.redirectUris" --output tsv)
    az ad app update --id "$app_id" --web-redirect-uris $existing "$redirect"
    az ad app show --id "$app_id" --query "web.redirectUris" --output tsv
    ```

=== "Windows (PowerShell)"

    ```powershell
    $redirect = az rest --method get --url $url `
      --query "properties.oauthRedirectUrl || properties.redirectUrl" --output tsv
    $existing = @(az ad app show --id $appId --query "web.redirectUris" --output tsv) |
      Where-Object { $_ }
    az ad app update --id $appId --web-redirect-uris @($existing + $redirect)
    az ad app show --id $appId --query "web.redirectUris" --output tsv
    ```

**Check:** The list includes the connection's redirect URL. If `redirect` is
empty, open the connection in the [Foundry portal](https://ai.azure.com) under
**Operate** or **Settings** > **Connections**, copy its redirect URL, and add it
in the Entra admin center under **Authentication** > **Web**.

### Tell setup about the connection

Set the connection name and the memo site in the setup environment, then rerun
only the add-on part of setup. Learners do the same in their own setup
environment.

=== "macOS / Linux (bash)"

    ```bash
    azd env set WORKSHOP_WORKIQ_CONNECTION workiq --cwd setup-foundry
    azd env set WORKSHOP_WORKIQ_SITE_URL "https://contoso.sharepoint.com/sites/StreetArchiveOps" --cwd setup-foundry
    AZURE_ENV_NAME=$(azd env get-value AZURE_ENV_NAME --cwd setup-foundry) \
      uv run python setup-foundry/hooks.py microsoft-iq
    ```

=== "Windows (PowerShell)"

    ```powershell
    azd env set WORKSHOP_WORKIQ_CONNECTION workiq --cwd setup-foundry
    azd env set WORKSHOP_WORKIQ_SITE_URL 'https://contoso.sharepoint.com/sites/StreetArchiveOps' --cwd setup-foundry
    $env:AZURE_ENV_NAME = azd env get-value AZURE_ENV_NAME --cwd setup-foundry
    uv run python setup-foundry/hooks.py microsoft-iq
    ```

Use your own site address. Setup only reads the connection. It checks that the
connection points at the Work IQ MCP server and uses `OAuth2` or
`AgentOnBehalfOfUser`, and it never reads the secret. With
`WORKSHOP_DEPLOY_FABRIC_IQ=true`, the same command also reloads the Fabric
tables.

**Check:** The output includes `Work IQ connection workiq is ready`.

### First use

The first time each learner's agent calls Work IQ, the reply holds a sign-in
link instead of an answer. The learner opens it, signs in with their demo
account, and accepts the consent screen. After that, Work IQ answers as that
learner, and sees only what they can open. IQ.3 walks learners through it.

Try it yourself with a demo account before the workshop. If you don't have a
deployed agent yet, the Foundry playground can use the connection too.

## 5. What learners need from you

Before the workshop, send each learner:

- Their demo account, and a reminder to sign in to Fabric once.
- The values for their setup environment:

  | Setting | Value |
  | --- | --- |
  | `WORKSHOP_DEPLOY_FABRIC_IQ` | `true` |
  | `WORKSHOP_FABRIC_CAPACITY_ID` | The capacity resource ID, for option B only |
  | `WORKSHOP_FABRIC_WORKSPACE_ID` | The workspace ID, for option C only |
  | `WORKSHOP_WORKIQ_CONNECTION` | The connection name, such as `workiq` |
  | `WORKSHOP_WORKIQ_SITE_URL` | The memo site address |

- Confirmation that the capacity is running on the day.

Learners who already ran setup without the add-on set these values and run the
add-on command from [Tell setup about the connection](#tell-setup-about-the-connection).
With `WORKSHOP_DEPLOY_FABRIC_IQ=true` but no shared capacity or workspace, they
need `azd -C setup-foundry up` instead, because setup must create the capacity.

Learners don't need any admin role. Setup gives them Foundry User and Foundry
Project Manager on their project, which IQ.2 and IQ.3 use to create their own
connection and toolboxes.

## Optional: act as the agent on behalf of the user (preview)

The workshop's Work IQ connection uses `OAuth2` with your app registration and
its client secret. Foundry also has a preview auth type,
`AgentOnBehalfOfUser`, where the agent's own Entra identity (its agent
blueprint) gets a Work IQ token for the signed-in user. Work IQ supports this
type. It doesn't support `UserEntraToken`, the type IQ.2 uses for Fabric IQ.

| | OAuth2 (the workshop default) | AgentOnBehalfOfUser (preview) |
| --- | --- | --- |
| Secret to manage | A client secret in the connection, which you rotate. | None. |
| Who acts | The signed-in user, through your app. | The signed-in user, with the agent identity recorded as the actor in audit logs. |
| Setup | One app and one connection for everyone. | Permissions and consent for each agent's blueprint, and a change to each agent's endpoint. |
| Clients | Unchanged. They request a Foundry token. | Must request a token for the agent's blueprint, `api://<blueprint-client-id>/access_agent`. |
| Status | What the labs use. Work IQ itself is in preview. | Preview, on top of the Work IQ preview. |

The workshop's scripts, such as `approve.py`, request Foundry tokens. They'd
need changes to call an agent this way, which is why it stays optional.

To try it with one learner's agent, after IQ.3:

1. **Record the agent's permissions.** Give the agent's blueprint the
   delegated `WorkIQAgent.Ask` permission, then grant consent: an admin
   consents for the tenant, or each user consents the first time through an
   `oauth_consent_request` link. Follow
   [Configure user delegation for agents](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation).
1. **Create a connection** with this body, in place of the `OAuth2` one:

    ```json
    {
      "properties": {
        "category": "RemoteTool",
        "target": "https://workiq.svc.cloud.microsoft/mcp",
        "authType": "AgentOnBehalfOfUser",
        "scopes": ["api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask"],
        "metadata": {"type": "generic_mcp"}
      }
    }
    ```

1. **Change the agent's endpoint** to accept the `AgentBlueprint` scheme. Read
   the agent first, because the update replaces the whole list of schemes, and
   keep `AzureRbac` in it during the preview. Foundry's own tools still use
   `AzureRbac`. See
   [Configure agent endpoint authorization](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-agent-endpoint-authorization).
1. **Change the client** to request `api://<blueprint-client-id>/access_agent`.
   The agent's details show its blueprint client ID.
1. Point `WORKSHOP_WORKIQ_CONNECTION` at the new connection, and rerun the
   add-on command and IQ.3's connect script. The agent code doesn't change.

**Check:** A learner who can open the memo site gets an answer. A demo user
without access to the site gets no memo content.

## Rotate or remove the client secret

To rotate the secret, run [Create the Work IQ connection](#create-the-work-iq-connection)
again. It adds a new secret and replaces the connection. Then delete the old
secret:

=== "macOS / Linux (bash)"

    ```bash
    az ad app credential list --id "$app_id" \
      --query "[].{id: keyId, name: displayName, ends: endDateTime}" --output table
    az ad app credential delete --id "$app_id" --key-id "<old key ID>"
    ```

=== "Windows (PowerShell)"

    ```powershell
    az ad app credential list --id $appId `
      --query "[].{id: keyId, name: displayName, ends: endDateTime}" --output table
    az ad app credential delete --id $appId --key-id '<old key ID>'
    ```

**Check:** The list shows one secret, with the latest end date.

Learners may need to sign in again after a rotation. Secrets expire on their
own, so a workshop that runs past the end date needs a rotation first.

To stop all Work IQ access right away, delete the connection (below), or open
the app's **API permissions** page in the Entra admin center and select
**Revoke admin consent**. Tokens that were already issued keep working until
they expire, which is usually within an hour.

## Clean up

When the workshop is over, remove what you created. Learners remove their own
agents, toolboxes, and data agents in
[Lab 08](../hosted-agent-labs/08-clean-up/README.md#if-you-did-the-microsoft-iq-add-on).

| What | How |
| --- | --- |
| A capacity that setup created (option A) | `azd -C setup-foundry down --purge` deletes it with the rest of that setup environment. Pause it until then. |
| A shared capacity (option B) | Delete it: `az rest --method delete --url "https://management.azure.com<capacity ID>?api-version=2023-11-01"`, or delete its resource group. Fabric soft-deletes the items in its workspaces, and they can be restored for 7 days by moving the workspace to another capacity in the same region. |
| Fabric workspaces | Setup doesn't delete them. In Fabric, open each `street-archive-*` workspace, or your shared one, and select **Workspace settings** > **General** > **Remove this workspace**. Or run `az rest --method delete --resource https://api.fabric.microsoft.com --url "https://api.fabric.microsoft.com/v1/workspaces/<workspace ID>"`. |
| The Work IQ connection | `az rest --method delete --url "https://management.azure.com<project ID>/connections/workiq?api-version=2026-11-01"`. Deleting the Foundry project removes it too. |
| The app registration | `az ad app delete --id <app ID>`. That removes its secret, its service principal, and the admin consent. |
| Learner access | Remove the Reader role on the capacity, the capacity contributor permission, and the learner group if you made one for the workshop. |
| The SharePoint site | In the site, select **Settings** > **Site information** > **Delete site**. A SharePoint Administrator can restore it from **Deleted sites** for a limited time. |
| Billing and settings | Lower or turn off the Copilot Credits spending policy if nothing else uses it. Set back any Fabric tenant settings you changed only for the workshop. |
| Demo users | Delete them, or remove their licences. |

Leave the Work IQ service principal in place. Other apps in the tenant may
use it, and Work IQ policy still controls it.

## Troubleshooting

| Symptom | Likely cause and fix |
| --- | --- |
| Setup says `can't read WORKSHOP_FABRIC_CAPACITY_ID` | The learner lacks Azure Reader on the shared capacity. Grant it as in option B. |
| Setup says the shared capacity must be in the same region | Use a capacity in the Foundry project's region, or create the project in the capacity's region. |
| `Fabric can't see capacity ... Check that you're its admin` | For a setup-created capacity, the signed-in user isn't the capacity admin. Set `WORKSHOP_FABRIC_CAPACITY_ADMIN` and rerun. For a shared one, add the learner to the capacity's contributor permissions. Tenant settings can take an hour to apply. |
| Creating the capacity fails with `Unable to authorize with Azure Active Directory` | The account running setup signs in from another tenant (B2B). Run setup as an account created in this tenant, with a Fabric licence. See [Licences and billing](#microsoft-fabric). |
| Creating the capacity fails with `exceeded subscription's regional Microsoft Fabric capacity quota` | The subscription has no Fabric quota in that region. Request 2 CU or more, as in [Licences and billing](#microsoft-fabric). |
| `Fabric capacity ... isn't active. Resume it, then rerun.` | The capacity is paused. [Resume it](#pause-and-resume-the-capacity). |
| Setup can't create the workspace or lakehouse | Check **Create workspaces** and **Users can create Fabric items** for the learner. In option C, check the learner is a Contributor. |
| `Work IQ connection ... isn't usable` | The connection is missing from the project, points somewhere else, or uses another auth type. Run the GET in [Create the Work IQ connection](#create-the-work-iq-connection) and check `target` and `authType`. |
| `WORKSHOP_WORKIQ_SITE_URL must be ...` | Use the site address only, such as `https://contoso.sharepoint.com/sites/StreetArchiveOps`, with no page or library path. |
| The sign-in link fails with a redirect URI error | The app is missing the connection's redirect URL. Repeat [Add the redirect URL to the app](#add-the-redirect-url-to-the-app). |
| The sign-in page asks for admin approval | Admin consent wasn't granted, or was revoked. Run `az ad app permission admin-consent` again. |
| Work IQ returns `403 Forbidden` | Copilot Credits billing or the spending policy isn't set up, or the learner lacks a required licence. See [Licences and billing](#licences-and-billing). |
| Work IQ returns `401 Unauthorized` | The token is for the wrong audience. Check the connection's scopes. |
| Work IQ returns no results | The learner can't open the site, or the memos aren't indexed yet. Search for `MetroPost` as that learner, as in step 3. |
| `Principal does not have access` | The learner lacks Foundry User on the project. Setup grants it, so check they ran setup or ask the project's admin. |
| Work IQ refuses an action as not allowed | The tenant policy blocks mutations. That's expected, and the labs only read. Don't retry the call. |

## References

- [Connect agents to Microsoft 365 with Work IQ](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/work-iq)
- [Work IQ retrieve tool](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve)
- [Work IQ MCP policy and governance](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/policy-governance-mcp)
- [Set up usage-based billing with Copilot Credits](https://learn.microsoft.com/microsoft-365/copilot/usage-based-billing-copilot-credits-setup)
- [Use Fabric IQ in Foundry](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/fabric-iq)
- [Fabric data agent tenant settings](https://learn.microsoft.com/fabric/data-science/data-agent-tenant-settings)
- [Manage your Fabric capacities](https://learn.microsoft.com/fabric/admin/capacity-settings)
- [Pause and resume your Fabric capacity](https://learn.microsoft.com/fabric/enterprise/pause-resume)
- [Configure user delegation for agents](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation)
- [Security and identity](security.md#microsoft-iq-add-on)
