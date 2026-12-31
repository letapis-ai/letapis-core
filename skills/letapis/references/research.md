# Working through a large document

For material that does not fit in context and will not yield to one question: a long PDF, a law, a manual, an unfamiliar module. It is indexed like anything else: take its folder by `index_folder`, wait for `get_operation` to say `done: true`; a PDF or a Word file also waits for the extractor ([corpus](corpus.md) § Documents).

1. **Learn its own words.** Search with `folder` on its directory and `extensions`; `structural_context` names the chapter of each hit, and in a PDF the page.
2. **Ask one narrow question at a time,** in the language of the document.
3. **Read on in the text itself.** `fetch_file` with the `id` of the hit brings the whole text of the document; a search shows one piece of a file.
4. **Write a summary as you go,** outside the conversation. A finding worth recalling goes into memory, `ena_add_episode`, with the document and the page in its text.

A directory holding several books answers for all of them: put a book into a directory of its own to ask it alone.

## What the index does not contain at all

**Only the text layer is indexed.** Whatever a document says in pictures — an icon standing for a
key, a label on a diagram, a value on a drawing, a dimension on a figure, any page of a scan with
no recognition layer behind it — is in the corpus only as the words the extractor recognised there.
What it did not recognise is not ranked low, it is absent: no phrasing reaches it, and no amount of
rephrasing will.

**The tell is not an empty answer. It is a hole inside a passage that came back.** A document
being read this way produced:

> take power off to the controller; then supply power again and keep on pushing ▮ for about
> 5 seconds

The search worked exactly as it should — that is the right passage, the one an expert would point
at. The answer to the question asked ("which button") was never in the corpus, because on the page
it is a drawing. The sentence arrives with a gap where its subject should be, and reads as *hold
[nothing] for five seconds*.

**So: when a retrieved sentence loses its object, stop querying and look at the page.** Render it
and read it yourself. Rephrasing is the wrong instinct here and costs the most time, because every
new query returns the same passage with the same hole, which feels like the search failing when it
is the corpus not holding the thing.

The same applies to the answer that is *almost* right: a passage naming a part number, a wiring
colour or a terminal, where the identifier itself sits in the illustration.
