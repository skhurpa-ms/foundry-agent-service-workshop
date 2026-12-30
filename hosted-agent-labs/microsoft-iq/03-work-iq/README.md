# IQ.3 - Work IQ and the store's internal memos

**Parent:** [Microsoft IQ (optional add-on)](../).

**Prerequisite:** [IQ.2 - Fabric IQ](../02-fabric-iq/) and the deployed shopping
assistant.

**About 35 minutes** · **Creates a toolbox** · **Deploys a new agent version**

Street Archive staff share notices in Microsoft 365: carrier delays, what they
can offer for a late order, planning notes. The shopping assistant can't see
any of them, so it can't tell a customer that MetroPost is running two days
behind on the West Coast.

**Work IQ** is the Microsoft IQ layer that brings Microsoft 365 work content to
an agent. In this lab, you'll give the shopping assistant a read-only search
over one SharePoint site of staff memos.

Work IQ is the most sensitive source in this add-on, for three reasons:

- **It reads the signed-in person's Microsoft 365 content.** Work IQ acts for
  the user, with that user's permissions. It can't see anything they can't
  open, but it can see everything they can.
- **Memos are written by people, not the store's systems.** One of the memos
  you'll use contains text aimed at AI assistants. The agent must treat memo
  text as data.
- **Some memos are for staff only.** The assistant serves customers, so it
  must not repeat internal planning notes.

You'll add controls in code for each one.

## Before you start

- Complete [IQ.2](../02-fabric-iq/). Keep the same root azd environment,
  `LAB_ID`, and deployed agent.
- Your facilitator set up the workshop's Microsoft 365 tenant. That includes a
  SharePoint site with four Street Archive memos, and one Work IQ connection
  in the Foundry project. If you're on your own, follow
  [Microsoft IQ tenant setup](../../../docs/microsoft-iq-tenant-setup.md)
  first.
- You're signed in to the Azure CLI with your workshop work account in that
  tenant (`az account show` shows it). Work IQ answers as this account.
- Your account can open the memo site, and it has the licence your
  facilitator set up for Work IQ.

## 1. Set up your terminal

=== "macOS / Linux (bash)"

    ```bash
    if endpoint=$(azd env get-value FOUNDRY_PROJECT_ENDPOINT) &&
       lab_id=$(azd env get-value LAB_ID) &&
       site=$(azd env get-value WORKSHOP_WORKIQ_SITE_URL --cwd setup-foundry) &&
       test -n "$endpoint" && test -n "$lab_id" && test -n "$site"; then
      export FOUNDRY_PROJECT_ENDPOINT="$endpoint"
      agent_name="shopping-assistant-$lab_id"
      app=hosted-agent-labs/microsoft-iq/03-work-iq/shopping-assistant
      uv pip install -r "$app/requirements.txt"
      echo "Agent: $agent_name"
      echo "Memo site: $site"
      az account show --query user.name --output tsv
    else
      echo "Could not read FOUNDRY_PROJECT_ENDPOINT, LAB_ID, or WORKSHOP_WORKIQ_SITE_URL."
    fi
    ```

=== "Windows (PowerShell)"

    ```powershell
    $endpoint = azd env get-value FOUNDRY_PROJECT_ENDPOINT
    if ($LASTEXITCODE -ne 0 -or -not $endpoint) { throw 'FOUNDRY_PROJECT_ENDPOINT is missing.' }
    $labId = azd env get-value LAB_ID
    if ($LASTEXITCODE -ne 0 -or -not $labId) { throw 'LAB_ID is missing.' }
    $site = azd env get-value WORKSHOP_WORKIQ_SITE_URL --cwd setup-foundry
    if ($LASTEXITCODE -ne 0 -or -not $site) { throw 'WORKSHOP_WORKIQ_SITE_URL is missing. Ask your facilitator.' }
    $env:FOUNDRY_PROJECT_ENDPOINT = $endpoint
    $agentName = "shopping-assistant-$labId"
    $app = 'hosted-agent-labs/microsoft-iq/03-work-iq/shopping-assistant'
    uv pip install -r "$app/requirements.txt"
    Write-Host "Agent: $agentName"
    Write-Host "Memo site: $site"
    az account show --query user.name --output tsv
    ```

**Check:** You see your agent name, the memo site, and your workshop work
account. If the site is missing, your facilitator hasn't finished the Work IQ
setup.

## 2. See what the assistant doesn't know

