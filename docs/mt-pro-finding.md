# Finding: the MT Pro (pixel class, newer firmware) only accepts vendor commands from the provisioner 0x0001

## What happens
An MT Pro, after a fixture firmware update, answers the box's status requests but
ignores every Telink vendor-model command (`0x26`): on/off, brightness, CCT, HSI,
identify. The other fixtures on the same mesh (MC, B7c) obey normally.
`mesh_commands_refused` and `mesh_send_failures` stay 0, and status read-back
works, so keys, address, IV index and replay state are all correct.

## Root cause (hardware evidence)
The MT Pro only acts on vendor commands whose **network source is the provisioner
`0x0001`** (the amaran app / the mesh owner). Proven on the bench with a fixture
responding:

- Box at its own high-address identity, and at a low test address: MT Pro ignores
  every command (byte-identical payloads the other fixtures obey).
- Box re-provisioned as `0x0001` with a sequence number ahead of the app's: on/off,
  brightness, HSI colour and CCT all drive the fixture, confirmed by eye.

So this is not a new opcode, element or payload. The command bytes are unchanged;
the newer MT Pro firmware refuses them unless they come from the mesh owner. This
looks like a fixture-side authorisation change in the pixel-class firmware, not a
protocol difference amble-home can encode per model, and it breaks the "the
protocol does not change per model, only the capability flags" assumption in
`docs/fixtures.md` for at least the pixel class.

## Why this is a scope decision, not a patch
The design keeps the box on its own high-address identity (decisions.md
2026-10-27; Spike 2) precisely so it never shares `0x0001`'s sequence space with
the app: two senders on one source make a fixture drop whichever message is behind
its per-source high-water mark. Driving the MT Pro means transmitting as `0x0001`,
which the project deliberately avoids.

## What this branch adds: sole-controller mode
For a mesh driven only through Home Assistant (the amaran app never used), the
simplest robust answer is for the box to **adopt the provisioner address `0x0001`
as its own mesh identity**. Then every fixture obeys it, the MT Pro included, with
no per-fixture special path:

```yaml
amble:
  release: true
  sole_controller: true          # the box becomes mesh node 0x0001
  # provisioner_seq_floor: 0x10000  # optional; default starts well ahead of the app
```

`sole_controller` overrides the derived high-address identity with `0x0001` and,
on first boot under that identity, raises the sequence number to
`provisioner_seq_floor` (default `0x010000`) so it starts ahead of the value the
fixtures remember from the app and they accept the box at once. The identity
history keeps the sequence monotonic across reboots as before; the persisted
fixture blob is unchanged (no NVS migration). Host tests pass.

**The trade-off, stated plainly:** the box and the amaran app must not drive this
mesh at the same time. If the app is used while the box is live, one of them loses
commands until its counter passes the other's; it self-heals. Transparent for
HA-only use, so the option is off by default.

## Alternative for concurrent-app use (not built)
Keep the box on its own identity, and for pixel-class fixtures only, craft the
network PDU with `src = 0x0001` and a sequence tracked from the box's existing
snoop of the app's `0x0001` traffic — the inverse of the status snoop, which
decrypts. This keeps concurrent app use workable, at real complexity in the
mesh/key path, and would need the cross-model review and hardware evidence the
working agreement requires before it ships.
