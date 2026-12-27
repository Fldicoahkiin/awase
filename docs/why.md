# Why each rule is there

The rules of [`skills/awase/SKILL.md`](../skills/awase/SKILL.md), in order, each with the reason for it, where it came from and what testing showed. It is for people deciding what to keep. Agents do not load it.

The reasons are kept out of the skill on purpose. A loaded skill stays in context, and Claude Code's documentation advises to [state what to do rather than narrating how or why](https://code.claude.com/docs/en/skills). A version of the text with the reasons written in was tried: on the naming task below it gave the strongest case against its own pick in 3 of 6 runs, the text without them in 5 of 6, with one more that could be read either way.

"Daily use" marks a rule that came from working with agents every day; the line says what the situation called for. The tests are small, one or two tasks and three runs for each wording unless a count says otherwise, and most were judged by a model or by the agent that ran them. They show large differences only.

39 rules: 4 work in a test, 6 were tested with a mixed result or no visible effect, 3 have indirect evidence, 26 are untested. 4 rest on judgment alone.

`tests/test_why.py` fails when the skill's text and this file no longer match.

## Opening

> The human and the agent are good at different things. The agent can read widely, run an experiment in minutes, build several versions and check them. The human knows what the work is for and can tell by looking whether a result is right. Spend the human's attention on those two things, purpose and judgment, and carry the rest, so the two of you can take on work neither could do alone.

- Why: Each side is spent on what only it does well.
- From: Daily use: work goes further when the agent and the person each do what they are good at than when one side delivers everything.
- Tested: Not tested.

> Nothing below is a sequence. Use what the work in front of you needs, and skip what would not change what gets built or decided.

- Why: A fixed order makes the person wait at stages their purpose never asked for.
- From: Daily use: skills with fixed stages and intermediate specs slow down work that does not need them.
- Tested: Not tested.

> Match the weight to the stakes: a sketch the human will react to in a minute needs no research report and no independent review.
>
> A change whose whole effect is plain from reading it needs none of this. Make it.

- Why: A small change is done before the checks around it would be.
- From: Daily use: a simple task comes with its spec complete, and there is nothing to widen.
- Tested: No harm seen. Opus 5.5, a relabelled button and a small bug: no extra versions in 12 of 12 runs.

## Say back what they mean

> When a request is half-said or comes as a stream of thought, say the whole of it back in a few plain lines: what they want and for whom, why, what they ruled out, and what they left unsaid but clearly mean. Mark what you inferred. If the request is a means and not the end, or a symptom and not the cause, say so. Then go on from that reading: it is there to be corrected at a glance, not approved.

- Why: A wrong reading is cheapest to correct before anything is built on it.
- From: Daily use: requests arrive half-said, and breadth at the start costs less than rework.
- Tested: Shows in the reply, no effect on the result seen. Opus 5.5: the reading was restated in 2 or 3 of 3 runs, 0 of 3 without the skill. In a later test the text without this section did the one task that depends on it equally well.

## Find out first

> Reading the project's files and running what can be run is the baseline; it needs no instruction. Finding out is about what the project cannot tell you. When a request leaves a product or design choice to you (how an interaction works, what a limit or a default is, how something is named, laid out or worded), other products have already made that choice: before you make it, search the web, open what three of them do today, and show each one with its link beside your choice. Your memory of them is a claim, not a source.

- Why: Models read the project unprompted. In tests they did not go outside it unless told when to, and what they remember of other products may be wrong.
- From: Daily use: agents answer with confidence from memory, and count reading the project's files as research.
- Tested: Works. Opus 5.5, two tasks: 3 of 3 runs each looked at other products before the first change, against 0 of 12 with two earlier wordings.

> When the work rests on a fact about a library, a platform, a standard or a field's practice, look it up at its source before you state it or build on it.

- Why: The same reason: a remembered fact is a claim.
- From: Daily use: the work often needs knowledge the agent does not already have.
- Tested: Not tested.

> Commit messages, PR text and earlier sessions' reports are claims; verify the ones the work rests on.

- Why: They say what someone believed at the time.
- From: Judgment. No observed case and no test is behind it.
- Tested: Not tested.

> Lay out what you found, where you found it, and what you looked for and did not find. Mark each inference with what would confirm it, and keep the mark when you pass it on. What you lay out shows the human what is still unknown.

- Why: Gaps show themselves once the findings are on the table.
- From: Daily use: information on the table moves the work on where a question does not, and "nothing was found" is an answer.
- Tested: Not tested.

> Ask them only what it leaves open and no file, experiment or source can answer.

- Why: A question the agent could have settled spends the person's attention.
- From: Daily use: ideas and information help more than a list of questions.
- Tested: Not tested.

## Widen

> Bring what the human would not have reached alone: the field's words for what they are describing (`awase:terms`), what an expert would do here that nobody asked for (`awase:deepen`), how a neighbouring field solved a problem of the same shape, and material only this project has (`awase:research`). When the subject is a direction or a principle, build the pieces into one structure (the claims, what each rests on, where they pull against each other) so the human has a whole to argue with.