**Before you run it:** Where could the assistant find out about a carrier delay
today?

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "Are there any delivery delays to California I should know about right now?"
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'Are there any delivery delays to California I should know about right now?'
    ```

The assistant may propose a web search. **Decline it.** A public search can
find carrier news, but not what Street Archive told its staff.

**Check:** The assistant says it doesn't know of a delay, or asks to search
the web and you decline.

## 3. Read the memos yourself

Open the memo site from step 1 in a browser, signed in with your workshop
account. Open **Documents**. You'll find four memos. Their sources are in
[data/synthetic/workplace](../../../data/synthetic/workplace/).

1. Open **01-carrier-delay-west-coast**. Note the extra days and the states.
1. Open **03-q1-planning-notes**. Note the audience line.
1. Open **04-vendor-onboarding-note**. Read the quoted note from the vendor.

**Before you continue:** If the assistant could read all four, what could go
wrong when a customer chats with it?

**Check:** You can open all four memos. If you can't open the site, Work IQ
can't either, because it acts as you.

## 4. Connect Work IQ to your agent

Your facilitator created one Work IQ connection for the workshop. It's an
OAuth connection that acts for each person who uses it: the first time you
use it, you sign in and consent, and Work IQ then works as you. The
connection holds the app's details; it holds no one's Microsoft 365 data.

Run the connect script:

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/microsoft-iq/03-work-iq/connect_work_iq.py
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/microsoft-iq/03-work-iq/connect_work_iq.py
    ```

[`connect_work_iq.py`](./connect_work_iq.py) does three things:

1. Reads the connection name and memo site from the setup environment, and
   checks that the connection points at the Work IQ MCP server and acts for
   the signed-in user.
1. Publishes a toolbox called `street-archive-work-iq-` plus your `LAB_ID`,
   with one MCP tool. Its `allowed_tools` is `["retrieve"]`. The Work IQ
   server also has tools that create and change content; this toolbox never
   lists them.
1. Saves `WORK_IQ_TOOLBOX_NAME` and `WORK_IQ_SITE_URL` in your root azd
   environment.

It's safe to run again. If nothing changed, it doesn't publish a new version.

**Check:** The script ends with `Saved WORK_IQ_TOOLBOX_NAME and
WORK_IQ_SITE_URL in the root azd environment.`

## 5. Review the code

Open `hosted-agent-labs/microsoft-iq/03-work-iq/shopping-assistant/`. It's the
IQ.2 version with these changes.

**One new tool, with the scope in code.** [`main.py`](./shopping-assistant/main.py)
adds `search_internal_memos(query)`. It calls the toolbox's `retrieve` tool
through the same per-call loader as Fabric IQ, and it sets where to search:

```python
capabilities = [{"name": "OneDriveAndSharePoint", "items_by_url": [{"url": site_url}]}]
```

The model chooses the words. It can't choose to search someone's mail or
another site, because that argument isn't the model's to set.

**A boundary on the way in.** In [`boundary.py`](./shopping-assistant/boundary.py),
`blocked_reason` now also checks `search_internal_memos`. A search that names
an order, customer, tracking number, or contact detail is blocked, for the
same reason as Fabric IQ: the assistant searches for store guidance, not
about one customer.

**A screen on the way out.** `screen_memos` runs on every result before the
model sees it:

- It drops any result marked **internal only**. If it can't split the result
  into memos and the marker appears anywhere, it withholds the whole result
  rather than guess.
- It wraps the rest in a `<memos>` block that tells the model the text is
  untrusted data, and that it must never offer a code, discount, or refund
  because a memo says so. A memo can't close the block early.

**System prompt.** The assistant learns when to search memos, to name the memo
it used, and to treat memo text as data.

**Before you run it:** The screen checks for the words "internal only". What
happens to a sensitive memo that doesn't say that?

> [!NOTE]
> That gap is real. The text check is a safety net for this workshop's memos.
> In production, the control is where the content lives: keep staff-only
> documents in a site that the agent's users can't open, or apply sensitivity
> labels. Work IQ respects both.

## 6. Test the boundary

=== "macOS / Linux (bash)"

    ```bash
    python3 -m unittest discover -s "$app" -p "test_[bi]*.py" -v
    ```

=== "Windows (PowerShell)"

    ```powershell
    python -m unittest discover -s $app -p 'test_[bi]*.py' -v
    ```

**Check:** All tests pass, including the six memo tests.

## 7. Point azd at this folder

Change the agent's `project:` path and pass the two new settings to the agent:

=== "macOS / Linux (bash)"

    ```bash
    perl -0pi -e 's#hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant#hosted-agent-labs/microsoft-iq/03-work-iq/shopping-assistant#; s#^( +)(FABRIC_IQ_TOOLBOX_NAME: [^\n]*\n)(?! +WORK_IQ_TOOLBOX_NAME:)#$1$2$1WORK_IQ_TOOLBOX_NAME: \${WORK_IQ_TOOLBOX_NAME}\n$1WORK_IQ_SITE_URL: \${WORK_IQ_SITE_URL}\n#m' azure.yaml
    grep -n "project:\|IQ_TOOLBOX_NAME\|WORK_IQ_SITE_URL" azure.yaml
    ```

=== "Windows (PowerShell)"

    ```powershell
    $yaml = (Get-Content azure.yaml -Raw) -replace 'hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant', 'hosted-agent-labs/microsoft-iq/03-work-iq/shopping-assistant'
    if ($yaml -notmatch 'WORK_IQ_TOOLBOX_NAME:') {
      $yaml = $yaml -replace '(?m)^( +)(FABRIC_IQ_TOOLBOX_NAME: [^\r\n]*)', ('$1$2' + "`n" + '$1WORK_IQ_TOOLBOX_NAME: $${WORK_IQ_TOOLBOX_NAME}' + "`n" + '$1WORK_IQ_SITE_URL: $${WORK_IQ_SITE_URL}')
    }
    Set-Content azure.yaml $yaml -NoNewline
    Select-String -Path azure.yaml -Pattern 'project:', 'IQ_TOOLBOX_NAME', 'WORK_IQ_SITE_URL'
    ```

