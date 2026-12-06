# Send as the amaran app: an advanced, experimental option

Status: proposed 2026-12-06. Not built until Chris approves it on the issue.

## The problem

Some Aputure lights obey only commands that come from the amaran app's own mesh address. The MC Pro and the MT Pro are the two known so far (#18). An amble-home box sends from an address of its own, so these lights show up in the import and then ignore the box completely: no response to commands, no answer to status requests.

Measured on the bench on 2026-12-06, with an MC Pro on factory firmware (Control 2.5, BLE 1.69) and the P60c beside it:

| The box sends from | P60c | MC Pro |
|---|---|---|
| its own address | obeys | ignores |
| another unused address | obeys | ignores |
| the amaran app's address | obeys | obeys, and answers status requests |

Two further results from the same bench:

- The app and the box took turns on the MC Pro (app, box, app, box) with nothing lost in either direction.
- Both lights accepted message numbers the box had already used. So these two lights do not enforce the mesh's message-counter rule against the box, which was the main reason for giving the box its own address. Two lights are not every light.

## What is proposed

One checkbox on the box's Edit page, in a new section at the bottom called **Advanced (experimental)**, off by default:

> **Send as the amaran app**
> Some Aputure lights (the MC Pro and MT Pro so far) only obey the amaran app. With this on, the box sends its commands from the app's address so those lights obey it too. It applies to every light on this box.
>
> This is experimental. It has worked in testing alongside the amaran app, but it has not been proven over months. If lights start ignoring the amaran app or this box, turn it off and tell us on GitHub. Do not turn it on for two boxes on the same lights.

Turning it on or off saves the setting and restarts the box, like Save does. Lights, names and Home Assistant entities do not change.

While it is on:

- The box's Home page says so in one line near the top: "Sending as the amaran app (experimental)".
- The box's status for scripts carries the same fact.
- The PIN, if set, protects the checkbox like every other change on the Edit page.

Erasing the box turns it off, like every other setting.

## What does not change

- Off is the default and the box behaves exactly as it does today. A box that never touches the checkbox never changes its address.
- The production box in the author's studio is not switched to it.
- The amaran app stays the source of truth for the mesh (standing rule 3). The box still never pairs, removes or reconfigures a light.
- No per-light choice and no automatic detection. One switch for the whole box.

## Risks, and what we know about each

1. **A light stops listening to the app or to the box**, because the two share one address and each light may remember only the highest message number it has seen from that address. Not seen on the bench with the MC Pro or the P60c, including when the box deliberately reused old numbers. Unknown for other models and for future firmware. Remedy: turn the option off; the box goes back to its own address, which no light has reason to refuse.
2. **Weaker encryption of light commands.** Two senders on one address can end up using the same one-time value. Someone within Bluetooth range who recorded both messages could read them. The content is light settings. Accepted for an opt-in experimental option, and stated in the developer notes.
3. **Two boxes on the same lights, both with the option on**, are two senders on one address in the same way. Not tested. The warning says not to.
4. **Pairing a new light or updating a light's firmware in the amaran app while the option is on.** Not tested yet; to be tried on the bench before release and the result written into the wiki.

## How it is built (for the reviewer)

- A stored flag beside the box's other settings. At boot, if the flag is set, the box's mesh address is the app's (`0x0001`) instead of the one derived from its seed.
- The box already knows how to change mesh identity safely: it records the old identity's counter and returns to it later (`identity.h`). Switching the option on and off uses that path and uses two identity records, however many times it is toggled.
- The transmit guard is unchanged: a release box still sends only to its own fixture list, and never to group or broadcast addresses.
- Listening is unchanged. Status replies are addressed to the app's address either way.
- The import payload still may not carry an address for the box.

## Evidence required before release

- Dev board on the product build (not the bench spike): option off, MC Pro ignored; option on, MC Pro obeys and reads back; option off again, P60c still obeys from the box's own address.
- The soak that began 2026-12-06: the dev board sending as the app to the two bench lights for several days, with the amaran app used on them in between; counters and any timeouts recorded on the issue.
- One light paired and, if one is on offer, one firmware update done in the amaran app while the option is on.
- Routine review plus cross-model review (it changes the mesh identity path).

## Documentation that changes with it

- `docs/decisions.md`: a new entry that amends "every box is its own mesh node at a seeded address" (2026-10-27) and the scope decision (2026-12-01): own address by default, the app's address as an opt-in experiment, and why.
- Fixture matrix: a new status, "Works with the experimental option", for the MC Pro (bench) and the MT Pro (a user's report).
- Wiki: Lights (what these lights need, and that the Ace 25c does the same job without it), Importing (the Advanced section), Troubleshooting ("a light is listed but never answers").

## Rejected

- **Per-light:** the same risks for fewer lights, at the cost of a much larger change inside the encryption path.
- **Automatic:** switching address without the owner choosing it would break the promise that the app keeps working exactly as before.
- **A build setting (PR #19):** cannot reach the ready-made images most people install.
