# Reading a response

An answer carries more than the text you asked for, and several of its fields say things the text
cannot. This page is what each one means, and which of them change how you should read everything
else in the result.


## `error: unknown_argument` — nothing was done

The call named an argument the tool does not have. `unknown_arguments` are the names it did not know,
`known_arguments` is everything it reads, and `similar` is a guess from the spelling, given only when there is
one. Fix the name and call again. `index_folder`, `update_folder`, `remove_folder` and `force_reindex` say the
same as `unknown_settings`, with the names it reads in `known_settings`, and no operation is started. The HTTP status
of either refusal is 200.

## `hint` — read this before the results

When the engine did something to your query that you did not ask for, it says so here. **Nothing
else in the answer will tell you**, and the results will look entirely normal.

The one that matters most: a query can come back **keyword-only**, with the semantic half missing
entirely, and the hint is the only place that appears. There are two reasons for it, and the hint
says which one you got.

**Nothing cleared the floor.** The semantic half ran, and no candidate passed the similarity cut:

```
hint: Results are BM25-only: no vector candidate cleared the engine's `vector_floor`,
      so the semantic arm contributed nothing and these rows come from keyword matching alone …
```

**The semantic half failed.** The embedding service failed on the query vector, or the store
failed on the vector search, so the semantic half never ran:

```
hint: Answered by keyword matching alone: the embedding service failed on the query vector,
      so the semantic arm did not run. Cause: <the service's error>
```

When the keyword search failed too, the hint opens with `No search path answered:` and names both
failures. The empty result under it says nothing about the corpus.

**Why that is worse than an empty answer.** Two searches run on every query: one by meaning, one
by literal words. When the meaning half returns nothing, the word half answers alone — and on a
technical query it answers *well*, because the words you typed are the words in the code. The
result looks like a good semantic answer and is a text match. Everything named differently was
never considered.

**What to do about it depends on which one you got.** After the floor, the hint names the next
step for your request, and the contract for `min_similarity` is in its schema — read it there
rather than from a second account here. What belongs on this page is how to read the outcome:
expect a genuinely different set of files, not the same list with more of it. An arm that
contributed nothing does not make the answer shorter, it makes it a different answer.

After a failure, nothing in the query brings the semantic half back: not rephrasing, not
`min_similarity`. The cause is the service the hint names. Until it answers again, read every
result as a text match.

**The other half can fail too**, and then the answer came by meaning alone:

```
hint: Answered by meaning alone: the keyword search failed, so an exact word or name may be
      missing here. Cause: <the store's error>
```

| The hint opens with | What to do |
|---|---|
| `Answered by meaning alone` | an exact word or name may be missing: ask again before concluding it is not there |
| `The search by meaning found nothing and …` | this is not "no match": half of the search was lost. Ask again |
| `No search path answered` | nothing was searched: ask again later and tell the person |

An engine with embeddings switched off has the keyword search only. When that fails, the answer is
`status: "error"`, with the cause in `message`.

**A file in the place you searched is not indexed yet:**

```
hint: Not everything in this folder is indexed yet: list_folders without `folder` names the file;
      ask the person whether it is needed.
```

The line comes only with a search narrowed by `folder` or `groups`. Do not read the absence of something
there as an answer. `heavy_files` in `list_folders` names the file, says how long it still needs, and holds
the call that leaves it out.

## An episode in a search result

Ordinary search reaches episodes too, and such a row looks unlike the others: `type: "episode"`, the text of the record in `chunk_text`, and none of the file fields — no path, no structural context. It is not malformed; it is a memory record surfacing in a corpus query. Take the record whole from [memory](memory.md) by its `id`.

## The scores — read the shape, not the first row

**Did anything separate the results?** Top value minus bottom value of a field. A clear leader with a
drop behind it means the engine sorted this. Rows within a few thousandths of each other mean it did
not, and the order in front of you is arbitrary — first place in a flat answer is not an answer.

**Which field did the separating?** The fields disagree, in both directions: either can be flat while
another spreads, and they can contradict outright — the row holding the highest `similarity` can hold
the lowest `rerank_score` and sit last. A position is a claim by one measure. Name the measure that
made it before you trust it.

**A flat answer is cured by narrowing the scope, not by rephrasing.** Restrict `folder` / `groups` to
where the material lives. Synonym-hunting changes the wording, not the shape.

