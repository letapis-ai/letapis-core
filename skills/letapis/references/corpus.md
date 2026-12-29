# Keeping a corpus

An engine answers about what it was told to watch. This page is the other half of that: deciding
what belongs in the index, adding and removing it, following the long jobs that do the work, and
retiring material that should stop surfacing without deleting anything.

None of it is daily work. All of it is what stands behind an answer that came back thin.


## What is in the index

```python
mcp__<engine>__list_folders()                 # what this engine actually watches
mcp__<engine>__index_folder(path="/path/to/folder", generate_embeddings=True)
mcp__<engine>__get_indexing_progress(path="/path/to/folder")
mcp__<engine>__update_folder(path="/path/to/folder", ignore_patterns=["**/fixtures/**"])
mcp__<engine>__remove_folder(path="/path/to/folder")
mcp__<engine>__get_embedding_errors(limit=50)
```

**`list_folders` is the answer to "is this indexed", and it is worth asking before concluding
something does not exist.** When the material you need is in no engine at all, name the source you
would want added — deciding to index it belongs to whoever runs the corpus, and a precise name
makes that decision easy.

**Its rows carry more than paths, and each field answers a question you would otherwise guess at:**

| Field | What it tells you |
|---|---|
| `active` | whether edits in the folder are heard as they happen. `false` — the folder still answers, by what was read before, and may lag behind the disk |
| `files_indexed` · `last_update` | how much is actually in there and when it was last touched. Zero files, or a date months old, is a diagnosis rather than a detail |
| `not_walked` | there only while the first walk since the engine started has not gone through: the reason it failed, or how far it is. Zero files beside it say nothing of what the folder holds |
| `ignore_patterns` | what was deliberately excluded **for this folder** — the single most common reason a file sits in a watched folder and never appears. It is one layer of several, and it is the only one you set here; see below |
| `recursive` | whether the watch descends into subdirectories or holds only the top level. A false here explains a subtree that was never indexed and never reported missing |
| `odoo_aware` | whether this folder is parsed with framework-specific extraction, which decides what the call graph can see in it |
| `parser` | the reading this folder named for its files, `null` when it named none — see below. For a C++ project it decides whether the `.h` files are read as C++ |
| `episodes` | whether documents here are remembered as events — see below. Off unless somebody said otherwise |
| `description` | free text about why this folder is watched, left by whoever added it. Useful, and no fresher than the day it was written |
| `nested_under` · `has_nested` | whether this folder sits inside another watch, or contains its own |
| `groups` | **not in these rows** — group tags are set on the folder with `update_folder(path, groups=[…])` and read back with `list_groups`. They are a search-time label rather than a property of the index, and what they are for is in [search](search.md) § Narrowing |

### What is excluded, and by which layer

