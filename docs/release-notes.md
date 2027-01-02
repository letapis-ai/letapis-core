# Release notes

**After an update you run nothing by hand,** unless the section of that version says so. When folders have to be read again, the engine does it by itself.

**Settings.** Keys are added and retired between versions. At start the engine names in its log the keys of your `config.yaml` it did not take. The sample is [config.yaml](../config/default/letapis/config.yaml).

## 27.102.2

Press **Update** in the panel. Your settings, folders and licence stay as they are.

**Update the plugin as well.** Claude Code does it by itself only if you turned auto-update on for the `letapis` marketplace:

```bash
claude plugin update letapis@letapis
```

Plugins up to 26.1228.1 describe tools and parameters that this engine does not have, such as `deep_index` and `scope_id`, and your assistant loses a call on each.

### What is new

- **`blast_radius` lists declarations without a body.** A trait method in Rust, an interface method in Go and TypeScript, a protocol method in Swift and a pure virtual method in C++ are among the definitions, each with the type it belongs to.
- **With `scope`, the definitions in other types are always listed,** in `other_definitions`.
- **`blast_radius` opens `.mdx` files** and says how many of them contain the name.
- **Search names the function or section** for a piece of a `.mjs`, `.cjs`, `.mts`, `.cts`, `.cxx`, `.hh`, `.hxx` or `.htm` file.

### What happens after you update

Files with these eight extensions are read again. Until that is done, search answers from the pieces it already has.

### What the engine tells the licence server