| Field | Spread means |
|---|---|
| `rerank_score` | the only scale falling near zero; extremes informative, middle not |
| `similarity` | a cosine; an absent subject can still show 0.3–0.5, so its **presence** says more than its size |
| `relevance` | can be the separator when the cross-encoder is flat |
| `rrf_score` | a function of POSITION — never read as quality |

Each field's name is its scale; they are never compared against one another, and an absent field was
not measured rather than measured zero. No thresholds here on purpose: a scale moves when its model
is replaced.

**No score says the answer came from the right corpus** — a wrong-corpus hit scores in the same band.
The path separates them, long before any number does.

## `word_chunk` — the keyword-matched chunk riding on a file row

A file row shows one chunk of the file — `chunk_text` and `chunk_index` — even
when several of its chunks matched: the per-file merge folds the file to a
single row, and until now the cost of the fold was only the count
`chunks_matched`. When the keyword arm matched a chunk other than the one the
row shows, that chunk's text disappeared from the answer — the match stayed
visible only as a number.

Such a row now also carries `word_chunk_index` and `word_chunk_text`: the
chunk the keyword arm matched. The row's own `chunk_text`/`chunk_index` keep
the shown chunk. `structural_context` on such a row describes the shown chunk
only — the keyword chunk carries none.

**Which chunk the row shows.** When the reranker is on, the shown chunk is the
one the cross-encoder judged the best answer to your query, not the one closest
by embedding. The reranker reads up to `search.rerank_chunk_pool` chunks of the
candidate files (the closest by embedding, 50 by default) plus
`search.rerank_bm25_chunks` keyword-matched chunks per query (5 by default); a
file is scored by its best chunk and appears once, with that chunk in
`chunk_text`. The row's `rerank_score` is that chunk's score. With
`use_reranker: false`, or no reranker configured, the shown chunk is the one
closest by embedding, as before. `word_chunk_*` is set against whichever chunk
is shown: it appears when the keyword-matched chunk is a different one.

The pair appears only when there is a second chunk to show: a row whose file
matched by meaning only, or whose shown chunk is itself the keyword match,
carries no `word_chunk_*` keys. As with the other named-scale fields, absent
means "nothing to add", never a measured zero.

## A lone number verifies nothing — check it against its neighbour

Before carrying a number out of an answer as evidence, find the other field of the same answer that
constrains it, and see whether the two agree. A count sits next to a rate; a returned figure sits
next to a total; a flag sits next to the thing it describes. Fields that disagree are the answer
telling you one of them is wrong, and that is a fact you can only get from the pair.

A field with no neighbour to check it against is not thereby trustworthy. It is unverifiable, which
is a different thing, and it should leave the answer labelled as such rather than as a measurement.

The pairing that catches this most often is a counter beside a rate derived from it: a rate cannot
be non-zero if nothing was counted, so a zero counter next to a live rate means the zero is wrong.

**The reranker did not judge everything.** Results it gave no verdict on stay in the answer and carry no
`rerank_score`. That is not a low score: read them.

| The hint says | What to do |
|---|---|
| `The reranker gave no verdict on N of these M results, whole or in part (cause: …)` | read those without `rerank_score` too |
| `Up to N more results without the reranker's verdict did not fit the limit` | raise `limit` |
| `The reranker judged nothing here (cause: …)` | judge the order yourself: it is the order of the merge, and no tail was cut |
| `… more went unread with the cut tail` | if you need them all, ask with `autocut: false` |

## `fused` in the hint — a signal from below only, and it is capped

The hint prints `fused: N → limit: M → returned: K`. When the reranker left results unjudged, the chain names
`limit on judged` and `autocut` as separate links. `N` is the size of the merge, and it is
**bounded above by `4 × limit`**: each arm fetches `limit × branch_candidates_per_result`
(a setting, default 2), and the merge is built from two such lists.

Three consequences, and skipping any of them makes the number lie:

1. **A value at the ceiling is saturation and carries no information.** A nonsense string at
   `limit 3` returned **12 of 12** — the arms hand over their quota for any rubbish.
2. `fused` is comparable across queries only at the same `limit`, and the actual `limit` is
   printed in the hint itself. Check it before comparing, not after. Beyond the ceiling, the pool
   width also decides whether `rrf_min_score` and the vector floor can fire at all — so two
   queries at different limits are incomparable in their CONTENT as well.
