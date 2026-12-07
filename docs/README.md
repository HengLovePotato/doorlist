# Doorlist documentation

The docs are organised with the [Diátaxis](https://diataxis.fr/) framework: pick the
column that matches what you need right now.

| | Learning | Doing |
| --- | --- | --- |
| **Practical** | **Tutorial**: [Quick start](../README.md#quick-start), run the stack with demo data, then follow [the demo tour](#tutorial-a-ten-minute-tour) below | **How-to guides**: [Run without Docker](../README.md#local-development-without-docker) · [Run on a phone with Expo Go](../README.md#running-on-a-phone) · [Contribute a change](../CONTRIBUTING.md) · [Publish to GitHub](../PUSHING.md) · [Deploy](../README.md#deployment) |
| **Theoretical** | **Explanation**: [Architecture](ARCHITECTURE.md) · [Decisions (ADRs)](adr/README.md) · [Security model](../SECURITY.md) | **Reference**: [API](API.md) · [OpenAPI spec](openapi.yaml) · [Database](DATABASE.md) · [Configuration](../README.md#configuration) · [Changelog](../CHANGELOG.md) |

## Tutorial: a ten-minute tour

1. Start everything: `docker compose up --build`, then open <http://localhost:8080>.
2. Tap **Guest** under *Try a demo account* and sign in as Sam.
3. On **Discover**, open *Kids' Coding Club Open Day*, add a plus-one and RSVP. Your ticket
   code appears under the perforation.
4. Open **Tickets**: Sam is *2nd in line* for the full *Sunday Park Run & Kopi*.
5. Back on **Discover**, enter the invite code `DESAAGM7` to open the unlisted residents'
   AGM and RSVP to it.
6. Sign out (Profile), sign in as **Door staff** (Dev). In **Hosting**, open the *Jalan Mawar
   Street Party* and tap **Door check-in**. Type the code from Sam's street-party ticket
   (step 4's Tickets tab) or any code from the **Guest list**. Then try the same code again.
7. Sign in as **Host** (Maya), open *Sunday Park Run & Kopi*, tap **Edit details** and raise
   capacity to 14: the waitlist is promoted straight away.

## Diagrams

All diagrams are Mermaid sources in [diagrams/](diagrams/) with rendered SVGs next to them.

| Diagram | Source | Rendered |
| --- | --- | --- |
| Entity-relationship | [erd.mmd](diagrams/erd.mmd) | [erd.svg](diagrams/erd.svg) |
| Data flow, level 0 | [dfd-level0.mmd](diagrams/dfd-level0.mmd) | [dfd-level0.svg](diagrams/dfd-level0.svg) |
| Data flow, level 1 | [dfd-level1.mmd](diagrams/dfd-level1.mmd) | [dfd-level1.svg](diagrams/dfd-level1.svg) |
| C4 context | [c4-context.mmd](diagrams/c4-context.mmd) | [c4-context.svg](diagrams/c4-context.svg) |
| C4 container | [c4-container.mmd](diagrams/c4-container.mmd) | [c4-container.svg](diagrams/c4-container.svg) |
| C4 component (API) | [c4-component.mmd](diagrams/c4-component.mmd) | [c4-component.svg](diagrams/c4-component.svg) |
| Sequence: sign-in and refresh | [sequence-auth.mmd](diagrams/sequence-auth.mmd) | [sequence-auth.svg](diagrams/sequence-auth.svg) |
| Sequence: cancel and promote | [sequence-rsvp.mmd](diagrams/sequence-rsvp.mmd) | [sequence-rsvp.svg](diagrams/sequence-rsvp.svg) |
| Sequence: door check-in | [sequence-checkin.mmd](diagrams/sequence-checkin.mmd) | [sequence-checkin.svg](diagrams/sequence-checkin.svg) |
| RSVP state machine | [rsvp-state.mmd](diagrams/rsvp-state.mmd) | [rsvp-state.svg](diagrams/rsvp-state.svg) |
| Deployment | [deployment.mmd](diagrams/deployment.mmd) | [deployment.svg](diagrams/deployment.svg) |

To re-render after editing a source (Mermaid CLI installed outside the repo):

```bash
npm install -g @mermaid-js/mermaid-cli
cd docs/diagrams
for f in *.mmd; do mmdc -i "$f" -o "${f%.mmd}.svg" -b white -t neutral; done
```
