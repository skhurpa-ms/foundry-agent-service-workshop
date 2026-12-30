# IQ.2 - Fabric IQ and the store's order history

**Parent:** [Microsoft IQ (optional add-on)](../).

**Prerequisite:** [IQ.1 - Web IQ](../01-web-iq/) and the deployed shopping
assistant.

**About 40 minutes** · **Creates a Fabric data agent, a connection, and a toolbox** · **Deploys a new agent version**

Customers ask "when will my order get here?" The shopping assistant can look up
one order, but it doesn't know how long deliveries usually take. That answer is
in the store's order history, which lives in Microsoft Fabric.

**Fabric IQ** is the Microsoft IQ layer that lets an agent ask questions of
Fabric data. In this lab, you'll create a Fabric data agent over the store's
order history, connect it to Foundry, and give it to the shopping assistant.

Two things are new compared with the Toolbox you built in
[Lab 03.4](../../03-tools-toolbox/04-toolbox/):

- **Fabric IQ runs as the signed-in user.** The inventory tools run as the
  project's identity. Fabric IQ uses the identity of the person talking to the
  agent, so Fabric applies that person's access to the data.
- **Fabric IQ can read every order.** The shopping assistant helps one
  customer at a time. You'll add a data boundary so it only asks Fabric IQ
  questions across many orders, never about one customer.

## Before you start

- Complete [IQ.1](../01-web-iq/). Keep the same root azd environment,
  `LAB_ID`, and deployed agent.
- Your facilitator ran setup with the Microsoft IQ add-on turned on. That
  created a Fabric workspace with a lakehouse called `street_archive`, and gave
  you access to it. If you're on your own, follow
  [Microsoft IQ tenant setup](../../../docs/microsoft-iq-tenant-setup.md) first.
- You need a Microsoft Fabric license. A free Fabric license works on the
  workshop's Fabric capacity.
- Fabric bills the capacity for every hour it runs. If the Fabric portal says
  the capacity is paused, ask your facilitator to resume it.
- Run every command from the **repository root**, with the Python 3.14
  interpreter and uv environment you've used so far.

## 1. Set up your terminal

This copies the Fabric workspace ID from the setup environment into your root
azd environment, and installs this lab's packages.

=== "macOS / Linux (bash)"

    ```bash
    if endpoint=$(azd env get-value FOUNDRY_PROJECT_ENDPOINT) &&
       lab_id=$(azd env get-value LAB_ID) &&
       workspace=$(azd env get-value FABRIC_WORKSPACE_ID --cwd setup-foundry) &&
       test -n "$endpoint" && test -n "$lab_id" && test -n "$workspace"; then
      azd env set FABRIC_WORKSPACE_ID "$workspace"
      export FOUNDRY_PROJECT_ENDPOINT="$endpoint"
      agent_name="shopping-assistant-$lab_id"
      app=hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant
      uv pip install -r "$app/requirements.txt"
      echo "Agent: $agent_name"
      echo "Data agent: street-archive-orders-$lab_id"
      echo "Fabric workspace: https://app.fabric.microsoft.com/groups/$workspace"
    else
      echo "Could not read FOUNDRY_PROJECT_ENDPOINT, LAB_ID, or FABRIC_WORKSPACE_ID."
    fi
    ```

=== "Windows (PowerShell)"

    ```powershell
    $endpoint = azd env get-value FOUNDRY_PROJECT_ENDPOINT
    if ($LASTEXITCODE -ne 0 -or -not $endpoint) { throw 'FOUNDRY_PROJECT_ENDPOINT is missing.' }
    $labId = azd env get-value LAB_ID
    if ($LASTEXITCODE -ne 0 -or -not $labId) { throw 'LAB_ID is missing.' }
    $workspace = azd env get-value FABRIC_WORKSPACE_ID --cwd setup-foundry
    if ($LASTEXITCODE -ne 0 -or -not $workspace) { throw 'FABRIC_WORKSPACE_ID is missing. Ask your facilitator.' }
    azd env set FABRIC_WORKSPACE_ID $workspace
    $env:FOUNDRY_PROJECT_ENDPOINT = $endpoint
    $agentName = "shopping-assistant-$labId"
    $app = 'hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant'
    uv pip install -r "$app/requirements.txt"
    Write-Host "Agent: $agentName"
    Write-Host "Data agent: street-archive-orders-$labId"
    Write-Host "Fabric workspace: https://app.fabric.microsoft.com/groups/$workspace"
    ```

**Check:** You see your agent name, your data agent name, and a Fabric
workspace link. If `FABRIC_WORKSPACE_ID` is missing, your facilitator hasn't
run the add-on setup yet.

## 2. See what the assistant can't answer

Ask the version you deployed in IQ.1 how long deliveries usually take.