3. Below the ceiling it means "at least one arm handed over less than its quota", and there
   are three reasons for that: few documents match by words, vector candidates sit under the
   floor, or the arm was switched off by an explicit `min_similarity`. So "few candidates, the
   corpus does not know this" is a **hypothesis to confirm** with a second query worded
   differently — never a rule.


## `structural_context` — where the excerpt sits, and whether the page goes on

Every hit is an EXCERPT, and nothing in its text says so. Read one as though it were the whole
page and you will write, in perfect good faith, things the page does not say — the commonest way
a summary drifts from its source, and one that rereading the summary never catches. This field is
what tells you otherwise, and it arrives without being asked for.

| Key | What it says |
|---|---|
| `section` | the nearest heading above the excerpt, **at whatever level** — on a page with subheadings this is the subheading, not the section a reader would say it belongs to |
| `section_path` | the chain of enclosing headings down to that one, starting at the page title when the page has one |
| `position` | `"7 of 43"` — the heading above the excerpt is the 7th of the page's 43. It counts headings, not text: "1 of 3" can be nine tenths of the page or two lines |
| `after` | the next heading in the outline — and it is **often a subheading INSIDE your own section** rather than the next section beside it: the outline is one flat list holding every heading of every level, and the answer never says which level an entry has. Read it as "there is more, and it is called X", never as "your section has ended" — and when the heading really is nested inside yours, `after_is_inside_this_section` says so |
| `before` | the previous heading in the outline — **often the heading that CONTAINS your excerpt**, in which case it repeats the second-to-last name in `section_path`. Not necessarily a section beside yours either |
| `section_continues` | `true`, and never anything else: the excerpt stopped before its own section did |
| `after_is_inside_this_section` | `true`: the heading `after` names is nested inside the excerpt's own section, so that section has NOT ended |
| `section_end_unknown` | `true`: the excerpt carried no end line, so whether it read its section out was never established |
| `outline_truncated` | `true`: the stored outline hit the 2000-heading cap, so every count in this field covers a PART of the file |

**`after` is the one to read first.** `"7 of 43"` with an `after` naming a heading you have not
seen means you are holding a fragment. Deciding to open the file is what this field is for.

### The outline is one flat list, so `after` can be inside your own section

The index stores one entry per heading, every level in the same list, in the order the document
writes them. A `###` sits in that list next to the `##` above it, and the answer never says which
level an entry has. `before` and `after` are simply the entries either side of yours.

So one `after` covers two situations that read nothing alike on the page:

```
## Shift handover            <- the excerpt is here, and `section` names this
...
### Checking the shift log   <- `after` names THIS: a subheading of your own section
...
## Escalation                <- on another page, `after` would name a heading like this
                                one instead: the next section beside yours
```

`before` mirrors this from the other side, and there the giveaway is visible: for an excerpt under
a subheading, the previous entry in the outline is the heading that CONTAINS it, so `before`
repeats the second-to-last name in your own `section_path`. That is the outline being read in
document order, not a duplicate.

Both `after` cases come back as a bare string, and nothing distinguishes them.
`after: "Checking the shift log"` does not say the page has moved on from shift handover — it says the next heading in the file is
that one, and here it is part of what you were reading. Read `after` as "there is more, and it is
called X", never as "your section has ended".

**What ends a section is decided by the outline of the material, and in markdown any heading ends
the one before it.** So `section_continues` compares your excerpt against the text up to the NEXT
HEADING, not up to the end of the `##` block a reader would call the section. On a page with
subheadings, no `section_continues` means "you read as far as the next heading" — which can be a
small part of the section as the page reads. In parsed code, where the outline genuinely nests, a
class runs to the end of the class and the key means what it looks like.

### Three keys arrive only when the obvious reading is wrong

`after_is_inside_this_section`, `section_end_unknown` and `outline_truncated` are marks, not
descriptions. Each is present in one state and absent in the other, and the state it marks is the
one where the reading a stranger brings to the answer is false:

| You see | It means | Without it |
|---|---|---|
| `after_is_inside_this_section: true` | the next heading is nested in your own section — it has not ended | `after` is the section beside yours, which is what you assumed |
| `section_end_unknown: true` | there was no end line to compare, so nobody asked whether you read the section out | you read it out (or `section_continues` says you did not) |
| `outline_truncated: true` | the outline was cut at the cap; counts here cover part of the file | the outline is the whole file |

