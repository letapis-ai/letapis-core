# Searching a corpus

Asking a corpus a question: phrasing that works, the three ways of reaching into it, and how to
read what comes back. What the corpus is *made of* — adding folders, following long jobs, retiring
material — is [corpus](corpus.md).


## Asking well

```python
mcp__<engine>__search(query="authentication logic", limit=10)
```

A hit carries the file path and an excerpt. **When the excerpt answers your question, you are
done** — opening the file adds nothing but tokens.

### Phrasing decides the answer

Semantic search is sensitive to register, and this is the single biggest lever you have. A query
written the way documentation talks finds documentation; a query written the way the code talks
finds code.

```python
# too abstract — finds tutorials and generic examples
mcp__<engine>__search(query="pydantic schemas API request response models")

# concrete — finds the file you meant
mcp__<engine>__search(query="schemas.py order validation pydantic")
mcp__<engine>__search(query="bearer token validation middleware")
```

What sharpens a query, in rough order of effect:

- **Name the area** — the module, service or subsystem, in the words the project itself uses.
- **Name the file** when you know it: `router.py`, `settings.yaml`.
- **Use the domain's own nouns** — the words that appear in the code, not the category they fall
  into. "webhook retry backoff" beats "error handling".
- **Prefer the specific over the general.** "bearer token validation" and "authentication" reach
  different depths of the same area.

**Sharpening a query and choosing its register are two different moves, and confusing them is the
common failure.** The list above makes a query more precise about the *machinery* — the module, the
file, the names the code uses. That is right when the answer sits in one named place. It is the
wrong move when you are asking where something happens: a symbol name returns the material built
out of that symbol, its tests and its neighbouring definitions, because that is what the corpus
holds about it. Describe what the system **does** and the place that does it comes back instead.

**One check tells you which register you are in: can you point at the file the answer must be
in?** Yes — sharpen as above; the text names itself and there is something to catch on. No —
describe the behaviour rather than the parts, because naming a part is what the structural axis is
for. A sweep is this same check applied to a change you just made (§ Meaning — the sweep).

**A query that returns the wrong thing is worth rewriting once before you reach for another
tool.** Most disappointing results are a register mismatch, not an absence.

### "Where is it" and "who else is there" are different kinds of question

The first is satisfied by one good hit, and ranking is built for exactly that. The second is not
satisfied by any number of good hits, because its whole content is **all of them** — and a ranked
list is truncated by construction. Asking it of search gives you an answer that looks complete and
is not.

The shape of the failure: a query for one attribute value returns a handful of hits out of
several times as many candidates, and some of what it does return are near-misses matching the
shape of the line rather than the value. The full set only comes from an exhaustive pass, and no
rephrasing of the query produces it.

**When the answer is a count, stop searching and enumerate.** Search is how you find *where* to
enumerate; the literal axis is how you enumerate (§ Letters — a literal match). The give-away is
the shape of your own question: "who else", "how many", "every place", "all of the" — none of
those can be answered by something that ranks.

**Name the field before you count, not after.** The same value can mean different things depending
on which attribute holds it — one saying "extends this" and another "opens this" — and a text
match returns both, because the difference is not in the text it matched.

### A question that reads two ways will answer both

A search matches meaning as written, and some phrasings describe an operation and its inverse
equally well. Ask where a discount is *applied to a price* and you can get back the places that
divide it out again to recover the original — the formula appears on both sides of the operation,
the surrounding names are identical, and both readings are honest matches for what you typed.

Most of what such a question returns can be code undoing the operation rather than performing
it — both readings are honest matches for what you typed.

**Ask for the consequence rather than the operation.** "Where is the discount applied" has two
answers in the corpus; "what number goes into the tax computation" has one. The test is whether
your sentence would still describe the code if the operation ran backwards — if it would, you have
not yet said which direction you mean.

### Which language to ask in

Register is one axis, language is another, and on a corpus written in more than one they pull
apart. Code spells its names in English whatever the team speaks; prose — docs, comments, notes —
carries the project's own language. So the language of the question quietly picks the half of the
corpus that answers it.

- **Identifiers, proper names and technical terms: English**, because that is how the code
  spells them and the keyword arm matches letters.