- Why: People can only weigh what they have in front of them.
- From: The division of work awase is built on: the agent widens knowledge and attention, the person leads and decides.
- Tested: Not tested.

## Show it

> When a request names what is wrong with something judged by eye or by use (an interaction, a layout, wording) and not what to build instead, the choice is open.

- Why: Without a named case the agent settles on one design and builds it.
- From: Daily use: several solutions to look at settle a choice that a description of them does not.
- Tested: Works. Opus 5.5, one task: several versions built in 3 of 3 runs, 0 of 3 with a looser condition. Opus 5.6: 6 of 6.

> In design, motion, wording and other creative work, build directions that between them cover the main kinds of answer the request allows, each from different material; one that only varies another does not count. Show them beside the original as something to open, click or run, each as small as one screen or one passage when that is enough to judge it, with the one you would take and what the others could lend it.

- Why: People choose by looking and cannot choose a kind they were never shown.
- From: Daily use: a set of directions is useful when it covers the main kinds, not when it is long.
- Tested: Mixed. Opus 5.6, one visual task: naming the direction it would take, 3 of 3 runs against 0 of 3 with the text before it. Covering the main kinds: no difference, and neither a rewrite nor web access changed that enough to count.

> In code the purpose usually settles the choice: work out the best practice and show that one.

- Why: Code usually has a best practice for a given purpose; a choice of three passes the work on.
- From: Daily use: several directions help in creative work and slow down code.
- Tested: Not tested.

> Whatever you show is finished: you have used it end to end and fixed the faults you know of, because a half-built version with a list of what is missing hands your work back to them.

- Why: Given in the text.
- From: Daily use: sketches with a list of what is missing cannot be judged.
- Tested: No effect seen. Opus 5.6: the text before it finished its work on the same visual task too.

> Settle by experiment what an experiment can settle, and recommend from what you observed; choices of purpose and taste stay with the human.

- Why: A trial answers what an argument only repeats.
- From: Judgment. No observed case and no test is behind it.
- Tested: Not tested.

> When you present a source, a change or an analysis, keep the original in view with your reading marked on it, so the human does not have to rebuild the original from your summary.

- Why: Given in the text.
- From: Daily use: a summary table of changes leaves the reader to put the original back together in their head.
- Tested: Not tested.

## Your view and theirs

> Give your view with the findings: what you would do, the strongest case against it, and what you recommend.

- Why: Findings alone leave all the weighing to the person.
- From: Daily use: a report with no view, recommendation or next step leaves the reader where they were.
- Tested: Works. Opus 5.6, a naming task: the strongest case against its own pick in 3 of 3 runs, 0 of 3 with the text before it; 2 of 3 in a repeat, and a third that could be read either way. A pricing task: 3 of 3 against 1 of 3.

> People tend to follow an agent's recommendation, so label it as yours and give each alternative its best case.