They are never sent as `false`. That is deliberate rather than an omission: the unmarked reading
holds on the great majority of hits, and a key saying so on every hit of every answer would buy
a reader nothing except the confirmation of what they already had right. The label is spent where
it changes an answer.

Which also means the silence is doing work, and copying these keys into your own summary as
`false` throws that work away.

**How you can tell what a missing key means differs between them, and one way is sturdier than
the other.** For `section_end_unknown` and `outline_truncated` the keys around them move with the
state: `section_continues: true` on a neighbouring hit, `position` shifting to `"8 of at least
2000"` — an empty place is legible against a full one.

`after_is_inside_this_section` has no such neighbour. `after` reads the same in both worlds, and
nothing else in the answer moves with it, so its absence is readable on one thing only: the key's
name makes sense the first time you meet it. A name comes with the answer; this page has to have
been read beforehand. If you have never seen the key, you read `after` as the next section along
— which is right — and the day the key does appear, it tells you the rest without sending you
here.

That is the thinner of the two grounds, and it is a bet on the name being obvious rather than an
argument. Worth knowing which of the two you are relying on when you read an absence.

**A key you cannot see is the part to get right.** Each one goes missing in more states than the
one it was added for, and the second state is where a confident misreading comes from:

| Key | Absent when | What its absence does NOT say |
|---|---|---|
| `section`, `section_path` | the excerpt sits above the page's first heading — frontmatter, a preamble — and in no other case | not that the page is unstructured |
| `position` | never, as long as the field itself is there. Above the first heading it takes its other shape, `"start of page, 43 sections"` | — |
| `before` | this IS the page's first heading, or the excerpt sits above it | not that no text precedes the excerpt |
| `after` | no FURTHER HEADING follows in the stored outline — and `outline_truncated` beside it tells you whether "stored" and "in the file" are the same thing here | **not that the page ends here.** Body text under the last heading runs on for as long as it likes, and nothing in this field measures it |
| `section_continues` | the excerpt reached its section's end — or it has no enclosing section at all, being above the first heading. A missing end line is reported separately, as `section_end_unknown: true` | above the first heading, not that anything was checked |

A corpus indexed by an older engine is where the missing end line comes from; on anything a
current engine indexed the line is there, so `section_end_unknown` is a mark you will rarely see
and should trust completely when you do.

**The outline is stored up to 2000 headings per file, and past that limit every count here covers
part of the file.** `position`, and whether there is an `after` at all, are over the STORED
headings rather than the page's. The answer says when that has happened:

- every hit from it carries `outline_truncated: true`, and `position` states what it actually
  knows: `"8 of 2500"` where the file's heading count was stored, `"8 of at least 2000"` where it
  was not — an index written before the count existed reads the outline stopping exactly at the
  cap and reports a floor rather than a number it cannot back.
- an excerpt from PAST the cut is not placed at all. It carries `outline_truncated: true` and
  `position: "past the 2000 stored headings"`, and no `section`, `before`, `after` or
  `section_continues` — because nothing about where it sits is known.

A file with exactly 2000 headings, indexed before the heading count was stored, cannot be told
apart from a longer file cut at the limit, so its hits arrive with `outline_truncated: true` and
`"N of at least 2000"`. A file that size is generated — an export, a merged changelog — and
reindexing it stores the count, after which the answer is exact.

**The whole field can be absent, and that is a different fact from a missing key.** It happens
when the hit IS the file rather than a piece of it — a whole-file hit has no place inside the
file, so there is nothing to name; when the file has no headings for a reader to be placed among,
which is the ordinary answer for data files; when the corpus was indexed before outlines were
stored and has none to answer from; and when the lookup that fetches them fails. None of these is
an error, and none of them says the page is short.

### It describes the page's shape, and nothing about what is written there

Every key here is about SHAPE: which headings the page has, how many, which one the excerpt fell
under. None of them is about the text inside those sections. The one piece of content that does
leak through is a heading's wording, and a heading is the label the author chose for a section,
not a description of what ended up in it.

