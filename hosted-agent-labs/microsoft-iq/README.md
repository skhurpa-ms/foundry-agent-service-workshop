# Microsoft IQ (optional add-on)

**Prerequisite:** [Lab 04 - Memory](../04-memory/). Labs 05 to 07 aren't
needed.

**About 2.5 hours** · **Four parts** · **Needs a Microsoft 365 tenant and Fabric capacity** · **Deploys new agent versions**

Your shopping assistant already uses one IQ. In
[Lab 03.1](../03-tools-toolbox/01-foundry-iq/), you gave it the store's
return policies through Foundry IQ. Microsoft IQ is the name for four such
layers, each bringing a different kind of knowledge to an agent:

| IQ | What it knows | Acts as | Part |
| --- | --- | --- | --- |
| **Foundry IQ** | Documents you index, like the refund policies | The agent | Built in Lab 03.1 |
| **Web IQ** | The public web | The agent | [IQ.1](01-web-iq/) |
| **Fabric IQ** | Business data in Microsoft Fabric, like order history | The signed-in user | [IQ.2](02-fabric-iq/) |
| **Work IQ** | Microsoft 365 work content, like staff memos | The signed-in user | [IQ.3](03-work-iq/) |

In this add-on, you'll connect the last three to the same shopping assistant,
then combine all four in one answer.

Each part also asks a security question. Web search sends text out of the
store. Fabric IQ can read every order. Work IQ reads what the user can read
in Microsoft 365, including text written to trick AI assistants. You'll add a
control in code for each one, and see where instructions alone aren't enough.

## What you'll do

1. **[IQ.1 - Web IQ](01-web-iq/):** Put a boundary in code that stops private
   details from reaching a web search, even after the customer approves it.
1. **[IQ.2 - Fabric IQ](02-fabric-iq/):** Create a Fabric data agent over the
   store's order history, connect it as the signed-in user, and keep one
   customer's details out of its questions.
1. **[IQ.3 - Work IQ](03-work-iq/):** Give the assistant a read-only search
   over one SharePoint site of staff memos, and screen what comes back.
1. **[IQ.4 - Capstone](04-capstone/):** Combine the order system and three
   IQs into one late-order answer, with a source list written by code and
   test cases you run as yourself.

Do the parts in order. Each one deploys a new version of the agent you built
in Lab 01, from its own folder.

## Before you start

- Complete [Lab 04](../04-memory/). Keep your deployed assistant, its root
  azd environment, and your `LAB_ID`. You also need the Toolbox with web
  search from [Lab 03.4](../03-tools-toolbox/04-toolbox/).
- Your facilitator has set up three things. If you're on your own, follow
  [Microsoft IQ tenant setup](../../docs/microsoft-iq-tenant-setup.md) to do
  them yourself:
    - A Microsoft 365 tenant with a work account for you, in the same
      Microsoft Entra tenant as the Foundry project.
    - A Fabric capacity and workspace, created by setup with the add-on
      turned on.
    - A SharePoint site with the Street Archive memos, and a Work IQ connection
      in the Foundry project.
- Your account has a Microsoft Fabric licence (the free one works), and the
  licence your facilitator chose for Work IQ.
- Sign in to the Azure CLI with that work account. Fabric IQ and Work IQ act
  as whoever is signed in.

> [!WARNING]
> A Fabric capacity bills every hour it runs, even when no one uses it. Your
> facilitator pauses it between sessions. If the Fabric portal says the
> capacity is paused, ask them to resume it.

## Skip ahead with the catch-up script

Each part of this add-on starts where [Memory](../04-memory/) ends. If you ran
the setup but not Labs 01 to 04, or you're testing the add-on, the catch-up
script can bring your environment to that point for you. It runs the same
commands and lab scripts the labs use.

Run it from the repository root. It only reads your environment and prints a
plan, one line per step, marked `done` or `to do`:

=== "macOS / Linux (bash)"

    ```bash
    python3 hosted-agent-labs/microsoft-iq/catch_up.py
    ```

=== "Windows (PowerShell)"

    ```powershell
    python hosted-agent-labs/microsoft-iq/catch_up.py
    ```

When the plan looks right, run the to-do steps. The script asks before each
step that creates a resource, assigns a role, or deploys:

=== "macOS / Linux (bash)"

    ```bash
    python3 hosted-agent-labs/microsoft-iq/catch_up.py --apply --verify
    ```

=== "Windows (PowerShell)"

    ```powershell
    python hosted-agent-labs/microsoft-iq/catch_up.py --apply --verify
    ```

What it does, in order. Steps that are already done are skipped, so you can
run it again after fixing a problem:

1. Runs `azd ai agent init` from Lab 01.2 to create the root `azure.yaml`, the
   root azd environment, and your `LAB_ID`. If you already have them, it keeps
   them.
2. Copies the non-secret settings the Memory agent needs from the setup
   environment to the root environment.
3. Points your agent service in `azure.yaml` at the Memory folder, with the
   memory store and Toolbox settings, as Labs 02 to 04 do.
4. Adds web search to the shared Toolbox with Lab 03.4's `add_web_search.py`
   and publishes that version, if the default version doesn't have it yet.
   Everyone in the same setup shares this Toolbox.
5. Deploys your agent if it doesn't exist yet, so it has an identity.
6. Gives the agent identity **Foundry User** on the project (Lab 04) and
   **Monitoring Metrics Publisher** on Application Insights (Lab 02.1), then
   waits two minutes for the roles to apply.
7. Deploys the Memory version of your agent.

It never prints setting values, only whether each one is set. It doesn't read
or copy the inventory API key: the Memory agent reaches its tools through the
Toolbox, so it doesn't need the direct tool access from Labs 03.1 to 03.3. Add
`--parity` if you also want those grants. Add `--yes` to skip the questions,
for example in a test run.

**Cost:** The script creates no new billable service. It deploys one hosted
agent, which runs on the same Foundry project as the labs, and it adds one
Toolbox version. You pay for the agent while it runs, and for model and web
search calls when you use it, as in Lab 04.

You still need the role permissions the labs ask for: Owner, Role Based Access
Control Administrator, or an equivalent on the project and Application
Insights, to assign roles.

**Check:** The last line is `RESULT: PASS`, and the output from
`hosted-agent-labs/04-memory/verify.py` above it also ends with
`RESULT: PASS`.

## Two kinds of identity

Foundry IQ and Web IQ run as the agent. Anyone who can talk to the agent gets
the same answers.

Fabric IQ and Work IQ run as the person talking to the agent. The agent can
only see what that person can see, and the first time each person uses one,
they sign in and consent. That's safer for private data, and it changes how
you build and test:

- The agent can't load these tools when it starts, because there's no person
  yet. It loads them inside each request.
- An evaluation that runs without a person gets a sign-in link instead of an
  answer. IQ.4 shows how to test them as yourself.

## Learn more

- [What is Foundry IQ?](https://learn.microsoft.com/azure/foundry/agents/concepts/what-is-foundry-iq)
- [Connect agents to Microsoft Fabric with Fabric IQ](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/fabric-iq)
- [Connect agents to Work IQ](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/work-iq)
- [How toolbox authentication works](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/tool-authentication)

[Next: IQ.1 - Web IQ](01-web-iq/)
