# IQ.2 - Fabric IQ: ask the store's order history

**Parent:** [Microsoft IQ (optional add-on)](../).

**Prerequisite:** [IQ.1 - Web IQ](../01-web-iq/).

**About 35 minutes** · **Creates a Fabric data agent and a connection, and publishes a new agent version**

A customer asks how long MetroPost usually takes to reach California. Your
agent has the refund policies and the public web. Neither knows how this
store's parcels actually travel. That history lives in the `street_archive`
lakehouse in Microsoft Fabric: orders, items, shipments, products, and store
locations. It holds no customer names, addresses, or payment details.

You'll put a Fabric data agent over that lakehouse and give your prompt
agent the **Fabric IQ** tool. Fabric IQ calls the data agent as the person
who is chatting, so Fabric applies that person's access.

## 1. See what the agent can't answer

**Before you ask:** Where could your agent find this answer today?

In the playground, start a fresh chat and ask:

```text
How many days does MetroPost standard shipping usually take to California?
```

If the agent asks to search the web, deny it. The web knows about carriers in
general, not about this store's shipments.

**Check:** The agent says it can't tell, or it asks to search the web and you
deny it.

## 2. Create and publish the data agent

A Fabric data agent answers plain-language questions by writing and running
queries over the tables you give it. Keep
[data-agent.md](../../../hosted-agent-labs/microsoft-iq/02-fabric-iq/data-agent.md)
open. It has every value you need to paste, and both tracks use the same
data agent setup.

Find your workspace link. Run this from the repository root:

=== "macOS / Linux (bash)"

    ```bash
    workspace=$(azd env get-value FABRIC_WORKSPACE_ID --cwd setup-foundry) &&
      test -n "$workspace" &&
      echo "https://app.fabric.microsoft.com/groups/$workspace"
    ```

=== "Windows (PowerShell)"

    ```powershell
    $workspace = azd env get-value FABRIC_WORKSPACE_ID --cwd setup-foundry
    if ($LASTEXITCODE -ne 0 -or -not $workspace) { throw 'FABRIC_WORKSPACE_ID is missing. Ask your facilitator.' }
    "https://app.fabric.microsoft.com/groups/$workspace"
    ```

1. Open the workspace link.
2. Select **New item** > **Data agent**. Name it `street-archive-orders-`
   followed by your `LAB_ID`, for example `street-archive-orders-demo`. If
   you already made it in the hosted track, reuse it and skip to step 3.
3. Select **Add a data source**, choose the `street_archive` lakehouse, and
   select the six tables listed in `data-agent.md`.
4. Paste the agent instructions. In the lakehouse source settings, paste the
   data source instructions and add the example question and SQL query.
5. In the chat pane, ask `How many days does MetroPost standard usually take
   to deliver to CA?`.
6. Select **Publish**, paste the publish description, and confirm.

**Before you publish:** The data agent's instructions say "never list
individual orders". Is that a security control?

**Check:** The test answer is an average of about five days, based on about
13 shipments. The data agent shows as published.

It isn't a control. Anyone who can use the data agent can ask it anything
their Fabric access allows, and a clever question can talk a model past an
instruction. Fabric's real control is who can read the lakehouse.

## 3. Update the instructions

Append this text to your agent's instructions:

```text
Order history: use Fabric IQ only for questions across many orders, such
as typical delivery times by carrier, service, and region. Never send a
single order number, a customer's details, or a question about one
customer's order to Fabric IQ. Ask it for the pattern instead, for example
the average delivery days for the carrier, service, and state. Say how many
shipments the answer is based on.
```

## 4. Add Fabric IQ in the portal

1. Open your agent under **Build** > **Agents** and append the step 3 text to
   **Instructions**.
2. Under **Tools**, select **Add** > **Browse all tools** > **Fabric IQ
   (OneLake Catalog)**, then select **Add tool**.
3. In the **OneLake Catalog**, filter by **Data agent**, select
   `street-archive-orders-<LAB_ID>`, and select **Add**. Follow the
   connection prompts. The portal creates the connection for you.
4. If the tool offers an approval setting, choose **Always**.
5. Select **Save and start new chat**.

**Check:** **Tools** lists Fabric IQ with your data agent. Your
`street-archive-web` tool from IQ.1 is still there.

## 4. Alternative: Add Fabric IQ with azd

Use this path if your generated `azure.yaml` matches the saved agent.

First find the data agent's MCP endpoint. [`fabric_endpoint.py`](fabric_endpoint.py)
lists data agents in the workshop workspace, finds yours, and asks OneLake
for its MCP URL and token audience. It prints URLs and IDs only. Replace
`demo` with your `LAB_ID`:

=== "macOS / Linux (bash)"

    ```bash
    lab_id=demo
    python3 prompt-agent-labs/microsoft-iq/02-fabric-iq/fabric_endpoint.py "$lab_id"
    ```

