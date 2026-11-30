---
name: awase
description: "Line up what the human means with what gets built, on one page: before serious work starts, when work already under way has no agreed account, and again when its direction changes. Use before a substantial code, design or writing task, when a result carries the conversation inside it, when the human says it feels wrong, or when invoked as awase:awase."
---

An agent builds from whatever is nearest: the conversation, the last draft, the wording of the facts it was handed. So what is agreed lives on one page, the work is built from the page, and a change of direction is a change of the page.

A change whose whole effect is plain from reading it needs none of this. Make it.

## The page

One page in the human's language, in a file they can open, outside the commits; say where it is. Sessions and agents on the work go by this file.

1. **Goal.** The problem under the request: check that it is the cause and not a symptom, the end and not a means, and say so if it isn't. Who uses the result and what is different for them; for something read or looked at, the one thing it should say. What is out of scope, and what neighbouring work owns.
2. **Decisions.** Each with its reason, what was or will be built because of it, and whose it is: the human's, with their words, or the agent's. The human not objecting does not make it theirs.
3. **Facts.** Those the decisions and the remaining work rest on, with where you read them, and what you looked for and did not find. Check that the checkout, docs and logs are current. Reproduce a bug before explaining it. Mark each inference with what would confirm it, and keep the mark when you pass it on.
4. **Open.** What only the human can answer, with your recommendation.
5. **Riskiest part.** The strongest case against the plan, and what a small trial showed; if the trial cannot run, what it would be.
6. **Done when.** What the human would call success, in their words; the checks to run; how to use the result by hand.
7. **State.** Done and verified, done and not verified, remaining.

When it outgrows a page, Facts give way first: point to the file and keep the conclusion.

## Getting to the page

- **Nothing built yet.** Read the files, callers and primary sources first. If the human cannot name what they want, show two or three small things to react to; `awase:terms` finds the field's words. If the request is shallow, `awase:deepen`.
- **Work is under way.** Read the human's latest message first. If it disputes something already built, it is a decision, even when phrased as a question: write down your reading of it, marked to confirm, and what it overturns, and go to When the direction changes. Fill State from the branch, diff, PR and tests, then the rest. Commit messages, PR text and earlier agents' reports are claims, and a green check may be a rerun: verify those the remaining work rests on. Work nobody asked for, and words of the human's you cannot place after searching the earlier conversation, go to Open.
- **The project has drifted.** Recover Goal from what the code does when run; follow `awase:realign`.
- **Design, copy or docs.** `awase:brief` covers the raw material, directions and sketches.

Reading, read-only commands, drafts and trials need no go-ahead; when a tool is missing, take another way and say so in a line. Put Open to the human together, and keep working on what does not depend on it.

Stop preparing when no remaining answer would change what gets built.

## Building

Hand the page and the files it names to a fresh context; without subagents, work from the page after rereading it. One owner per set of files.

Wording leaks as surely as conversation does. A metaphor in a fact becomes a heading; a label in old copy becomes a label in the new. Use plain words on the page. Contexts given the same material have the same idea, so different directions need different material.

Where the result is judged by eye, show one small piece before building the rest.

## When the direction changes

1. Find which part the human means and what they see there. Say it back in a line. Check under their conditions.
2. Find the line of the page that was wrong; without a page, the decision in the code that was. If none was, the result missed the page: fix the result.
3. Rewrite the line. The old one leaves, and the page stays one page.
4. Take out what was built because of the old line, then build from the new one as if it had been there on the first day. A patch beside it keeps both.

When the human corrects the same thing twice, a line is missing from the page; find it before continuing. When a correction would recur on other work, make it a test, a type, a lint rule or a line in the project's rules, replacing what it supersedes.

## Checking

Use the result yourself, the way Done when says. Then give a context that saw none of the work, on another model if there is one, the result and the page:

- Does it meet Done when? For something read: what does it say in one sentence, and is that the page's sentence?
- What does no line of the page account for: dropped options, earlier versions, the requester's words, narration, parallel old and new paths, wording in [reads-as-ai.md](../review/references/reads-as-ai.md)?
- Which claims have no source?

A fault is reported once it has been reproduced. Say what was checked and what was not. Checking can cost as much as building, so check the small trial first, and the whole once.
