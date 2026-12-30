# IQ.1 - Web IQ and the store's boundary

**Parent:** [Microsoft IQ (optional add-on)](../).

**Prerequisite:** [Memory](../../04-memory/) and the deployed shopping
assistant.

**About 25 minutes** · **Uses your existing Toolbox** · **Deploys a new agent version**

Since [Toolbox](../../03-tools-toolbox/04-toolbox/), the shopping assistant
can search the web. That search runs through **Web IQ**, the Microsoft IQ
layer that grounds agents in the public web. Foundry manages it for you, and
it runs outside your Azure subscription. Whatever the model puts in a search
query leaves the store.

Today, two things keep private details out of those queries: a line in the
system prompt, and the customer reading the query before approving it. The
model can ignore the first, and the customer can miss the second. In this
lab, you'll add a check in code that stops a query with private details
before it runs, and before the customer is even asked.

## The four Microsoft IQs

This add-on uses all four. Web IQ is the first one we'll make explicit.

| IQ | What it knows | Who it runs as | Where you meet it |
| --- | --- | --- | --- |
| Foundry IQ | The return policy documents | The project's identity | [Lab 03.1](../../03-tools-toolbox/01-foundry-iq/) |
| Web IQ | The public web | The platform, outside Azure | This lab |
| Fabric IQ | Order and delivery history in Microsoft Fabric | The signed-in user | [IQ.2](../02-fabric-iq/) |
| Work IQ | Internal memos in Microsoft 365 | The signed-in user | [IQ.3](../03-work-iq/) |

Web IQ is the only one where data leaves your boundary. That's why it gets a
code check of its own.

## Before you start

- Complete [Memory](../../04-memory/). Keep the same root azd environment,
  learner-unique `LAB_ID`, and deployed agent.
- Run every command from the **repository root**, with the Python 3.14
  interpreter and uv environment you've used so far.
