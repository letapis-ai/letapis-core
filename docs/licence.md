# Licensing the engine

The panel needs no licence: it is open source and updates itself from a public channel. The
**engine** is the licensed part: until this machine has been logged in, it refuses to start and
says so.

## What you need before you start

Two things, typed only into a web page:

* your **licence key**,
* the **email address the licence was issued to**.

There is no public sign-up. If you have the engine but no key, ask us.

You do not need a server address: a released engine has the login page's address built in.

## How it works

You open our login page in a browser **once**, type the key and the email there, and the page
prints a **licence string**, a line beginning `lt_`. You hand that string to the engine, and
that is the end of your part. From then on the machine renews itself: it holds the string on
disk, shows it to the licence service, and gets the next one back together with a fresh copy of
the licence. **The key and the email never reach this machine.**

## Activating from the panel

The engine row carries a **key button**. Press it and a small window opens.

1. The window prints the address of the login page. Open it in a browser; any machine will do,
   it does not have to be this one.
2. On that page, type your licence key and the email the licence was issued to. It answers with
   a string starting `lt_`.
3. Paste the string into the window and press **Activate**.

The window shows you the engine's own answer. On success it says the machine is licensed and
will renew by itself; then press **Start** on the engine row.

The button belongs to a row, not to the machine: it logs in the engine **that row starts**. If a
row cannot be logged in — because it launches a script rather than an engine — the panel refuses
before the window opens and says why on the row you pressed.

## Activating without the panel

The same thing, on the command line, for a machine with no screen:

```bash
letapis license activate                 # prints the login address, exits 2
letapis license activate < string.txt    # hands over the string from a file, exits 0
pbpaste | letapis license activate       # the same on a Mac, from the clipboard
```

The string is taken from the standard input only: written after the command, it is refused.

**Logging in with a string from another key moves this machine onto that licence.** The check
and the write happen under one lock, so a renewal that started earlier cannot write its older
licence over the one you just brought. A renewal at start or before an update is different: it
never moves the machine to another key, and a licence for someone else's key is refused there.

**A refused login says why in a sentence of its own, on stderr, and exits `1`.** The string itself is
never printed. Whatever licence was on disk stays exactly as it was.

| What the sentence says | What it asks of you |
|---|---|
| *That string was not accepted. It may have been used already: a string works once.* | log in again for a fresh string |
| *This licence has run out. Renew it, then log in again.* | renew it, then log in again |
| *This licence has been stopped. Contact us.* | contact us |
| *We do not know this licence. Contact us.* | contact us |
| *The licence document we were handed is not one of ours. Nothing was saved.* | contact us: this is on our side |
| *The licence is signed by a key this build does not know. Nothing was saved.* | contact us |
| *The licence document the service answered with is not readable. Nothing was saved.* | contact us |
| *The licence the service accepted could not be saved on this machine.* | check the licence directory's permissions and free space, then log in again |
| *The licence service could not be reached, or answered badly. Nothing was saved.* | check the connection and try again |

## Checking that it took

In the engine's data directory there is a `license/` folder with a `current` pointer, and in the
directory it names, two files:

```
license.json   the signed licence
token.json     the string, and the moment it stops being good
```

Two files, not three. A `receipt.json` there means the machine is running an **old** engine from
before this scheme, and the way forward is a newer engine and a fresh login.

## Living with it afterwards

| What | How it behaves |
|---|---|
| How long the string is good for | **7 days**, decided by the licence service |
| When the engine asks | at **every start**, and before an engine update — never while it is running. It exchanges the string once the term is inside its last **3 days** |
| What the engine sends | the string and its own version number. Your name, your files and the name of the machine are not sent |
| What comes back | the next string and a fresh copy of the licence, checked before anything is written |
| Service unreachable | the engine keeps working until the string's 7 days run out, and warns |
| Licence revoked | the refusal arrives at the **next start or update**; a running engine keeps running until it is restarted |

There is no weekly login. A machine nobody touches keeps working on its own.

**Do not copy the data directory to a second machine.** Both will work, until the string is
renewed. Then one of them gets the new string and the other is refused, and you will not know
which one it will be until it happens.

## When you need a person again

Three cases only: the data directory was lost along with the string · the licence was revoked and
a new one issued · another machine (a copy) renewed the string first. In all three you log in
again.

## When it refuses

The engine refuses with a sentence:

The engine stops before it listens, and the words stand in its log behind `letapis: stopped:`.

| What you read | What to do |
|---|---|
| *this machine has not been logged in yet* | run `letapis license activate`; it prints the address to open in a browser and takes the string that page gives you back |
| *the licence service gave no answer to use, and there is nothing on this machine to fall back on* | connect this machine to the network and start again |
| *this machine has been unable to reach us for too long* | connect it to the network and start again. The licence itself is fine: the engine has not been able to check in |
| *the string this machine holds was not accepted* | run `letapis license activate` and log in again. A string works once, so this is also what a second copy of this install looks like |
| *the licence ran out* | renew it and start again |
| *the licence was revoked* | contact us to have it restored |
| *the licence service does not know this licence* | contact us |
| *the licence documents are damaged* | remove the licence directory and run `letapis license activate` again |
| *the licence documents were not signed by us, or were edited after signing* | remove the licence directory and run `letapis license activate` again. If it happens twice, contact us |
| *the licence service could not verify this licence* | contact us. Nothing on this machine needs to be removed |
| *the licence is signed with a key this build does not know* | this binary is older than the licence. Update the engine and start again |
| *the licence is being rewritten at this very moment* | another process on this machine is saving a fresh copy of the licence. Start again in a few seconds |
| *the licence documents cannot be read by the user running the engine* | check that the licence directory and the files in it are readable by the user that starts the engine |

Only the two rows about damaged or unsigned documents ask you to remove the licence directory.
Every other refusal leaves a working licence in place, and removing it would only force a new
login.

## The panel's lamp

The lamp says only whether the engine is running. An engine that fails the licence check at start does
not start, so the row is red; one that refuses work later stays green. In both cases the reason is in its
log, `/tmp/letapis-core.log` (the **Logs** button).
