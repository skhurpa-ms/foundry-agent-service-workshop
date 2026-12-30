# Microsoft IQ (optional add-on)

**Prerequisite:** [Lab 05 - Web chat experience](../05-user-interface/), or
any earlier lab that leaves you with the prompt agent from Lab 02.

**About 2 hours for all four parts** · **Optional** · **Needs extra tenant setup**

Your Street Archive assistant already reads the store's refund policies. In
this add-on, it learns three more things: what the public web says, how long
deliveries usually take, and what staff have been told this week. Each source
is one of the four **Microsoft IQs**. They answer different questions, run as
different identities, and need different safeguards.

The add-on doesn't change the lab numbers. Do it after the lab you finished
last and before [Lab 06 - Clean up](../06-clean-up/). The hosted track has
its own version of this chapter in
[hosted-agent-labs/microsoft-iq](../../hosted-agent-labs/microsoft-iq/),
where the same rules live in code. Here, everything is configuration, so you'll
see which rules the platform enforces and which ones depend on the model.

## The four Microsoft IQs

| IQ | What it knows | Who it runs as | Data leaves your boundary? | Where you meet it |
| --- | --- | --- | --- | --- |
| Foundry IQ | The refund-policy PDFs in Azure AI Search | Your Foundry project | No | [Lab 02.2](../02-tools-and-skills/02-foundry-iq/) |
| Web IQ | The public web | The Foundry platform, outside Azure | Yes, every search query | [IQ.1](01-web-iq/) |
| Fabric IQ | Order and shipment history in a Fabric lakehouse | The signed-in user | It can. Learn warns that Fabric IQ data may leave the Azure boundary | [IQ.2](02-fabric-iq/) |
| Work IQ | Staff memos on a SharePoint site | The signed-in user | It leaves Azure for Microsoft 365 | [IQ.3](03-work-iq/) |

[IQ.4](04-capstone/) asks one late-order question that needs all four, then
runs an evaluation with a prompt injection and an internal-only memo in it.

## What you'll build

| Part | You add | The control you'll test |
| --- | --- | --- |
| [IQ.1 - Web IQ](01-web-iq/) | Web search behind your own Toolbox, with approval | You read each search query before it leaves the store |
| [IQ.2 - Fabric IQ](02-fabric-iq/) | A Fabric data agent over order history | Questions go to Fabric across many orders, never about one customer |
| [IQ.3 - Work IQ](03-work-iq/) | Read-only access to the staff memos | The agent can only call `retrieve`, and you check the site it asks for |
| [IQ.4 - Capstone](04-capstone/) | One question that uses all four | An evaluation with an injected memo and an internal-only memo |

## Before you start

- You have your prompt agent from Lab 02, and you know its name. It's the
  name you chose in Lab 01, such as `shopping-prompt-<LAB_ID>` from the portal
  or `shopping-prompt-standard-<LAB_ID>` from azd. Use the same `LAB_ID`.
- Your facilitator turned on the Microsoft IQ add-on in setup. That adds a
  Fabric workspace with a `street_archive` lakehouse, a SharePoint site with
  four staff memos, and one shared Work IQ connection. If you're on your own,
  follow [Microsoft IQ tenant setup](../../docs/microsoft-iq-tenant-setup.md)
  first. It needs a tenant administrator.
- You need a Microsoft Fabric license (the free license works on the
  workshop's capacity) and read access to the SharePoint site.
- You need the Azure CLI, signed in to the workshop tenant, and Python 3.14
  for the verify script. The script uses only the standard library.
- All data is synthetic. The lakehouse has no customer or payment details.

Check that setup has the add-on values. Run this from the repository root:

=== "macOS / Linux (bash)"

    ```bash
    for name in FOUNDRY_PROJECT_ENDPOINT FABRIC_WORKSPACE_ID FABRIC_LAKEHOUSE_ID \
        WORKSHOP_WORKIQ_CONNECTION WORKSHOP_WORKIQ_SITE_URL; do
      if value=$(azd env get-value "$name" --cwd setup-foundry) && test -n "$value"; then
        echo "$name is set"
      else
        echo "$name is missing"
      fi
    done
    ```

=== "Windows (PowerShell)"

    ```powershell
    foreach ($name in 'FOUNDRY_PROJECT_ENDPOINT', 'FABRIC_WORKSPACE_ID', 'FABRIC_LAKEHOUSE_ID',
        'WORKSHOP_WORKIQ_CONNECTION', 'WORKSHOP_WORKIQ_SITE_URL') {
      $value = azd env get-value $name --cwd setup-foundry
      if ($LASTEXITCODE -eq 0 -and $value) { "$name is set" } else { "$name is missing" }
    }
    ```

**Check:** All five lines say `is set`. If any Fabric or Work IQ value is
missing, ask your facilitator. You can still do IQ.1 without them.

## A note on instructions

Every part adds a few lines to the agent's instructions. They help, and the
model follows them most of the time. They aren't a control: a model can skip
an instruction, and a document it reads can try to override one. In each
part, look for what actually stops a mistake. Sometimes that's the platform,
sometimes it's you approving a tool call, and sometimes it's nothing yet.
[Lab 04](../04-security-and-governance/) has the wider picture.

## Cost

Web IQ searches, Fabric capacity hours, Work IQ calls (billed as Copilot
Credits), model calls, and evaluation runs can all incur charges. The Fabric
capacity bills for every hour it runs, whether or not you use it.

## References

- [Microsoft IQ tenant setup](../../docs/microsoft-iq-tenant-setup.md)
- [Web search tool](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/web-search)
- [Fabric IQ tool](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/fabric-iq)
- [Connect agents to Microsoft 365 with Work IQ](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/work-iq)

[Start: IQ.1 - Web IQ](01-web-iq/)