The engine sends its version number when it renews the licence: at every start, at a login and before an update. See [licence.md](licence.md#living-with-it-afterwards).

## 26.1231.2

**The engine is rewritten from the ground up.** It is the same letapis-core: the same name, the same row in the panel, the same `config.yaml`, port, tools and licence. Your assistants' settings stay as they are. Inside, it is one small program written in Rust in place of a large bundle.

Press **Update** in the panel. Before you do, look at the next section: Qdrant must be new enough. After it, update the MCP proxy too: `git pull` in its clone, or update the plugin. If one proxy serves all your sessions, restart it.

### Before you update

**Qdrant 1.21.0 or newer.** With an older one the engine does not start, and the panel brings the previous version back. See which one you have:

```bash
curl -s http://127.0.0.1:3131/api/v1/health | grep -o '"qdrant_version": *"[^"]*"'
```

To update it, follow [updating.md](updating.md). Do not skip minor versions.

### What is new

**Small and light**

- The program takes 61 MB on the disk; the previous one took 258 MB.
- It needs a fraction of the memory. On our server with 145 folders it holds under 0.5 GB while it reads them all; the previous one held 1.6 GB.
- It starts in seconds, and answers other questions while it reads a large folder.

**Search finds more**

- **Ask about code in your own language.** Names and comments in code are English, so a question in another language often misses the file. `search` now takes the same question in English too, in `query_en`, and your assistant fills it in by itself. On 180 questions about code asked in Russian, the file needed was missing 19 times instead of 41.
- **More of the right places.** The engine looks four times wider in the index before it chooses, so a good match is lost less often in a large one.
- **Several places in one file.** A found file names up to two more places in it, with their lines and sections, in `also_at`.
- **Fewer good files cut off.** The end of an answer is trimmed only when the best match is certain.
- **It says what fills a folder.** Ask how far a folder is read, and the answer names the kinds of files and the files that take the most room in the index, so you see what to shut out.
- **It says what it could not do.** A folder that is still being read, a part of the search that failed, a parameter that changed nothing, a folder that is not in the index: each is named in the answer.

**Code is cut where it makes sense**

- A comment above a function stays with that function, and a long function is cut between statements, not in the middle of one.
- 26 kinds of code and markup are cut by their own structure, among them Python, JavaScript, TypeScript, Go, Java, PHP, Rust, Swift, C, C++, C#, Ruby, SQL, YAML and TOML.

**Who calls this function**

- `blast_radius` tells a call from a mere mention more strictly: a loop variable or a parameter of the same name is no longer listed as a reader.
- It finds keys with a dot, a dash or non-Latin letters: names of settings, events and records in a registry.
- It follows the links of Odoo, Spring, Magento, SAP Commerce and Tauri, where a method is called by its name in markup.

**Documents and books**

- PDF, Word and other documents are read by a separate program, [letapis-extract](https://github.com/letapis-ai/letapis-extract). It is optional: everything else works without it. If you want documents in search, install it, start it, and name it in `config.yaml`:

  ```yaml
  reading:
    url: http://127.0.0.1:8100
  ```

- It reads PDF, Word, Excel, PowerPoint, old `.doc`, `.xls` and `.ppt`, LibreOffice, Apple Pages, Numbers and Keynote, EPUB, Kindle and DjVu.
- In a book the answer names the chapter and, where it is known, the page.

**Passwords stay out of search**

- More ways to write a password into the settings of an agent are recognised, such as `sshpass`, `curl -u name:password` and `mysql -ppassword`.
- A document whose name is only a word about passwords, `passwords.pdf` or `secrets.xlsx`, is not read.

### What happens after you update

- **Folders and their rules, what you have forgotten, your settings, memory and licence come over by themselves.** Settings that have no meaning any more are listed in the log at the first start.
- **All folders are read again.** Vectors that were counted before are taken from the previous index, so your model counts only the rest. On a large set of folders it still takes hours. Search answers meanwhile, and names the folders that are not finished in `folders_partial`.
- **PDF and Word files are found only with the extractor.** The previous version read the simple ones by itself. Without the extractor they are not in search; connect it at any time, and they come back by themselves.
- **You need free disk space,** about as much as Qdrant takes now: the previous index stays, so that you can go back.

### What is gone

`deep_index` and the tools for research findings. A book stays in search as an ordinary file, with its chapters and pages. Research made before remains in the previous index.

### Going back

If the engine does not come up, the panel brings the previous version back. To go back later:

```bash
~/.local/letapis-core/letapis-current/Contents/MacOS/letapis update --rollback
```

Then press **Restart** in the panel. The previous index is as you left it; files changed since are read again.

## 26.1228.1

Update with the **Update** button in the panel. No reindex and no config change are needed. Three things may need your attention.

### 1. Keys and tokens kept in service folders: check them and change them

**Who this is about.** Anyone whose watched folder holds `.git`, `.ssh`, `.aws`, `.gnupg`, `.kube` or a tool's token file, at any depth, or holds a link into one. A watched home folder or a dotfiles repository is the usual case.

The earlier version read these files into search and sent their text to the embedding model. It skipped what lay inside `.git`, unless a link led there. `fetch_file` handed any of them, `.git/config` included, to whoever asked for the path.

**How to check.** On macOS or Linux, run this in each watched folder (your assistant names them with `list_folders`):

```bash
find . \( -ipath '*/.ssh/*' -o -ipath '*/.aws/*' -o -ipath '*/.gnupg/*' -o -ipath '*/.kube/*' \
  -o -ipath '*/.docker/config.json*' -o -ipath '*/.config/gh/*' -o -ipath '*/.config/gcloud/*' \
  -o -ipath '*/.config/hub' -o -ipath '*/.config/doctl/config.yaml*' -o -ipath '*/.config/rclone/rclone.conf*' \
  -o -ipath '*/.azure/accessTokens.json*' -o -ipath '*/.azure/msal_token_cache.*' \
  -o -ipath '*/.azure/service_principal_entries.json*' -o -ipath '*/.m2/settings*.xml*' \) -not -type d
find . -type l -exec ls -l {} +
find . \( -path '*/.git/*' -o -path '*.git/*' \) -name config -exec grep -lE '://[^/ ]+@' {} +
```

The first command lists the files. The second lists the links: look for one that leads into a folder above. The third lists git repositories whose remote address may carry a token.

**What to do.**

1. Update. The first pass of the new engine, which it makes when it starts, takes these files out of search.
2. Change the keys and tokens in the files you found. A token in a remote address counts if anyone could ask your engine for that file.
3. If you ran `deep_index` over such a place, run it again with the same `scope_id`: a research scope keeps its text until then.

The engine now refuses these places whatever the file is called, and no setting opens them. To have a harmless file from one of them in search, keep a copy outside. The list is in [corpus.md](../skills/letapis/references/corpus.md#names-of-keys-and-passwords-the-engine-refuses).

### 2. Passwords written into the settings of your agents and editors

**Who this is about.** Anyone who keeps a password or a token written out in `.codex/config.toml`, `.mcp.json`, `opencode.json`, `.claude/settings.json` or the like, inside a watched folder.

The earlier version read these files into search, so an assistant could find the password there.

**How to check.** In each watched folder, list the files that mention one. The command prints names only:

```bash
find . \( -name config.toml -path '*/.codex/*' -o -iname '*mcp*.json' -o -name 'opencode.json*' \
  -o -path '*/.claude/settings*.json' -o -path '*/.vscode/settings.json' -o -path '*/.gemini/settings.json' \
  -o -path '*/.continue/config.*' -o -name '.aider.conf.yml' \) -type f \
  -exec grep -liE 'password|token|secret|api[_-]?key|authorization|://[^/ ]+:[^/ ]+@' {} +
```

**What to do.** Change the passwords you find written out, and put a reference to an environment variable in their place. After the update the engine does not read such a file, and its first pass takes its text out of search. A file that names variables is read as before. So is every other file: **a password copied into a note, a script or a document is not recognised.**

The engine also leaves out, whatever they hold, the files programs write their logins into (`auth.json` of Codex and OpenCode and the like), `.gitconfig` and shell history files.

### 3. A misspelt or extra argument is refused: run your own scripts once

**Who this is about.** Anyone with a script, a program or an automation that calls the engine's REST API, or passes fixed arguments to its tools.

A call with an argument the tool does not have does nothing and names it.

**How to check.** Run each script once and look for `"error": "unknown_argument"` in the answer, or `"error": "unknown_settings"` from `index_folder`, `update_folder`, `remove_folder` and `force_reindex`. The HTTP status is still 200, so a script that checks only the status will not notice.

**What to do.** Remove the argument or fix its name. The answer lists what the tool reads in `known_arguments` or `known_settings`, and `unknown_argument` suggests the name you may have meant.

### Memory keeps hidden folders to itself

Memory tools, links between records and saved findings leave out what lies in a hidden folder and what you have forgotten. To work with a hidden folder, name it in `reveal`, which the memory tools now take too. A recall limited to dates gives the newest records of the period.

### Search keeps what the reranker could not judge

When the reranker fails on some results, they stay in the answer, after the ones it accepted, and `hint` says how many and why. Read them too: they have no `rerank_score` because nobody judged them.

### A new memory record is compared with everything found

`ena_add_episode` compares a new record with all the candidates of its search. If the reranker judged only some of them, the answer has `checked: false`. A record with a lesson can take a few seconds longer.

### When the store does not answer, you get an error

The engine does not take the silence for "no such record". A memory file the store did not take is written down by the engine and tried again every minute, across restarts too. If `ena_add_episode` answers that the file is written, do not call again.

### A closed folder or a disconnected disk removes nothing

Records of files the engine cannot reach stay, and the answer names the folders in `folders_unreachable`. Renaming a file only in letter case leaves no old copy behind.

### Deleting files is lighter on a large corpus

The cleanup that follows reads only the records of that folder, not the whole store.

### The engine reads a document again when its extracted text is missing

This covers the text the extractor lays beside a document, after a folder is deleted and restored or `.letapis` is cleaned.

### Search says when half of it failed

Search looks by meaning and by words. When the search by words fails, `hint` opens with `Answered by meaning alone` and gives the cause. An exact name may be missing from such an answer, so ask again before concluding it is not there.

When words alone answer, each file stands in the answer once, and `limit` counts files.

A search narrowed to a folder or a group says in `hint` when a file there is still being indexed. What each line means is in [response.md](../skills/letapis/references/response.md#hint--read-this-before-the-results).

### Deleting many notes does not hold up other edits

Edits to other files are found right away, also after you delete a whole folder of notes. What memory kept from the deleted notes leaves it a few seconds later. Put a note back, and it is in memory again; what you have forgotten stays forgotten.

### A folder you add is read even when the system sends no file events

The engine reads the folder, keeps asking the system for its events, and until they come looks through the folder for edits now and then. While a folder has not been read yet, `list_folders` shows `not_walked` with the reason: zero files there does not mean it is empty. `file_events` in `/api/v1/health` says how many folders get no events: [health.md](health.md#the-file_events-row).

## 26.1226.1

**Update, then check whether the earlier version had read any of your keys or passwords.** It could take some of them for ordinary text. Such a text stood in the index, was sent to the embedding model, and could turn up in what your assistant found. The update takes it out of search. The key or the password itself you have to change.

1. **Update the engine**: press **Update** in the panel. When the engine starts again, it goes through every watched folder by itself and removes what it no longer accepts.
2. **Look for files that could have been read.** On macOS or Linux, run this in each watched folder (your assistant names them with `list_folders`):

   ```bash
   find . \( -type l -o -iname '.env*' -o -iname 'credentials*' -o -iname '*secret*' -o -iname 'id_*' \
     -o -name '.pem' -o -name '.key' -o -name '.credentials' -o -name '*.env' -o -name '*.p8' \
     -o -name '.pgpass' -o -name '.htpasswd' -o -name '*.tfvars' -o -name '*.ovpn' -o -name 'kubeconfig*' \
     -o -name '.git-credentials' -o -name '.my.cnf' -o -iname 'service*account*.json' \
     -o -iname 'password*' -o -iname '.password*' \) \
     -not -path '*/node_modules/*' -not -path '*/.git/*' -exec ls -ld {} +
   ```

   The earlier version read four kinds of them:
   - a link (`->` in the list) that leads to a key or a file of passwords, directly or through another link;
   - a known name with capital letters in it: `.ENV`, `Credentials`, `Secrets.yaml`. The same names in small letters were refused already;
   - a file called just `.pem`, `.key`, `.secret` or `.credentials`, with nothing before the dot;
   - a usual name that version did not know: `.env.prod`, `prod.env`, `credentials.json`, `password.json`, `.pgpass`, `server.p8`, `id_ed25519_work`, or a copy such as `id_rsa.old`.
3. **Change the keys and passwords in the files you found.**
4. **Open your `config.yaml` and look at `reading.parsers`.** If it has `".key": extract`, remove that and restart the engine: with it, every `.key` file in your folders goes to the extractor, private keys included. If the extractor runs on another machine, change those keys.

   **You had that line once and have already removed it?** The keys went out while it stood there, so change them too if the extractor is on another machine.

**The engine goes by names, so keep passwords out of files with ordinary ones.** It now knows the usual names of keys and password files and refuses files with those names; the list is in [corpus.md](../skills/letapis/references/corpus.md#names-of-keys-and-passwords-the-engine-refuses). A password in `notes.txt` or `config.yaml` is still read as text. The best place for such a file is outside the watched folders. If it has to stay, add its name to `indexing.exclude_patterns` in `config.yaml`, restart the engine and ask your assistant to run `cleanup_orphaned_files`.

**Excluding a file takes it out of search only.** `fetch_file` still gives an excluded `config.yaml` to whoever asks for its exact path. Only moving it out of the watched folder prevents that.

**Research scopes are cleaned separately.** A scope is what `deep_index` builds when an assistant studies a book or a folder in depth. If you never asked for that, skip this. `list_research_graphs` shows the scopes and the `source_path` each was built from. If a scope covers a file you found in step 2, run `deep_index` again on the folder where that file or link lies, with the same `scope_id`. The answer says in `secrets_removed` how many such texts it took out. `secrets_removed_from` names them. If the link is listed in `.gitignore`, a run on the folder passes it by: run `deep_index` on the link itself. If the answer has a `files_unchecked` above zero, the disk did not let the engine look at that many files, and their text is still in the scope: run it again when they can be read. If the run ends with `Permission denied`, the folder holds a link into a closed folder, or a folder whose files cannot be opened. Open the access or remove the link, then run it again.

### More keys and password files are recognised

The engine refuses `.env` with any ending, every `*.env`, `credentials`, `secrets` and `passwords` with the extension of a data file, private SSH keys under any suffix, and the password files of common tools. Documents and code with similar names, such as `credentials.md`, are read as before.

**Some files with nothing secret in them leave the search too.** The engine cannot tell them by the name: every `*.tfvars`, `kubeconfig`, a `*.env` with plain settings, a `password.json` from test data. No setting brings them back. If you need one in search, rename it, or keep a copy under another name.

**Templates are read, `.env.example` among them.** It used to be refused, while `.env.sample` and `.env.template` were read. If real passwords stand in a `.env.example` of yours, move them out before you update.

A link is now judged by every name it leads through. Other links are read as before.

`fetch_file` refuses the names on the list too. It used to hand out `.env` or `secrets.json` to whoever asked for the path, so if other people or machines can reach your engine, change what those files hold.

In the answer of `get_indexing_progress` for a folder, `skip_reasons` counts the links that were refused under a new word, `leads_to_a_secret`.

### Keynote documents are found by search

This needs an extractor that reads `.key`; `letapis-extract check` prints what yours reads. No line in `reading.parsers` is needed. The engine tells a Keynote document from a private key by its content and sends only the document.

The documents already in your folders are taken when the engine starts. One that is still in iCloud has to be downloaded first. One called `master.key` or `production.key` has to be renamed, because these names are on the list.

### A folder that waits for the embedding model says so

A pass that stood in line for the model looked like one that hung at the same percentage. Now `phase` in `list_operations` and `get_operation`, and `status` in `get_indexing_progress`, read `waiting_for_embedder` while its calls wait and `embedding` while the model computes one. `list_folders` shows the same word in `last_run` when you ask with `folder` or `full=true`.

If you read `get_indexing_progress` from a script: a folder that waits and has no pass on record now answers with `path` and `status` alone, where it answered `not_found`. The call no longer takes `scope_id`, which never changed the answer; follow a `deep_index` with `get_operation` and the id it returned.

### The engine notices when file events stop

The system can stop telling the engine about edits, and then saved files are missing from search. The engine now checks once a minute, opens a new subscription by itself and walks the folders for what was missed. You do not have to restart it. A missed edit is usually found within a few minutes; while the event service of the system does not answer, it can take up to an hour.

`dependencies` in `/api/v1/health` has a new row about this, `file_events`: [health.md](health.md#the-file_events-row).

### A very large file no longer holds up the others

A table or an export with more than a million characters of text could keep the whole folder waiting for hours. Such a file is now embedded apart, one at a time, and the other files are found meanwhile.

**It starts over when the engine restarts.** If you switch the computer off every evening and the file needs longer than a day, it is never finished. Ask your assistant to call `list_folders`: `heavy_files` names the file and says in `about` how long it still needs. Leave the computer on until it is done, or exclude the file: the same entry of `heavy_files` has the ready call for that, under `exclude`.

The limit is `indexing.heavy_file_chars`; 0 turns this off. `skip_reasons` counts such files as `queued_as_heavy`. While one waits or is computed, `list_operations` shows it with `detail.trigger` `heavy`. `cancel_operation` stops it, but what was computed is lost, and the file comes back with the next pass over the folder; to keep it out, exclude it.

### A shortened file leaves nothing behind in a research scope

When the target of a link became shorter, a second `deep_index` left the end of the former text in the scope. It is now removed.

## 26.1225.3

**Update your Qdrant to 1.21.** The engine now keeps the field indexes of your collection on disk instead of in memory. On a collection of a million points Qdrant went from 3.8 GB of memory to 2 GB.

There is nothing to do for the indexes themselves. On the first start the engine moves them to disk and adds one new index, in the background: from seconds to a couple of minutes on a collection of a million points or more. Search answers all that time. A file you save meanwhile is indexed when the work is done. A field that could not be finished is named in the log and tried again at the next start.

Update Qdrant first, then the engine: 1.21 is what keeps search fast with indexes on disk. [updating.md](updating.md) has the steps.

### A file or a memory record is not left out of search after a refusal

When the embedding model is restarting or overloaded, or the store refuses a write, the engine now comes back to the file or the record by itself. The pause between tries grows, and the wait survives a restart. Before, such a file could stay out of search until its folder was walked again or the engine restarted.

### Unusual files no longer stop the engine

A markdown note with hundreds of nested quotes or lists, or a YAML file nested as deeply, could end the engine's process, and it met the same file again after the restart. Such files are now indexed. If the header of a note is nested deeper than 30 levels, the note is indexed without its header.

### Search answers while folders are being indexed

A very large Python file, a damaged Python or C++ file, or a start with many watched folders could hold every search for seconds or longer. Search now answers while they are worked on.

### A damaged list of folders does not empty the index

The engine keeps the list of watched folders in `watches.json`. If that file was cut short or lost, the engine took every indexed file for abandoned, and the hourly cleanup removed them all. Now the engine deletes nothing and does not write over the file. Calls that need the list answer `registry_unreadable` and say what to do, and `folders` in `/api/v1/health` says it too. Once you mend the file, the engine takes the folders up again without a restart.

A rule or a tag sent as one string, `"file_patterns": "*.md"`, is taken as a list of one.

## 26.1225.1

**You can connect the document extractor with this version.** It is a separate program that reads PDF, Word, Excel and PowerPoint files for the engine; [ONBOARDING.md](../ONBOARDING.md#11-pdf-word-excel-and-powerpoint--optional), step 11, sets it up. Updating changes no setting and reindexes nothing. Without an extractor one thing changes: a renamed or moved folder is picked up within about ten minutes even when files around it keep changing.

### One MCP proxy for all sessions, if you want it

The proxy can now run as a single service that your clients reach by address, instead of one process for every session. Nothing changes unless you switch: an existing setup keeps working as it is. The steps for macOS, Linux and each client are in [ONBOARDING.md](../ONBOARDING.md), step 9.

The proxy also installs now on a machine that has no suitable Python of its own: `uv` could pick Python 3.15, for which some dependencies have nothing prebuilt.

### A document is found as soon as it is read

The engine takes the text the moment the extractor lays it; what remains is the time the embedding model needs, seconds for a short document and longer for a book. When hundreds of documents are read at once, a file you save does not wait behind them.

Renamed and moved folders are picked up by a pass over the folder. Events do not put it off for more than ten minutes; a folder that is being indexed at that moment is waited out first.

### `extensions` searches inside PDF, Word, Excel and PowerPoint

`extensions=["pdf"]` finds the words of a PDF the extractor has read. The same goes for the other formats.

### Forgetting a document hides the captions of its pictures too

`forget_document`, `restore_document` and `forget_folder` cover the whole document: its text and the captions of its pictures.

Search takes from `.letapis/<file name>/` only what the extractor laid there: `index.md` and `fig_<number>.md`. A note of your own put into that folder stays on the disk and is not found.

## 26.1224.1

**Connect the document extractor only to this version or a newer one: an earlier engine with `reading.url` set can delete the repositories you cloned through it, `~/.letapis/workspace`, so clear that setting before going back to an earlier version.**

Without an extractor there is no setting to change. PDFs already in the index are cut again once, on the next pass over their folder. `ena_get_context` no longer takes `max_depth`; a call that still sends it is answered as if it did not.

### Documents are read by the extractor, and none is dropped in silence

With `reading.url` set, the engine asks the extractor which formats it reads and hands it those files. Formats the engine opens itself stay with it: text, `.docx`, and a PDF in which every page has text and none has a picture. A PDF with an empty page or a picture goes to the extractor. To hand over a format the engine reads itself, name it in `reading.parsers`, for example `".docx": extract`.

The text is laid beside the document, in `.letapis/<file name>/index.md`, and search returns it under the document's own path. The engine needs write access to the folder, and the text goes when the document does. In a git repository, list `.letapis/` in `.git/info/exclude` rather than in `.gitignore`: `deep_index` on a folder follows that folder's `.gitignore` and would skip the texts.

A file that could not be read waits, and the wait survives a restart. When the extractor comes back, or a reader for the format appears, the engine sends the file itself; you do not reindex. While a changed file waits, its former text keeps answering.

### `/api/v1/health` and `get_embedding_errors` say what is waiting

`dependencies` has a new `extractor` row: `state`, a `note` with the cause, the `readers` and `unavailable_readers`, how many files are `waiting` by reason, how many were `sent`, and how many are `out_of_reach`. Without an extractor the row says `off`.

`get_embedding_errors` and the `gap` block have a new reason, `waits_for_the_extractor`. It asks nothing of you: `error` says what the file is waiting for now. When a person has to act, the file carries `what_to_do`. If you match the list of reasons in a script, add the new one. [health.md](health.md) describes every field.

### A hit says which chapter it is from and which pages nobody read

For a PDF read by the extractor, `structural_context` names the chapter from the document's bookmarks, and `get_research_structure` builds its tree from them. When some pages gave no text, a hit carries `pages_unread`: how many, of how many, and why. Nothing on those pages is in the index, so finding nothing there proves nothing. `get_research_structure` gives the same count per document.

### Forgetting a document takes its text with it

`forget_document` and `restore_document` now cover the text the extractor laid, and answer with `nodes_left`: how many records the call did not reach. Two statuses are new. `partial` means call again to finish. `in_progress` means the work is longer than one call and goes on; the same call later tells the outcome. A file being written at that moment is hidden at once. The folder calls answer `in_progress` too, and count the files being written in `still_written`.

### A file that runs out of time is tried three times

A file refused with `Parse timeout` is taken again on later passes, three attempts in all on the same content. After that it waits until the file changes or a new version of the engine cuts that format differently. The error names the attempt. The cut is now told to stop, so its thread is usually free again soon. Before, such a file was tried on every pass without end.

### The timeline in memory is read from dates

`ena_walk_timeline` and `include_causal` now work out what stands before and after a record from its date and its projects, at the moment you ask. A record added with an earlier date, or one that was forgotten, no longer leaves a gap. These are neighbours in time; one did not necessarily lead to the other. A page too large to be served whole is refused with the limit named. `isolated` in `ena_hygiene_scan` now means a record with no project, or the only one in each of its projects.

### The engine keeps answering while it works

Walking a large folder and cleaning up after deleted files no longer hold up search. Large text files are cut in one pass, and a long PDF no longer keeps every page in memory while it is read.

## 26.1217.2

The call map reads more of what your code says, and its answers say where each link came from. A name used as a value now counts: in Python the value passed as a keyword argument and the value of a default parameter, and in TypeScript and JavaScript the value of a default parameter, are reported as reads of that name, so a lookup no longer misses a use that hides inside a call or a signature. Every row of `callers` may carry `via`, the labels of the edges behind that row: an impex import writes `translator=`, `processor=` or `cellDecorator=` and the class it names arrives labelled, while a call written in code carries no `via` at all.

Impex reading covers `cellDecorator=` beside the two modifiers above: the decorator class reaches the map like any other named class. Scripts embedded in an import or in a process definition stay unread, and the answer now says why: the Groovy reading takes `.groovy` files, and markup hands it nothing.

The `spring` and `hybris` readings judge a tag by the namespace it stands in. A document whose beans namespace is bound on a wrapper root answers the same edges as the flat form of the same document, and a tag of a declared foreign vocabulary no longer yields a key from inside a recognised one.

`list_folders` names the extensions the call map reads under `parsers.map_reads`. An absent key means the answer carries no table, not a declared absence.

Nothing here needs action from you: the answer fields only grow, and the readings keep their names and settings.

## 26.1217.1

A SAP Commerce tree and a pure Spring project now have readings of their own, and the folder says which one it wants. Set `parser="hybris"` on a SAP Commerce tree: the map answers bean keys from Spring markup and Java annotations, plus hybris process definitions (`bean="…"` on an `<action>` under the processdefinition namespace) and imports — the `springId` column, `bean='…'` attributes, `getBean("…")` strings, and the classes named by the `translator=` and `processor=` modifiers. Set `parser="spring"` on a pure Spring project: beans, aliases and reference forms under the beans namespace, and the annotation keys in Java. Under either parser the answer carries `registrations` and `named_at` as before.

Under `parser="spring"` a process definition or an `.impex` file yields no edges and declares a refusal naming `hybris`, so a folder still set to the old name learns which reading answers it. Without a lens, an `.impex` file opens saying it reports nothing. The name is never inferred from file content, and `list_folders` lists what this engine knows under `parsers.lenses`.

## 26.1216.1

Java and Groovy need neither a setting nor a re-index: both join the call map as the engine updates,
and lookups answer on them at once. The lens for hybris trees is a choice per folder: the folder is
read with `parser="spring"` when it is updated, and the name is never inferred from file content.

### Java and Groovy join the call map

A lookup for a name written in a `.java` or `.groovy` file now answers with edges. Both
extensions leave the `unread` list of `blast_radius`: definitions, calls, reads and mentions in
those files are extracted the way Python and Rust files are.

In Java a lookup sees, among other things: the left operand of `instanceof` still yields the calls
inside it; the generic arguments of a creation site are reads of those types; a qualified method
reference `Outer.Inner::method` reads its receiver segments and the name after `::` as a read; the
body of an enum constant is walked under the enumeration's scope; an interface constant, implicit or
explicit `static final`, counts as a definition scoped to the interface; an annotation element
declaration counts as a definition; a type parameter bound is read while the parameter name binds
like a local. A wildcard import `import x.y.*` names a namespace and yields no edges.

In Groovy the reader takes class, interface, enum, trait and constructor declarations, methods and
top-level `def` functions, and the calls they hold — a paren-less call such as `log.info "x"` counts,
as does a call through safe navigation, `obj?.method()`. A key quoted inside a script,
`getBean("k")`, surfaces as a named key. A member reached by a quoted name, `obj."foo"()`, yields
no edge: the reader records that form as a refusal, and the object around it is still read. The
part of a file the grammar could not parse is declared in the answer's refusal instead of being
passed over in silence; what parses is read.

### A lens for SAP Commerce (hybris) trees

A folder set with `parser="spring"` reads the names a hybris tree wires services by. Under that
parser the answer carries two fields. `registrations` says what stands behind each bean key: the
class where the markup names one, the target bean for an alias marked `via="alias"`, and for a bean
under `parent=` or built by a factory the key itself with an empty class. `named_at` says where the
key is written. The key is a `<bean id="…">` or `<alias>` under the beans namespace with any prefix, a
`ref=` or `depends-on=` in markup, a `@Resource`, `@Qualifier`, `@Named`, `@DependsOn` or
`@Component` string in Java, the `springId` column, `bean='…'` attributes, `getBean("…")` strings
and the classes named by `translator=`/`processor=` modifiers in `.impex`, and the `bean="…"` on an
`<action>` of a hybris process definition; a process document under a wrapper inherits the
namespace declared on its ancestor. The `named_at` list caps at 200 entries and `named_at_count`
carries the full total.

What the lens leaves unread it declares: hybris' own `beans.xsd` dialect, the same `<beans>` root
describing DTO fields is a refusal rather than silence; a nameless `@Component` keeps the
container's naming convention out of the file; the code of a `#%` script is unread while a
`getBean("…")` key quoted inside it is read.

The skill page `skills/letapis/references/corpus.md` walks through the lens on a hybris tree.

## 26.1213.1

You do not need to change any setting for this release: `/api/v1/health` now names which failure
its embedding model has been giving, and the refusal record beside it carries an HTTP code.

### The health summary names the failure

The `embeddings` row of `/api/v1/health` carries a new `failure` field: which kind of refusal has
gone three in a row with no answer between. `errors` means the server answered that it could not
compute (500, 502, 504); `retry_later` means it is alive and asks to come back (503 `Loading
model` among them, 429, 408, 425); `no_answer` means nothing came back, a deadline ran out or the
connection dropped; `null` means no such row, including while the kinds mix. The word appears only
at the threshold that makes `state` `down`, so it never argues with the rest of the row, and the key
stands in the row always: an embedder that is `off` or never wired carries it as `null`.

For whoever decides on restarts: `down errors` — restarting is worth trying; `down retry_later` —
wait, a restart only delays readiness; `down no_answer` — restart only if your own check of the
process says it is not answering (the port refuses connections, or its `/health` does not answer),
and otherwise wait: a slow server under indexation looks exactly like a hung one. `last_refusal`
gained a `status`: the HTTP code the refusal came with, `null` when no answer arrived.
[health.md](health.md) describes every field.

## 26.1212.1

You do not need to change any setting for this release: the one new key has a default. What to look at:
the engine now keeps its own journal file (see below), `/api/v1/health` has a new `loop` block, and
`blast_radius` answers more often with a refusal or a note about files it did not read.

### The call map reads CUDA and HIP

`blast_radius` reads `.cu`, `.cuh`, `.hip`, `.hip.cpp` and `.hip.hpp` with the CUDA grammar. A
kernel launch `K<<<grid, block>>>(args)` is a call of `K`, so the callers of a kernel come back with the
file and line of the launch. Plain C++ is read as before. It also reads `.loom` files: functions and
their calls, by their `@` names.

### A file the engine cannot read is named, not skipped

When the files that carry the name have an extension no reader covers, `narrowed_by` lists that
extension with `carried_the_name: null`: the files were counted by extension and never opened, so
an empty `callers` list is not an answer about them. At most ten extensions are listed, with the
count of the rest.

### `blast_radius` refuses a hidden copy you did not name

With `folder` naming a hidden copy of a tree, or a directory inside it, and without that copy in
`reveal`, the answer is `status: hidden_folder_not_revealed`, with the path in `message` and `null`
in every list field. Name the copy in `reveal` and the same call answers in full.

### The engine writes its own journal

The engine's log lines go to `<data_dir>/logs/engine.log`: one file a day, rotated at midnight, the
last 7 days kept. The new setting `server.log_rotation_backup_count` (default 7, at least 1) sets the
number of days, and so the most the journal can take on disk. Routine lines (a fast store call, a
file skipped without reading) are written at the `trace` level instead of `debug`, so `log_level: debug`
shows the slow and the failed ones; set `trace` to see all of them.

### `/api/v1/health` counts event-loop stand-stills

The new `loop` block holds `enabled`, `stalls_total`, `worst_late_s`, `last_late_s` and `last_at`. The
count comes from the watch behind the `loop.stalled` log line and survives the journal being rotated;
`enabled: false` means `server.loop_stall_seconds` is 0. [health.md](health.md) describes the fields.

### The event loop does not read the disk for every file event

A burst of file changes used to make the loop ask the disk about each event; it now resolves the
ignore rules from the path alone, caches the directory checks, and hands the loop back between
batches of events.

### Git operations run in the background

`git_clone`, `git_pull` and `git_fetch` return an `operation_id` and keep running on the engine.
The outcome carries `status` (`success` or `error`) and git's output, cut to a fixed size. Cancelling
stops the git process, and a clone that was cancelled removes only the directory it created. A second
clone of the same target asked while the first runs gets the first one's `operation_id`.

### A watched folder whose root is gone keeps its rows

When the root of a watched folder is no longer a folder (a disk not mounted, a directory renamed),
a search answer keeps that folder's rows and names the roots in `folders_unreachable`; cleanup and
the verification pass skip it instead of deleting its rows and nodes.

### Memory

- `ena_get_context` takes `kinds`: `kinds=["lesson"]` returns only lessons. The filter is applied in
  the store before `limit` counts.
- The chain of a project's episodes is ordered by the date of the event, not by the order they
  arrived in. An episode written later about an earlier date takes its place between its neighbours.
- A research chunk that was not completely written no longer appears in search results, neighbours
  or graph walks.

## 26.1204.1

You do not need to change any setting for this release: both new ones have defaults. What to look
at: the excerpt under a file in a search answer is now the passage the reranker judged best, so it
may be a different chunk from the one you saw before, and a query takes longer (see below). To get the
old behaviour, set `search.rerank_chunk_pool: 0`.

### The reranker reads chunks, and the file shows the chunk that won

Until now the cross-encoder scored one excerpt per file, the one closest by embedding, so a file
whose answer sat in a later chunk was ranked by a passage that did not contain it. It now scores up
to `search.rerank_chunk_pool` chunks of the candidate files (the closest by embedding, 50 by
default) together with `search.rerank_bm25_chunks` keyword-matched chunks per query (5 by default).
A file is scored by its best chunk, appears once, and shows that chunk in `chunk_text`;
`rerank_score` is that chunk's score. `word_chunk_*` is now set against the chunk shown. Merging,
`chunks_matched`, the file `id` and what is stored did not change. With `use_reranker: false`, with
no reranker configured, or with `search.rerank_chunk_pool: 0`, a row shows the chunk closest by
embedding, as before.

Measured on LongMemEval (419 questions, same index, same reranker model, one run each):

| | recall_any@1 | recall_any@5 | recall_all@5 | recall_all@10 |
|---|---|---|---|---|
| 26.1203.1 | 0.8162 | 0.8616 | 0.5728 | 0.5871 |
| 26.1204.1 | 0.8520 | 0.8926 | 0.6348 | 0.6444 |

On a separate set of 63 questions over 207 project documents (plans, reviews, test protocols), the right file was first in 49 of 63 queries
instead of 40 (0.78 against 0.63), and in the top five in 60 instead of 57.

**Cost.** Scoring chunks is more work than scoring one excerpt per file: on our test stand, with one
query at a time, the median query took 2.5 seconds against 1.3 before (the slowest, 2.9). The pool of
50 was measured on a small corpus; on a much larger one, how much of the right file's chunks fall
inside it has not been measured.

### New settings

- `search.rerank_chunk_pool` (default 50): chunks offered to the reranker per query; `0` returns to
  one excerpt per file.
- `search.rerank_bm25_chunks` (default 5): keyword-matched chunks added to the pool; `0` adds none.

## 26.1203.1

You do not need to change any setting for this release: every new one has a default, and a config
that still holds the two removed ones loads as before. What to check: any script or agent call that
hands the engine a path starting with `~`, a variable or no root at all is now refused (see "A path
that is not absolute is refused by name" below). What to look at: `steps` in `/api/v1/health` shows
what the engine is working on and for how long.

### A hung file does not hold its folder

The cut of one file, which is reading it, parsing it and building its outline, now runs in a pool
of threads of its own, under two limits. A cut that runs longer than `indexing.cut_deadline_s`
(600 seconds), counted from the moment a thread begins it, is refused with `Parse timeout`. A file
that finds no free thread in the pool within `indexing.cut_queue_s` (300 seconds) is refused with
`Parse queue timeout`. A parser that never returns therefore cannot hold the pass of its folder,
stopping a folder's watch, `remove_folder` or `forget_folder`. The pass moves on, the refused file is named among
the errors of the pass (`result.error_texts`), and the next pass tries it again; a file that was
waiting for its vectors stays on the list of files owed one.

A hung cut cannot be stopped from outside, so it keeps its thread until it ends, and its file is not
taken again meanwhile. `indexing.cut_threads` sets the size of the pool; left unset it is
`index_max_files` plus 6, so a pass is never narrower than its own setting and six hung cuts are
borne before it narrows. The two limits are for a handler that never comes back, not for a slow
one; the defaults need no change on ordinary material.

### A big file does not hold the files beside it

A file that is cut goes into the next batch at once, whichever file of its group is ready first, and
the following files are taken while a batch is being written. A small file does not wait for a slow
neighbour, and a slow cut does not stop the pass. On a test folder of 28 small files and seven PDFs,
the small files took a median of 18.5 seconds from the start of the pass to being written, against
53 seconds in the previous release, and the whole pass was about 14 % shorter. The work in flight stays bounded by the
indexing and embedding settings.

### The engine keeps answering while a cut runs

A cut running in a worker thread holds the interpreter's lock, and the event loop gets it back only
when the thread yields. At start the engine shortens the interval between two such checks and raises
the thresholds at which the garbage collector runs a full collection, so a pass interrupts requests
less. On a test stand the longest `/health` answer during a pass fell from 3.82 to 0.23 seconds,
and the pass was not slower.

Two settings under `server` hold the values. `switch_interval_seconds` defaults to `0.0002`; `0`
leaves the interpreter's own `0.005`, and anything else must lie between `0.0001` and `0.05`.
`gc_thresholds` defaults to `[20000, 50, 50]`, three whole numbers (the first from 100 to 1 000 000,
the other two from 1 to 1000); `[]` leaves the interpreter's own. A value outside these bounds,
or a number that is not finite, is refused when the config loads, naming the bound. The engine writes
what it found and what it set as the log lines `process.switch_interval` and `process.gc_thresholds`
at start.

### The engine says how long each step took

`/api/v1/health` has a new top-level field, `steps`: what the engine is working on at this moment
(a cut of a file, a call to the embedding model, a call to the store, a call to the reranker), each
beside the time such a step usually takes, so a step that is slow today stands out. A step shown
without a usual time simply has too few finished runs to be compared with. Nothing is limited or
stopped by it. [The health endpoint](health.md) names every field.

The log carries the same measure. The `search.complete` line of a search now holds
`total_s` and the seconds of each step of the request as `<step>_s` fields, and the lines of an
indexing pass that run at debug level say where the time of a cut and of a batch went.

### A path that is not absolute is refused by name

A tool that takes a folder or a file on the engine's disk now refuses a path that does not start at a
root, before reading or changing anything. The answer has `status: "error"`, `error:
"path_not_absolute"`, the `tool`, the `argument`, the `value` sent and a message saying why. Three
forms are refused: a relative path, a path starting with `~`, and a path starting with a variable
left unexpanded (`$NAME`, `${NAME}`, `%NAME%`). The engine does not expand anything: `~` would mean
the home of whoever typed it, and the engine may run on another machine. A mistyped path is thus
told as such, not read as "nothing there". The one place a relative value is still read is the `folder` filter of `search`, where it
matches whole path segments; `~` and a leading variable are refused there too. The engine's stop and
abort routes are covered the same way. The route that returns a file's content cannot carry a refusal
at status 200 without it being taken for the file, so it answers with status 400 and the same body.

The proxy in the plugin passes such a refusal to the agent in the engine's words. Update the plugin
to the version published with this release to get that.

### Two settings that did nothing are gone

`embeddings.delay_ms` and `embeddings.idle_timeout_ms` are removed from the engine and from the
sample config: the engine had stopped reading them. A config that
still holds them loads and they have no effect, so you can delete them. [Embedding
settings](EMBEDDING_SETTINGS.md) no longer lists them.

## 26.1201.2

### Cleanup keeps answering while many files leave a folder

When a lot of files leave a watched folder at once (a branch switch, a deleted worktree copy, a
new ignore rule over a large directory), the cleanup that follows checks each file against the
removal set in constant time. The engine keeps answering requests during that pass. On a store
of 165,000 files with 20,000 to remove, the longest pause of the event loop is under a tenth of
a second, and the pass finishes in about six seconds. Which files are removed and which are kept,
forgotten files that left the disk included, is the same as before.

## 26.1201.1

### Indexing runs in even batches, and one scheduler owns the model

An indexing pass no longer sends one embedding request per chunk. It groups chunks into a batch
and writes them together with their vectors, and every call to the embedding model — from a pass,
an edited file or a research scope — goes through one scheduler with three lanes: `query` (a
search), `live` (a file just edited), `bulk` (a pass). A search always goes first, an edited file
follows it, and a pass gets a guaranteed share instead of either the whole model or nothing. Each
lane has its own deadline and queue limit; a call that cannot be answered in time is refused with
a name (`model_timeout`, `queue_full`) rather than piling up. `sender_workers` became a ceiling on
calls in flight rather than a fixed number of senders, and a file's own writes, its marking and
its deletion now run through one queue per file, so a batch cannot step on a deletion of the same
file.

The default `token_batch_size` is now 2048, and the budget of a single call moved to its own
setting, `call_batch_tokens` (default 8192). [Embedding settings](EMBEDDING_SETTINGS.md) says how
to choose both; a config whose window is larger than its call budget is refused at load, naming
both numbers.

A file that changes while its pass runs carries a generation stamp, and every read — a search or
an internal one — takes only the chunks of the file's current generation: an answer never mixes
old and new chunks of the same file.

`/api/v1/health` gained the ledger behind these moves. The `embeddings` dependency row used to
answer `unknown, but the service reports no liveness signal` forever; it now reads the calls that
actually reached the model — `unknown` until one has, `ok` while its last word was an answer,
`degraded` after one or two refusals in a row, `down` after three — with the backlog owed a vector,
each lane's depth and limit, the refusals and their last message beside it. [The health
endpoint](health.md) names every field of the answer.

### A search row names the chunk the words matched

When the keyword half of a search matched a file, the row showed an excerpt chosen by the merge
and the matched chunk's text came through only as a count. Such a row now also carries
`word_chunk_index` and `word_chunk_text`: the chunk the keyword half matched. The pair appears
only when there is a second chunk to show — a file matched by meaning alone, or one whose shown
excerpt is itself the keyword match, carries no `word_chunk_*` keys — and the response order, the
candidate set and the scoring do not move.

### One file, one node: files behind symlinks stop being written twice

A file the watcher reached through a symlink used to be indexed twice: once under the path the
link stands at and once at the file's real path, and the two records could come to disagree. The
scan now writes one node per file, under its real path, and the call graph follows links by the
same rule.

### Memory refuses a lesson that does not carry its line

`ena_add_episode` takes `lesson` as a kind now, beside `decision`, `milestone`, `insight`,
`boundary` and `conversation`. A record declared a `lesson` without a `lesson` line is refused
(`code: lesson_line_required`): the thing learned travels with the record or nothing is written.
`ena_correct_fact` takes the kind too, the hygiene scan ages a lesson as slowly as a decision (a 365-day half-life), and
recall returns it as `lesson` where it used to answer `insight`.

### The call graph can read a folder no watch covers

`blast_radius` given a `folder` that no watch covers — a directory inside a watched tree whose
rules ignore it, a worktree copy being the standing case, or a place a symlink leads to outside
the watched root — reads it from disk as an area of its own and marks that in `narrowed_by` with
`read_without_watch`. The row carries a number of the files there holding the name, and a `0`
answers "looked, and not here", where other cuts answer `null` for places they never opened.
`search` still answers from the index alone: an unregistered copy stays invisible to it until
`index_folder` registers it.

### The call graph's file search stops forking the engine

The text search behind `blast_radius` starts with `posix_spawn` now instead of forking the
engine's process. Nothing about its answers changes; what stops is the gRPC `fork_posix` warning
the engine used to write on every one.

### The reranker starts on llama.cpp 1.1.0 without `--no-mmap`

llama.cpp 1.1.0 removed `--no-mmap`, and a launch script still passing it dies at start. The
shipped `reranker.sh` names no load flag now — the server's default `auto` decides — and an
existing `~/.config/letapis-app/services/reranker.sh` that carries `--no-mmap` needs the flag
removed after updating. [Services and their cards](services.md) explains how the weights load and
when to change it.

## 26.1128.2

### A batch keeps its vectors when one of its files changes mid-write

On a slow embedding model one batch can run for tens of seconds, and a file in it may be edited,
deleted or rewritten before its vectors arrive. The engine writes the vectors of the points that
are still there, names the ones that are gone, and moves on. The files beside the changed one get
their vectors.

- A file that was deleted leaves no record behind. A file that was rewritten is indexed again from
  its new content by the watcher. Neither is counted as indexed in that pass, and neither is marked
  as failed.
- In a research scope (`deep_index`), a file whose chunks vanish while their vectors are written
  stays unfinished: it gets no commit mark and no edges, and the next run cuts it again.

### Log lines to read when something looks wrong

- `indexing.embed.points_gone` names a file whose points were gone when its vectors were written,
  and how many chunks it had. It is normal after an edit. Repeated for files you did not touch, it
  is worth a look.
- `store.points_deleted` is written for every removal from the store, with `reason`, `count`,
  `scope` and `collection`. A removal nobody named shows `reason=unknown` and a `via` field with the
  callers that led to it. Quote that line when you report a deletion you did not expect.
- `loop.stalled` means the event loop stood still past its threshold. The line gives how late it
  was and the stack of the code that held the loop. The same stack in several lines points at one
  function.
- `Watch error` and `reconcile.failed` keep their message and add `error_type` and `error_trace`.
  The trace names the exception types and the places they were raised. It carries no messages and
  no variable values, so it is safe to paste into a report.
- `process.open_files_limit` is written at start with `outcome`, `before`, `after`, `hard` and
  `wanted`. A `warning` means the system did not allow the raise, and `after` shows the limit the
  engine stayed at.

### A store answer over the size limit is refused with HTTP 502

When the store's answer to one read is bigger than the engine accepts, the call returns HTTP 502
with `error: store_response_too_large`. The body names the read (`op`) and gives its size and the
limit, in bytes. The read is refused, not cut short, so no partial data reaches you. Ask for less:
a narrower filter, a smaller `limit`, or fewer fields. This is not the spilled answer that
`answer_too_large` describes. That one is a large result the engine stores for you to fetch.

### Windows: a watched root that is deleted and created again is watched again

When the deletion of a watched root arrives, the engine ends that watch and starts a new one on the
directory of the same name, if it exists by then.

### macOS: the engine raises its open-file limit at start

A process started from launchd gets a soft limit of 256 open files, and each watched folder takes a
share of it. At start the engine raises its own soft limit towards the hard one, up to 65536, so a
large set of watched folders fits. If folders are still refused, the `process.open_files_limit`
line shows what the system allowed.

## 26.1127.1

**If your Qdrant is older than 1.20, update it to the latest 1.20 patch (1.20.2 at the time of this
release).** The engine's Qdrant client is now 1.20, and at start the engine warns about a server
older than 1.20.0. Qdrant 1.20.0 fixes `must_not` conditions being ignored when they equal an
indexed `must` condition, and datetime filters with microseconds behaving differently with and
without a payload index ([1.20.0 release notes](https://github.com/qdrant/qdrant/releases/tag/v1.20.0)).
On the way, go through the latest patch of each minor version, in the order `docs/updating.md`
describes.

### Memory asks about a lesson before it writes it

`ena_add_episode` takes a new argument, `lesson`: what was learned, in one sentence. The line is
kept beside the record, recall finds the lesson by it, and it does not show up as an episode of its
own in newest-first lists, conflict checks or the hygiene scan.

Before writing, the engine compares the line with the lessons memory already holds. If close
lessons exist and the call carries no `verdict`, **nothing is written**. The answer has
`status: "decide"`, `code: "similar_lessons"` and the lessons (`id`, `event`, `rerank_score`,
`source_file`, `lesson`), and you write again with one of four verdicts:

- `repeat:<id>`, the same lesson again; the case is kept as a record linked to that lesson and
  counted on it;
- `extend:<id>`, another case of that lesson, in your own words;
- `new`, a different lesson. Beside close lessons it needs a non-empty `difference`, otherwise it is
  refused with `code: "difference_required"` and nothing is written; `differs_from` and
  `difference` are stored in the record;
- `unchecked`, when you cannot compare. It needs a `reason`.

A recall that matches a case answers with the lesson itself and carries `found_by_case`, as long as
the lesson passes the same `projects` and date window. A record written without `lesson` is
written whatever it resembles, and the close records the engine finds come back in `similar`. `checked` in the answer and
in the record says whether the comparison happened; it is `false` when the reranker or the search
did not answer, and the record is then written with `check_reason`.

`ena_hygiene_scan` flags records written `unchecked` or with `checked: false` as `unchecked`, and
with `with_graph=true` it flags a lesson with `repeat_threshold` cases or more (default `3`) as
`repeated_lesson`.

### A date window and a newest-first recall answer through the reranker

`ena_get_context` with `date_from` / `date_to`, or with `order: "t_valid_desc"` and a query, now
judges its candidates with the same cross-encoder barrier as an ordinary recall. A record with no
date still competes with the dated ones on meaning and words, and is admitted only if the barrier
admits it.

The answer's `order` block now holds `by`, `candidates` and `undated_not_placed`. `similarity_floor`
and `floor_set_by` are gone, because there is no separate cosine floor any more. The barrier judges
by the cross-encoder score alone: the keys `memory.ena.confident_threshold` and
`memory.ena.uncertain_threshold` no longer exist. A configuration that still names them loads, and
they change nothing. The keys that set the bar are `rerank_confident_threshold` and
`rerank_uncertain_threshold`.

### Search no longer cuts its tail on a shaky leader

`autocut` cuts the tail of an answer at the biggest drop in cross-encoder score. It now does that
only when the drop can be trusted. If the best score is `0.5` or more and below `0.95`, the whole set
comes back, and with `verbose` the answer's `advanced_metrics.autocut.signal` is `unconfirmed`. A
needed row is no longer lost to a cut made behind an uncertain leader.

### The engine names the Qdrant it runs on

At start the engine asks its store for the version and writes it to its log with the transport and
the port. `/api/v1/health` carries the same in `dependencies.storage`: `qdrant_version`,
`qdrant_commit`, `transport` and `port`. A Qdrant older than `qdrant.recommended_version` (default
`1.20.0`) draws a warning at start and a `note` in that row; the engine keeps running. A store that
does not answer within about two and a half seconds is reported as `unknown`, and the start does
not wait longer for it.

The engine's Qdrant client is now 1.20.

### A large write goes in parts

A write to Qdrant that would exceed the server's request limit is cut into parts under it, for
nodes, vectors and edges alike. The limit is `qdrant.max_request_bytes` (default 32 MB, the
server's `service.max_request_size_mb`). A part that is refused is named by its number and size, in
the result of the pass and in the log.

A research file that was only partly written no longer looks finished. Its content hash is set last,
and a resumed run compares the number of chunks and their chain with what the file should have; if
they disagree, the file is cut again.

### Logging in with another key replaces the licence

`letapis license activate` with a string issued for another key now puts that licence in place of
the one on the machine. The check and the write happen together under one lock, so a renewal that
began earlier cannot write an older licence over it. A renewal at start or before an update still
never moves the machine to another key.

Every refused login has its own sentence on stderr, a line with the state and a fingerprint of the
string, and exit code `1`. What was on disk is left as it was. The table is in `docs/licence.md`.

## 26.1125.2

### A file that fails to parse is not parsed again on every pass

When a reader refuses a file, such as a PDF with a broken structure or a text file that holds
binary bytes, the engine records the refusal on the file. The next pass skips that file and does
not parse it again or count it as an error again. It is parsed again when its size or modification
time changes, or when a new engine version changes how files of that kind are read.

The file stays in `get_embedding_errors` with `reason: "parse_failed"`, so a broken file is still
visible. If a storage or embedding service fails, the file is not marked this way, and the next
pass tries it again.

## 26.1125.1

### Memory finds an episode by its words as well as by its meaning

`ena_get_context` searches episodes by meaning and by words at once, and a cross-encoder orders
what both found. An episode that carries the exact name or term you asked about comes back even
when its meaning sits far from the query. The list is ordered by how close each episode is to the
question. `provenance` and `confidence` still tell you how far to trust a record, but they do not
move it up or down.

Each episode carries `rerank_score`, the cross-encoder's judgement on a 0–1 scale, and the
confidence bar is drawn on it. `similarity` is `null` for an episode found by its words alone.
When the reranker does not answer, the episodes come back in the order the two searches merged
them, with `memory_barrier: "not_measured"`, and the session's trust is left as it was.

Three keys under `memory.ena` set this step: `rerank_candidates` (default `20`, how many rows the
cross-encoder scores), `rerank_confident_threshold` (default `0.5`) and
`rerank_uncertain_threshold` (default `0.1`).

### A refused operation ends with `error`

A background operation whose work was refused ends with `status: "error"` in `get_operation`:
a removal with nothing to remove, a reindex of a folder nobody watches, a scope another run is
walking. `error.code` names the refusal in one word, such as `not_found` or `scope_busy`; the
full list is in the description of `get_operation`.

### A removal and a `deep_index` over the same paths do not run together

`remove_folder` is refused with `deep_index_running` while a `deep_index` runs inside the folder,
over it, or on the folder itself. `deep_index` is refused with `removal_running` while a removal
covers its path. Nothing is removed or indexed, and the answer carries the `operation_id` of the
operation in the way. Call again when it ends.

### A removed folder stays removed

`remove_folder` stops the folder's indexing batches along with its watch, and waits for the files
those batches are already writing. A file that was being indexed when you removed the folder does
not bring the folder's records back.

### A pass says why it indexed each file

An indexing pass counts the files it sent to be cut, by reason: `new`, `size_changed`,
`hash_changed`, `no_embeddings`, `handler_changed`, `handler_version_changed`,
`changed_while_read`, `read_error`, `stat_error` and `batch_error`. The counts are in
`result.index_reasons` of the operation, in the indexing progress, and in the folder's full
record from `list_folders`. A folder you did not touch that keeps coming back with `hash_changed`
is being rewritten on disk. An empty `index_reasons` means every file was already in the index.

### A file with nothing to index is not read again

An empty file, or one its reader yields nothing from, is skipped on the next pass
instead of being parsed every time. A file the engine refuses, by its name or by its size, leaves
the index, and the pass counts it under `skipped` with its reason. Tightening a rule (a smaller
`max_file_size_mb`, a new skipped extension) therefore takes the matching files out of search at
the next pass; loosening it brings them back. The engine makes the same decision about a
file whichever way a pass reaches it.

## 26.1123.1

### Windows paths are read as Windows paths

On Windows, a folder, a search scope or a file path written as `C:\Users\…\docs` behaves the way
`/Users/…/docs` does on a Mac. The folder boundary there ignores case and takes either separator,
so a file under a watched folder is found under it, and a nested folder keeps its files apart
from its parent's.

A folder you name in `search`, `forget_folder`, `restore_folder` or any other folder command gives
the same answer whatever case or spelling you use, as long as it is the same place on disk. The
engine uses the spelling the watch was registered under.

Records indexed by an older engine get their path keys filled in by a background task after the
first start. The start does not wait for it. To see how many are left, run
`letapis migrate-schema --dry-run` and read the line
`path_prefixes: missing …, to write …, written …, no absolute path …`.

### A bad ignore pattern is refused before it is saved

`index_folder` and `update_folder` check `ignore_patterns` before they write anything. A pattern
that does not compile, or one with `\` where a separator was meant (`tool_output\logs`), is
refused with `error: "invalid_ignore_pattern"` and nothing is saved. Each entry in
`invalid_ignore_patterns` has the `pattern` and the `reason`; a backslash entry also has a
`suggest` spelling with `/`. Real escapes such as `\#` and `\!` are accepted. Patterns use `/`
as the separator on every platform.

### Indexing progress follows the embedding phase

In `get_indexing_progress`, `processed`, `percentage`, `remaining` and the ETA move while the
engine embeds chunks that still have no vector, even when `indexed` stays at 0. A pass with
nothing to index ends at the number of files it looked at, for example `150/150`.

### Embedding resumes after an interrupted run

If the engine stopped in the middle of embedding, it embeds the chunks still missing a vector on
its next start. The files do not need touching.

A forgotten file is not embedded. When a file is forgotten during a pass, only the batches
already sent for it finish. When the engine cannot tell whether a file is forgotten, it keeps
the batch back and the next pass takes it.

### A file saved through a temporary file stays indexed

Many editors save by writing a temporary file and renaming it over the original. Such a file
stays in the index. On every live event the engine looks at the disk: a file that is there is
parsed again, a file that is gone is removed. Events for one path are handled one at a time.

### Smaller fixes

- A numeric `tags` or `project` value in a note's frontmatter is read as text, and the episode is
  created.
- A folder watched inside another watched folder takes over the chunks its parent had indexed
  for it.

## 26.1120.1

### A memory record is retired by its id

**This changes existing behaviour.** `ena_forget_fact` and `ena_correct_fact` act only on the
record named by `episode_id`. A call that passes only `query` (or `old_query` for
`ena_correct_fact`) no longer forgets or replaces anything. It answers `status: "candidates"`
with a list of ids, text, projects, date and similarity, closest first. To retire one of them,
call again with its `episode_id`. A script or agent that forgets or corrects by query alone
should take the id from the candidates answer, from `ena_get_context` or from
`ena_list_forgotten`.

```python
ena_forget_fact(episode_id="episode-…", reason="…")
ena_correct_fact(episode_id="episode-…", new_text="…", reason="…")
```

An unknown id is refused with `not_found`, an id that is already forgotten with
`already_forgotten`, and nothing changes in either case. When the candidates list is empty,
nothing in memory matched the query.

### A forgotten record comes back with `ena_restore_fact`

`ena_restore_fact(episode_id=…)` brings back a record forgotten by mistake. The mark comes off
its file first and then off the store, so the record stays in recall after a rebuild from files.
For a record born from a document, the document is set to `episode_retracted: false` and its
`episode_retracted_reason` line is kept; the answer says so.

It refuses with nothing changed: `not_found` for an unknown id, `not_forgotten` for a record that
is not forgotten, and `no_carrier` for a record with no file to restore from.

A record with no file of its own can still be forgotten or corrected, in the store only. The
answer then carries `carrier_marked: false`, and its `message` says that the record cannot be
restored.

## 26.1119.1

### A search says when its semantic half failed

When the embedding service fails on the query vector, or the store fails on the vector search,
`search` still answers from keyword matching. The answer then says so in `hint`, names which of
the two failed and quotes the error it gave:

```
Answered by keyword matching alone: the embedding service failed on the query vector,
so the semantic arm did not run. Cause: <the service's error>
```

If the keyword search fails as well, the hint opens with `No search path answered:` and names
both failures. An empty result under that hint says nothing about the corpus.

Rephrasing the query or changing `min_similarity` does not bring the semantic half back in this
case. The cause is the service named in the hint.

### The keyword-only hint names the next step for your request

When the semantic half ran and no candidate cleared the similarity floor, the hint says the rows
come from keyword matching alone and ends with a step that fits the request:

- `min_similarity` in the request is above the engine's `vector_floor`: the value may have cut
  the semantic half. Send the request without `min_similarity`; if it is still keyword-only,
  rephrase the question in the words the material itself would use.
- otherwise nothing in the searched scope, filters included, cleared the floor. Rephrase.

The hint does not suggest a `min_similarity` below `vector_floor`, and the description of the
`min_similarity` parameter says the same.

## 26.1118.1

### An indexing pass says how it ended

`get_operation` and `list_operations` used to answer `completed` for any pass that ran to its end,
including one where the embedder refused every file and nothing reached the index. A finished
pass now ends in one of three states:

- `completed` — no service failed. Files the parser could not take are counted in
  `result.errored`, with their reasons in `result.error_texts`, and do not change the status.
- `partial` — the embedder or the store failed on some files; the rest is in the index.
- `error` — the pass left nothing in the index while something failed. The reason is in
  `error.message`, and the counts stay in `result` beside it.

`partial` is a new final state. A script or agent that waits for a pass by checking
`status == "completed"` should wait for `done: true` instead and then read `status`.

### The embedder's own words reach the answer

`result.error_texts` lists the distinct failure messages of the pass, up to five, each with the
number of files it stopped. A misconfigured model name now shows up as the embedding server's
reply, for example `Embedding model 'x' is not available … Only '<model>' can be used`, instead
of the single word `embedding`. The per-file list is still in `get_embedding_errors`.

### Folder progress agrees with the operation

`get_indexing_progress` shows `error` for a folder whose pass left nothing in the index, with
`error_message` saying how many files failed, instead of `watching`.

## 26.1117.1

### A licence refusal asks you to remove the licence only when it is damaged

When the licence stops the engine from starting, the message now names the actual cause, and it
asks you to remove the licence directory only when the files on this machine are damaged or
fail their signature. These cases each get their own message and leave the licence in place:

- the panel or a second engine is saving a fresh copy of the licence at that moment. Start again
  in a few seconds.
- the licence service sent an answer or a licence the engine did not accept. Nothing on the
  machine was changed; try again shortly.
- the licence files cannot be read by the user that runs the engine. Fix their owner or
  permissions and start again.

The full list of messages and what to do about each is in `docs/licence.md`, under "When it
refuses".

### A start reads the licence again if it is renewed at the same moment

If another process renews the licence while the engine is reading it, the engine reads the new
copy instead of refusing to start.

### Touching a file without changing it costs nothing

A file whose time changed but whose content did not, such as one re-saved by a sync tool or
touched, is skipped and only gets its new time recorded. Installing this version re-indexes
nothing by itself. A file indexed by an earlier version is cut once more the first time it is
touched after the upgrade, and from then on touching it is free.

### `blast_radius` finds Odoo registrations made through a variable

`registrations` now includes the form where a registry category is first stored in a variable
and then added to:

```js
const WIDGETS = registry.category("view_widgets");
WIDGETS.add("gauge", GaugeWidget);
```

The edge carries the same key, class, category (in `via`) and line as the chained form
`registry.category("view_widgets").add("gauge", GaugeWidget)`.

## 26.1113.2

### `include_forgotten` brings forgotten documents back into search

`search` with `include_forgotten: true` now returns forgotten documents alongside the rest.
Before this version the flag did not reach the store, and a forgotten document was missing from
the answer with it just as without it. Without the flag nothing changes: forgotten documents stay
out of the answer.

### A forgotten document stays forgotten until it is restored

Forgetting is bound to the path. A forgotten file stays forgotten when it is edited, re-indexed,
`force_reindex`-ed, or deleted and written back under the same path, which is how sync tools often
save. Only `restore_document` (or `restore_folder`) brings it back. Before this version the file
itself stayed forgotten after a re-index while its chunks came back into search, and calling
`forget_document` again answered `no_match`, so there was no way to hide them short of a restore
and a second forget.

- `forget_document` on a file that is already forgotten still answers `no_match`, and now that is
  the whole truth: nothing of it is visible.
- Moving the file to a new path makes a new document, and it is visible like any other.
- `remove_folder` removes forgotten files along with the rest.

### Forgetting covers what `deep_index` built from the file

`forget_document` and `forget_folder` now mark the `research_chunk`, `chapter` and `section`
nodes that `deep_index` built from a file, together with its chunks and with the same reason.
`restore_document` and `restore_folder` bring all of them back. A `deep_index` run over a
forgotten file lays its nodes forgotten. Before this version these nodes answered search while
their file was forgotten.

`chapter` and `section` nodes are also found by hidden folders and by `remove_folder` now: a
hidden folder keeps them out of other answers, and removing the folder removes them.

### `force_reindex` and `cleanup_orphaned_files` keep forgotten files forgotten

- `force_reindex` keeps the record of a forgotten file instead of deleting it, reads the file
  again and lays its new chunks forgotten.
- `cleanup_orphaned_files` drops the chunks of a forgotten file that is gone from disk but keeps
  its record, so the file is still forgotten if it comes back under that path.

Both answers count these files in the new field `forgotten_kept`, apart from `files_deleted` and
`files_removed`.

`stale_check` now scans the chunks of forgotten files as well. A forgotten file whose chunks are
intact reads clean; a live chunk standing beside a forgotten one at the same place is reported.

### What already sits in your index

The fix keeps forgetting from being lost from now on; it does not mark what was lost before.
Chunks of a forgotten file that came back into search under an earlier version stay visible, and
so do `deep_index` nodes of files forgotten before this version. For each such file, run
`restore_document` and then `forget_document` once more with its reason.

## 26.1113.1

### `blast_radius` answers on a folder whose `parser` is a map

A folder can set `parser` to a map of extension to name, such as `{".xml": "odoo-xml"}`.
On such a folder `blast_radius` reads each file with the lens the map gives its extension.

An extension the map does not list is read without a lens, even when a lens of the same name
covers it. The map and the bare name therefore give different answers on the same tree:

- `parser="odoo-xml"` reads every extension the `odoo-xml` lens covers, Python included, so a
  caller in a model is scoped by the model's `_name`, for example `sale.order`;
- `parser={".xml": "odoo-xml"}` reads only `.xml` through that lens. Python is read plainly, and
  the same caller is scoped by its class name, `SaleOrder`.

For an Odoo tree, set the bare name. Use a map when the extensions of one folder need different
readings, and then list every extension you want read as Odoo code. The `odoo-xml` lens covers
`.py`, `.pyi`, `.xml`, `.js`, `.mjs` and `.ts`; on the Python and XML files of a tree,
`{".xml": "odoo-xml", ".py": "odoo-xml"}` answers the same as `"odoo-xml"`.

### A lens alias opens only the files that lens reads

A framework lens can look for related names besides the one you asked about: under `magento`, a
lookup for `match` also looks for `beforeMatch`, `afterMatch` and `aroundMatch`. Those names
open a file only when the folder gives that file the lens and the lens reads its extension. Under
`parser="magento"`, a `.js` file that mentions `afterMatch` is not a candidate for `match`.

Two things follow:

- an unscoped lookup is refused with `scope_required` less often: files that could never answer no
  longer count toward the limit on candidate files;
- `no_extractor` in `narrowed_by` and `with_the_name` in `unread` count only files that write the
  name you asked about. A file that writes only a related name, such as a `.md` mentioning
  `afterMatch`, is not counted as carrying `match`.

### The `blast_radius` hint counts files, and says what was read in part in one paragraph

`READ, NOT CALLED` in `hint` gives the number of places and files from the whole of `readers`,
even when the list in the answer is cut short. A record in `readers` is one file and one enclosing
scope, so one file can hold several records. When the list is cut, the hint says so as
"`readers` shows N of M records".

What a reading leaves out by design is said under the label `READ IN PART`, which replaces
`NOT LOOKED AT`: one paragraph per extension, or per group of extensions with the same list and
the same file counts. When the records of one extension carry different file counts, each item
keeps its own count: the counts are not added up, because the records do not say which file got
which reading.

`extension_contributed` in `skipped_on_purpose` is `true` when any file of that extension put
something into the answer, readers included. It describes the extension, not each file.

When a name is not found and the answer carries `unparsed`, the hint does not offer "its
extension has no extractor" as a cause: a reader did run on those files. A count of one
file is said in the singular.

No reindex is needed: `blast_radius` reads the files from disk each time it is asked.

## 26.1102.1

### A `#define` constant in C and C++ is a definition

Ask `blast_radius` about a name set by an object-like macro such as `#define WIFI_SLOTS 5` and
`definitions` lists that directive. A function-like macro such as `#define TWICE(x) ((x) * 2)`
defines nothing, and its calls are counted under `noise_name`.

### C and C++ report readers

Places that read a name as a value now arrive in `readers`, for any C or C++ name: an expression,
an array size, an enumerator's value, a preprocessor condition, a field taken off a struct. The name
being declared, a parameter, a call's function slot and the left side of an assignment are not
reads, and neither is a type name standing where a type goes.

A read inside another macro's body arrives with that macro's name as `reader_scope`. Given
`#define STATUS_MAX (WIFI_SLOTS * 2)`, `WIFI_SLOTS` has a reader in `STATUS_MAX`.

An upper-case name read as a value is a reader when the lookup also reads a C or C++ definition of
it: an object-like `#define`, a function, or a type declared with a body. Without one, as with a
macro from an SDK outside the folders you asked about, the read is counted under `noise_name`. A
call `WIFI_SLOTS(x)` of a name defined only by an object-like `#define` is not a caller and also
stays under `noise_name`.

### New `skipped_on_purpose` records for C and C++

An answer that reaches `.c` files, or `.h` files read as C, now carries four records: calls made
inside macros, the function a call through a pointer reaches, a macro call the parser takes for a
declaration, and uses of an upper-case name defined outside the scanned folders.

C++ gains the record about a macro call the parser takes for a declaration. Its record about
upper-case names now reads "uses of an upper-case name declared outside the scanned folders", and it
covers reads as well as calls.

No reindex is needed: `blast_radius` reads the files from disk each time it is asked.

## 26.1101.1

### `blast_radius` reports declared types as definitions

Ask about a type and `definitions` now lists where it is declared in TypeScript, Rust, C, C++ and
Swift: `interface`, `type`, `enum` and abstract classes in TypeScript, along with a function
signature without a body (`declare function`, an overload); `struct`, `enum`, `trait`, `union` and
`type` in Rust; `struct`, `union`, `enum` and `typedef` in C, and `class` and `using` as well in
C++; `typealias` in Swift. In C and C++ a `struct`, `union`, `enum` or `class` counts only when it
has a body. A forward declaration such as `struct Foo;` does not.

### A type named in a signature is a reader

In TypeScript, Rust and Go, a type named in a parameter, a return type, a field or a variable
declaration arrives in `readers`. Renaming or merging a type touches every one of those places,
and the answer now lists them. The name in the type's own declaration line, a generic parameter
and an enum variant are not reported as reads.

### Upper-case calls in C and C++ are callers when the type is declared

C and C++ code spells macros and some types the same way, in UPPER_SNAKE. A call such as
`LLM_KV(arch)` arrives in `callers` when the lookup also reads, under that name, a C or C++
function definition or a type declared with a body. Without such a definition in the folders you asked about, the call is
still treated as a macro and counted under `noise_name`. A constant of the same name, or a
definition in another language, does not change that.

The `skipped_on_purpose` record for C++ now reads "calls to an upper-case name declared outside
the scanned folders". The Go record about type names in signatures is gone, because those places
are now reported.

## 26.1007.1

### Cleanup removes files that no folder takes

`cleanup_orphaned_files`, and the cleanup the engine runs by itself every hour, now remove
indexed files that no watched folder takes and files their folder's `file_patterns` no longer
take. The answer counts them as `unowned` and `outside_whitelist`.

### A folder that moved is left alone

A watched folder moved after it was registered is no longer indexed: `list_folders` shows
`moved_to`, and `index_folder` and `force_reindex` answer `status: "moved"`. To go on indexing
it, run `remove_folder` on the old path and `index_folder` on the new one.

### A call by path acts on the watch recorded under that path

`remove_folder`, `update_folder` and the other calls that take a folder act on the watch
recorded under the path you give, even when that path is now a symlink. A watch registered
under the link's target is not touched.

### The engine keeps answering during heavy work

Searches and `health` are answered while a large folder is indexed, cleaned up or removed.
Cancelling a pass, or removing a watch, stops the walk of its folder at once.

## 26.930.1

### `blast_radius` answers on Go

A `.go` file yields definitions, calls and reads, as files in the engine's other languages do.
Ask about a Go function, method or type and you get who calls it, with file and line.

Definitions are functions, methods, types (aliases included) and package-level `const` and
`var`. A method is filed under its receiver's type in `defined_on_models`: `func (b *Box[K])
Get()` belongs to `Box`. A method declared inside an interface has no body and is not a
definition. The types that implement it are.

The map reads a plain call and a call through a selector (`x.Close()`, `fmt.Println()`), with or
without `go` and `defer` in front, a callee in parentheses (`(helper)()`), and a generic function
called with explicit type arguments in either form, `F[T](x)` or `F[T](a, b)`. A conversion
`T(x)` counts as a call of `T`, so a type answers with the places that convert to it. `T{}` and
`[]byte(s)` are not calls.

A function taken as a value comes back in `readers`, not in `callers`. That covers a function
passed as an argument, stored in a struct field or assigned to a package `var`. The key of a
composite literal (`RunE:` in `RunE: runStart`) is a field name and is not a read.

Go's built-in functions called by a bare name (`len`, `append`, `make` and the rest) count as
background noise and stay out of the answer. A parameter, a local, a package `var` or a function
that takes a built-in's name is not the built-in, and its callers come back.

`.go` no longer appears in `unread`.

Calls are matched by name, as in every language the engine reads: `x.Close()` reaches every
`Close` in the scanned folders. When methods of one name are defined on several types,
`ambiguous` is `true` and `defined_on_models` lists the types.

### What reading Go leaves out

Every answer that reaches `.go` files carries five records in `skipped_on_purpose`, and `hint`
repeats them:

- the function a call through a function value reaches: `f := helper; f()` is recorded as a call
  to `f`;
- the implementation an interface call reaches: `x.Shutdown()` answers for every `Shutdown`;
- code that `//go:generate` would produce and that is not on disk;
- calls made through `reflect`;
- the places a type is named in signatures and fields. A type comes back where it is defined and
  where it is converted to.

If the change you are about to make depends on one of these, check it by hand.

## 26.928.1

### All watched folders share one file-system subscription

The engine watches every folder through one subscription per pair of watch settings
(`recursive`, `debounce_ms`). Folders on the default settings share one, so a single thread waits
for file events however many folders you watch, and waiting takes no thread from the engine's
shared worker pool.

Each event goes to the folder that owns the path: a nested watched folder gets its own events, and
its parent does not see them. Filters, ignore rules and batching stay per folder.

### If the subscription drops, the engine brings it back

When the operating system ends the subscription without any folder being at fault, the engine
opens it again after 1, 2, 4, 8 and 16 seconds. When it stands again, each folder that was left
uncovered gets a reconcile pass, which finds files added, changed or removed in the meantime. If
all five retries fail, the folders are taken down and the liveness check names them in the log
(`watch.liveness.dead`).

One folder with a problem goes down alone and the others keep receiving events. That covers a
root deleted or made unreadable while it is watched, a tree the OS refuses to watch, and an event
the folder fails to process.

### New log lines

The subscription writes its log lines under `watch.stream.*`:

| Line | Meaning |
|---|---|
| `watch.stream.opened roots=R folders=F` | a subscription stands over `R` roots serving `F` folders |
| `watch.stream.fell` | the subscription ended without being asked to |
| `watch.stream.retry attempt=K of=5 pause_s=P` | another attempt follows in `P` seconds |
| `watch.stream.gap_closed path=… unwatched_s=S` | a folder was uncovered for `S` seconds and has a reconcile pass on the way |
| `watch.stream.folder_dropped path=… reason=…` | one folder was taken down for its own problem: `root_missing`, `root_deleted`, `root_unreadable`, `tree_refused`, `deliver_failed` |
| `watch.stream.unrecoverable` | five retries failed; the uncovered folders were taken down |

At start-up the log shows a run of `opened` lines while the watched folders come back one after
another. After that, a new `opened` line appears when you add or remove a top-level folder.

## 26.915.2

### A name in a file the engine read counts as on disk

`symbol_found_on_disk` says whether a file the lookup handed to a reader carries the name. That
holds even when the reader took nothing from it: a macro or a global used as a value in C, a name
written only in a comment, a name treated as background noise, a file the reader gave up on. The
lists stay empty, the field is `true`, and `narrowed_by` names the cause with the number of files:

    "symbol_found_on_disk": true,
    "narrowed_by": [{"by": "nothing_taken", "detail": "this name stands in 5 files that were read, and their reading took nothing from it (no call, definition, read or string)", "carried_the_name": 5}]

Read that as "the name is in use, and this answer cannot show where". Search the folder for it as
text before you rename or remove it.

`false` with an empty `narrowed_by` and a hint that opens with `NOT FOUND ON DISK` still means the
name is nowhere in the folders the lookup answered for.

### What a number in `carried_the_name` tells you

A number means the files in that row were opened and carry the name. `null` means they were never
opened, and the row says nothing about the name either way.

The number does not decide `symbol_found_on_disk` on its own. Beside `nothing_taken` or
`noise_name` it comes with `true`. Beside `no_extractor`, a file type with no reader such as `.go`
or `.md`, the field is answered from the other files alone, so it can be `false` while the name
sits in those files. Under a framework lens the `no_extractor` count also takes in files that write
only a related name, for example `afterMatch` when you asked for `match`.

### `unparsed` counts the files that carry the name

Each row in `unparsed` is now `{extension, files, with_the_name}`, and `with_the_name` counts only
the files that write the name itself. A lens can open a file for a related name: under `magento`,
a lookup for `match` opens a plugin that defines only `afterMatch`. If the reader gives up on that
file, the hint says so without claiming the name is in it:

    COULD NOT PARSE: 1 `.php` file was read and the extractor gave up, so what it defines or calls is missing here.

When some of the failed files do carry the name, the hint adds how many of them.

Nothing needs reindexing: `blast_radius` reads the files when you ask, so the next lookup answers
this way.

## 26.915.1

### The call map reads C++

`blast_radius` answers for a symbol in a C++ project with its definitions and its callers, each
with a file and a line. Ask for a method by its last name, `decode` rather than
`llama_context::decode`. The class comes back in `definitions[].model`, and the function making
the call in `callers[].caller_scope`:

    "definitions": [{"file": ".../llama-context.cpp", "line": 1647, "model": "llama_context"}],
    "callers": [{"file": ".../llama-context.cpp", "caller_scope": "llama_decode", "lines": [4028]}]

`.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`, `.hxx`, `.cu` and `.cuh` are read as C++ in any folder, with
nothing to set.

### A folder names how its files are read

`.h` belongs to C as much as to C++, so unless a folder says otherwise it is read as C. A C++
project says so for its folder:

    update_folder(path="/path/to/project", parser="cpp")

Without that, a C++ header loses every method whose body sits inside a class, together with the
calls made from those bodies, and the answer gives no sign of it. The folder's choice shows as
`parser` in `list_folders`, and the names the engine accepts are listed there under
`parsers.lenses`. The call map uses the new reading on the next lookup; `cpp` needs no reindex.

### What the C++ reading does not see

A file is read before the preprocessor runs and without a type checker, so some things are out of
its reach:

- calls made inside macros;
- the function a call through a pointer reaches;
- the override a virtual call reaches. Calls are matched by name, so `base->decode(b)` counts for
  every `decode` in the folder;
- template instantiations;
- **calls to a type named in upper case.** An UPPER_SNAKE name is taken for a macro, so
  `LLM_KV(arch)` is not counted as a call. The constructor shows its definition and no callers;
  look for its uses as text.

Every answer names these for the files it read, in `skipped_on_purpose`, once per boundary and per
kind of file, so a folder of `.cpp` and `.h` lists each of them twice:

    {"extension": ".cpp", "files": 3, "not_reported": "calls to an upper-case type's constructor", "why": "…"}

When one of these is listed, an empty `callers` settles nothing either way: the boundary is
declared for the files that carried the name, not established for this symbol. Check the code
before calling the symbol unused — and before calling it used.

## 26.913.1

### A file with missing chunks now repairs itself

Until this version, a file that had lost part of its chunks never came back to the parser. The
engine decides whether a file needs re-reading from what its own record claims, and that record
said the file was indexed — so every pass skipped it as unchanged. Search kept answering from the
part of the file that survived and said nothing about the rest being gone, which is the worst shape
a gap can take: the answer looks complete.

A fresh `stale_check` now repairs what it flags. It takes the freshness claim off every file whose
chunk numbering is broken, and the next ordinary indexing pass reads that file again:

    "anomaly_count": 3, "claims_withdrawn": 3, "claims_unreachable": []

`claims_withdrawn` is how many files this scan handed back to the parser. `claims_unreachable`
names the ones it could not — those stay broken until someone acts, and it is the one list worth
chasing. Zero in both is the healthy answer, and the ordinary one.

Three boundaries are worth knowing before you rely on it:

- **the cached answer repairs nothing.** It is the previous scan's report. `refresh=True` runs a
  new scan, and that scan is a background job — collect it by id;
- **no row is rewritten in place.** A file is repaired by being read again, so until a pass covers
  its folder the corpus still answers from the old content;
- the scan also runs on a schedule, so on a live engine this happens without anyone asking for it.

### A folder's file count follows the corpus

`files_indexed` in `list_folders` used to describe the last indexing pass and nothing else. A
folder whose indexed data had been removed kept showing the number that pass had seen — and a
folder with a healthy-looking count reads as a live folder, so a search that finds nothing in it
looks like a bad query rather than an empty index.

Every cleanup that runs to the end now brings each watch's count back in line with what the corpus
holds, and says how many records it corrected:

    "files_removed": 0, "folders_recounted": 2

It does this even when nothing was deleted, which is the only way a folder whose data is already
gone ever gets its count corrected. So a number that dropped between two readings is usually this
repair rather than a loss.

Read the number as an order of magnitude rather than a contract. What a folder holds on disk, what
its ignore patterns admit, and what the engine could parse are three different counts; only the
last is in this field, and it is not meant to match a count you take yourself.

## 26.911.2

### Recall can put the newest match first

`ena_get_context` takes an `order`. The default, `similarity`, ranks by closeness to the query.
`t_valid_desc` puts the newest first:

    ena_get_context(order="t_valid_desc", projects=["my-project"], limit=1)
    ena_get_context(query="the release pipeline", order="t_valid_desc", limit=3)

Without a query, the answer is the newest records that `projects` and the date window let
through. With a query, it is the newest among the records at or above the memory's
`confident_threshold`. Every record above that floor is weighed, so a fresh match still comes
first when older records are closer to the query. `min_similarity` raises or replaces the floor.

A broad query clears the floor for a large share of memory, and the answer is then little more
than the newest records overall. For a topic, use narrow words or raise `min_similarity`. For
what a project did last, leave the query out and name the project in `projects`.

The answer carries an `order` block:

    "order": {"by": "t_valid_desc", "similarity_floor": 0.5, "floor_set_by": "confident_threshold", "candidates": 412, "undated_not_placed": 0}

`floor_set_by` says where the floor came from: `confident_threshold`, `min_similarity`, or
`barrier` when the value you passed is below the floor the memory barrier keeps anyway.
`undated_not_placed` counts records with no readable date, which a newest-first order has no
place for. `capped` appears when more than 10,000 records clear the floor, and then only the
closest 10,000 are ordered. Records listed without a query show `similarity: n/a`. An unknown
`order` is refused with the list of accepted values.

### A date window counts every record it could not check

`date_window.undated_not_checked` counts every record without a readable date, whether it made
it into the answer or `limit` left it out. The text answer says how many of them it holds:

    WARNING: 5 episodes carry no date, so this window could not check them; 2 of them are in this answer.

A count larger than what you see means undated records were left out. Raise `limit` or drop the
window to see them.

## 26.911.1

### The memory doctor's guard counts what it would retire

When many records lose their file at once, `letapis doctor` retires none of them. A whole batch
going missing together usually means the vault's volume has not mounted, not that someone deleted
the files, and the run tells you to check the volume and try again.

The limit is held against the records this run would actually retire. A record an earlier run
already retired can't be retired again, so it isn't counted. A memory that has retired many
records over the months can still retire the few that lost their file today, and a volume that
really went missing is still refused.

The refusal carries both numbers:

    "carrier_refusal": {"missing": 520, "retirable": 130, "addressed": 8000, "limit": 80, "reason": "…"}

`missing` is how many carriers are gone in all. `retirable` is how many this run would retire,
and it's the one compared with `limit`. The `reason` line, which the plain-text report prints
after `REFUSED:`, names both. `memory_repair_carriers` returns the same block, and `sync_episodes`
returns it as `carrier_check_refusal`.

### Every doctor check says how many records it would really mend

`letapis doctor --json` gives each check a `would_land` count: how many of the records it found
the cure would actually apply to. It's counted on a refused run too, so a refused run still shows
what an unblocked one would do. Checks that only report stay at zero.

`repairable` is what this run promises to do. For the check the refusal blocked, it's zero.

## 26.909.1

### A search answer says what answering cost you

Every answer now ends with a `saved` block:

    "saved": {"bytes": 22767, "of": 26568, "files": 2, "basis": "files_read_whole"}

It compares the answer against reading the files it named. Read it as a ceiling rather than a
saving: the base assumes every named file read in full, and no reader does that. You open one or
two, and in pieces.

Bytes rather than tokens, because file sizes are known exactly and a token count would be a guess
against a tokenizer that is not yours.

The field is absent when no named file has a stored size, and when the answer is no smaller than
the files it stands for. Both mean there is nothing honest to claim.

### `blast_radius` tells reading a name from calling it

Places that read a name rather than call it arrive in `readers`: a constant, an attribute taken
off an object, a name pulled in by an import. They are grouped by file like `callers`, with the
enclosing scope and the lines.

The two fields answer different questions. `callers` is who invokes this; `readers` is who depends
on its value. An empty `callers` beside a non-empty `readers` means the name is depended on and
not called. It never means nobody uses it: a constant read in twelve files has no callers at all,
and deleting it on that evidence breaks all twelve.

### A name assigned at module level is a definition

A module-level constant is reported like any other definition, with `defined_on_models` naming the
module, chains and unpacking included. Ask about one and the answer says where it is defined and,
through `readers`, everywhere its value is taken.

### "Not found on disk" is said about the disk alone

Eight things narrow a lookup before it reads anything: the `folder` you named, the watch rules of
the folder itself, an extension with no reader. Each one that fired arrives in `narrowed_by`, as
`{by, detail, carried_the_name}`.

`carried_the_name` is the part to read. A number means those files were opened and carry your
name, so the answer may say the name is there. `null` means they were never opened, and the answer
speaks only for its own reach.

Do not judge by counting empty fields. `narrowed_by` fills while `unread`, `unparsed`,
`skipped_on_purpose` and `mentions` all stay empty, which is the ordinary shape of a lookup you
scoped with `folder`. Read `hint` instead: it opens with `NOT FULLY SCANNED` when the zero speaks
for part of a folder.

### ripgrep finds the files to read, when it is on your PATH

The first phase of a `blast_radius` lookup asks which files carry the name as text. That phase
goes through ripgrep where it is available, and through the engine's own walk where it is not,
where it failed, or where it ran out of time. An unscoped lookup over a full corpus went from
3.3 s to 1.57 s; a scoped one is unchanged. `candidate_source` says which way the answer went.

The answer itself does not change. Ignore rules, the allow list, nested watches and the identifier
boundary are applied to what ripgrep returns, so both paths agree by construction.

ripgrep is listed among the dependencies in the onboarding. Without it the engine answers the
same, only slower.

### A Tauri command is one edge, front to back

`invoke("core_update")` in a frontend and the Rust handler behind it are one connection rather
than two halves that never met. The Rust side reports the command in `registrations`, the frontend
in `named_at`, with `via: invoke` or `via: listen`.

Where the command name travels in a variable instead of being written out, the two halves stay
apart and the frontend side arrives as a mention: the literal sits with whoever sends it.

### The engine hands your client an account of itself

`GET /tools` answers `{instructions, tools}`. The `instructions` string is the node's own account
of what it holds and which tool answers which question, and the proxy passes it to your client at
the handshake, where it becomes part of the prompt. Its figures about the corpus are read live, so
it describes the node you are talking to rather than a node in general.

This one needs the proxy updated, not only the engine. A proxy built before the field does not
read it, everything else keeps working, and nothing tells you the text is missing.

## 26.905.1

### Every hit says where in the page it sits, without being asked

`structural_context` is on by default. You no longer pass a parameter for it, and answers to
queries you have not changed will look different because of it.

    "structural_context": {
      "section": "Rolling back", "section_path": ["Deployment", "Rolling back"],
      "position": "7 of 43", "before": "Rolling forward", "after": "Checking the log"
    }

`position` places the excerpt among the page's headings, `before` and `after` name the headings
either side of it BY DOCUMENT ORDER. An `after` naming a heading you have not seen is what tells
you that you are holding a fragment rather than the page.

**The list of peer headings is gone.** It grew with the number of headings in somebody else's
document and answered a question nobody asks of a hit. Anything reading `siblings` will not find
it; `position` and `after` are what replace it, at a size that does not depend on the page.

### Three marks appear only where the obvious reading would be wrong

| Mark | What it tells you |
|---|---|
| `after_is_inside_this_section: true` | that next heading is nested INSIDE your own section, which has therefore not ended |
| `section_end_unknown: true` | there was no stored end line, so whether the excerpt read its section out was never established |
| `outline_truncated: true` | the stored outline hit the 2000-heading cap, so every count in this field covers a PART of the file |

None of the three is ever sent as `false`. Their absence is the ordinary case — the section beside
yours, the section read out, the outline being the whole file — and it holds on nearly every hit.
Do not turn an absent mark into a `false` when you carry these fields onward: a mark that arrives
on every hit tells a reader nothing.

### An excerpt from past a truncated outline no longer borrows someone else's heading

On a file with more than 2000 headings, an excerpt from beyond the stored outline used to be
anchored on the last heading that was stored. It came back with that heading as its `section`,
`"2000 of 2000"`, and no `after` — "the page's last section, read out, nothing follows" — while
hundreds of headings still lay ahead. That answer was wrong, not merely thin, and anything written
from it was wrong too.

Such an excerpt is now not placed at all:

    "structural_context": {"outline_truncated": true,
                           "position": "past the 2000 stored headings"}

Inside the stored part of such a file, `position` states what it knows: `"8 of 2500"` where the
file's heading count is available, `"8 of at least 2000"` where it is not.

### The page describing the field has been rewritten

`skills/letapis/references/response.md` now covers what the field does NOT say as carefully as
what it does — which absences mean what, and why a heading's wording is no evidence about the
section under it.

## 26.904.1

### A zero from the call map says what it did not read

`blast_radius` used to answer an unknown name and a name it could not read the same way: an empty
`callers` list. Those are different facts, and the answer now separates them.

    "callers": [], "caller_count": 0,
    "unread": [{"extension": ".abap", "files": 757, "with_the_name": 1}],
    "hint": "NOT READ: 757 `.abap` files here have no extractor, and 1 of them
             carry this name, so the zero above speaks only for what was read."

`unread` names an extension the engine has no reader for, how many such files sit in the scanned
folders, and how many of them carry the name you asked about. A non-zero `with_the_name` means the
empty `callers` above is about what was read, not about your codebase.

`unparsed` is the neighbouring case: files that were opened and whose reader gave up. A zero beside
an empty `unparsed` and an empty `unread` is a zero about the whole folder.

### A name met inside a string is a mention, not a call

A framework often reaches code by writing its name as text — a command name, a registry key, an
event. The call graph cannot see that by construction, and until now the answer swallowed it.

Those places come back in `mentions`, with `mention_count` for the total before the list is capped:

    "mentions": [{"file": "src/app/commands.ts", "line": 42, "kind": "string"}],
    "mention_count": 3

A mention is never promoted to a call. What a string *means* is the caller's business; this field
says only that the name is written there.

### A class reached through a registry is an edge, not a silence

Some code is never called by name — it is put into a registry under a string key, and whoever wants
it names the key. `registrations` answers from both ends: give it the symbol and you learn the key
it is registered under; give it the key and you learn what answers to it.

    "registrations": [{"key": "product.template", "symbol": "ProductTemplate",
                       "via": "_name", "file": "models/product.py", "line": 18}]

`named_at` is the other half — the places in markup that write that key, with `named_at_count` for
the total. Zero callers beside a registration reads "reached the other way", not "unused".

### What the reader skipped on purpose says so

A reader that deliberately ignores part of a file — a docstring, a comment block — now declares it
in `skipped_on_purpose` instead of leaving the omission invisible. What is missing from an answer
and why is part of the answer.

### The engine answers in English

Diagnostics, hints and refusal messages come back in English throughout.

## 26.831.1

### A PDF with bookmarks now gives you its table of contents

Ask a research scope for its structure and you get the chapters and sections the document carries
in its own bookmarks, with the nesting you can rebuild from them.

    get_research_structure(scope_id="…")

A book-sized tree does not fit in one answer: the engine writes it to a file on its own disk and
hands you the path. Follow it.

Sections come back in one list per chapter, each with `level`, `order` and `file_path`. A
section's parent is the nearest preceding entry of a smaller level. Order runs per document, so
in a scope holding two files `order` 5 can be followed by `order` 0 — that is the second document
starting.

**Only PDF bookmarks are read.** A `.docx`, an `.epub`, a markdown file never carried an outline,
and no re-indexing gives them one. Figures and tables are not built for anyone.

### An empty structure tree tells you which of four things happened

`empty_because` separates four facts:

| Value | What it means |
|---|---|
| `none_found` | bookmarks were read and there are none: a scan, or a PDF published without them |
| `read_failed` | the bookmarks are there and reading them failed: whether this document has a structure is unknown. `message` names the files and the error, and the scope is worth re-indexing |
| `not_built` | no file here carries an outline at all — wrong format for a tree |
| `unknown` | the scope was indexed before any of this existed |

### Your scope was indexed by an older version

`structure_needs_reindex` tells you when the tree holds nodes this engine did not write.
Re-indexing does not clear them — delete the scope and index it again.

### An answer that did not fit names the parameters of the tool you called

When a reply is too large, the engine hands back its size and an address instead of the body. That
refusal now also lists what the tool you called actually accepts, read from its own schema:

    … This tool takes: kind, active.

Narrow with those. They differ per tool — `list_operations` takes `kind` and `active`, memory
recall takes `query`, `limit`, a date window and more — so the names in the refusal are the ones
that will work on the call you just made.

A path that belongs to no tool — the file channel, a panel route — lists none.

## 26.830.2

**A pass** is the engine reading a folder and bringing the index up to date with it. One runs
when a watched file changes, one runs on a timer every five minutes, and you can start one
yourself with `index_folder`. A pass only ever *adds and refreshes*; taking entries out is a
separate job — see the section on removing files.

**Calls** are written as `name(argument=…)`. That is the tool name your client shows, and each
one has an HTTP address given next to it the first time it appears.

---

### Read first: one change can alter what your corpus holds

#### A `.gitignore` in a watched folder no longer affects indexing

**Your corpus will grow.** Everything a `.gitignore` was keeping out becomes eligible on the
next pass — for many folders that is `data/`, `dist/`, fixtures, generated files. If any of it
should stay out, move those patterns into the folder's own rules **before** the next pass runs,
not after: once entries are in, taking them out is a second job.

    update_folder(path="…/your-folder", ignore_patterns=["build/", "fixtures/"])
    POST /api/v1/files/update

`ignore_patterns` replaces the folder's list — it does not append to it. Read the current one
first if the folder already has rules.

A `!` line that used to let something back in has the same meaning written among the folder's
rules. Write it there and it keeps working.

    folder_rules(path="…/your-folder")
    GET /api/v1/files/folder-rules?path=…/your-folder

That answer names every rule dropping files in this folder and which layer carries it, so you
can see what your folder is left with before anything runs.

---

### What decides whether a file is indexed

Three lists of patterns, glued into one in this order, and **the last line that matches wins** —
so a rule written lower overrules the same rule written higher:

    1. the engine's built-in list
    2. your config
    3. the folder's own rules      ← lowest, so a `!` here overrules the two above

Two more things drop files and are **not** part of that list, so no `!` reaches them: the VCS
directories (`.git/`, `.svn/`, `.hg/`), which sit below the folder, and the sets matching by file
extension, by file name, or by a substring that marks a secret. `ignore_patterns()`
(`GET /api/v1/files/ignore-patterns`) lists every layer and says which of them a folder may
overrule.

#### One folder needs the file type your config excludes everywhere

Write the cancellation among that folder's own rules, prefixed with `!`:

    update_folder(path="…/vendor-docs", ignore_patterns=["!*.md"])

That folder keeps them; every other folder still drops them. There is no separate field for
this and no list of allowed values to pick from — a `!` line is an ordinary rule that happens to
sit lower than what it overrules.

A rule carried by more than one layer is only cancellable when every one of them is. `.DS_Store`
is carried by three, so a `!` on it does nothing.

#### A file is on disk and search does not find it

    folder_rules(path="…/addons_oca")

Next to each dropping rule the answer names the layers it came from. That is which one caught
your file.

#### You added an exclusion and the files are still in the index

A pass will not remove them. Entries already in the index stay until you sweep them out:

    cleanup_orphaned_files()
    POST /api/v1/files/cleanup

It drops index entries nothing currently backs — a file gone from disk, or a file excluded by
that folder's current rules. Your files on disk are never touched.

---

### Everything else

#### A file is in the index but searching it returns nothing

The next ordinary pass over its folder reads the file again and fills it in, with no reindex by
hand.

#### You want to tell a folder how to read its files and do not know the names

Name one you know is not there, and the refusal tells you what is:

    update_folder(path="…/your-folder", parser="no-such-name")
    → error: unknown_parser, with known_parsers and known_lenses in the answer

Parsers cut files into chunks; lenses read the links between them. A name may be registered as
one, the other, or both. Nothing is written when the name is unknown, so the folder keeps the
setting it had.

What your engine has depends on the build it was made from, so the refusal is the list.

#### You ask what the engine is busy with and get thousands of lines back

    list_operations(active=true)
    GET /api/v1/operations?active=true

`active` narrows the answer to work that is queued or running. Without it you get every
operation the engine remembers; when that does not fit in one answer, the engine writes it to a
file on its own disk and hands you the path.

The summary of a finished operation is in `result`. If your code reads it from `detail.result`,
move to `result`: it is there for every ending except `ERROR`, which carries `error` and nothing
else. A run someone stopped still hands you the summary it had by then.

#### One pass over your Odoo folders will be slow after this upgrade

Files in a folder you named `odoo-xml` are read again once, on the first ordinary pass after you
install. Nothing to do on your side. Folders named anything else are untouched.

#### Files that failed to get embeddings take a long time to retry

The retry pass asks for everything waiting at once instead of one file at a time, so it spends
its time on the work rather than on round-trips to the embedding service.

#### A pass over a large folder takes longer than the work in it

The search for records whose file is gone runs on its own schedule, so an ordinary pass reads
only what it removes.

## 26.828.3

### A folder names how its files are read

A watched folder can name a lens, and both halves of the engine answer to that name: the one
that reads links and the one that cuts files into chunks. Set it with `update_folder`:

    update_folder(path="…/magento2/app/code", parser="magento")

The engine refuses a name it does not know and tells you what it has. Parsers and lenses are
listed separately, because a name can be known to one side and not the other. `magento` is the
name for a Magento tree; `odoo-xml` and `xml` were already there.

### Magento's wiring is part of the call map

Under the `magento` lens, `blast_radius` reads the wiring the framework declares in markup.
A `preference` in `di.xml` binds an interface to a class, and the map follows it. A plugin
class named `afterSave` resolves to the `save` it wraps. No file spells that link out; the name
is the only place it is written.

### Templates are code

A `.phtml` template answers as a `.php` file does. A method called from inside `<?php … ?>`
comes back as a caller, with the template's path and line. A name written in the surrounding
HTML is not a call and is not reported.

Templates are also cut by their own markup now, so a search hit lands on a whole insert, not
half of one.

### Magento's XML is cut by its declarations

A chunk of `di.xml`, `events.xml`, `webapi.xml` or a layout file is a declaration with its own
name — `preference`, `type`, `virtualType`, `plugin`, `event`, `observer`, `route`, `block`,
`container`, `referenceContainer` and the rest. A search result says which declaration it came
from instead of showing an unnamed piece of markup.

Layout nests a block inside a block, and the name follows the nesting the whole way down:
`content.category.products.category.product.list`. A declaration deep in a layout file carries
its own name rather than riding inside its ancestor.

Chunks already in the index keep the shape they were cut into. Files this release reads
differently get re-cut on the next pass over their folder; the rest are skipped. Restarting the
engine after an install normally starts that pass.

If a folder you named `magento` still comes back as unnamed markup, run `force_reindex` on it.

## 26.828.2

### The call map reads PHP

`blast_radius` answers on PHP. A `.php` file yields definitions and calls the way a Python one
does: functions, methods, and the four type declarations (class, interface, trait, enum). A
declaration with no body is a definition too, so a call by name reaches the interface that
states the contract as well as the class that implements it.

The map reads a bare call, a namespaced call, `$this->x()`, `Klass::y()`, `$x?->y()` and
`new Klass()`. It leaves out a callee with no static name: `$fn()`, `$obj->{$method}()`,
`$obj->{CONSTANT}()`. Those names are decided while the code runs, and taking the written one
would claim a call to a method that need not exist.

PHP symbols keep their own namespace, so a `save` in PHP does not collide with a `save` in
Python, TypeScript, C, Swift or Rust.

The map covers `.php`. A `.phtml` template yields no definitions or calls.

## 26.828.1

### Work on a branch in a copy of the tree

A copy of a repository is indexed without appearing in anyone else's answers. Register it as a
watched folder with `hidden: true` and `supersedes: "<the watched trunk>"`, then name it in
`reveal` on each call: you get your copy, and the trunk it stands in for drops out of that one
answer. Everybody else gets the trunk.

The whole procedure is in `skills/letapis/references/worktree.md`: registering the copy, asking
while you work, catching up with the trunk, retiring it.

### The folder that owns a file decides its fate

`cleanup_orphaned_files` judges a file by the watched folder that owns it, which is the
innermost one whose path covers it. Where folders nest, the inner rules govern the inner files.
`index_folder` and `update_folder` judge the marks by the same rule.

### Cleanup narrows to the folder you name

Pass `path` to `cleanup_orphaned_files` and the sweep covers that folder alone. Ask
`get_indexing_progress` about a research scope with `scope_id` and the answer is about that
scope.

### One question per key in the visibility note

`visibility.hidden_folders` names the hidden folders kept out of this answer.
`superseded_by_reveal` names the trunk your copy stood in for, and appears only when a
substitution happened. You act on them differently: a hidden folder opens when you name it in
`reveal`, while a superseded trunk returns as soon as you stop revealing.

### Refusals with a name

`supersedes` is accepted when it names a watched tree and comes from a folder whose watch is
running. Otherwise the call is refused by name, `supersedes_unwatched` or `supersedes_from_inactive`,
and nothing is written.

`ena_correct_fact` takes `context`, the same free-form payload `ena_add_episode` takes.

## Recall takes a projects filter

`ena_get_context` accepts `projects`. Pass one or several values and you get records from
those projects only. The store does the narrowing, so you get everything that matches, not
the part that surfaced first.

The reply also says how many records carry no project at all — those no filter can reach.

`max_depth` and `min_similarity` are now declared in the tool schema.

## Date windows are applied by the store

`date_from` and `date_to` are a condition on the `t_valid` index. A window returns what it
holds, whatever else is in the corpus and whatever limit you asked for.

Records without a date are returned and counted separately: a window cannot check them, and
dropping them would empty the very questions that ask what was decided.

## search says when a filter does not apply

`types=['episode']` together with `groups` no longer answers zero. Group tags resolve to
watched folders and episodes carry none, so the reply says the filter does not apply here and
names what narrows episodes instead.

## Points no longer carry a copy of their own vector

Points written by this release keep their vector in one place. Copies written by earlier
versions stay where they are — that is your data, and removing it is your call.

`letapis doctor` knows the condition:

    letapis doctor --dry-run --only payload_carries_the_vector

It prints how many points carry a copy and writes nothing. Swap `--dry-run` for `--apply` to
remove them.

The cure takes out one payload key. Vectors are not recomputed, indexes are unchanged, search
results are the same before and after, and nothing is reindexed. It works in batches and stops
if the counts stop adding up. Interrupting is safe: whatever is left is still there next run.

Both halves read the whole collection — the key is not indexed, and indexing it would keep in
memory the thing you are removing. On 50 000 points the dry run takes under half a second and
the cure about ten.

If you do nothing, nothing breaks. The copies keep taking up memory, and they stop growing.