That distinction is easy to lose, because the field arrives looking like knowledge. Holding
`position: "1 of 3"` and `after: "Escalation"`, it is a short step to a confident-sounding claim
about a page never opened: that the material is short, that some subject is not covered, that the
rest of it is about escalation. Nothing in the answer supports any of that. `position` counts
headings rather than lines, so "1 of 3" measures no proportion of anything; and a heading is a
promise the section may or may not keep.

The step is easy to take without noticing: a reader who would otherwise open the page, or say
nothing at all, builds a statement on `"1 of 3"` about content they have never seen. The field
answers one question — is this an excerpt, and does the page go on — and the move it is there to
prompt is opening the file. If you catch yourself saying what an unread section contains, this
field did not tell you.

**In a PDF read by the extractor the entries can be the document's own bookmarks.** The text is cut by size and
not at them, so `section` names the chapter most lines of the excerpt stand in; the excerpt may open
with the end of `before` or run on into `after`.

**How good the naming is depends entirely on the material:**

| Material | What you get |
|---|---|
| code the extractor parses | function and class names, a true tree — the best case |
| prose with headings | the heading path and the page's own sections — equally good, often better |
| code parsed loosely | an exploded syntax tree: fragments of function bodies and truncated source lines listed as sections |
| shell and similar | first words of lines as section names |
| data files | the field may be absent altogether |

**Judge it per hit rather than trusting it per corpus.** When the section names read like fragments
of source, it is the parser talking; fall back to reading.

`structural_context: false` switches the whole field off, and that also spares the one extra store
round-trip it costs. Worth doing when you are scanning a list of paths and never intend to read a
hit through.

## `pages_unread` — part of this document is not in the index

```json
"pages_unread": {"unread": 3, "of": 412, "why": {"no_text": 3}, "empty": 1}
```

The document was read, and `unread` of its pages gave no text. `why` counts them by reason: `no_text` is
a scan or a picture, and other words name what went wrong. `empty` counts blank sheets apart, and `of` is
missing when the total is not known. **Finding nothing about a subject in such a document proves nothing**:
it may stand on a page nobody read. Open the document. The field is absent when every page was read, when
the reader does not count pages, and under `structural_context: false`.

## `folders_unreachable` — records kept because a folder does not answer

An answer names folders here when the engine could not look into them: a folder it may not open, a disk that is
not mounted, a link to such a place, a watched folder that was renamed. Their records stay in the answer and in
the index, not dropped as if the files had been deleted. The cleanup answers with the same field, and
`folders_unreachable_hint` says what to do: open the folder or connect its disk; if it is gone for good, stop
watching it, add it to the ignore patterns of its watch, or delete the link.

## `saved` — a ceiling on what answering cost you, not a saving

A search answer closes with what it cost against reading the files instead:

```json
"saved": {"bytes": 22767, "of": 26568, "files": 2, "basis": "files_read_whole"}
```

**Read it as a ceiling.** The base assumes every file the answer named was read **in full**, which
no reader does — you open one or two, and in pieces. The real saving is smaller than the number,
and by how much depends on how you would have read them.

Bytes, not tokens: file sizes are known exactly, while a token count would be a guess against a
tokenizer that is not yours.

The field is absent in two cases, and both mean there is nothing honest to claim: no named file
has a stored size, or the answer is no smaller than the files it stands for.

## `blast_radius` — the fields that say what a zero means

| Field | What it actually tells you |
|---|---|
| `symbol_found_on_disk` | **reads as a claim about the disk; is a claim about the files this lookup handed to a reader.** `true` means such a file carries the name — as a definition, a call, a read, a string, or only as text its reader took nothing from: a form the reader does not record, a name written in a comment, a file the reader gave up on. So `true` beside every list empty is a real answer, and `narrowed_by` names why nothing was listed. `false` speaks only for files handed to a reader: a name written in a language with no extractor returns `false` while sitting in those files many times over — `unread` and `narrowed_by` below are what tell you that is what happened |
| `hint` | the one that carries the real reason — an extension with no extractor, a scan narrowed before it began, or a file its reader took nothing from. It opens with `NOT FULLY SCANNED` when the zero speaks for part of what is on disk rather than all of it. Without it the flag above misleads |
| `readers` · `reader_count` | places that **read** the name instead of calling it: a constant, an attribute taken off an object, a name pulled in by an import, a type named in a signature. One record per file and enclosing scope, with the lines, so one file can hold several records; `reader_count` counts records, not files. `hint` gives the number of files and places |
| `candidate_source` | which way the files to read were found — `ripgrep` when it is on the `PATH`, a walk of the index otherwise. The answer is the same either way; what changes is how long you wait for it |
| `caller_count` vs `call_site_count` | distinct callers against distinct places. One caller invoking a symbol three times reads as `1` and `3`; take the first for "one place" and you miss two |
| `definitions` | **count them yourself.** More than one definition of the same name is worth reading whichever language you are in |
| `ambiguous` | fires when a name lives on several *types*. In languages where free functions all sit at module level it stays `false` even with several definitions — so it is not a general duplicate detector |
| `scope_relation` | present on each caller **when a scope was given**. `scope` selects among definitions and cannot select among callers, so the list can hold call sites belonging to other types; this field says which is which |