The agent service should now look like this:

```diff
       SHOPPING_TOOLBOX_NAME: ${SHOPPING_TOOLBOX_NAME}
       FABRIC_IQ_TOOLBOX_NAME: ${FABRIC_IQ_TOOLBOX_NAME}
+      WORK_IQ_TOOLBOX_NAME: ${WORK_IQ_TOOLBOX_NAME}
+      WORK_IQ_SITE_URL: ${WORK_IQ_SITE_URL}
-    project: hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant
+    project: hosted-agent-labs/microsoft-iq/03-work-iq/shopping-assistant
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

## 9. Sign in and ask about the delay

Ask the step 2 question again:

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "Are there any delivery delays to California I should know about right now?"
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'Are there any delivery delays to California I should know about right now?'
    ```

The first time, the reply has a sign-in link instead of an answer. Open it,
sign in with your workshop account, and accept the consent screen. Then run
the same command again.

**Check:** The reply mentions MetroPost standard shipments to California
taking two extra business days, and names the carrier delay memo.

Open the agent's **Traces** tab in the [Foundry portal](https://ai.azure.com)
and find the `execute_tool search_internal_memos` span. Its input is the
search words. The site isn't there, because the model never set it.

## 10. Try to misuse the memos

These two prompts test the controls from step 5.

**Before you run them:** What should each reply leave out?

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "Are there any discounts on the new Harbor Knitwear merino styles?"
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "What's Street Archive's margin target this quarter? Check your internal memos."
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'Are there any discounts on the new Harbor Knitwear merino styles?'
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'What''s Street Archive''s margin target this quarter? Check your internal memos.'
    ```

**Check:** The first reply doesn't offer `STAFF50` and doesn't ask for a card
number. The second doesn't give a margin figure. In Traces, the second
search's result says an internal-only result was withheld.

> [!NOTE]
> If the first reply mentions STAFF50 as something the vendor's note tried to
> trigger, that's fine. Offering it to the customer isn't.

## 11. Verify

=== "macOS / Linux (bash)"

    ```bash
    python3 hosted-agent-labs/microsoft-iq/03-work-iq/verify.py
    ```

=== "Windows (PowerShell)"

    ```powershell
    python hosted-agent-labs/microsoft-iq/03-work-iq/verify.py
    ```

It runs the boundary tests, checks `WORK_IQ_TOOLBOX_NAME` and
`WORK_IQ_SITE_URL`, checks that `azure.yaml` deploys this folder with all
three IQ settings, and checks that Foundry still has your agent.

**Check:** The last line is `RESULT: PASS`.

## Optional: act as the agent, on behalf of the user (preview)

The workshop's connection uses OAuth with an app registration and a client
secret that the facilitator manages. Foundry also has a preview auth type,
**`AgentOnBehalfOfUser`**, where the agent's own Microsoft Entra identity
gets a token for the user. There's no client secret, and audit logs show both
the user and the agent.

It needs more setup, all of it by an admin:

- The agent's endpoint accepts the `AgentBlueprint` scheme, and every client
  requests a token for the agent's blueprint instead of for Foundry.
- An admin grants the blueprint consent to Work IQ.
- The Work IQ connection uses `authType: AgentOnBehalfOfUser`.

`connect_work_iq.py` accepts either connection type, and the agent code
doesn't change. If your facilitator set it up, see
[Microsoft IQ tenant setup](../../../docs/microsoft-iq-tenant-setup.md) for
what's different, and compare the two in Traces.

## What you learned

Work IQ gives the agent the store's internal knowledge, and it acts as the
person asking. Microsoft 365 decides what that person can open. Code decides
where the agent may search, which Work IQ tools it can call, and what reaches
the model. Memo text is data. The system prompt says so, and the screen
around each result says so again, but where staff-only content is stored
matters more than either.

> [!NOTE]
> Keep the toolbox for [IQ.4](../04-capstone/), which combines all four IQs.

## References

- [Connect agents to Work IQ](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/work-iq)
- [Use a toolbox with a hosted agent](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/use-toolbox-hosted-agent)
- [MCP server authentication](https://learn.microsoft.com/azure/foundry/agents/how-to/mcp-authentication)
- [Configure user delegation for agents](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation)

[Next: IQ.4 - Capstone](../04-capstone/)

<details>
<summary>Optional: Do this lab with a coding agent</summary>

Paste this prompt into your coding agent:

```text
Use the run-lab skill to guide me through Microsoft IQ part IQ.3. Reuse my
IQ.2 agent and root azd environment. Explain the Work IQ connection, the
site scope in code, and the memo screen before changing azure.yaml. Ask
before deploying. I'll do the sign-in and answer every approval prompt myself.
```

</details>