- **Asking about prose: the language the prose is written in.**
- **Asking about code: English plus a name FROM the code.** `RerankerService rerank` beats a
  description of what the thing does — the identifier exists in the source and not in the
  documentation, so the keyword arm has something to catch on.

On a corpus whose code is written in English and whose prose is not, the same question asked in
each language reaches different material: the prose language finds the documentation, English
finds the implementation. The failure is quiet — a fluent, plausible answer built entirely from
documentation, with the implementation never considered.

**Looking for code while asking in another language: give both.** Keep the question in `query` and
put the same question in English into `query_en`:

```python
mcp__<engine>__search(
    query="где решается, какой файл отсеять из выдачи",
    query_en="where is it decided which file is dropped from the results",
    folder="/path/to/repo")
```

Each question brings its own candidates, and the second model judges them all by the English one:
descriptions in your language no longer crowd the code out of the answer. You know a name from the
code — put it into `query_en` too, as you would into an English question.

**Leave it out when you look for a document, a plan, a decision, a rule or a record of memory.**
Those are written in their own language, and candidates by the English question take their places,
those of records of memory first of all. `types: ["episode"]` does not use the field at all.

The answer names `query_en` when it was used. When it was not, the `hint` says why.

### `instruction` — the same query, a different facet

An instruction tells the embedding model what kind of thing you are after, which is often faster
than rewriting the query itself.

```python
mcp__<engine>__search(query="batch processing", instruction="Find documentation explaining this concept")
mcp__<engine>__search(query="batch processing", instruction="Retrieve source code implementing this feature")
mcp__<engine>__search(query="batch processing", instruction="Find configuration files for this setting")
```

Reach for it when a query returns a mix of docs, code and tests and you wanted one of them. Skip
it when the query is already specific, or when you deliberately want everything.

**An instruction changes the embedding and nothing else.** It does not move the similarity floor:
that is one constant the engine applies to every query, whatever its length and whether or not an
instruction came with it.

**Where the model's own response to instructions is concerned, corpora differ.** On some
embedders a well-aimed instruction sharpens a vague query; on others it narrows toward the named
kind of content and costs you the hit you wanted. Settle that half by running the same handful of
queries with and without one and watching where the right answer lands.

### Narrowing

A broad corpus answers broadly. Narrowing is how you turn it into the part you actually mean, and
there are two kinds of it — by **where** something lives and by **what** it is.

| Filter | Narrows to |
|---|---|
| `folder` | one indexed folder, by path prefix — `list_folders` gives the valid values |
| `groups` / `exclude_groups` | folders carrying a tag, and everything except those |
| `extensions` | file types: `["py", "ts"]`. A rule, a guide or a plan that lies in a folder of code: `["md"]`, or the code crowds it out |
| `types` | node kinds, e.g. files against memory |

**A corpus can hold two versions of the same framework, and only the path tells them apart.**
This is the narrowing failure that costs the most, because nothing about the answer looks wrong.
Index two releases of one library and a question about either matches both: same file paths, same
symbol names, same prose. A broad question on such a corpus returns most of its hits from
the release you are not working on, and some of them are *the same chunk* in both — one identifier
apart, every surrounding line identical down to the comments, the two scores a millionth apart.

Ranking cannot save you here and neither can reading carefully: the excerpt is correct, it is
simply from the wrong world. **Name which world you mean whenever the index holds more than one.**

```python
mcp__<engine>__list_folders()                                  # what is indexed, and how many worlds
mcp__<engine>__search(query="…", folder="/corpus/lib-2.0")     # by path
mcp__<engine>__search(query="…", groups=["current"])           # by tag, once the folders carry one
```

**Group tags are the one worth knowing about**, because they are the only filter that is not
derivable from the material itself. A folder can be tagged — by stack, by ownership, by "ours
against vendored", by anything the corpus owner finds useful — and then one query reaches exactly
that slice:

```python
mcp__<engine>__list_groups()                                    # what tags exist, and what carries them
mcp__<engine>__search(query="retry backoff", groups=["backend"])
mcp__<engine>__search(query="retry backoff", exclude_groups=["vendored"])
```