**Two refusals arrive as `status` rather than as an answer, and in both the call-map lists come back
`null` rather than `[]`.** `scope_required` is an unscoped lookup too broad to answer precisely; it
asks you to narrow with `folder` or `groups`, and `folders` carries the per-folder tally — the one
field a refusal does hand you. `hidden_folder_not_revealed` is a `folder` naming a directory inside
a hidden watched folder that the call did not name in `reveal`; `message` carries the path and the
parameter that opens it, and names any watch of its own under that folder, because those are the
paths the call map can already read. Neither says anything about the corpus, so read the `null` as
the refusal and not as an empty list.

**`callers: []` and `readers: []` are different facts, and the pair is the one to read first.**
`callers` answers "who invokes this"; `readers` answers "who depends on its value". A zero in the
first beside a non-empty second reads **"depended on, not called"** — never "nobody uses it". A
constant read in twelve files has no callers at all, and deleting it on that evidence breaks all
twelve.

**A caller row can carry `via`, and when it does the edge was born of data rather than a call.**
Each row of `callers` is `{file, caller_scope, lines}`; `via` lists the labels of the edges behind
that row, and is present only when the class was *named by data or configuration* instead of
invoked — an impex import writes `translator=`, `processor=` or `cellDecorator=` and the class it
names arrives labelled, `via: ["translator modifier"]`. A call written in code carries no `via`
field at all, so its absence is the ordinary case and reads "a real call, not a named reference".

**Several fields name what the lookup did NOT read, and they are what turns a zero into an answer.**

| Field | What it claims |
|---|---|
| `unread` | an extension with no extractor: `{extension, files, with_the_name}` — how many such files were scanned and how many of them carry your name. A non-zero `with_the_name` means the empty `callers` speaks only for what was read |
| `unparsed` | files that were opened and whose reader gave up: `{extension, files, with_the_name}`. Different from `unread`: there the language is unknown, here the file is. `with_the_name` counts the files that write the name itself — a file can be opened for a name it never writes, when a framework reading looks for a related one — and only those are said to carry the name. Such a file is also counted under `nothing_taken` in `narrowed_by`, and `symbol_found_on_disk` is `true` |
| `skipped_on_purpose` | what a reading leaves out by design, one record per extension and kind: `{extension, files, not_reported, why, extension_contributed}`. `not_reported` names the kind of construct the reading does not report — a call through a function value, the implementation an interface call reaches, a template instantiation — and `why` says why a reading of the file cannot see it. `files` counts the files of that extension that carry your name. `extension_contributed` is `true` when any file of that extension put something into this answer, so the lists above are partial for those files rather than empty; it says nothing about each file on its own. `hint` sums the records up under `READ IN PART`: one paragraph per extension, or per group of extensions with the same list and the same file counts. Where the records of one extension carry different counts, each item keeps its own: the counts are not added up, because the records do not say which file got which reading. When the change you are about to make depends on that kind of construct, check it by hand |
| `mentions` · `mention_count` | places where the name stands inside a **string** rather than in a call. Never promoted to a call: what a string means is the caller's business |
| `narrowed_by` | what kept the answer from listing everything: `{by, detail, carried_the_name}`. Some cuts come **before** the scan — a `folder` you named and the watched folders left outside it, a group, a hidden folder, the watch rules of the folder itself, a place read from disk without a watch (`read_without_watch` — `folder` named a directory its covering watch ignores by its rules, a worktree copy being the standing case, or a place a symlink leads to outside the watched root; such a place is read from disk in full, as an area of its own), an extension with no reader (`no_extractor` — an extension named in neither the reader table nor the hand-kept language and format lists falls here too: those files are counted by extension alone and never opened, so their row carries `carried_the_name: null` and says nothing about the name). Two come **after** a file was handed to a reader — a name treated as background noise (`noise_name`), and a name standing in the file with nothing taken from it (`nothing_taken`), a file the reader gave up on included. `carried_the_name` is a number when those files were opened and carry your name, and `null` when they were never opened — such a row says nothing about the name. `read_without_watch` is the one cut that cannot answer `null`: the place was read in full, so the number is real and `0` there reads *looked, and not there* — the silence the other rows are allowed to keep. A number does not by itself decide `symbol_found_on_disk`: beside `noise_name` or `nothing_taken` the files were handed to a reader and the field is `true`; beside `no_extractor` they were matched as text and never parsed, and the field answers from the other files alone |