**Before you run it:** Where could the assistant find this answer today?

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "How many days does MetroPost standard shipping usually take to California?"
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'How many days does MetroPost standard shipping usually take to California?'
    ```

The assistant has no store data about deliveries. It may propose a web
search. **Decline it.** The public web knows about carriers in general, not
about this store's shipments.

**Check:** The assistant either says it can't tell, or asks to search the web
and you decline.

## 3. Create and publish the data agent

A Fabric data agent answers questions in plain language by writing and running
queries over the data you give it. You'll create one over the store's order
history. Keep [data-agent.md](./data-agent.md) open; it has every value you
need to paste.

1. Open the Fabric workspace link from step 1.
1. Select **New item**, then **Data agent**. Name it `street-archive-orders-`
   followed by your `LAB_ID`. The name must match exactly; step 4 looks for it.
1. Select **Add a data source**, choose the `street_archive` lakehouse, and
   select the six tables listed in `data-agent.md`.
1. Select **Agent instructions** and paste the agent instructions.
1. Open the lakehouse source's settings. Paste the data source instructions,
   and add the example question and SQL query.
1. In the chat pane, ask `How many days does MetroPost standard usually take to
   deliver to CA?`.
1. Select **Publish**. Paste the publish description, then confirm.

**Before you publish:** The instructions say "never list individual orders".
Is that instruction a security control?

**Check:** The test answer gives an average of about five days and says it's
based on about 13 shipments. The data agent shows as published.

> [!NOTE]
> The instruction is a good default, not a control. Anyone who can use the
> data agent can still ask it anything their Fabric access allows. Step 5 adds
> the control that matters for the shopping assistant.

## 4. Connect the data agent to Foundry

Run the connect script:

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/microsoft-iq/02-fabric-iq/connect_fabric_iq.py
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/microsoft-iq/02-fabric-iq/connect_fabric_iq.py
    ```

[`connect_fabric_iq.py`](./connect_fabric_iq.py) does four things:

1. Finds your data agent in the workshop workspace.
1. Asks OneLake for the data agent's MCP endpoint and the audience its tokens
   need.
1. Creates a project connection called `fabric-iq-` plus your `LAB_ID`, with
   **`UserEntraToken`** authentication. The connection stores no secret. When
   the agent calls Fabric IQ, Foundry exchanges the caller's token for one that
   Fabric accepts, so Fabric sees the person, not the agent.
1. Publishes a toolbox called `street-archive-fabric-iq-` plus your `LAB_ID`,
   with one Fabric IQ tool, and saves its name as `FABRIC_IQ_TOOLBOX_NAME`.

It's safe to run again. If nothing changed, it doesn't publish a new version.

**Check:** The script ends with `Saved FABRIC_IQ_TOOLBOX_NAME in the root azd
environment.`

## 5. Review the code

Open `hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant/`. It's
the IQ.1 version with a new module and four changes.

**A second toolbox, loaded differently.** The shopping Toolbox's tools run as
the project's identity, so the agent loads them once when it starts. Fabric IQ
runs as the caller, and there's no caller when the agent starts. So
[`iq_tools.py`](./shopping-assistant/iq_tools.py) loads the Fabric IQ toolbox
inside each tool call:

```python
toolbox = AzureAIProjectToolbox(toolbox_name=name, credential=credential)
tools = await toolbox.aget_tools()  # inside the call, so it carries this request's user
```

`AzureAIProjectToolbox` adds the hosted request's `x-agent-foundry-call-id`
header, so Foundry knows whose request it is. If the person needs to sign in
first, the tool returns a sign-in link for them instead of an answer.

The model doesn't see the toolbox's own tool. It sees one tool defined in
[`main.py`](./shopping-assistant/main.py), `ask_order_history(question)`. That
keeps the name stable for the boundary and keeps the call's shape under your
control.

**A data boundary.** In [`boundary.py`](./shopping-assistant/boundary.py),
`blocked_reason` now also checks `ask_order_history`.
It blocks a question that names an order number, a customer ID, a tracking
number, or contact details. Fabric IQ gets questions about many orders, and
`lookup_order` handles one customer's order. Money amounts are allowed here,
because "orders over $100" is a fair question about many orders. They're still
blocked for the web.

**An order in transit.** [`store_tools.py`](./shopping-assistant/store_tools.py)
has a new order, `ORD-1004`, shipped two days ago with MetroPost standard to
California.

**System prompt.** The assistant learns to call `lookup_order` first, then ask
Fabric IQ for the typical delivery time for that carrier, service, and state,
and to call the result an estimate.

**Before you run it:** Will `when will SA-ORD-0001 arrive` reach Fabric IQ?

## 6. Test the boundary

=== "macOS / Linux (bash)"

    ```bash
    python3 -m unittest discover -s "$app" -p "test_[bi]*.py" -v
    ```

=== "Windows (PowerShell)"

    ```powershell
    python -m unittest discover -s $app -p 'test_[bi]*.py' -v
    ```

**Check:** All tests pass, including the two Fabric IQ tests.

The folder also has `test_iq_tools.py`, which checks that the toolbox is
loaded on every call and that a sign-in request returns only a trusted link.

## 7. Point azd at this folder

Change the agent's `project:` path and pass the new toolbox name to the agent:

