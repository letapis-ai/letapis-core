# Setting up letapis, start to finish

One page, in order, with a box to tick at every step. Each step says **what you do**, **how you
know it worked**, and where the long version lives if something goes wrong.

Budget about an hour. Most of it is downloads; the parts that need you take a few minutes each.

The stack is five programs, and the panel starts all of them. Nothing here runs in the cloud:
everything is on your machine. The engine and the panel go online for two things only: to check the
licence and to ask whether there is an update.

**How to read the commands on this page.** Anything in a black box is for you to paste into a
terminal — either to *do* something (download the models, unpack the engine) or to *check* that a
step worked. The only exceptions are marked **FYI** right above the box: those show what a button
in the panel does for you, so you can see it before you press it, or run it yourself if the button
stays silent. You never need to type an FYI box for the installation to succeed.

---

## Before you start

**From us, by hand — you cannot get these anywhere else:**

- [ ] a **download link for the engine kit** — it expires a few minutes after we make it, so ask
      when you are ready to install, not the day before;
- [ ] your **licence key** and the **email address it was issued to**. You will type both once,
      into a web page, and never again.

**Your machine:**

| | Requirement | Why |
|---|---|---|
| **OS** | macOS **13.0** or newer | the panel's minimum system version |
| **Chip** | Apple silicon | the models run on the GPU through Metal |
| **Memory** | **16 GB** or more | the two models together hold roughly 3 GB resident (see [models.md](docs/models.md)); the engine and Qdrant want their share on top. Qdrant's share grows with the index — about 2 GB for a million points, on Qdrant 1.21 or newer |
| **Disk** | **~1.6 GB** to install, plus room for the index | the two models ~1.2 GB, the engine ~240 MB, Qdrant ~70 MB, the panel ~20 MB, llama.cpp ~20 MB. Add another ~240 MB when the first engine update fills the second slot. The index grows in `~/.letapis/qdrant/` as the engine feeds it — plan for that separately |
| **llama.cpp** | installed | both models run under its `llama-server` |
| **uv** | installed | how the MCP proxy runs (step 9) |
| **ripgrep** | installed | how `blast_radius` finds the files to read |
| **Homebrew** | installed | how the other three get onto the machine |

- [ ] a terminal to paste commands into. There is no installer.

---

## 1. Four dependencies

The panel supervises the model servers and the database; it does not install them.

- [ ] **Homebrew** — not part of macOS. If `brew --version` does not answer, install it from
      [brew.sh](https://brew.sh) and follow the "Next steps" it prints (on Apple silicon it asks
      you to put `/opt/homebrew/bin` on your `PATH`, and `brew` does not work until you do).
- [ ] **llama.cpp** — `brew install llama.cpp`
- [ ] **uv** — `brew install uv`. Step 9 runs the MCP proxy with it.
- [ ] **ripgrep** — `brew install ripgrep`. The engine runs without it and answers the same
      thing either way; what changes is how long a wide question takes. Asking `blast_radius`
      for a name across the whole corpus means finding every file that so much as mentions it,
      and on a large corpus that search is the bulk of the wait. With `ripgrep` on the `PATH`
      the engine hands it that search; without, it walks the folders itself and a wide question
      takes several times longer. A narrowed question — one with a `folder` — is quick either
      way. Which one answered is in the reply, under `candidate_source`.

**Worked?**

```bash
brew --version && llama-server --version && uv --version && rg --version && echo "all four answer"
```

---

## 2. The panel

