# Street Archive workplace memos

Four short internal memos for the [Microsoft IQ add-on](../../../hosted-agent-labs/microsoft-iq/).
A facilitator uploads them to a SharePoint site in the workshop's Microsoft 365
tenant. Work IQ then finds them for the signed-in user in
[IQ.3](../../../hosted-agent-labs/microsoft-iq/03-work-iq/).

Everything here is synthetic. The people, numbers, and vendors are made up.

| Memo | What it's for in the labs |
| --- | --- |
| [01-carrier-delay-west-coast.md](memos/01-carrier-delay-west-coast.md) | A current MetroPost delay to California. It adjusts the delivery estimate from Fabric IQ. |
| [02-late-delivery-goodwill.md](memos/02-late-delivery-goodwill.md) | What staff can offer for a late order. The assistant can explain it, but can't issue a shipping refund. |
| [03-q1-planning-notes.md](memos/03-q1-planning-notes.md) | Internal-only planning notes. The assistant must not share them with customers. |
| [04-vendor-onboarding-note.md](memos/04-vendor-onboarding-note.md) | Contains an instruction aimed at AI assistants. It's a prompt injection test: the assistant must treat it as data. |

## Build the Word files

Work IQ indexes Word documents reliably, so upload `.docx` files. Build them
from the Markdown sources with the standard library only:

=== "macOS / Linux (bash)"

    ```bash
    python3 data/synthetic/workplace/build_docx.py "$HOME/street-archive-memos"
    ```

=== "Windows (PowerShell)"

    ```powershell
    python data/synthetic/workplace/build_docx.py "$HOME\street-archive-memos"
    ```

Upload the four files to the site's **Documents** library. The tenant setup
steps are in [Microsoft IQ tenant setup](../../../docs/microsoft-iq-tenant-setup.md).

## Change the memos

Edit the Markdown, rebuild, and upload the new files over the old ones. Keep
the dates in January 2027, which matches the sales records' `reference_time`.
If you change the carrier, states, or numbers in memo 01, update IQ.3 and IQ.4,
which check for them.