Tags are set on the folder with `update_folder(path, groups=[…])`, and changing them takes effect
immediately — they are a search-time label, not part of the index, so no reindexing follows.

**Several tags add up rather than narrow down.** `groups=["a", "b"]` answers from folders carrying
`a` **or** `b`, not from those carrying both — the filter is a union, and asking for two tags
widens the corpus. Narrowing to an intersection is not something this filter does; reach for
`folder` when you mean one place. `exclude_groups` beats `groups` where they overlap, and a tag
that no folder carries is refused, `unknown_group`, with the tags there are.
`blast_radius` takes the same `folder` and `groups` narrowing, which is what makes a structural
lookup of a common name tractable.

**Groups are folder labels, not document tags**, and the shared word causes real confusion.
Tagging a *document* is a different mechanism: a note vault has its own, outside this engine. `groups` never reaches it — it selects whole watched folders.

The rest of the knobs change the shape of the answer rather than its scope:

| Parameter | What it does |
|---|---|
| `use_reranker` | on by default; `false` gives the raw fused order — see below for when it earns its place |
| `autocut` | drops the files the cross-encoder scored below a hundredth of the best one, and only when it is sure of the best, so the answer can be shorter than `limit`. Omitted, it follows the engine's configuration; `false` forces the full list — see below |
| `include_forgotten` | brings back material deliberately retired — the only way to search what was hidden, and exactly what you want when asking what the corpus *used to* say |

The text around an excerpt is read in the file itself: `fetch_file` with the `id` of the hit. `also_at`
names the lines to begin with, see [response](response.md).

**A knob you do not know about is a knob you do not use.** The common shape of that: four queries,
one per folder, where one query with a group tag would have done.

### The reranker, and why a flat A/B does not mean it is useless

A cross-encoder over the merged result: it re-reads query and document **together**, which the
embedder cannot — that one encodes each side separately and never sees the pair. It reorders the
top candidates before you see them. It reads **chunks**, not whole-file excerpts: for each
candidate file it scores the chunks that came closest to the query, and the file takes the score
of its best one. That chunk is the one the row shows in `chunk_text` — see
[response](response.md) — so with the reranker on, the excerpt under a file is the passage judged
to answer the question, and a file whose answer sits deep inside it is no longer ranked by its
opening.

**Where it earns its place:** a mixed corpus of code, prose and memory, where the embedder is
drawn to topically similar documents. It pulls the concrete implementation up and pushes generic
prose, duplicates and stray notes down.

**On easy queries it is neutral by construction** — the right answer was already first, and there
was nowhere to improve. This is worth knowing *before* you measure: a flat result on an easy query
set says the set had no room, not that the reranker does nothing. Judge it on queries where the
embedder currently gets the order wrong.

### When the answer is shorter than `limit`

When the reranker left some pieces without a verdict, nothing is cut: nobody judged them.

After reranking, when the best score is `0.95` or more, the engine drops the files scored below a
hundredth of it. Every other file it scored stays, up to `limit`; files it never read stand last and go
with the dropped ones, and `autocut: false` brings them back. A file scored `0.1`–`0.4` under a sure
leader is worth opening: when the answer lies in several files, the second half of it often looks like
that.

**Under an unsure leader nothing is cut.** Below `0.95` the whole set comes back, and its length says
nothing about how good it is. Trust the order more than the numbers: right files are found there with
small scores. When every score is small, open the first two or three; if the answer is not there, ask in
other words or look in another folder. What was cut off is said in `hint`, `returned: N`.

### Deciding which to reach for

The list above is what exists. This is the order that works.

**Start by asking what the corpus is made of, not by guessing a path.** `list_folders` gives the
valid `folder` values and `list_groups` gives the tags — and tags may not exist in a given corpus
at all, which is itself worth knowing before you narrow four times by hand. One call each, once
per corpus, and after that you are choosing rather than guessing.

**A folder filter is a path prefix, so it covers nested watches too.** A parent directory that is
itself indexed alongside several of its subdirectories will return hits from all of them under one
`folder` value. That matters most in the negative: an empty result under a parent really does mean
the area is empty, not that the children were excluded.

