# Updating, rolling back, uninstalling

**Two programs update themselves; the panel supervises one of them.** Qdrant and the two models
are not among them: they are ordinary downloads, and you replace them yourself. The section at
the bottom says how.

The panel replaces its own `.app` from its own channel. The engine replaces its own installed copy — on a Mac that is the
whole `letapis.app` directory, not a single file — downloading, checking and installing it
exactly as it does on a Linux server where no panel exists. The panel's part is to ask
it to, and then to restart it, which is the one thing a running program cannot do for itself.

The panel therefore knows **one** address, its own, and **it is inside the program**. A released
panel carries the address it updates from; there is no file to edit, nothing to point elsewhere,
and nothing on your disk that decides where your panel looks. Moving the channel is done by
publishing a new build, which is the only way that reaches everybody.

That is deliberate, and the reason is worth one sentence: an address kept in a config file is
written once and never rewritten, so it would outlive every later decision: a panel installed
today would still be asking yesterday's address years from now, and nobody could change it.

**The engine does not carry an address either.** It asks the licence service where its channel
is and what that channel holds, so there is nothing on your disk, and nothing in its environment,
that points it anywhere. Neither program can be aimed at a different channel by editing something
on this machine. That is the whole design, not a limitation of it.

> **Building the panel yourself?** A build made from source carries no address, and says so
> instead of guessing: the Update button reports *Panel update channel is not configured*. Give
> it one by writing `~/.config/letapis-app/update.yaml` — the panel reads that file only when it
> was built without a channel of its own:
>
> ```yaml
> panel_manifest_url: https://github.com/letapis-ai/letapis-panel/releases/latest/download/latest.json
> ```
>
> The whole manifest URL goes in, not a base to build one from — different hosts spell that
> address differently.

## Updating

What changed in the version you are moving to is in
[release-notes.md](release-notes.md). Read it before updating, in case it asks
something of you.

One button, **Update**, in the panel's toolbar. It asks both — the engine's channel through the
engine, its own directly — and installs what is stale: the engine first, then the panel.

While it runs, the service controls are locked and the panel says why. One owner at a time: a
Start pressed underneath the update would be a second hand on the same service.

**The panel** replaces itself and relaunches. Nothing to do.

**The engine** is replaced in two steps, and you are told between them:

1. The engine downloads the new build, verifies it, and installs it **beside** the one that is
   running — **while it keeps serving.** It keeps two slots and always writes into the free one,
   then points its entry link at the new slot. The running process is untouched: it goes on
   serving from the slot it started in until it stops. Nothing is interrupted in this step, and
   it is the long one (tens of megabytes; minutes on a slow link, with no progress bar — the
   engine does not report one).
2. The panel says *Engine updated — restarting it now*, restarts the engine's card, and waits
   for the new build to answer. This is the only moment the engine is down.

Between the two you may briefly see the engine row read `26.811.1 (installed 26.811.2)` — the running
version and the one on disk, differing. That is not a fault; it is the state the two steps
create, said out loud.

**The check is honest about what it could not do.** Under the engine row you will see *update:
not checked* until something asks, and *update: could not check* if the channel was unreachable.
"Up to date" is only ever printed for an answer actually received.

**The proxy is a third program, and neither button updates it.** The panel updates the engine and
itself; the MCP proxy you installed by hand — or through the plugin — is replaced the way you
installed it: `git pull` in the clone, or a plugin update. It matters when a release changes the
handshake rather than a tool: the engine's account of itself arrives that way, and an older proxy
passes on everything except that.

**Coming from an earlier version of the proxy: you have nothing to do.** Your client starts it
the same way, and the same settings mean the same things. Running one proxy for all sessions is
new and optional — see [ONBOARDING.md](../ONBOARDING.md), step 9. If you do run it that way,
`git pull` in the clone and then restart the bridge: it keeps running the old code until you do.

## When an engine update fails

**Whatever went wrong, you are reading the engine's own words.** The panel does not translate
them: it is the engine that knows whether the channel was unreachable, the licence expired or a
checksum failed, and a second account of the same event would only be a worse one.

Failures separate into the two steps above:

| What you read | What actually happened |
|---|---|
| `letapis update: manifest fetch failed: …` | the engine could not reach its channel. Nothing was downloaded, nothing changed |
| `letapis update: sha256 mismatch …` | what arrived was not what the channel promised. Refused before anything was replaced |
| a block beginning `letapis cannot start:` | the engine refused for licence or configuration reasons. Nothing was replaced |
| `could not run the engine at …` | the engine could not be started to do the work at all — a different thing from an update that failed. Nothing was attempted |
| `the engine on disk is X — NOT restarted: … holds :3131` | the files are updated, but the port is held by something that is not ours, so nothing was signalled. Start the row when you want it |
| `core updated to X` | done, and the new engine is serving |

**If the new build will not come up, it is rolled back for you.** There is no rollback button,
and that is not an omission: the panel stops what it started, asks the engine to restore the
previous version (`letapis update --rollback`), starts it again, and confirms *it* answers
before saying anything:

| What you read | What actually happened |
|---|---|
| `the new engine did not come up — rolled back to X, which is serving again` | you are back where you started |
| `the new engine did not come up AND the restored X did not come back` | both failed. Start the row by hand and read its log |
| `the new engine did not come up, AND the rollback to X was refused: …` | the engine would not restore it; its reason is quoted |

**Going back deliberately** — as opposed to recovering from a failed update — is an operation of
the engine itself:

```bash
letapis update --list-versions        # what is in the two slots
letapis update --rollback             # go back to the other slot
letapis update --rollback 26.811.1      # the same, refusing unless that is what is there
```