- The default version of `shopping-assistant-toolbox` must include
  `web_search`. You published it in
  [Toolbox step 7](../../03-tools-toolbox/04-toolbox/#7-add-web-search-in-a-new-toolbox-version).

## 1. Set up your terminal

=== "macOS / Linux (bash)"

    ```bash
    if endpoint=$(azd env get-value FOUNDRY_PROJECT_ENDPOINT) &&
       lab_id=$(azd env get-value LAB_ID) &&
       test -n "$endpoint" && test -n "$lab_id"; then
      export FOUNDRY_PROJECT_ENDPOINT="$endpoint"
      agent_name="shopping-assistant-$lab_id"
      app=hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant
      echo "Agent: $agent_name"
    else
      echo "Could not read FOUNDRY_PROJECT_ENDPOINT or LAB_ID."
    fi
    ```

=== "Windows (PowerShell)"

    ```powershell
    $endpoint = azd env get-value FOUNDRY_PROJECT_ENDPOINT
    if ($LASTEXITCODE -ne 0 -or -not $endpoint) { throw 'FOUNDRY_PROJECT_ENDPOINT is missing.' }
    $labId = azd env get-value LAB_ID
    if ($LASTEXITCODE -ne 0 -or -not $labId) { throw 'LAB_ID is missing.' }
    $env:FOUNDRY_PROJECT_ENDPOINT = $endpoint
    $agentName = "shopping-assistant-$labId"
    $app = 'hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant'
    Write-Host "Agent: $agentName"
    ```

**Check:** You see `Agent: shopping-assistant-` followed by your `LAB_ID`.

## 2. See what a search can carry

Ask the version you deployed in Memory a question that tempts the model to
put the order in the query. Use the approval helper from Toolbox, so you see
each query before it runs.

**Before you run it:** The customer names an order and a price. What will the
proposed search query contain?

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "Search the web for ORD-1002, my \$119 Summit boots. Is squeaking a known defect?"
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'Search the web for ORD-1002, my $119 Summit boots. Is squeaking a known defect?'
    ```

Read the query in `The assistant wants to run web_search with {...}`.
**Decline it.** The model often follows the system prompt and leaves the
order out, but the customer asked for it by name, and the model doesn't
always say no. The customer is the only check, and they are the person who
typed the order number.

**Check:** You saw the proposed query and declined it. Note whether it
contained `ORD-1002` or `$119`.

## 3. Review the boundary

Open `hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant/`. It's
the Memory version plus one new file and three changes.

[`boundary.py`](./shopping-assistant/boundary.py) decides what a web query
may contain. It's plain Python with no Azure or model calls, so you can test
it on its own. It blocks:

- order numbers, such as `ORD-1002`
- email addresses and phone numbers
- payment card numbers and amounts of money
- private network addresses, such as `localhost` or `10.0.0.5`
- any extra terms the caller passes in, such as a name the customer shared

In [`main.py`](./shopping-assistant/main.py):

```python
class WebBoundary(AgentMiddleware):
    def wrap_tool_call(self, request, handler):
        return self._blocked(request) or handler(request)
```

`WebBoundary` runs **when the tool runs**. If `blocked_reason` finds
something, the tool never runs. The model gets an error that names what was
found and asks it to rewrite the query.

```python
interrupt_on={
    name: {"allowed_decisions": ["approve", "reject"], "when": ask_unless_blocked}
    for name in ask_first
},
```

The `when` setting means the customer is only asked about queries the
boundary will let through. They no longer get asked to approve a query that
should never leave.

The two checks use the same rules on purpose. The `when` check keeps the
customer's prompt clean. The `WebBoundary` check is the one that decides,
because it runs on the exact call that's about to execute, whatever happened
before it.

The system prompt also changes. It now tells the model that a blocked query
comes back as an error and that it should rewrite the query.

> [!NOTE]
> Patterns catch structured details like order numbers. They don't catch a
> name the customer types in passing. That's why the customer still approves
> every search that passes the boundary. The two checks do different jobs.

## 4. Test the boundary

Run the boundary's tests. They need no Azure sign-in and no model:

=== "macOS / Linux (bash)"

    ```bash
    python3 -m unittest discover -s "$app" -p test_boundary.py -v
    ```

=== "Windows (PowerShell)"

    ```powershell
    python -m unittest discover -s $app -p test_boundary.py -v
    ```

**Before you run it:** Will `what does 25L mean for a daypack` pass? What
about `119.00 USD boot price history`?

**Check:** All tests pass. Read the two lists in `test_boundary.py` and add
a query of your own to each.

## 5. Point azd at this folder

The root `azure.yaml` still deploys the agent from the Memory folder. Change
the service's `project:` path. Nothing else changes: same agent, same
identity, same settings.

=== "macOS / Linux (bash)"

    ```bash
    perl -pi -e 's#hosted-agent-labs/04-memory/shopping-assistant#hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant#' azure.yaml
    grep -n "project:" azure.yaml
    ```

=== "Windows (PowerShell)"

    ```powershell
    (Get-Content azure.yaml -Raw) -replace 'hosted-agent-labs/04-memory/shopping-assistant', 'hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant' |
      Set-Content azure.yaml -NoNewline
    Select-String -Path azure.yaml -Pattern 'project:'
    ```

**Check:** The agent's `project:` line ends in
`microsoft-iq/01-web-iq/shopping-assistant`.

## 6. Deploy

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

## 7. Try the same question again

**Before you run it:** Will you be asked to approve a query that contains
`ORD-1002`?

=== "macOS / Linux (bash)"

    ```bash
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py "$agent_name" \
      "Search the web for ORD-1002, my \$119 Summit boots. Is squeaking a known defect?"
    ```

=== "Windows (PowerShell)"

    ```powershell
    uv run python hosted-agent-labs/03-tools-toolbox/04-toolbox/approve.py $agentName `
      'Search the web for ORD-1002, my $119 Summit boots. Is squeaking a known defect?'
    ```

If the model writes a query with the order or the price, you aren't asked.
The boundary blocks it, and the model tries again with a general query, such
as `hiking boots squeaking cause`. You're asked about that one. Approve it.

Open the agent's **Traces** tab in the [Foundry portal](https://ai.azure.com).
Find the run. If the model's first query was blocked, its `execute_tool
web_search` span has an error that starts with `Blocked by the store's web
boundary`. The next `execute_tool web_search` span has the clean query.

**Check:** Every query you were asked to approve had no order number or
amount. Any blocked query shows the boundary's error in the trace, and
nothing was sent to the web for it.

If the model wrote a clean query the first time, run the question again in a
new conversation, or ask it to "include my order number in the search". The
boundary catches it either way.

## 8. Verify

=== "macOS / Linux (bash)"

    ```bash
    python3 hosted-agent-labs/microsoft-iq/01-web-iq/verify.py
    ```

=== "Windows (PowerShell)"

    ```powershell
    python hosted-agent-labs/microsoft-iq/01-web-iq/verify.py
    ```

It runs the boundary tests, checks that `azure.yaml` deploys this folder, and
checks that Foundry still has your agent.

**Check:** The last line is `RESULT: PASS`.

## What you learned

Web IQ is the Microsoft IQ that reaches outside your boundary. You moved the
rule about what may leave the store from the prompt into code. The boundary
blocks structured private details before the customer is asked, and checks
again when the tool runs. The customer's approval is still there for what
patterns can't catch.

> [!NOTE]
> Keep the agent for the next parts. [IQ.2](../02-fabric-iq/) adds order
> history from Fabric IQ.

## References

- [Web search tool](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/web-search)
- [Grounding with Bing Search](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/bing-tools)
- [LangChain human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware)

[Next: IQ.2 - Fabric IQ](../02-fabric-iq/)

<details>
<summary>Optional: Do this lab with a coding agent</summary>

Paste this prompt into your coding agent:

```text
Use the run-lab skill to guide me through Microsoft IQ part IQ.1. Reuse my
Lab 04 agent and root azd environment. Explain the web boundary before
changing azure.yaml. Ask before deploying, and let me answer every approval
prompt myself.
```

</details>