**`types` separates kinds of node** — `file` for files, `file_chunk` for pieces of their text, `episode` for memory. Use it when a query is pulling documents into a memory question or the reverse.

**`limit` defaults to `search.default_limit` of the engine's `config.yaml` (10 unless it sets another number),
and the default is invisible in the answer.** A result of that size is what the
parameter did, not what the corpus holds; concluding "there are about ten of these" from a
default-sized result is the most common way to be confidently wrong about volume. When the count
itself is the question, raise the limit or ask a tool that reports totals.

### Reading a hit properly

A result carries more than a path and an excerpt — structural context around the hit, and fields
that say what the engine did to your query. How good each of them is depends on the material, and
one of them is the only warning you get when the semantic half of the search did not run at all.
That is [response](response.md).


## Three reaches, and how to run each

[SKILL.md](../SKILL.md) explains why these complement each other. This is how you use them.

### Meaning — the sweep

A fix usually arrives aimed at one place: this file, this method. Real codebases hold **siblings** —
the same pattern, or the same missing guard, in another module, another entry point, another
stage of the same workflow. A sweep is a short semantic search for those, run while the change is
still fresh in your head.

**Run it per change, not batched at the end.** Three moments earn one:

- **An anomaly surfaced** — a silent skip, an unexpected error, behaviour that does not fit. Ask
  the corpus whether this happens anywhere else.
- **You are about to change a specific method.** The plan named one point, because plans name one
  point; the codebase decides how many there really are.
- **You are unsure of the scope.** Sweeping *before* the edit widens what you understand about how
  the change lands.

**How to phrase it.** Describe what you fixed along two or three axes — the behaviour, the guard,
the stage — rather than naming the symbol you touched. The symbol is what a structural lookup is
for; the sweep hunts places that *rhyme* with your change without sharing its names.

**Read every hit as one of three things:** already handled, and it is worth knowing why · genuinely
different, the resemblance is superficial · a missed surface, so either widen the fix or say out
loud that you found it and left it.

Writing the outcome down is what makes a sweep worth running twice. A short table of the surfaces
you checked and why each is safe is the difference between "I looked" and something the next
person can trust.

**When it is overkill:** a typo or a rename carries no behavioural pattern to find; a plan that
already swept upfront has done this work; a fix at a level everything inherits from covers its
siblings by construction.

**What skipping costs:** a surface nobody covered does not announce itself. It sits quietly and
turns up weeks later as an incident, in the one path that was never on the list.

### Structure — `blast_radius`

```python
mcp__<engine>__blast_radius(symbol="action_done")                 # exact callers, plus definitions
mcp__<engine>__blast_radius(symbol="create", scope="SomeModel")   # scope when the name is ambiguous
```

It returns exact call sites with file and line, the definitions, and an `ambiguous` flag when the
name lives on more than one type. Beside the callers it reports the places that **read** the name
rather than call it (`readers`), the places it stands in as a string (`mentions`), the registry
keys it is reached by (`registrations`), and what the lookup was narrowed by before it began
(`narrowed_by`). It walks edges rather than embeddings, so it is deterministic, and it reads the
files on disk, so it follows a branch switch without reindexing.

**Aim at the symbol that carries the impact, not at the facade.** Run it on a widely overridden
method or a UI-facing entry point and you get hundreds of callers, most of them tests. Run it on
the inner symbol that actually does the thing and you get a clean map.

**"Every caller is a test, none in production" is a signal, not an answer.** It usually means the
real entry arrives over a transport — a route, an event, a `model.method` string called from a
front end — which a same-language call graph cannot see. Go looking for the contract string
itself rather than concluding nobody calls it.

**Declarative links live outside the graph.** A call graph is keyed by symbols. A contract that
travels as a **string** — a view attribute read by a template, a config key, a data binding — is
not a symbol and not a call edge, so the lookup comes back empty **by design**. For those surfaces
the honest check is a list-to-list diff of the two sides. Missing one is a silent no-op: invisible
to the graph, invisible to unit tests, visible only when someone opens the page.

**`ambiguous=true` with several definitions is a duplication detector**, not merely a hint to
narrow. The same name on several types is often one piece of logic copied twice, and reading all
the definitions is a cheap way to find drift a semantic sweep would not surface.