A file is turned away by more than one mechanism, and only the last of them is per-folder: the
engine's built-in list, the machine's `indexing.exclude_patterns`, a set of binary extensions and
file names refused before anything is read, and finally the folder's own `ignore_patterns`. A list
of names of keys and password files is refused whatever the folder says:
[below](#names-of-keys-and-passwords-the-engine-refuses).
Patterns use `/` as the separator on every platform. A pattern that does not compile, or one
with `\` where a separator was meant, is refused by `index_folder` and `update_folder` with
`invalid_ignore_pattern` before anything is saved; each entry carries the `pattern`, the `reason`
and, for a backslash, a `suggest` spelling with `/`.

```python
mcp__<engine>__list_folders()        # the per-folder layer
mcp__<engine>__ignore_patterns()     # all layers, each one named and explained
```

**A folder is taken WHOLE.** Build output, test-expectation files, notebooks and vendored copies
are indexed as eagerly as sources, so look at what is in there before adding it — that is part of
the job rather than a precaution. The moment of adding is also the cheapest moment to narrow it.

**Adding a folder is three steps, and the first one is not `index_folder`.**

1. **Look at what is there.** The folder sits on the engine's filesystem, not yours, so its own
   instrument is what shows you: `workspace_browse(path=…)` (§ Bringing material onto the engine).
   A listing on your own machine describes a different directory that happens to share a name.
2. **Choose which of the two selectors fits — they are not interchangeable** (below).
3. **Index, and read what comes back.** The engine judges your patterns against the folder's real
   files and names the ones that add nothing (§ Ask before you write).

**Two selectors, and the choice is made from what you know about the tree.**

| Selector | Reach for it when | Why |
|---|---|---|
| `file_patterns` — name what you take | you do not know the contents, but you know what you took the folder **for** | a list of what you do not want is never complete on an unfamiliar tree: every pass turns up a kind of clutter the last one had no reason to expect |
| `ignore_patterns` — name what you skip | the tree is yours or familiar, and the surplus is a short, known list | everything is worth having except the build and output directories you can name — and a whitelist here would cut material you did want |

**Neither is the default.** A whitelist on a tree you know well throws away the file types you
forgot to list; a blacklist on a tree you do not know keeps whatever you failed to anticipate. The
question to answer before choosing is simply which of the two lists you can actually write.

**A whitelist matches the file NAME, not its path.** `*.py` works; `src/*.py` matches nothing at
all — directories are not its business (see below), so a path-shaped pattern has nothing it could
ever match. The mistake is easy to make and easy to catch: it turns every file in the folder away,
so the `pattern_misses` below comes back equal to the whole tree.

**Neither selector discards in silence, but they account for it differently, and the difference
matters.** The answer from `index_folder` carries `pattern_misses` — how many files the whitelist
turned away — whenever that is not zero. Read it: a number far larger than you expected means the
pattern is narrower than you meant, and it is the cheapest correction you will ever get.

The blacklist reports `ignored_files` and `ignored_dirs`, and the second one is a count of
**directories, not of what was in them**. A pruned tree is not walked, so its contents are never
numbered — deliberately, since walking a vendored dependency directory to number what you skipped
costs more than knowing. So: after a whitelist you know exactly what you lost; after a blacklist
you know how many doors you closed, not what was behind them.

**They combine because they work at different levels, not because it happens to be convenient.**
The blacklist is applied to every entry before anything asks whether it is a file or a directory,
so a matched directory is skipped *and never descended into*. The whitelist is consulted only for
files. Neither can do the other's job: a whitelist cannot stop a walk, and a blacklist cannot say
what a folder was taken for.

The practical consequence is the shape you will want most often. Naming extensions still leaves
directories made of exactly those extensions — `tests/`, `fixtures/`, `reports/` — and only the
blacklist can cut those, because only it reaches directories.

```python
mcp__<engine>__index_folder(
    path="/path/on/the/engine",
    file_patterns=["*.py", "*.md"],          # what this folder was taken for
    ignore_patterns=["tests/", "reports/"],  # directories made of exactly those
)
```

**What guessing costs — one unfamiliar repository, three passes:**

| Pass | What was declared | What was indexed |
|---|---|---|
| first | nothing | 568 files, 31 571 chunks — benchmark runs and model weights among them |
| second | ignore rules for the clutter that first pass revealed | still 2 011 chunks of built JavaScript, from six files |
| third | `*.py`, `*.md` | 272 files, 1 624 chunks |

**The middle pass is the argument.** Its ignore rules were written with the first result in hand,
and they still missed a whole category. Not for want of care: there is nothing to guess an
unfamiliar tree's contents *from*. The third pass did not need to guess, because it asked a
different question — not "what is in here that I do not want", but "what did I come here for".

**Ask before you write.** Most patterns written into a folder by hand turn out to add nothing:
either a layer above already catches what they catch, or nothing in that folder matches them at
all. Writing them costs nothing and is easy to keep doing for years, since the layers above are
not visible from the folder.

`index_folder` and `update_folder` judge your patterns **against that folder's real files** —
remove the pattern, would anything reach the index that did not before. Each one that adds nothing
comes back with which of two cases it is: **nothing here matches it**, or **already caught by**
a named rule. The first has no rule to name, because nothing in the folder reached the question.
They drop none of your patterns. When a folder is empty, missing, or too large to walk, the answer
says it is **not judging** rather than returning an empty list, which would read as "every one of
yours is needed".

**The built-in list is deliberately basic.** It covers what nearly every tree has and carries
nothing for Xcode, Java, .NET or your framework's cache directory. When you add a folder from a
stack the engine has never heard of, look at what its build writes and name it yourself: build
output of that kind runs to tens of thousands of indexable files, and it competes with your
sources in the results rather than sitting quietly beneath them.

**A folder can overrule the machine.** The lists are glued in one order — the built-in list, the
machine's config, then the folder's own rules — and the last line that matches wins, so a folder
cancels a pattern from either list above it by writing `!<pattern>` among its own. Two things no
`!` reaches: the version control directories, which sit below the folder, and the sets matching by
file extension or file name, which are not part of the pattern list at all. `ignore_patterns()`
names every layer and says which of them a folder may overrule.

### Whether a folder grows memory

Indexing a folder and remembering what happens in it are two different decisions, and `episodes`
is where the second one is made:

```python
mcp__<engine>__index_folder(path="/path/to/vault", episodes=True)     # from the start
mcp__<engine>__update_folder(path="/path/to/vault", episodes=True)    # or later
```

**The flag decides one thing only: whether a document counts as an event.** Indexing and search
are unaffected either way — an unmarked folder is watched, chunked, embedded and searchable
exactly as a marked one is; its documents simply do not become episodes. What episodes are, and
what a document needs in its frontmatter to become one, is in [memory](memory.md).

**The default is no, and it is set on the root of a watch.** A file belongs to the watched folder
whose path is its longest prefix, so marking the root covers the tree below it, and a nested watch
overrides its parent for its own subtree. A document nobody claims is not remembered: memory grows
only where someone said it should.

Changing the flag applies from the next indexing pass. Episodes already recorded stay — turning it
off stops new ones rather than retracting old ones.

**Do not mark the folder the engine writes its own memory into.** Episodes are persisted as files
there, and a marked folder reads those files as documents — so each episode produces a second
episode about the same event, and that one is a document too. Nothing announces it: recall keeps
answering, and the twins look like ordinary results until someone counts. Duplicates accumulate at
the rate the folder is written to, so a busy vault reaches hundreds within weeks. The same caution
applies to any folder holding material generated by the engine rather than written by a person.

### How a folder's files are read

A folder can name the reading its files get, and `parser` is where that is set:

```python
mcp__<engine>__update_folder(path="/path/to/cpp-project", parser="cpp")
```

**The value is a name the engine has registered, and the engine lists them.** `list_folders`
carries them under `parsers.lenses` and `parsers.cut`, so read the names there rather than from a
page. A name the engine does not have is refused with `unknown_parser` before anything is written,
and the refusal carries `known_parsers`. The value can also be a map of extension to name,
`{".xml": "<one>", ".html": "<another>"}`, for a folder that wants a different reading per
extension; each cell is checked on its own, and a refusal says which extension it was for. The
folder's own choice is the `parser` field of its row.

**Beside those two vocabularies, `list_folders` also carries `parsers.map_reads` — what the call
map opens for reading with no lens declared.** Where `lenses` and `cut` are names you may write
into a folder, `map_reads` is a fact about this build: a flat sorted list of the extensions the
map reads by its own path, and an extension missing from it is not proof the map cannot read that
material. If the key is absent, this answer does not provide the table — it is not a measured
zero; an empty list means a manifest declared none; a populated list names the extensions this
build reads. Membership says the map *opens* such files, not that reading them yields edges: a
reader's refusals travel with it and land in `blast_radius` as `skipped_on_purpose` (an `.impex`
file with no `hybris` lens is the standing case).

**A name and a map read the folder differently, and `blast_radius` shows it.** A bare name applies
to every file whose extension its lens covers. A map gives a lens only to the extensions it lists,
and a file of any other extension is read without one, even when a lens of the same name could read
it. The `odoo-xml` lens covers `.py`, `.pyi`, `.xml`, `.js`, `.mjs` and `.ts`, so under
`parser="odoo-xml"` a caller in a Python model is scoped by the model, `sale.order`. Under
`parser={".xml": "odoo-xml"}` the views are read as Odoo and the Python is not, and the same caller
is scoped by its class, `SaleOrder`. Neither answer is an error, which is why the difference is
easy to miss when you compare a copy of a tree with the tree itself. For an Odoo tree, set the bare
name. Reach for a map when the extensions of one folder need different readings, and then list
every extension you want read as Odoo, `.py` among them: `{".xml": "odoo-xml", ".py": "odoo-xml"}`.

**A bean is reached by NAME, and two readings see those names: `spring` for a pure Spring project and
`hybris` for a SAP Commerce tree.** A bean lives behind a string key: `<bean id="…">` and
`<alias name="A" alias="B"/>` under the namespace `http://www.springframework.org/schema/beans`, any
prefix — and consumers write the same key: `ref="…"`, `depends-on="…"` in markup,
`@Resource(name = "…")`, `@Qualifier("…")`, `@Component("…")` in Java. Without either reading none
of it reaches the map: a lookup for a bean name answers zero registrations and zero named places
while the class behind the key sits in the graph, and an `.impex` file opens saying it reports
nothing. Under either parser the answer carries `registrations` — what stands behind each key: the
class where the markup names one, the target bean for an alias marked `via="alias"`, and for a bean
under `parent=` or built by a factory the key itself with an empty class — and `named_at`, where the
key is written, from a `ref=` in markup to an annotation string in Java; that list caps at 200
entries and `named_at_count` carries the full total.

**`spring` reads what pure Spring carries; `hybris` includes all of it and adds the two formats only
a hybris tree holds.** `spring` covers `.xml` — beans, aliases and reference forms gated on the
beans namespace — and `.java`, where the annotation strings land on top of the ordinary reading.
`hybris` covers the same two plus hybris process definitions — `bean="…"` on an `<action>` under
`http://www.hybris.de/xsd/processdefinition` — and `.impex`, the data side: the `springId` column,
`bean='…'` attributes, `getBean("…")` strings and the classes named by `translator=`,
`processor=` or `cellDecorator=` modifiers. On a hybris tree set the bare name —
`mcp__<engine>__update_folder(path="/path/to/hybris-tree", parser="hybris")`; on a pure Spring
project set `parser="spring"` — and the name is never inferred from file content. Under `spring`, a
process document or an `.impex` file yields no edges and declares a refusal naming `hybris`, so a
folder still named the old way learns which reading answers it. What neither container resolves
statically stays declared rather than silent: hybris' own `beans.xsd` dialect, the same `<beans>`
root describing DTO fields, is a refusal under both readings; a nameless `@Component` keeps the
container's naming convention out of the file; the code of a `#%` script is unread while a
`getBean("…")` key quoted inside it is read.

**A C++ project names `cpp` for the sake of its headers.** `.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`,
and `.hxx` are read as C++ in any folder, with a lens or without one. `.cu`, `.cuh`, `.hip`, `.hip.cpp` and
`.hip.hpp` are read the same way, by the CUDA grammar: a kernel launch `K<<<grid, block>>>(args)` counts as a
call of `K`, and the other C++ is read as before. `.loom` files are read too: functions and their
calls, by their `@` names. `.h` is not,
because a header can be plain C just as well as C++, and without the lens it is read as C. On a C++
header that reading drops every method whose body sits inside a class, together with the calls made
from those bodies, and says nothing about it. An out-of-class `Klass::method` in the same file can
still come back, so the answer looks complete while part of the file is missing. With `parser="cpp"`
the folder's `.h` files are read as C++.

**When the change takes effect depends on which list the name is in.** A name under
`parsers.lenses` decides what the call map reads, and `blast_radius` reads the files from disk each
time it is asked, so the new reading applies on the next lookup. A name under `parsers.cut` decides
how files are cut into chunks for search, and what is already indexed was cut under the old
setting: follow the change with `force_reindex` on the folder, or search by meaning goes on
answering from the old chunks and gives no sign of it. `cpp` is a lens only and needs no reindex; a
name that sits in both lists changes both.

### Names of keys and passwords the engine refuses

The engine does not read a file whose name says that it holds keys or passwords. It goes by the name alone, in
letters of any case; what a file holds is not looked at, except in a `.key` file, because Keynote documents bear
the same extension.

- **Settings with passwords:** `.env`, `.env.` with any ending, `.env-…`, `.env_…`, every `*.env`, `.envrc`.
- **`credentials`, `credential`, `secrets`, `secret`, `passwords`, `password`**, with or without a dot in front, with the extension
  `.json`, `.yaml`, `.yml`, `.toml`, `.ini`, `.cfg`, `.conf`, `.xml`, `.csv`, `.txt` or `.properties`; also
  `credentials`, `secrets` and `.secrets` alone, `client_secret*.json`, `service-account*.json`, `service_account*.json`,
  `application_default_credentials.json`, `credentials.tfrc.json`, `http-client.private.env.json`,
  `*.secret.exs`, `secret_token.rb`.
- **Files of tools:** `.npmrc`, `.yarnrc`, `.pypirc`, `.netrc`, `_netrc`, `.pgpass`, `pgpass`, `pgpass.conf`,
  `.htpasswd`, `htpasswd`, `.git-credentials`, `.my.cnf`, `.mylogin.cnf`, `.s3cfg`, `.boto`, `.dockercfg`,
  `.dockerconfigjson`, `.vault-token`, `kubeconfig`, `kubeconfig.yaml`, `kubeconfig.yml`, `sftp-config.json`,
  `*.tfvars`, `*.tfvars.json`.
- **Keys:** `id_rsa`, `id_dsa`, `id_ecdsa`, `id_ed25519`, also with an ending after `.`, `-` or `_`; `master.key`,
  `production.key`; the extensions `.pem`, `.p8`, `.p12`, `.pfx`, `.pkcs12`, `.cer`, `.crt`, `.der`, `.pub`,
  `.ppk`, `.jks`, `.bks`, `.keystore`, `.ovpn`, `.credentials`, `.secret`, and a file called by one of them alone.
- **A copy** of any of these: `id_rsa.old`, `credentials.json.bak`, `secrets.yaml~`.
- **A link** when any name it leads through is one of these. Other links are read.

**Read all the same:** prose, code and pictures with such a name, `credentials.md` or `secrets.test.ts`, and
templates, with `example`, `sample`, `template` or `dist` in the name, `.env.example` among them.

**No setting gives a refused name back.** A `*.tfvars`, a `kubeconfig` or a `*.env` with nothing secret in it
is found only under another name: rename it, or keep a copy.

**What the engine cannot know:** a password written inside an ordinary file; `settings.xml` of Maven,
`gradle.properties`, `config.json` of Docker, `hosts.yml` of the GitHub CLI, which may hold a password or a token
and are called like files that hold none; a name with a word put in, such as `secrets.prod.yaml` or
`credentials-prod.json`; `vault_pass.txt` of Ansible; `token.json`; a file under a name of its owner's own, a hard link, a copy renamed to something harmless. When you meet such a file in a watched folder, tell the
person. It is best moved out of the folder. To leave it there and out of search, add its name to the folder's
`ignore_patterns`, keeping the ones already there, and run `cleanup_orphaned_files`: excluding alone does not
remove what is already indexed. `fetch_file` gives an excluded file to whoever asks for its path.

**Places of keys.** Some folders and files are refused whatever the file in them is called, in letters of any
case and at any depth: everything in `.git`, `.ssh`, `.aws`, `.gnupg` and `.kube`; `.docker/config.json`;
`.config/gh`, `.config/gcloud`, `.config/hub`, `.config/doctl/config.yaml`, `.config/rclone/rclone.conf`;
`.azure/accessTokens.json`, `.azure/msal_token_cache.*`, `.azure/service_principal_entries.json`;
`.m2/settings.xml`, `.m2/settings-security.xml`; the `config` of a bare repository (`*.git/config`). A link that
leads into one is refused too. No `!` rule in a folder opens them. `index_folder` of a folder inside such a place
answers `folder_of_secrets` and names it. An earlier engine read these files into search, `.git` excepted unless a
link led there, and handed all of them out by path: after the update tell the person to change the keys they hold.
Its first pass takes them out of search; a research scope keeps them until `deep_index` runs again.

**Settings of agents and editors** are the one kind the engine judges by what they hold: `.codex/config.toml`,
`.mcp.json` and `mcp.json`, `.claude/settings*.json` and `.claude.json`, `claude_desktop_config.json`,
`opencode.json`, `.vscode`, `.zed`, `.gemini` and `.qwen` `settings.json`, `.continue/config.*`, `.aider.conf.yml`,
and the like, Codex profiles (`.codex/<name>.config.toml`) among them. A password written out under a field whose
name says so, on a command line, in an `Authorization` header or inside an address takes the whole file, and so does
a value in the shape a service issues (`sk-…`, `ghp_…`, `hf_…`, `gsk_…`, `npm_…`, `AKIA…`, `AIza…`, a JSON web token,
a private key in PEM, the address of a Slack hook or a Telegram bot) under any field. Comments are read too, and so
are a field written twice and a rule of permissions that stands as the name of a field. The name of a field is
judged by its words: `ACCOUNT_PASSWORD` holds a password, `token_count`, `secretVersion` and `PASSWORD_FILE` do
not. A number is a password only under the name of a password or of a key. The same names are judged inside a
string: an address parameter, a header among the arguments, `name=value`. A secret written into the path of an
address without a name, or given to a flag like `-p` or `-u`, is not recognised. A reference to a variable or to a
password manager, an empty value or a sample does not take the file. The reason is `secret_in_settings:<what>`, where
`<what>` is a word such as `password` or `api key` found in the name of the field, a usual field such as `args`, or
`(key)`: nothing in it is copied from the file. Such a file that does not parse is
not read either: `unreadable_settings:<file name>`. Refused by name:
the `auth.json` of Codex, OpenCode, Kilo and Pi, `goose/secrets.yaml`, the Gemini and Cline credential files,
`.gitconfig` and shell history. A password copied into any other file is not recognised: tell the person when you
meet one.

**How a refusal shows.** `skip_reasons` in the pass's result and in `get_indexing_progress` counts the files:
`sensitive_file` for a name, `secret_place` for a place, `secret_in_settings` for settings with a secret, `unreadable_settings` for settings that do not parse, `skip_extension` for an extension, `leads_to_a_secret` for a link. The names
of the files are in the engine's log at `debug`, those of `skip_extension` at `trace`. `fetch_file` answers 403,
or 400 where it does not serve the extension at all.

**An engine before `26.1226.1`** judged a link by its own name, knew
fewer names and those in small letters only, and read a file called just `.pem` or `.secret`. The first pass of the newer engine, which it makes when it starts,
takes such texts out of search. A research scope keeps them until `deep_index` runs again with the same `scope_id` on the
folder where the file or the link lies. Its answer counts in `secrets_refused` the files it turned away as keys
and password files, and in `secrets_removed` those whose text the scope had held and holds no more;
`secrets_removed_from` lists the names it was held under. A link listed in `.gitignore` is passed by when the
folder is walked, so name the link itself. `files_unchecked` counts files the disk did not let the engine look
at, and `unchecked_paths` names the first of them: their text stays, so run again once they can be read.
A link into a closed folder, or a folder whose names are listed and whose files cannot be opened, still ends the
whole run with `Permission denied`: open the access or remove the link first. When
`secrets_removed` is not zero, tell the person: that text could be found by search, so the key or the password
has to be changed.

### Documents the engine does not read itself

Spreadsheets, presentations, LibreOffice documents, Apple Pages, Numbers and Keynote documents, and PDFs with
pictures or empty pages are read by the **extractor** (scans only with its optional reader for them), a
separate program the engine is connected to with `reading.url` in its config. `/api/v1/health` says whether there is one:
`dependencies.extractor`, where `off` means none is connected and such files are not in the index.

- **Who reads what.** The extractor names its formats itself. A format the engine opens stays with the
  engine: text, `.docx`, and a PDF in which every page has text and none has a picture; a PDF with an
  empty page or a picture goes to the extractor. `reading.parsers` hands over more, for example
  `".docx": extract`.
- **Keynote needs no line there.** From `26.1226.1` the engine tells a Keynote document from a private key
  by its content, and only the document goes to the extractor. A line `".key": extract` sends the keys as
  well. A document called `master.key` or `production.key` is taken for a key: rename it. So is one still in
  iCloud that was never read: download it, and the next pass over the folder takes it.
- **Where the text goes.** Beside the document, in `.letapis/<file name>/index.md`. A hit carries the
  document in `path` and that text file in `id`. The folder's rules judge the text by its document:
  `file_patterns=["*.pdf"]` takes the text of a PDF too. A folder whose rules hide `.letapis/` gets no
  text, and its documents are counted in `out_of_reach`.
- **`.letapis/` belongs to the engine.** Do not edit it: it is rewritten when the document changes and
  removed when the document goes. A note of your own put there is not found by search. Git does not show it:
  the engine lays a `.gitignore` of its own inside. Texts that were committed before go on showing until
  `git rm -r --cached`.
- **`extensions` goes by the document.** `extensions=["pdf"]` finds the words inside a PDF the extractor has
  read, and `["md"]` does not return them. Before 26.1225.1 it was the other way round: on an older engine
  leave the filter out, or narrow by `folder`.

**A document that is not read yet waits, and there is nothing to run.** The engine sends it when the
extractor answers, when a reader for its format appears, and after a pause when a reading failed.
`get_embedding_errors` lists such files with `reason: "waits_for_the_extractor"`, and `error` says what
each one waits for. Reindexing does not hurry them.

### Long jobs run in the background, and you have to collect them

Indexing a folder does not finish inside the call. It returns an **`operation_id`**, and the work
continues on the engine:

```python
op = mcp__<engine>__index_folder(path="/path/to/folder", generate_embeddings=True)
mcp__<engine>__get_operation(operation_id=op["operation_id"])   # status · phase · progress · result
mcp__<engine>__list_operations()                                # everything in flight right now
mcp__<engine>__cancel_operation(operation_id=…)                 # stops at the next safe boundary
```

**`waiting_for_embedder` is a wait, not a hang.** While a pass has calls to the vector model, `phase` in
`list_operations` and `get_operation`, `status` in `get_indexing_progress` and `last_run` in `list_folders`
say so: `waiting_for_embedder` when the calls stand in line for the model, `embedding` when it is computing
one. The counts beside the word in `get_indexing_progress` may be of the folder's previous run; the run itself
is in `list_operations`. `last_run` comes only when `list_folders` is asked with `folder` or `full=true`.

**A very large file is embedded apart, and the rest do not wait for it.** A file with more than a million
characters of text (`indexing.heavy_file_chars`) goes into a line of its own, one at a time. The pass counts it
in `skip_reasons` as `queued_as_heavy` and ends without it, so `done: true` does not mean that this file is in
search. `heavy_files` in `list_folders`, `get_indexing_progress` and `get_operation` names it: `text_mb`,
`chunks`, `state`, `about` with the time it still needs, and in `exclude` the `update_folder` call that leaves it
out. If `then` is present, the file is already in search, and excluding it takes `cleanup_orphaned_files` as well.

In `list_operations` the file is an operation of its own, with `detail.trigger` `heavy` and its name in
`detail.file`, so `active: true` answers truly whether anything is running. `cancel_operation` stops it: what was
computed is lost, and the file comes back with the next pass or change. To keep it out, use `exclude`.

A restart of the engine starts such a file over; until it is done, search answers from its former version. Look
at `heavy_files` before you restart. If the person switches the computer off every day and `about` says longer
than that, tell them: the file will never be finished. Offer to leave the machine on, or to exclude the file when
it is an export or a log.

**A call that returned is not a job that finished.** Treating the return value as completion is how
a search gets run against a half-built index and comes back thin — which looks exactly like "there
is little about this here". `get_operation` carries the final `result` once `done` is true, and
`status` says how the pass ended: `completed` — no service failed; files the parser refused are
counted in `result.errored` with their reasons in `result.error_texts`, and leave the status as it
is; `partial` — the embedder or the store failed on some files, and the rest is in the index;
`error` — the pass left nothing in the index while something failed, the reason in `error.message`
and the counts still in `result`. A pass that ended `error` built nothing to search, however
quickly it finished.

`error` is also how any background operation ends when its work was refused: a removal with
nothing to remove, a reindex of a folder nobody watches, a scope another run is walking. The
refusal names itself in `error.code`, one word such as `not_found` or `scope_busy`; the full list
is in the description of `get_operation`. An operation that failed by exception carries
`error.message` and no `code`. Either way, `error` means the operation did not do what it was
asked, so read the code before you read the counts.

**A file refused for time is named in the pass's errors, and a later pass tries it again.** The
cut of one file (reading it, parsing it, building its outline) runs in a pool of its own threads
under two limits. A file whose cut runs longer than `indexing.cut_deadline_s` is refused with a
`Parse timeout` error; a file that finds no free thread in the pool within `indexing.cut_queue_s`
is refused with `Parse queue timeout`. Both appear in `result.error_texts` and leave the status of
the pass as it is, like any other file the parser refused. After `Parse timeout` the same content gets
three attempts in all, and the error counts them; then the file waits until it changes or a newer
engine cuts its format differently. The cut is told to stop, and one deep in a single long call hears it
only when that call returns: until then it keeps its thread and its file is not taken again; the folder's pass, stopping its watch,
`remove_folder` and `forget_folder` are no longer held by it. A handful of such files on a large
corpus is a reason to look at those files, not at the engine; many of them at once is a reason to
read `steps` in the engine's `/api/v1/health` (see its health page) before raising either limit.

**A removal and a `deep_index` over overlapping paths never run together.** The second call is
refused in its own answer, before any operation starts: `remove_folder` answers
`deep_index_running`, `deep_index` answers `removal_running`, each with the `operation_id` of the
one in the way. Nothing is removed or indexed; wait for that operation to end and call again.
Overlapping means inside the folder, over it, or the folder itself.

`cancel_operation` stops cleanly and keeps whatever was already done.

### Paths are the engine's, not yours

The engine may run on another machine or inside a container, and it reports paths as **it** sees
them. When a path from a hit does not resolve on your disk, `fetch_file(path=…)` pulls the file
from the engine rather than leaving you to work out the mapping. It refuses the names of keys and password files [listed above](#names-of-keys-and-passwords-the-engine-refuses). And every call that takes a
folder wants the path exactly as `list_folders` reports it — not the one you would type.

**A path that does not start at a root is refused by name, and nothing is read or changed.** The
answer carries `status: "error"`, `error: "path_not_absolute"`, the `tool`, the `argument`, the
`value` you sent and a `message` saying why. Three forms are refused: a relative path (the engine
would read it against a working directory you cannot see), a path starting with `~` (the home of
whoever typed it, and the engine may run on another machine), and a path starting with a variable
left unexpanded — `$NAME`, `${NAME}` or `%NAME%`. Nothing is expanded for you; write the full path
from the root. A `$` or `%` elsewhere in a path is an ordinary character. The one place a relative
value is allowed is the `folder` filter of `search`, where it is read as whole path segments
(`addons/max` matches `/x/addons/max/y`); even there `~` and a leading variable are refused. This
applies to every tool that takes a folder or file path, and to `reveal` and `supersedes`.

### Two versions of one thing are two worlds with one set of paths

Indexing two releases of the same library, framework or product is a normal and useful thing to
do. What it costs is that **a question about either matches both**, and nothing in the answer
marks the difference: file paths repeat, symbol names repeat, prose repeats. On such a corpus one
broad question returned eight hits with five from the release that was not the subject; two of the
eight were the same chunk in both, one identifier apart, scored 0.000013 apart.

There is no ranking fix for this, because both hits are honest. The corpus-side remedy is to make
the difference nameable before anyone asks:

```python
mcp__<engine>__update_folder(path="/corpus/lib-2.0", groups=["current"])
mcp__<engine>__update_folder(path="/corpus/lib-1.4", groups=["legacy"])
```

After that a query can say which world it means — `groups=["current"]`, or
`exclude_groups=["legacy"]` — instead of relying on whoever reads the answer to check the path.
Tagging is a search-time label, so it takes effect immediately and costs no reindexing.

**The same applies to any pair the corpus holds twice**: a vendored copy beside the original, a
fork beside upstream, a generated tree beside its source. If two folders can answer the same
question and only one of them should, that is what group tags are for.

## Retiring material that should stop surfacing

Archived plans, superseded designs and deprecated docs keep answering queries long after they
stopped being true. `forget_document` hides one from search **without touching the file on disk**.

```python
mcp__<engine>__forget_document(path="/path/to/archive/old_plan.md",
                               reason="superseded by the 2026 rewrite; kept for history")
```

The file node is marked, and the mark — reason included — cascades to every node indexed from
that file: its chunks, the text the extractor laid for it, and the chunks and outline `deep_index`
built from it. Search excludes
them by default; `include_forgotten: true` on `search` brings them back into the answer. You can
still open the file directly, and the audit trail can find it again.

| Someone says | What it means |
|---|---|
| "why does this old doc keep coming up" | stale — hide it |
| "this is out of date" / "deprecated" / "we removed that" | same |
| "we archived that plan, it should not surface" | same |
| results keep coming from an `*_archive/` path | worth proposing proactively |

**Related calls:** `forget_folder(folder, reason)` hides a whole subtree in one go;
`restore_document` and `restore_folder` undo either; `list_forgotten_documents` shows the audit
trail with the reason and the time.

**Read `status` in the answer; a call can end before the work does:**

| `status` | What it means |
|---|---|
| `forgotten`, `restored` | done. If the file was being written at that moment, `message` says that whatever the write adds follows by itself |
| `partial` | `nodes_left` records were not reached; make the same call again |
| `in_progress` | the work is longer than one call and goes on. The same call later tells the outcome |
| `no_match`, `not_forgotten` | nothing to do: the file is forgotten already or unknown, or it was not forgotten |

`partial` comes from the two document calls. The folder calls count the files being written at that
moment in `still_written`; those finish by themselves.

**Write the reason for the person who finds it in a year** — same discipline, and the same
worked examples, as for correcting a memory: [memory](memory.md) § Write the reason.

**Forgetting is bound to the path, and only a restore undoes it.** The file stays forgotten when
it is edited, re-indexed, `force_reindex`-ed, or deleted and written back under the same path —
which is how sync tools often save — so there is nothing to re-run after any of these. Calling
`forget_document` again on a forgotten file answers `no_match`, and that is correct: it is
already forgotten. Two things do end it. Moving the file to a new path makes a new document that
is visible like any other, and `remove_folder` removes forgotten files along with the rest.

**And do not forget a document you have not read** — "looks old" and "is superseded" are
different claims, and only one of them survives someone asking why the answer disappeared.

## Bringing material onto the engine

Indexing needs the material to be on the machine the engine runs on, which is not always the
machine you are on. For source you do not have yet, the engine can fetch and track it itself:

```python
mcp__<engine>__git_clone(url="https://…/project", branch="main", depth=1)   # shallow by default
mcp__<engine>__git_pull(path="/path/on/the/engine")                          # fast-forward only
mcp__<engine>__git_fetch(path="/path/on/the/engine")
mcp__<engine>__git_status(path="/path/on/the/engine")                        # branch, ahead/behind
mcp__<engine>__workspace_browse(path="/path")                                # what is on the node
mcp__<engine>__list_workspace_folders()                                      # watched folders, git-aware
```

**`git_clone`, `git_pull` and `git_fetch` are long jobs too.** Each returns an `operation_id` and the
git process keeps running on the engine; collect the outcome the way § Long jobs run in the
background describes. The outcome carries `status` (`success` or `error`) and git's output, cut to a
fixed size. Cancelling the operation stops the git process. A second clone of the same target asked
while the first is running gets the first one's `operation_id` instead of starting another.

**A clone is not an index.** Fetching a repository puts files on the node; the engine only answers
about them once `index_folder` has *finished* — the call starts a pass and returns, and a query
sent while it runs comes back partial and looks complete (§ Long jobs run in the background). The reverse trap costs more: a watched clone that nobody pulls
answers confidently from the state it had when it arrived — the index is fresh, the source is
stale, and nothing in the answer says so. `git_status` is what tells you which.

## When the index and the disk disagree

An index can fall out of step with the files it was built from, and the symptoms read as engine
faults: a hit pointing at a line that has moved, material plainly indexed that never matches by
meaning. What to read in each case, and which operations change state rather than report on it,
is in [admin](admin.md) — it is not repeated here.
