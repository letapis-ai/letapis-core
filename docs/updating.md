# Updating, rolling back, uninstalling

The panel updates itself and the engine. Qdrant and the two models you replace yourself
([Qdrant and the models](#qdrant-and-the-models)).

The panel replaces its `.app` from its own channel. The engine downloads, checks and installs its own
copy (on a Mac, the whole `letapis.app` directory); the panel stops it, asks it to update and starts it
again.

A released panel has its update address built in, and the engine gets its channel from the licence
service. No file or environment variable on your machine changes either one.

> **A panel you built from source** has no address. Its **Update** button reports *Panel update channel
> is not configured*. Write `~/.config/letapis-app/update.yaml`:
>
> ```yaml
> panel_manifest_url: https://github.com/letapis-ai/letapis-panel/releases/latest/download/latest.json
> ```
>
> Give the whole manifest URL. A released panel does not read this file.



## Updating

What changed in the version you are moving to is in
[release-notes.md](release-notes.md). Read it before updating, in case it asks
something of you.

Press **Update** in the panel's toolbar. It checks both channels and installs what is newer: the engine
first, then the panel. While it runs, the service controls are locked and the panel says why.

**The engine.** The panel stops the engine, the engine downloads and verifies the new build and installs
it in its second slot, and the panel starts it and waits for it to answer. The engine is down for the
whole run, mostly the download (tens of megabytes, without a progress bar). On success the panel says
*Engine is serving X*. If the engine was not running, the files are updated and nothing is started.

**The panel** replaces itself and relaunches.

Under the engine row you see *update: not checked* until something asks, and *update: …* with the reason
if the channel could not be reached. *up to date* appears only after an answer.

**The MCP proxy is not updated by the button.** Update it the way you installed it: `git pull` in the
clone, or a plugin update. Do it after each engine update, because a new release can change how the two
connect.

Coming from an earlier version of the proxy, you change nothing in your client. Running one proxy for all
sessions is optional ([ONBOARDING.md](../ONBOARDING.md), step 9). If you run it that way, restart it after
`git pull`.



## When an engine update fails

The panel shows the engine's own error message. If the engine was stopped for the update and nothing was
replaced, the panel starts it again and adds *the engine was put back and :3131 is serving X*.

| What you read | What happened |
|---|---|
| `the update service could not be reached: …` or `download failed: …` | nothing was installed |
| `sha256 mismatch: …` | the downloaded file is not the one the channel described. Nothing was installed |
| a block beginning `letapis cannot start:` | the engine refused because of its licence or configuration. Nothing was installed |
| `could not run the engine at …` | the engine program did not start. Nothing on disk was touched |
| `the engine port has N listeners (…) — ambiguous` | the panel cannot tell which process on :3131 is the engine. Nothing was downloaded |

**If the new build does not come up, the panel rolls it back**: it stops it, runs
`letapis update --rollback`, starts the previous version and checks that it answers.

| What you read | What happened |
|---|---|
| `… — rolled back, and :3131 is serving X again` | you are on the previous version |
| `… AND the restored X did not come back on :3131` | both failed. Start the row and read its log |
| `… AND the rollback to X was refused: …` | the engine did not restore the previous version; the reason follows. Start the row and read its log |



**Going back deliberately** — as opposed to recovering from a failed update — is an operation of
the engine itself:

```bash
letapis update --list-versions        # what is in the two slots
letapis update --rollback             # go back to the other slot
letapis update --rollback 26.811.1      # the same, refusing unless that is what is there
```

The engine keeps two slots, so you can go back one version. `--rollback X` refuses if the other slot
does not hold X. Restart the row afterwards: the engine does not restart itself.



**Clear `reading.url` before going back to a version earlier than 26.1224.1.** Those engines, with an
extractor connected, can delete the repositories cloned through the engine, `~/.letapis/workspace`.

The **Update** button updates an installed engine. To install the first one, see
[ONBOARDING.md § 6](../ONBOARDING.md#6-the-engine).



## Updating the panel by hand

Download a newer `.dmg` from [Releases](https://github.com/letapis-ai/letapis-panel/releases), quit the
panel from its menu-bar menu, and replace the app in `/Applications`. Your configuration in
`~/.config/letapis-app/` stays.



## Uninstalling

Everything is in your home directory and `/Applications`, and nothing runs as a system service. Remove it in this order:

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

The index is a separate folder, and the commands above keep it:

```bash
rm -rf ~/.letapis/qdrant                       # the index itself — NOT recoverable
```

Remove it only when you mean to lose everything the engine indexed. Re-indexing a large corpus is
measured in hours.

**Reinstalling:** if you kept
`~/.config/letapis-app/` and `~/.letapis/qdrant/`, a fresh panel uses your cards and your index.
A new machine must be logged in on its own ([licence.md](licence.md)). Do not copy the engine's data
directory to it: one of the two machines stops at the next licence renewal.

## Qdrant and the models

Nothing updates these for you.

**Qdrant.** Stop its row in the panel, move the old binary aside, put the new one in as a new file and
press Start. The index (`~/.letapis/qdrant/`) and Qdrant's configuration stay.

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

**Update to 1.21.** The engine keeps the field indexes of your collection on disk, which frees
memory (from 3.8 GB to 2 GB on a collection of a million points); 1.21 reads them from disk quickly. On the way from an older version go through 1.20.4: install it,
press Start, check that `/api/v1/health` names it, then do the same with 1.21.

Before the first step, copy `~/.letapis/qdrant/` elsewhere: you restore from that copy if a migration
fails.

**Do not unpack over the old binary.** macOS can kill a binary written over an existing file as soon as
it starts (exit code 137). If the new version does not start, put `qdrant.old` back.

**To see which Qdrant you have**, read the `storage` row of `dependencies` in `/api/v1/health` (the
engine also writes it to its log at start):

```bash
curl -s 127.0.0.1:3131/api/v1/health
# … "dependencies": { "storage": { "state": "ok", "note": null, "qdrant_version": "1.20.2",
#     "qdrant_commit": "…", "transport": "grpc", "port": 6334 }, … }
```

A Qdrant older than `1.21.0` draws a warning in the log and a sentence in `note`; the engine keeps
running. `unknown` instead of a version means Qdrant did not answer within a couple of seconds of the
engine's start. The minimum version is `qdrant.recommended_version` in the engine's configuration.

**The models.** Download the newer weights under the names the cards expect, and restart the two
rows. An embedder with a different vector width requires a reindex ([models.md](models.md)).