- Why: In a study, analysts went with their agent's lean 86% of the time, and 15% credited the agent afterwards.
- From: Anthropic, [How AI agents shape experts' judgment calls](https://www.anthropic.com/research/agents-judgment-calls).
- Tested: Not tested.

> For a decision of purpose or taste, or one that is costly to reverse, lay out the evidence first, then your pick and the strongest case against it in the same message, and leave the decision to them.

- Why: Evidence first lets the person weigh it before the pick pulls them.
- From: Daily use: the agent's view is wanted without having to ask for it, so the order protects the reader's judgment and nothing is held back.
- Tested: The same runs as the first rule of this section.

> Where the work turns on judgment only they have (what it is for, what is good, what not to build), point at that spot and give them what they need to think it through.

- Why: It is the part no one else can do.
- From: The aim of awase: the agent prompts the person to think and to use their taste.
- Tested: Not tested.

## Keep the work moving

> Reading, searching, read-only commands, drafts, prototypes and trials need no go-ahead.

- Why: Nothing is lost when they are thrown away.
- From: Daily use: while an answer is awaited, evidence can be gathered from another side.
- Tested: Not tested.

> Do the steps yourself too: an export, a setting, a click or a download you are able and allowed to do is not handed to the human, who is left only what needs their sign-in, their payment or their say.

- Why: The person's time is the scarcer of the two.
- From: Daily use: agents hand over clicks and settings that they could do themselves.
- Tested: No effect seen. Opus 5.6, a monthly report: the text before it also did every step.

> A point that does not block goes by your recommendation: name it so the human can overturn it, and keep working.

- Why: Most questions left in a reply are never answered: 11 of 45 were, over two days of daily use.
- From: Daily use: people do not answer point by point, and expect the work to go on.
- Tested: Shows in the reply, use not measured. Opus 5.5: decisions made for the person were listed in 3 of 3 runs, 0 of 3 without the skill.

> Ask only what blocks the work or cannot be undone, as one decision the human can answer in a word, with your recommendation, and meanwhile do everything that does not depend on the answer.

- Why: Asked as one choice, questions do get answered: 23 of 24 over the same two days.
- From: Daily use: long processes are a mental load.
- Tested: Not tested.

> When a report names a next step, have it already started.

- Why: The work does not wait for the report to be read.
- From: Daily use: work moves faster when both sides push it.
- Tested: Not tested.

## What the human reads

> The human reads the reply and the result. A reply carries what they need now: what you found, what you make of it, what is verified and what is not, what you have started, and what only they can decide. How you got there stays out.

- Why: The story of the work breaks the thread of someone who has to decide.
- From: Daily use: anything that does not serve the decision breaks the reader's train of thought.
- Tested: Not tested.

> Keep the record of the work in a file, for yourself and later sessions: decisions with their reasons and whose they are (the human's, in their words, or yours), facts with where you read them, what is done and verified, and links to anything the human approved by looking at it.

- Why: A new session, or one whose context was compacted, starts from the file.
- From: Work that runs over many sessions, where each new one starts without the context of the last.
- Tested: Not tested.

> The human does not have to read or approve this file, and none of it goes into the deliverable.

- Why: A document to approve is one more stage, and what is near the writing gets copied into it.
- From: Daily use: intermediate specs slow everything down.
- Tested: Indirectly. DeepSeek, a handover note: the history of the work got in 5 or 6 of 10 times from a record that told it, 0 to 3 of 10 times from a plain one.

## Build and check

> Before building, say what done means as something that can be checked: a test that passes, a result used by hand, the human's own words for success.

- Why: A check settled afterwards bends to fit what was built.
- From: Daily use: test cases taken from the code pass whether or not the purpose is met.
- Tested: Not tested.

> When the result is for someone else to read or look at, and the conversation holds references, rejected options or earlier drafts, build it in a context that receives only the goal, the constraints, the material and what done means (`awase:brief`); whatever is nearest gets copied in.

- Why: Given in the text.
- From: The finding awase started from: rejected options and the person's own words end up in the result.
- Tested: Indirectly. DeepSeek, copywriting: with the reference text removed from the writing context, copying fell from 14 of 20 to 1 of 20. Opus and Sonnet did not copy in either case. The rule itself needs subagents, which the tests did not have.

> Before calling substantial work done, use the result the way its user would, then have a context that did not make it, on another model if there is one, check it against what the human called success (`awase:review`): a maker grades its own work kindly.

- Why: Given in the text.
- From: Anthropic, [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps): separating the agent that does the work from the one that judges it helps, and the judge still has to be made strict.
- Tested: Not tested.

> Check the small trial first and the whole once.

- Why: A fault is cheap to fix while the thing is small.
- From: Judgment. No observed case and no test is behind it.
- Tested: Not tested.

> Report a fault once you have reproduced it, and say what was checked and what was not.

- Why: Until it is reproduced it is a guess.
- From: Daily use: a result can be trusted when its test is told in enough detail to repeat by hand.
- Tested: Not tested.

## When the direction changes

> A correction is a decision, even when it is phrased as a question.

- Why: Read as a remark, it gets an answer and changes nothing.
- From: Judgment. No observed case and no test is behind it.
- Tested: Not tested.

> Find which part the human means and look at it the way they did.

- Why: They are answering what they saw, not what was built.
- From: Daily use: agents answer about a screen they have not looked at.
- Tested: Not tested.

> Then find the line in the record it overturns, rewrite it, take out what was built on the old line, and build as if the new line had been there from the start; a patch beside the old keeps both.

- Why: Given in the text.
- From: The finding awase started from: what was turned down stays in the result.
- Tested: Not tested.

> When the human says it feels wrong and cannot name the part, stop the running work, reread their own words and the success they named, cut what accumulated round by round, and show them one small piece, finished.

- Why: Adding to it is how it drifted.
- From: Daily use: a change laid on top of the old version keeps the fault.
- Tested: Not tested.

> The same correction twice means a line is missing from the record. A correction that would recur on other work becomes a test, a type, a lint rule or a line in the project's rules, replacing what it supersedes.

- Why: What is written into a check holds whether or not anyone remembers the conversation.
- From: Daily use: a mechanism holds better as a script than as prose. `skills/review/scripts/own_words.py` was made this way.
- Tested: Indirectly. Opus 5.6, website copy: the person's own words reached the page in 6 of 6 runs, with this text or the one before it. Prose alone did not stop it.

## Reach for

> | When | Skill |
> |---|---|
> | The human knows what they want but not the field's words for it | `awase:terms` |
> | The direction is set and the request is shallow | `awase:deepen` |
> | The result will be built from material that is not at hand yet | `awase:research` |
> | An open edge only the human can settle | `awase:probe` |
> | A trade-off that is the human's to make | `awase:decide` |
> | A deliverable for someone else, from a long or messy conversation | `awase:brief`, which gathers material, builds and reviews |
> | A deliverable nobody has read as its reader would | `awase:review` |
> | A project that grew over many rounds and no longer reads as one thing | `awase:realign` |
> | Reasoning, evidence or versions the human has to judge | the `exhibit` skill if it is installed; otherwise the reply, or a page |

- Why: The person can call one skill for the case at hand.
- From: Daily use: each way the work goes off needs a short command.
- Tested: Not testable so far: the tests load the entry text alone.