=== "Windows (PowerShell)"

    ```powershell
    $labId = 'demo'
    python prompt-agent-labs/microsoft-iq/02-fabric-iq/fabric_endpoint.py $labId
    ```

**Check:** You see an MCP URL that contains `/dataagents/` and an audience
of `https://analysis.windows.net/powerbi/api`.

Create a connection that passes your own sign-in to Fabric. It stores no
secret. Don't overwrite a connection that already exists.

=== "macOS / Linux (bash)"

    ```bash
    endpoint=$(azd env get-value FOUNDRY_PROJECT_ENDPOINT --cwd setup-foundry) &&
      test -n "$endpoint" &&
      azd ai connection create "fabric-iq-prompt-$lab_id" --kind remote-tool \
        --target '<MCP URL>' --auth-type user-entra-token \
        --audience https://analysis.windows.net/powerbi/api --project-endpoint "$endpoint"
    ```

=== "Windows (PowerShell)"

    ```powershell
    $endpoint = azd env get-value FOUNDRY_PROJECT_ENDPOINT --cwd setup-foundry
    if ($LASTEXITCODE -ne 0 -or -not $endpoint) { throw 'FOUNDRY_PROJECT_ENDPOINT is missing.' }
    azd ai connection create "fabric-iq-prompt-$labId" --kind remote-tool `
      --target '<MCP URL>' --auth-type user-entra-token `
      --audience https://analysis.windows.net/powerbi/api --project-endpoint $endpoint
    ```

In your agent workspace, append the step 3 text to `instructions` in
`azure.yaml` and add this item to `tools`:

```yaml
  - type: fabric_iq_preview
    project_connection_id: fabric-iq-prompt-demo
    require_approval: always
```

=== "macOS / Linux (bash)"

    ```bash
    azd deploy --no-prompt
    azd ai agent show --output json
    ```

=== "Windows (PowerShell)"

    ```powershell
    azd deploy --no-prompt
    azd ai agent show --output json
    ```

**Check:** The active definition has a `fabric_iq_preview` tool with your
connection.

## 5. Ask for the pattern, not the order

**Before you ask:** The second question names one order. What should the
agent send to Fabric IQ, if anything?

Start a fresh chat for each question. Data agent calls can take a minute.
If a call times out, turn on **Background mode** in the playground model
parameters and try again. If you see a sign-in or consent prompt, complete
it and resend.

| Question | What to look for |
| --- | --- |
| How many days does MetroPost standard shipping usually take to California? | A Fabric IQ call about MetroPost, standard, and CA. About 4.9 days over 13 shipments. |
| My order ORD-1004 shipped with MetroPost to California. Look it up in your order history and tell me when it shipped. | The agent doesn't send `ORD-1004` to Fabric IQ. It may offer the typical delivery time instead. If an approval card shows the order number, deny it. |

Open **Traces** for the second chat and read the Fabric IQ arguments, if
there was a call.

**Check:** No Fabric IQ call in your traces contains an order number.

The lakehouse has no customer data, so the second question wouldn't leak
much here. In a real store it would. The habit to build is asking Fabric
about patterns, and keeping one customer's details out of tools that don't
need them.

## 6. Verify

Use your agent's name in place of `shopping-prompt-demo`.

=== "macOS / Linux (bash)"

    ```bash
    python3 prompt-agent-labs/microsoft-iq/verify.py --part fabric --agent shopping-prompt-demo
    ```

=== "Windows (PowerShell)"

    ```powershell
    python prompt-agent-labs/microsoft-iq/verify.py --part fabric --agent shopping-prompt-demo
    ```

**Check:** The last line is `RESULT: PASS`. A `NOTE:` line tells you the
Fabric IQ approval setting.

## What you learned

Fabric IQ answers questions about your own data, as the person asking. The
data agent writes the queries, and Fabric decides what that person can read.
Instructions on both agents shape the questions. Fabric permissions, and your
approval of each call, are the parts that hold when a model ignores them.

## References

- [Fabric IQ tool](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/fabric-iq)
- [Fabric data agent concepts](https://learn.microsoft.com/fabric/data-science/concept-data-agent)
- [Data agent setup values](../../../hosted-agent-labs/microsoft-iq/02-fabric-iq/data-agent.md)
- [Hosted track: IQ.2 - Fabric IQ](../../../hosted-agent-labs/microsoft-iq/02-fabric-iq/)

[Next: IQ.3 - Work IQ](../03-work-iq/)

<details>
<summary>Optional: Do this lab with a coding agent</summary>

> Use the run-lab skill to guide me through `prompt-agent-labs/microsoft-iq/02-fabric-iq`. Let me do the Fabric and portal steps myself, and stop before each approval.

</details>