**There is one step back, not a history.** The engine keeps two slots, so going back means
pointing the entry link at the other one. The version after `--rollback` is not a choice from a
list — it is what you *expect* to find in the other slot, and the engine refuses rather than
switch to something else. Restart the row from the panel afterwards; the engine never restarts
itself.

**Clear `reading.url` before going back to a version earlier than 26.1224.1.** Those engines, with an
extractor connected, can delete the repositories cloned through the engine, `~/.letapis/workspace`.

**Installing an engine for the first time is not something the button does.** It updates an
engine that is already there — there has to be one to ask. First installation is
[ONBOARDING.md § 6](../ONBOARDING.md#6-the-engine).

## Updating the panel by hand

You do not have to use the button. The panel is an ordinary macOS app: download a newer `.dmg`
from [Releases](https://github.com/letapis-ai/letapis-panel/releases), quit the panel from its menu-bar menu, and replace the app in
`/Applications`.

Your configuration is untouched by this — it lives in `~/.config/letapis-app/`, not inside the
app.

## Uninstalling

Nothing is installed outside your home directory and `/Applications`, and nothing runs as a
system service. Removing it is removing files, in this order:

```bash
# 1. Stop every row from the panel window, then quit the panel from its menu-bar menu.

# 2. The app.
rm -rf /Applications/letapis-app-rs.app

# 3. The panel's configuration — service cards, launch scripts, update channels.
rm -rf ~/.config/letapis-app

# 4. The engine and its configuration.
rm -rf ~/.local/letapis-core ~/.config/letapis

# 5. Qdrant, and the models, if you want the disk back.
rm -rf ~/.local/letapis-qdrant
rm -f ~/models/harrier-oss-v1-0.6b-Q8_0.gguf ~/models/Qwen3-Reranker-0.6B.Q8_0.gguf
```

**The index is separate, and outlives all of the above.** It is a folder:

```bash
rm -rf ~/.letapis/qdrant                       # the index itself — NOT recoverable
```

Remove it only when you mean to lose everything the engine indexed. Re-indexing a large corpus is
measured in hours.

Running Qdrant in a container instead? Then the index is in a runtime volume rather than that
folder, and it goes with `docker volume rm letapis_qdrant_storage` (`podman` takes the same
arguments). A volume belongs to the runtime that made it: switching runtimes leaves the old index
where it was and starts the new one empty.

**Reinstalling** is this page's opposite read backwards, with one shortcut: if you kept
`~/.config/letapis-app/` and `~/.letapis/qdrant/`, a fresh panel picks up your existing cards and
your existing index, and the stack comes up where it left off. If you are moving to a new
machine, the new one has to be logged in on its own — see [licence.md](licence.md). Do not carry
the engine's data directory across: both machines would work until the licence string is renewed,
and then one of them stops, unpredictably.

## Qdrant and the models

Neither updates itself, and nothing here updates them for you. Both are files you downloaded; you
replace one by downloading a newer file over it.

**Qdrant.** Stop its row in the panel, move the old binary aside, put the new one in as a new
file, press Start. The index is not in there — it lives in `~/.letapis/qdrant/`, separately, and
survives the swap. So does the configuration beside the binary, which is yours once the panel has
written it.

```bash
curl -L -o /tmp/qdrant.tar.gz \
  https://github.com/qdrant/qdrant/releases/latest/download/qdrant-aarch64-apple-darwin.tar.gz
mkdir -p /tmp/qdrant-new && tar -xzf /tmp/qdrant.tar.gz -C /tmp/qdrant-new
mv ~/.local/letapis-qdrant/bin/qdrant ~/.local/letapis-qdrant/bin/qdrant.old
mv /tmp/qdrant-new/qdrant ~/.local/letapis-qdrant/bin/qdrant
```

**Do not skip minor versions.** Qdrant's own upgrade guide
(<https://qdrant.tech/documentation/upgrades/>) says to upgrade to the latest patch of each
intermediate minor version first, and that a single node cannot skip versions either, so that
every data migration is applied. From 1.17 to 1.20 that is the latest 1.18 patch, then the latest
1.19 patch, then 1.20. Which patch is the latest of each minor is on the
[releases page](https://github.com/qdrant/qdrant/releases). The `latest` address above jumps
straight to the newest; for an intermediate step put that version in the address instead:
`https://github.com/qdrant/qdrant/releases/download/v<version>/qdrant-aarch64-apple-darwin.tar.gz`.
Copy `~/.letapis/qdrant/` somewhere else before the first step; the copy is what a failed
migration is undone from.

**Do not unpack over the old binary.** A binary written on top of an existing file can be killed
the moment it starts on macOS, with exit code 137 and nothing else to explain it. A new file at
the same path does not have that problem, and `qdrant.old` is what you put back if the new one
does not start.

Running it in a container instead? Then it is `docker pull qdrant/qdrant` and a restart of the
row, and the volume holding the index is untouched by that too.

**Which Qdrant you have is something the engine can tell you.** At start it asks the store for its
version and writes it to its log with the transport and the port it uses. `/api/v1/health` carries
the same in the `storage` row of `dependencies`:

```bash
curl -s 127.0.0.1:3131/api/v1/health
# … "dependencies": { "storage": { "state": "ok", "note": null, "qdrant_version": "1.20.2",
#     "qdrant_commit": "…", "transport": "grpc", "port": 6334 }, … }
```

A Qdrant older than `1.20.0` draws a warning in the log and a sentence in `note`; the engine keeps
running. `unknown` instead of a version means the store did not answer within a couple of seconds
of the start: the engine does not guess, and does not hold the start for it. The version it
treats as the floor is `qdrant.recommended_version` in the engine's configuration.

**The models.** Download the newer weights under the names the cards expect, and restart the two
rows. Changing an embedder for one that produces vectors of a different width is a different
operation and costs a re-index — [models.md](models.md) says why.