**Output larger than you want to read** — narrow with `folder` or a group tag, both of which cut
the files scanned. `scope` is not that kind of filter: it selects among definitions and leaves the
caller list at full length (see below). There is no `limit` here; a structural lookup returns what
it found.

**What comes back needs reading, not just counting.** Two counters mean different things, one
flag claims more than it knows, and the `hint` carries the real reason for a zero —
[response](response.md) § blast_radius.

**Whole languages sit outside the graph, not just declarative links.** A call graph is built by a
parser, and a parser covers the languages it was written for. Everything else — shell scripts,
configuration, templates, generated code — produces no edges at all, and asking the graph about a
symbol defined in one of them returns zero every time.

**A zero has several readings, and the answer says which one you are holding.** The name may be
read rather than called — then `readers` is not empty and the zero means "depended on, not
called". It may live as *data* — a config key, an event name, a registry key — and then
`mentions` or `registrations` carries it. The file may be in a language the parser does not cover,
and `unread` says so. The file may have been handed to the parser with nothing taken from the
name — a form the parser does not record, a comment, or a file the parser gave up on — and then
`symbol_found_on_disk` is `true` beside empty lists. The scan may have been cut short before it
began. In both cases `narrowed_by` says by what. Read those fields before reading a zero as "nothing calls this"; `hint` names the reason in
words: «The name is in no file the map read», «It also stands in N files the map does not read»,
«The lists are not whole for …» — [response](response.md) § `blast_radius`.

**`scope` disambiguates by class or model**, which is worth knowing in a corpus where the same
method name lives on many types. Where names are already unique, it does nothing for you.

**And it narrows the definitions only — it cannot narrow the callers.** A call site is found by
name, and a name does not say which type it was called on; resolving that would mean following
the receiver, which a by-name lookup does not do. So a scoped answer can list call sites belonging
to other types entirely. On a corpus where one method name lived on twelve models, an answer
scoped to one of them returned six callers and **not one** of them was on that model — four were
on other types that define the same name themselves, two could not be decided either way.

The answer labels this rather than hiding it: each caller under a scope carries `scope_relation`,
and a mixed list raises a `hint`. Read that field before you read the list —
[response](response.md) § `blast_radius`.

### Letters — a literal match

A text search answers about strings: a key in a config, a column name, an event name, a value
passed around as data. Names that live as *data* rather than as code are invisible to the graph,
and this is exactly where a text match is the only tool that works.

It is also the pinpoint step **after** a semantic search has located the file: the exact string
for an edit, the exact line to confirm.

**Two traps when refactoring:**

- **A text-match hit is a candidate, not a fact — commented-out code looks alive.** A plain match
  cannot tell a live call from one behind a comment marker. Either build the inventory from
  corpus chunks, which carry enough context to see it, or confirm each hit by reading around it.
- **When you replace a symbol or an event, verify by symbols, not by names.** Turning "publish an
  event, listen for it" into a direct method call makes a text search for the event name blind to
  the callers you missed — the new pattern does not contain the old name, so there is nothing to
  match. The loop that works, per migration step: sweep by meaning for who else takes part → make
  the change → `blast_radius` each symbol you touched → account for every caller as done, known
  remainder, or noise. The same query cheaply reveals dead methods: zero callers of your own is a
  strong candidate for removal.

**Proving a name appears nowhere needs two of the three.** The graph answers about calls, a text
match about strings; a name that lives in a config or as a passed value is visible only to the
second. One axis gives a claim, two give a finding.

## Deep analysis of one document

For a large file or an unfamiliar module, narrow the search to it and read on from the hit in the file itself: [research](research.md).

## When search comes back empty

- **Check you asked the right engine.** With several registered, an empty result most often means
  the corpus you queried never held the thing.
- **Check it is indexed** — `list_folders`, and see [corpus](corpus.md) if it is not.
- **Rewrite the query in the register of the material**, once, before switching tools.
- **If the target is a name rather than a concept**, the semantic route is the wrong one: use the
  structural lookup, or a literal match.

If none of those is it, the fault may be below the query — a half-built index, missing vectors,
chunks out of step with the files. [admin](admin.md) is where that gets diagnosed.