- [ ] Download `letapis-app-rs.dmg` from
      [the panel's Releases](https://github.com/letapis-ai/letapis-panel/releases) and open it.
- [ ] The window has two icons — the app and the `Applications` folder. Drag the first onto the
      second. It is signed and notarised, so macOS opens it without argument.
- [ ] Eject the disk image. Launch the app.

**Worked?** The panel lives in the **menu bar**, not the Dock — its icon is at the top right.
There is no window until you ask for one: click the icon, or pick **Show Panel**.

---

## 3. What the first launch made for you

You do not have to do anything here: read it, tick it, move on. The panel wrote three things and
will never touch any of them again:

- [ ] `~/.config/letapis-app/` — the service cards it starts things from. **Yours** from now
      on: change a port or a path and the panel obeys ([services.md](docs/services.md));

  ```
  ~/.config/letapis-app/
  ├── services.yaml            the list of services, in start order
  └── services/
      ├── qdrant.yaml          one card per service…
      ├── embedder.yaml
      ├── reranker.yaml
      ├── letapis-bin.yaml
      ├── qdrant.sh            …and the three launch scripts
      ├── embedder.sh
      └── reranker.sh
  ```

- [ ] `~/.config/letapis/config.yaml` — the **engine's** configuration, already pointing at the
      services you are about to start. Without it the engine refuses to start, and nothing else
      on the machine creates it.
- [ ] `~/.local/letapis-qdrant/config.yaml` — **Qdrant's** configuration: where it keeps the
      index and which ports it binds. The panel wrote it beside where the binary goes, at the
      same moment it made the Qdrant card, because it is the only one that knows those numbers.
      You do not write this file, and you do not need to wait for it — it is there now, before
      the binary it belongs to.

[`config/default/`](config/default/) in this repository holds a sample of each of these files with
every value explained. You do not need to copy anything from it: the panel has already written a
working set.

> **The panel never writes over a file that is already there.**
>
> The cards and the engine's config come from a launch that finds no `~/.config/letapis-app/` at
> all. A panel that already has cards leaves both alone: they are yours.
>
> Qdrant's config goes by its card, not by the launch. The panel writes it in the run where it
> creates `services/qdrant.yaml` itself — the launch above on a fresh machine, or a later one
> where a card you never had is added. If the card was already on disk, the
> panel writes nothing beside it.
>
> To start from scratch, remove `~/.config/letapis-app/` and `~/.config/letapis/` before
> launching — that throws away any service cards you had changed.

**Worked?** The panel window shows **four rows**, all of them red. That is correct; nothing they
start is installed yet.

---

## 4. Qdrant

The database the engine keeps its index in. One download and one unpack, the same shape as the
models in step 5 and the engine in step 6.

There is no Homebrew formula for it, so you take the archive from its Releases.

- [ ] Download the build for Apple silicon and unpack it where the card looks for it:

```bash
mkdir -p ~/.local/letapis-qdrant/bin

curl -L -o /tmp/qdrant.tar.gz \
  https://github.com/qdrant/qdrant/releases/latest/download/qdrant-aarch64-apple-darwin.tar.gz

tar -xzf /tmp/qdrant.tar.gz -C ~/.local/letapis-qdrant/bin
```

- [ ] Press **Start** on the Qdrant row.

Its configuration is already there — `~/.local/letapis-qdrant/config.yaml`, written by the panel
in step 3. It says where the index lives and which ports to bind, and you do not have to touch it.

**Worked?**

```bash
curl -s 127.0.0.1:6333/healthz          # healthz check passed
```

**That check is answered by whatever holds the port**, and on a machine where 6333 was already
busy it will be something other than the Qdrant you just installed. The panel's lamp reads the
same address and goes green on the same stranger. The one place that tells you apart is the log:

```bash
grep -c "Address already in use" /tmp/letapis-qdrant.log     # 0 if the port was yours
```

If the row stays red, press **Logs** on it. The script names what is missing in as many words:
`binary not executable` means the unpack did not land where the card looks, `no config` means the
configuration file is not there.

> **Your index lives in `~/.letapis/qdrant/storage`.** It is an ordinary folder; you can open it
> in Finder. Deleting it throws away everything the engine indexed, and re-indexing is the only
> way back. Replacing the Qdrant binary does not touch it.

---

## 5. The two models

Both are public downloads, about 610 MiB each.

- [ ] Download them:

```bash
mkdir -p ~/models

curl -L -o ~/models/harrier-oss-v1-0.6b-Q8_0.gguf \
  https://huggingface.co/majentik/harrier-oss-v1-0.6b-GGUF-Q8_0/resolve/main/harrier-0.6b-Q8_0.gguf

curl -L -o ~/models/Qwen3-Reranker-0.6B.Q8_0.gguf \
  https://huggingface.co/ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF/resolve/main/qwen3-reranker-0.6b-q8_0.gguf
```

**Both commands rename the file.** The service cards look for `harrier-oss-v1-0.6b-Q8_0.gguf` and
`Qwen3-Reranker-0.6B.Q8_0.gguf` in `~/models`. If you download them another way, give them these
names or put the real paths into the cards ([services.md](docs/services.md) shows how). When a file
is not found, the row's log says `FATAL: model weights not found`.

- [ ] Press **Start** on the **Embedder** row, then on the **Reranker** row.

**What that button does.** Each row runs a small script the panel wrote next to its cards
(`~/.config/letapis-app/services/embedder.sh` and `reranker.sh`). The script starts `llama-server`
with the weights you just downloaded and leaves it running in the background — there is no window,
and nothing appears in the Dock. Loading the weights takes a few seconds, so a row goes green a
moment after the click, not instantly. The log goes to `/tmp/letapis-embedder.log`.

Nothing else happens: no download, no install, no change to your system. If you would rather run
the script yourself, it is an ordinary file and you can read it first.

**Worked?**

```bash
curl -s 127.0.0.1:12436/v1/models >/dev/null && curl -s 127.0.0.1:8086/health && echo " both up"
```

If a row stays red, press **Logs** on it. A missing weights file says so in as many words, and
so does `llama-server` not being on your `PATH`.
What each model is and why the launch flags are what they are: [models.md](docs/models.md).

---

## 6. The engine

This is the licensed part. It is not in this repository and there is no public download — you
received a link from us.

- [ ] Download the kit with the link we gave you. It is a `.tar.gz` whose single top-level entry
      is `letapis.app`.

> **`letapis.app` is not an app to drag into `/Applications`.** It is a bundle only because
> that is how a signed program travels on macOS: double-clicking it does nothing you can see,
> and putting it in `/Applications` leaves the panel unable to find it. The app that belongs in
> `/Applications` is the panel, `letapis-app-rs.app`, from step 2 — this one goes where the
> commands below put it, and the panel starts it for you.

The engine goes under `~/.local/letapis-core/`, and the layout is the engine's own:

```
~/.local/letapis-core/
├── ota_0/letapis.app/          the version you install now
├── ota_1/                      empty until the first update fills it
└── letapis-current -> ota_0/letapis.app     the entry point, a link
```

There are two slots. An update fills the free one and moves the link to it.

The panel starts the engine **through the link**, never through a slot directly:

```
~/.local/letapis-core/letapis-current/Contents/MacOS/letapis
```

- [ ] Put it where the panel starts it from — three commands, and the third one is a link, which
      is why this is not a drag in Finder:

```bash
mkdir -p ~/.local/letapis-core/ota_0
tar -xzf ~/Downloads/letapis-core-*-darwin-aarch64.tar.gz -C ~/.local/letapis-core/ota_0
ln -sfn ~/.local/letapis-core/ota_0/letapis.app ~/.local/letapis-core/letapis-current
```

**Worked?** Ask it its version — this also runs it through the link, which is the path the panel
will use:

```bash
~/.local/letapis-core/letapis-current/Contents/MacOS/letapis --version
```

**Do not press Start yet.** An engine that has never been logged in refuses to start, and the row
would go red for a reason that is not a fault. Log in first — the next step.

---

## 7. Log this machine in

- [ ] Press the **key button** on the engine's row. A window opens with the address of our login
      page.
- [ ] Open that address in a browser, type your **licence key** and the **email the licence was
      issued to**. It answers with a string beginning `lt_`.
- [ ] Paste that string back into the panel's window.

Your key and your email stay in the browser — they are never written to this machine. The string
leaves the screen by itself a few minutes after it appears; copy it while it is there.

- [ ] When the window says the machine is licensed, press **Start** on the engine row.

**Worked?**

```bash
curl -s 127.0.0.1:3131/api/v1/health
```

The answer names the Qdrant the engine runs on (`dependencies.storage`: version, transport, port).
A Qdrant older than 1.21.0 carries a note there; [updating.md](docs/updating.md) says how to
replace it.

Every refusal this step can produce, and what each one asks you to do: [licence.md](docs/licence.md).

---

## 8. Four green

- [ ] The panel shows four green rows. Confirm by hand if you like:

| Row | Port | Check |
|---|---|---|
| Qdrant | 6333 | `curl -s 127.0.0.1:6333/healthz` |
| Embedder | 12436 | `curl -s 127.0.0.1:12436/v1/models` |
| Reranker | 8086 | `curl -s 127.0.0.1:8086/health` |
| letapis-core | 3131 | `curl -s 127.0.0.1:3131/api/v1/health` |

- [ ] Turn on **Autostart** if you want the machine to bring this up by itself. The switch arms
      two things at once: the panel relaunches when you log in, and it starts the whole stack.

---

### An access key

The engine listens on this machine only. Out of the box it asks for no key. To let in only the clients
that know one, add it to `~/.config/letapis/config.yaml` and restart the engine:

```yaml
server:
  api_keys:
    - key: pick-your-own
```

Give the same key to the proxy as `LETAPIS_API_KEY` (step 9). With a key set, a request without it, from
a program or from a web page, is refused; only `/api/v1/health` stays open.

---

## 9. Point your assistant at it

The MCP proxy connects your assistant to the engine. It asks the engine which tools there are, so a
new tool reaches your assistant without any work here. Update the proxy when you update the engine.

### Claude Code: the plugin does all of this

- [ ] Install it, and skip the rest of this step:

      ```
      /plugin marketplace add letapis-ai/letapis-plugin
      /plugin install letapis@letapis
      ```

      The plugin carries the proxy, registers it, and brings two things you would otherwise
      assemble yourself: a skill on how to ask and how to read an answer, and a hook that has
      the assistant recall the last few days from memory before it acts. The engine address it
      uses is `http://localhost:3131`; if yours is elsewhere, change it in the plugin's
      `.mcp.json`.

      The first session after installing comes up without the tools while `uv` builds the
      proxy's environment. Restart once and they are there.

### By hand: any other client

- [ ] Install the proxy, in one of two ways:

      **Clone this repository**, then start it from there:

      ```bash
      git clone https://github.com/letapis-ai/letapis-core.git ~/letapis-core
      uv run --project ~/letapis-core/letapis-mcp letapis-mcp
      ```

      Versions come from the lock file, and it runs with no network at all. The
      repository stays on the machine; put it wherever you like and change the path to match.

      **Straight from git**, nothing to clone:

      ```bash
      uvx --from "git+https://github.com/letapis-ai/letapis-core#subdirectory=letapis-mcp" letapis-mcp
      ```

      This way **every start goes to the network**.

- [ ] Register it with your client — the config blocks for Claude Code, opencode and the others
      are in [letapis-mcp/README.md](letapis-mcp/README.md). Whichever way you installed it, the
      command above is what goes in the client's config.

If you set an access key in step 8, give it to the proxy as `LETAPIS_API_KEY`.

**Worked?** Your assistant lists letapis tools and answers about your own files.

That is the whole installation. From here the machine looks after itself: the engine renews its
own login, and updates arrive through the panel's **Update** button
([updating.md](docs/updating.md)).

### One bridge for all sessions — optional

What you just did starts a proxy of its own for every session your assistant opens, and that
keeps working. If you run many sessions at once, you can run **one** proxy as a service and
point every client at its address instead. The engine and the tools stay the same.

**1. Put the proxy where an update will not move it.** A clone of this repository does; the
plugin's own folder does not, it changes with every plugin version. If you have no clone yet:

```bash
git clone https://github.com/letapis-ai/letapis-core.git ~/letapis-core
```

**2a. macOS: let the panel run it.** Save this as
`~/.config/letapis-app/services/letapis-mcp.yaml`:

```yaml
id: letapis-mcp
name: "letapis: MCP"
health:
  kind: http
  url: http://127.0.0.1:31330/health
# engine not at http://localhost:3131? start the next line with: LETAPIS_SERVER_URL=http://host:port nohup ...
start: nohup uv run --project ~/letapis-core/letapis-mcp letapis-mcp --transport http --port 31330 >> /tmp/letapis-mcp.log 2>&1 &
restart_policy: auto
stop:
  kind: port
  port: 31330
logs:
  kind: file
  path: /tmp/letapis-mcp.log
```

Add `- conf: ~/.config/letapis-app/services/letapis-mcp.yaml` at the end of the `services:`
list in `~/.config/letapis-app/services.yaml`, press **↻**, then **Start** on the new row. With
`restart_policy: auto` the panel starts it again if it stops while the panel is open.

**2b. Linux: a systemd user unit.** Save this as
`~/.config/systemd/user/letapis-mcp.service` (`uv` is the one from step 1 of this guide; if
`command -v uv` names another path, use that):

```ini
[Unit]
Description=letapis MCP bridge

[Service]
# engine not at http://localhost:3131? uncomment and set its address:
# Environment=LETAPIS_SERVER_URL=http://host:port
ExecStart=%h/.local/bin/uv run --project %h/letapis-core/letapis-mcp letapis-mcp --transport http --port 31330
Restart=always

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now letapis-mcp
loginctl enable-linger "$USER"      # keeps it running after a reboot, before you log in
```

**3. Check that it answers** before you touch any client. The first start takes longer while
`uv` builds the environment. The first command asks the bridge only: it says `ok` even when
there is no engine behind it. The second asks the engine, at the address you gave the bridge.

```bash
curl http://127.0.0.1:31330/health          # {"status":"ok"}
curl http://localhost:3131/api/v1/health    # {"status":"ok","service":"letapis-core",...}
```

**4. Point your client at the address.** Do one of these, so that the client has one `letapis`
server and not two.

- **Claude Code with the plugin.** Keep the plugin for its skill and hook, and switch off only
  its server. Add to `~/.claude/settings.json`:

  ```json
  { "deniedMcpServers": [ { "serverName": "plugin:letapis:letapis" } ] }
  ```

  then:

  ```bash
  claude mcp add --scope user --transport http letapis http://127.0.0.1:31330/mcp
  ```

  Without the first part you get two servers: Claude Code matches a plugin's server against
  yours by its command or address, not by its name. The tools are now called `mcp__letapis__…`
  instead of `mcp__plugin_letapis_letapis__…`, so permissions you granted under the old names
  have to be granted again.

- **Claude Code, registered by hand.**

  ```bash
  claude mcp remove letapis
  claude mcp add --scope user --transport http letapis http://127.0.0.1:31330/mcp
  ```

- **Codex.**

  ```bash
  codex mcp remove letapis
  codex mcp add letapis --url http://127.0.0.1:31330/mcp
  ```

- **opencode** — replace the `letapis` entry with a remote server. The form depends on the
  version, which `opencode --version` prints.

  OpenCode 1 ([docs](https://opencode.ai/v1/docs/mcp-servers/)):

  ```json
  { "mcp": { "letapis": { "type": "remote", "url": "http://127.0.0.1:31330/mcp" } } }
  ```

  OpenCode 2 ([docs](https://opencode.ai/docs/mcp-servers/)):

  ```json
  { "mcp": { "servers": { "letapis": { "type": "remote", "url": "http://127.0.0.1:31330/mcp" } } } }
  ```

- **Cursor** — in `~/.cursor/mcp.json`
  ([MCP in Cursor](https://cursor.com/docs/context/mcp)):

  ```json
  { "mcpServers": { "letapis": { "url": "http://127.0.0.1:31330/mcp" } } }
  ```

**Worked?** Start a new session: there is one `letapis` server, and it answers about your files.

The bridge is now yours to update: `git pull` in `~/letapis-core`, then restart it — a plugin
update does not touch it. To go back, remove the server you added (and the `deniedMcpServers`
entry), then register letapis the way you had it.

---

## 9a. An older config: check `token_batch_size`

Open `~/.config/letapis/config.yaml` and find `token_batch_size` under `embeddings:`. A panel from
before 2026-08-28 wrote 512.

**If yours says 512, change it to 2048 and restart the engine row.** At 512, chunks come out shorter
than `chunk_size`, and PDF and Word chunks are split in two. Files indexed with 512 keep their chunks
until they change or you run `force_reindex` on their folder. Details:
[embedding settings](docs/EMBEDDING_SETTINGS.md).

## 10. Before you index your first folder

A folder is indexed whole, with build output, vendored copies and generated files. They take space
and crowd the results, so exclude them before you index.

**The built-in exclusions** cover what nearly every tree has —
`node_modules`, Python caches and virtualenvs, `build/`, `dist/`, `target/`, `out/`, editor
droppings — plus a set of binary extensions refused by name, and the version control directories
in a layer of their own that nothing overrules. They carry **nothing**
for Xcode, Java, .NET, Go, mobile toolchains or your framework's cache directory: add those yourself.

- [ ] **Look at the folder before you add it.** Whatever your build writes — `DerivedData/`,
      `.gradle/`, `bin/obj/`, `.next/`, `vendor/`, a packaged application server — name it.

- [ ] **Ask what is already covered**, so you write only what is yours. Ask your assistant —
      *what does the engine already exclude?* — and it answers with the `ignore_patterns` tool:

      ```
      ignore_patterns()
      ```

      Every layer comes back named, with what each one is for.

- [ ] **Add yours when you add the folder**, through your assistant:

      ```
      index_folder(path="/path/to/repo", ignore_patterns=["DerivedData/", ".gradle/", "*.class"])
      ```

      The answer names any of your patterns that add nothing in that folder, checked against the
      files actually there, and says which of two things it found: nothing there matched the
      pattern at all, or what it catches is already caught — and then it names the rule doing
      that. Nothing is dropped; it just tells you what you did not need to type.

- [ ] **Machine-wide instead of per-folder?** Put it in `indexing.exclude_patterns` in your
      config file (step 3 wrote it) and restart the engine. Use this for what every folder on
      this machine should skip — your sync tool's droppings, your own toolchain's caches.

**A folder can overrule the machine.** The lists are glued in one order — the built-in list, your
config, then the folder's own rules — and the last line that matches wins. A folder cancels a
pattern from either list above it by writing `!<pattern>` among its own rules. Still keep the
global list to what is genuinely machine-wide: a cancellation is worth writing once, not in every
folder.

Two things no `!` reaches: the version control directories, which sit below the folder on purpose,
and the sets matching by file extension or file name, which are not part of the pattern list at
all. `ignore_patterns()` names every layer and says which of them a folder may overrule.

**Already indexed the junk?** Add the pattern, then force a reindex of that folder. Changing the
patterns stops new files arriving; it does not remove what is already stored.

### Notes are a second decision

Adding a folder of notes — an Obsidian vault, a directory of design documents, anything where you
write down what you decided — indexes it for search like any other folder. It does **not** make
those documents part of the engine's memory. That is a separate choice, and it is off unless you
make it:

```
index_folder(path="/path/to/vault", episodes=True)     # when you add the folder
update_folder(path="/path/to/vault", episodes=True)    # or later, on a folder already there
```

With the flag on, a document that records a decision or a milestone also becomes an episode: the
engine can later be asked what was decided about something and answer from those notes rather
than from a keyword match. With it off, the folder is searched exactly as any other; its
documents simply never become episodes.

The flag is set on the watched root and covers everything under it — subdirectories do not need
their own. The default is off.

One folder should stay unmarked — the one the engine writes its own memory files into. Marking it
would make the engine remember its own memories, and the copies pile up.

---

## 11. PDF, Word, Excel and PowerPoint — optional

letapis works without this step. On its own the engine reads text, Word, and PDFs that hold text. The
**extractor** is a separate program that also reads Excel, PowerPoint, old Word, LibreOffice and Apple
Pages, Numbers and Keynote files, and gets more of the text out of Word and PDF. Keynote documents are found
by search from engine `<version>` on. It needs no model and takes about 200 MB. Scans need more than this
step: see [its own page](https://github.com/letapis-ai/letapis-extract#scans-and-pictures).

- [ ] **Check the engine's version first: 26.1224.1 or newer.** The engine row in the panel shows it.
      If yours is older, press **Update**. Do not skip this: an earlier engine with an extractor
      connected can delete the repositories you cloned through letapis.

- [ ] **Install it.** `uv` is there from step 1:

```bash
git clone https://github.com/letapis-ai/letapis-extract.git ~/letapis-extract
cd ~/letapis-extract
uv tool install -c constraints.txt .
```

**Worked?** Give it any document of yours; it prints the text:

```bash
~/.local/bin/letapis-extract read ~/Downloads/some-document.pdf
```

- [ ] **Give it a row in the panel.** This writes its service card:

```bash
cat > ~/.config/letapis-app/services/letapis-extract.yaml <<EOF
id: letapis-extract
name: Extractor
health:
  kind: command
  command: $HOME/.local/bin/letapis-extract check
start: 'unsetopt BG_NICE; mkdir -p $HOME/.letapis/extract/logs; nohup $HOME/.local/bin/letapis-extract run >> $HOME/.letapis/extract/logs/extract.log 2>&1 &'
restart_policy: auto
stop:
  kind: port
  port: 8100
logs:
  kind: file
  path: $HOME/.letapis/extract/logs/extract.log
EOF
```

- [ ] Open `~/.config/letapis-app/services.yaml` and add one line at the end of the `services:` list,
      above `seeded:`:

```yaml
- conf: ~/.config/letapis-app/services/letapis-extract.yaml
```

- [ ] Press **↻** at the top of the panel window, then **Start** on the new **Extractor** row. The first
      start takes ten seconds or a little more.

- [ ] **Tell the engine where it is.** Add this at the end of `~/.config/letapis/config.yaml`, then
      restart the engine row:

```yaml
reading:
  url: http://127.0.0.1:8100
  parsers:
    ".pdf": extract
    ".docx": extract
```

**Worked?** The engine names the extractor and its state:

```bash
curl -s 127.0.0.1:3131/api/v1/health | grep -o '"extractor":{"state":"[a-z]*"'
```

The answer ends in `"state":"ok"`. `off` means the engine did not see the new lines: check that
`reading:` starts at the left edge, and restart the row. `down` means the extractor is not running.

- [ ] **Find a document.** Put a PDF or an Excel file into a folder the engine already watches, wait a
      minute, and ask your assistant about something written inside it. The answer names the file.

The text of each document is kept beside it, in a hidden folder `.letapis/`. The engine makes that
folder, keeps it current and removes it with the document. When a document is not found, start from
[the extractor row](docs/health.md#the-extractor-row).

---

## When a step does not work

| What you see | What it means | Where to look |
|---|---|---|
| a row stays red | the service did not come up | **Logs** button on that row |
| `no config file was found on this machine` | the engine's config is missing or moved | step 3 — the panel writes it at first launch |
| `this machine has not been logged in yet` | the engine is fine, the licence step is not done | step 7 |
| the login page refuses your key and email | one of the two does not match | [licence.md](docs/licence.md) — every refusal by name |
| the download link says it expired | it lives minutes, by design | ask us for another |
| a model row is red right after Start | the weights are not where the card looks | step 5 — the file names |
| a PDF or an Excel file is not found | no extractor is connected, or it has not read the file yet | step 11, and [health.md](docs/health.md#the-extractor-row) |
| your build output turned up in search results | the built-in exclusions are basic and carry nothing for your stack | step 10 — ask what is covered, add what is yours |

Something wrong that is not in this table — **open an issue on this repository**. That is what it
is here for, and it is the one place you can reach us about the engine.