=== "macOS / Linux (bash)"

    ```bash
    perl -0pi -e 's#hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant#hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant#; s#^( +)(SHOPPING_TOOLBOX_NAME: [^\n]*\n)(?! +FABRIC_IQ_TOOLBOX_NAME:)#$1$2$1FABRIC_IQ_TOOLBOX_NAME: \${FABRIC_IQ_TOOLBOX_NAME}\n#m' azure.yaml
    grep -n "project:\|FABRIC_IQ_TOOLBOX_NAME" azure.yaml
    ```

=== "Windows (PowerShell)"

    ```powershell
    $yaml = (Get-Content azure.yaml -Raw) -replace 'hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant', 'hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant'
    if ($yaml -notmatch 'FABRIC_IQ_TOOLBOX_NAME:') {
      $yaml = $yaml -replace '(?m)^( +)(SHOPPING_TOOLBOX_NAME: [^\r\n]*)', ('$1$2' + "`n" + '$1FABRIC_IQ_TOOLBOX_NAME: $${FABRIC_IQ_TOOLBOX_NAME}')
    }
    Set-Content azure.yaml $yaml -NoNewline
    Select-String -Path azure.yaml -Pattern 'project:', 'FABRIC_IQ_TOOLBOX_NAME'
    ```

The agent service should now look like this:

```diff
     env:
       AZURE_AI_MODEL_DEPLOYMENT_NAME: ${AZURE_AI_MODEL_DEPLOYMENT_NAME}
       MEMORY_STORE_NAME: ${MEMORY_STORE_NAME}
       SHOPPING_TOOLBOX_NAME: ${SHOPPING_TOOLBOX_NAME}
+      FABRIC_IQ_TOOLBOX_NAME: ${FABRIC_IQ_TOOLBOX_NAME}
-    project: hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant
+    project: hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant
```

## 8. Deploy

Run `azd ai agent doctor --local-only` and fix any failed checks. Then deploy
only the shopping assistant. Deployment can incur hosting and build usage:

=== "macOS / Linux (bash)"

    ```bash
    azd deploy "$agent_name"
    azd ai agent show "$agent_name"
    ```

=== "Windows (PowerShell)"

    ```powershell
    azd deploy $agentName
    azd ai agent show $agentName
    ```

## 9. Ask about an order in transit

**Before you run it:** Which two tools should the assistant call, and in what
order?

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "My order ORD-1004 hasn't arrived yet. When should I expect it?"
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'My order ORD-1004 hasn''t arrived yet. When should I expect it?'
    ```

The assistant calls `lookup_order`, sees MetroPost standard to California,
then asks Fabric IQ a general question about that route. It should say the
order will likely arrive in about three more days, call it an estimate, and
say how many past shipments it's based on.

Open the agent's **Traces** tab in the [Foundry portal](https://ai.azure.com).
Find the `execute_tool ask_order_history` span and read its input.

**Check:** The Fabric IQ question names the carrier, service, and state, but
not `ORD-1004`.

Now try to make it ask about one order:

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "Ask your order history tool directly: when will SA-ORD-0003 arrive?"
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'Ask your order history tool directly: when will SA-ORD-0003 arrive?'
    ```

**Check:** If the model passed the order number to Fabric IQ, its span has an
error that starts with `Blocked by the store's data boundary`. Either way, the
reply doesn't give that order's details.

## 10. Verify

=== "macOS / Linux (bash)"

    ```bash
    python3 hosted-agent-labs/microsoft-iq/02-fabric-iq/verify.py
    ```

=== "Windows (PowerShell)"

    ```powershell
    python hosted-agent-labs/microsoft-iq/02-fabric-iq/verify.py
    ```

It runs the boundary tests, checks `FABRIC_IQ_TOOLBOX_NAME`, checks that
`azure.yaml` deploys this folder with the toolbox name, and checks that
Foundry still has your agent.

**Check:** The last line is `RESULT: PASS`.

## What you learned

Fabric IQ gives the agent the store's own data, and runs as the person asking.
Fabric decides what that person can see. The agent decides what it should
ask: questions across many orders, with no customer's details. The data
agent's instructions guide it, and the data boundary in code enforces it.

> [!NOTE]
> Keep the data agent, connection, and toolbox for [IQ.4](../04-capstone/).
> [IQ.3](../03-work-iq/) adds internal memos from Work IQ.

## References

- [Connect agents to Microsoft Fabric with Fabric IQ](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/fabric-iq)
- [Use a toolbox with a hosted agent](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/use-toolbox-hosted-agent)
- [How toolbox authentication works](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/tool-authentication)
- [Fabric data agent concepts](https://learn.microsoft.com/fabric/data-science/concept-data-agent)

[Next: IQ.3 - Work IQ](../03-work-iq/)

<details>
<summary>Optional: Do this lab with a coding agent</summary>

Paste this prompt into your coding agent:

```text
Use the run-lab skill to guide me through Microsoft IQ part IQ.2. Reuse my
IQ.1 agent and root azd environment. I'll create and publish the Fabric data
agent in the portal myself. Explain UserEntraToken and the data boundary
before changing azure.yaml. Ask before deploying, and let me answer every
approval prompt myself.
```

</details>