A zero beside every one of these empty is a zero about the whole folder. A zero beside a non-empty
one is a zero about a part of it, and the field says which part. **Do not count the empty fields
to decide which you are holding** — `narrowed_by` fills while all the others stay empty, and that
is the ordinary shape of a lookup you scoped with `folder`. Read `hint` instead: it opens with
`NOT FULLY SCANNED` exactly when the answer speaks for a part.

**`registrations` and `named_at` — the edge a call graph cannot see.**

Some code is never called by name: it is put into a registry under a string key, and whoever wants
it names the key. `registrations` answers from both ends — ask the symbol and you learn its key,
ask the key and you learn what answers to it. `named_at` is where that key is written in markup,
with `named_at_count` for the total before the list is capped.

**Zero callers beside a registration reads "reached the other way", not "unused".**

**`scope_relation` has three values, and the third is the one that matters.**

| Value | What is known |
|---|---|
| `in_scope` | the call site sits on the type you asked about |
| `defines_its_own` | it sits on another type that defines this same name itself — so it is almost certainly calling its own, not yours |
| `undetermined` | a test class, a helper, or a type that does not define the name at all. The lookup cannot decide, and says so |

`undetermined` is not a gap waiting to be filled. A call site found by name carries no receiver,
so some of them are genuinely undecidable — and they stay in the answer with that label rather
than being dropped. **A filter would have been quieter and worse**: it would delete exactly the
entries nothing can judge, and the list would then look authoritative while being short.

When the list is mixed, `hint` says so. An answer whose callers are all `in_scope` raises no hint
at all — the warning is earned rather than automatic, because one printed on every scoped answer
is how a real one stops being read.

## What a recall carries

An episode arrives with more than its text, and three of its fields are about the record rather
than the subject: `t_valid` (the date it can be filtered by — **null means it cannot be**),
`provenance` (`user_confirmed`, `observed`, `inferred`, `generated`) and `confidence`. They say how far to
trust the record once you have it; they do not decide where it stands in the list.

Recall searches episodes by meaning and by words, and a cross-encoder orders what both found.
Each episode carries two numbers, on two different scales:

| Field | What it is | Read it as |
|---|---|---|
| `rerank_score` | the cross-encoder's judgement of this episode against your query, 0–1 | the order of the list and the confidence bar both come from it |
| `similarity` | the cosine of the semantic half | **`null` means the episode was found by its words alone**, not that it scored zero |

The two are not comparable, and a high `similarity` beside a low `rerank_score` is an episode
that is near the subject without being about it.

Two numbers head the response and belong to the **session**, not to the answer:

| Field | What it measures | What it does **not** mean |
|---|---|---|
| `Trust` | a running average over this session of whether recalls found confident matches | nothing about whether *this* answer is correct |
| `Self-Continuity` | how close this query is to the previous one in the same session | it drops when you change subject, which is normal and not a warning |

Repeat a query verbatim and self-continuity reads 1.00; ask something unrelated and it falls.
Neither number is a quality signal for the material you got back.

**`memory_barrier` is the one that is.** It appears when nothing crossed the confidence bar:

| Value | What came back |
|---|---|
| absent | at least one confident match |
| `uncertain` | only weak matches — worth reading, not worth resting a claim on |
| `no_match` | nothing about the subject; the list is empty rather than padded with neighbours |
| `not_measured` | the reranker did not answer: episodes are there in the order the two searches merged them, and nobody judged how close they are. Trust is left as it was |

An answer carrying `uncertain` or `no_match` is telling you its own contents are thin;
`not_measured` is telling you the judge was away, which is a different thing.

## What a folder listing tells you beyond paths

`list_folders` is not only "is this indexed". Five of its fields answer questions you would
otherwise guess at: `active` (whether edits in the folder are heard as they happen; `false` — it answers by what was read before), `files_indexed` and
`last_update` (zero files or a date months old is a diagnosis), `ignore_patterns` (the most common
reason a file in a watched folder never appears), `odoo_aware` (which extraction mode decides what
the call graph can see), and `parser` (the reading the folder named for its files — for a C++
project, whether its `.h` files are read as C++).

**`files_indexed` follows the corpus, not the last pass.** Every cleanup that runs to the end
rewrites it from what the store actually holds, so a number that dropped between two readings is
usually a repair rather than a loss. Read it as an order of magnitude, not as a contract: what a
folder holds on disk, what its patterns admit, and what the engine could parse are three different
counts, and only the last one is in here.

**Zero files with `not_walked` beside them is not an empty folder.** Nobody has read it yet, and the field says
why, or that the first walk is still going on. On a folder with files it means that this walk failed, so what is
in the index may be out of date.

**`index_reasons` says why the last pass cut what it cut.** It is a count per word of the verdict
the scan reached about each file: `new`, `size_changed`, `hash_changed`, `no_embeddings`,
`handler_changed`, `handler_version_changed`, `reader_offered` (an extractor can read the file now),
`text_gone` (the extracted text beside the file is not on the disk any more),
`cut_retry` (another attempt after `Parse timeout`), `changed_while_read`, `read_error`, `stat_error`, and
`batch_error` for a batch the store failed to answer. It sits in the whole record of a folder
(`list_folders` with `folder`, or `full=true`) and in `result.index_reasons` of an indexing pass in
`get_operation`. A folder you did not touch that keeps coming back with `hash_changed` is being
rewritten by something on disk; one that comes back with `no_embeddings` is waiting on the
embedder; a pass with an empty `index_reasons` cut nothing, because every file was already in.

**`description` and group tags are free text, and free text outlives its meaning.** A folder
described as one thing and tagged as another will answer confidently from material that is neither.
When a name and its contents disagree, the contents win — count the files or read a couple of hits
rather than trusting the label.

## What a maintenance answer carries

Two of these operations report what they repaired, and the numbers are the only place the repair is
visible — nothing in a later search says it happened.

| Field | Where | What it means |
|---|---|---|
| `claims_withdrawn` | `stale_check` | files whose freshness claim this scan took off, so the next ordinary pass reads them again. Zero is the healthy answer |
| `claims_unreachable` | `stale_check` | the files it could not repair, by path — the one list worth chasing, because those stay broken until someone acts |
| `folders_recounted` | `cleanup_orphaned_files` | watch records whose `files_indexed` this pass brought back in line with the corpus. Zero means every folder already agreed |
| `unowned` | `cleanup_orphaned_files` | indexed files that no watched folder takes; removed |
| `outside_whitelist` | `cleanup_orphaned_files` | indexed files their folder's `file_patterns` no longer take; removed |
| `forgotten_kept` | `cleanup_orphaned_files`, `force_reindex` | forgotten files whose record was kept rather than deleted, so they stay forgotten: in cleanup, files gone from disk (their chunks are dropped); in `force_reindex`, files read again under their mark. Not counted in `files_removed` / `files_deleted` |
| `possible_keys_removed` | `deep_index` | files gone from the disk that bore the extension `.key`: each was a key or a Keynote document, and nothing tells which. `possible_keys_removed_from` names the first ten |
| `moved_to` | `list_folders`, `index_folder`, `force_reindex` | where a watched folder is now, after it was moved |

**No row is ever rewritten in place by either of them.** A file is repaired by being read again on
a later pass, so the corpus answers from the old content until that pass runs — and on a large
folder that is minutes, not seconds.

`status: "moved"` from `index_folder` or `force_reindex` means the folder was moved after it was
registered and nothing was done. Remove the old watch with `remove_folder` on the old path, and
register the new place with `index_folder` on `moved_to`.
