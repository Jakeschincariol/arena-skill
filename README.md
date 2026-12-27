# The Arena skill

When Claude keeps giving you bad answers, make 100 versions of it fight to the death. One Claude
Code skill. Free, MIT, no signup, no API key, nothing to connect.

You use it when you are not happy with what Claude gave you. Instead of asking again and again,
`/arena` spins up 100 sub-agents and gives every one of them the exact same task, word for word.
Each one gets a different strategy card: a way of reasoning, a workflow and a strategy, so each one
attacks the task differently. Then they pair off. Each attacks the other's solution, each defends
and revises its own, and a judge scores the match on a written rubric. The loser is out. 100
becomes 50, then 25, 13, 7, 4, 2, 1.

What comes back is the one solution that survived, the attacks it beat on the way, and how many
rounds it took.

**It never touches your files.** Every sub-agent writes inside `.arena/`. The winning answer comes
back to you, and using it is your call.

## Install

Paste this into Claude:

```
https://github.com/Jakeschincariol/arena-skill

Install this skill, then confirm /arena works.
```

Or copy the folder yourself, in Claude Code:

```bash
git clone https://github.com/Jakeschincariol/arena-skill.git
cp -r arena-skill/skills/arena ~/.claude/skills/
```

Or as a plugin:

```
/plugin marketplace add Jakeschincariol/arena-skill
/plugin install arena-skill@arena-skill
```

Claude Code namespaces plugin skills, so installed as a plugin it shows up as `/arena-skill:arena`.
Copy the folder instead if you want plain `/arena`. Project-local instead of global: copy the same
folder into your repo's `.claude/skills/`.

It needs Claude Code, because it spawns sub-agents with the Agent tool, and Python 3.8 or newer.
Nothing to pip install.

## Use it

```
/arena
/arena --quick write the headline for our pricing page
/arena --agents 32 fix the flaky test in tests/test_api.py
/arena --seed 7 plan my launch week, I have 6 hours a day
```

On its own, `/arena` takes your last request as the task and the answer you did not like as the one
to beat. Claude can also reach for it without the slash, when you say something like "that's a bad
answer, make them compete". When it starts itself like that, it asks before it spends anything.

| flag | what it does |
| --- | --- |
| `--agents N` | N competitors. Default 100. |
| `--quick` | 16 competitors. The everyday setting. |
| `--seed S` | Same seed, same cards and same bracket. Default random, and recorded. |
| `--wave W` | Sub-agents per wave. Default 10. Only raise it if you raised Claude Code's limit. |

## How it works

1. **Spawn.** N sub-agents, one Agent call each. Every one gets the same task text, byte for byte
   (a test checks it), plus one strategy card. There are 15 reasoning modes (first principles,
   inversion, analogy, adversarial, constraint first, worked example, Socratic, contrarian, systems
   thinking and more), 12 workflows (draft, critique, rewrite; outline first; test first; research,
   then synthesise; three drafts, pick one...) and 12 strategies (simplest thing that works, maximal
   rigour, user empathy first, edge cases first, speed...). That is 2,160 different cards. The
   dealer gives each agent its own, with no repeats.
2. **Attack.** Solutions are paired, and the pairing avoids putting two agents with the same
   reasoning mode against each other. Each side attacks the other's solution through its own card:
   what is wrong, what requirement it missed, the exact input that breaks it. Up to 7 attacks,
   labelled FATAL, MAJOR or MINOR.
3. **Defend.** Each side answers every attack it took, conceding or rebutting with evidence, then
   rewrites its solution to fix everything it conceded.
4. **Judge.** A separate judge sub-agent reads both revised solutions, checks every attack itself,
   and scores both on [the rubric](skills/arena/rubric.md): correctness 30, completeness against the
   task 25, robustness to the attacks raised 20, specificity 15, clarity 10. The judge never sees
   the cards. `bracket.py` does the arithmetic: the higher total goes through, and a solution with a
   verified fatal flaw cannot beat one without. The loser is out.
5. **Repeat.** The survivors carry their revised solutions into the next round. An odd number means
   one bye, never to the same agent twice while anyone else is waiting for one.
6. **Result.** One solution left. You get it, the attacks it survived, its card and the round count.
   If you started from an answer you rejected, a last judge compares the winner with it blind and
   the skill tells you the score, even when the old answer wins.

The 100-agent bracket, from `python3 skills/arena/bracket.py plan`:

```
  round  alive  matches  bye  sub-agent calls  waves
  spawn    100        -    -              100     10
      1    100       50    -              250     25
      2     50       25    -              125     13
      3     25       12  yes               60      8
      4     13        6  yes               30      5
      5      7        3  yes               15      3
      6      4        2    -               10      3
      7      2        1    -                5      3
  total                                 595     70

  alive per round: 100 -> 50 -> 25 -> 13 -> 7 -> 4 -> 2 -> 1
```

The whole tournament lives in one JSON file, managed by `bracket.py`. The main Claude session
only runs the loop and never reads the hundreds of solution files: every sub-agent writes its work
to disk and replies with one line, so the main context holds receipts and bookkeeping, not the
work. If the conversation gets compacted halfway through, `bracket.py next` picks it up from the
file.

## What it costs

The skill is free. The tokens are yours, and 100 agents is a lot of them.

| agents | rounds | sub-agent calls | waves of 10 |
| --- | --- | --- | --- |
| 100, the default | 7 | 595 | 70 |
| 64 | 6 | 379 | 49 |
| 32 | 5 | 187 | 28 |
| 16, `--quick` | 4 | 91 | 16 |
| 8 | 3 | 43 | 10 |

Add one call when there is a rejected answer to beat. Every call reads the task and one or two
solutions, so the bill grows with the size of the task. Use `--quick` or `--agents 16` for
everyday things and save the full 100 for the answer that matters. The skill prints these numbers
before it starts, and `python3 skills/arena/bracket.py plan --agents N` prints them any time.

## Mixed models

By default every competitor is the Claude model you are running. You can also make different models
fight, from any provider, with `run_models.py`:

```bash
python3 skills/arena/bracket.py init --agents 8 --task-file task.md --models model-a,model-b,model-c
python3 skills/arena/run_models.py --runner "python3 examples/bedrock_runner.py"
```

- Models are dealt as evenly as the cards. Where it can, the bracket pairs different models.
- **A model never judges a match it is fighting in.** That is why `--models` needs at least 3.
- `--runner` is any command that reads a prompt on stdin and prints the reply on stdout. The model's
  name is in the `ARENA_MODEL` environment variable. `examples/bedrock_runner.py` does it for Amazon
  Bedrock (it needs boto3).
- These competitors get text only: no tools, and no files except the ones in the run folder that
  their brief points to. Use it for ideas, plans and writing, not for tasks that need to read your
  code.
- If a provider fails, the run stops instead of forfeiting the match. Run the same command to resume.

This costs money at your provider: the number of calls is in the table above.

## The tool

`bracket.py` is standard-library Python. It is the reason the orchestrator never loses track.

```bash
python3 bracket.py plan --agents 100        # rounds, calls, waves. Writes nothing
python3 bracket.py init --agents 100 --seed 7 --task-file task.md [--baseline-file old.md]
python3 bracket.py next                     # what to do now, with the exact command
python3 bracket.py prompts attack           # write every sub-agent brief, list the jobs in waves
python3 bracket.py pairings                 # this round's matches, including the bye
python3 bracket.py collect                  # record the judges' verdicts
python3 bracket.py record r3-m07 a042 --reason "..."   # or record one by hand
python3 bracket.py advance                  # eliminate the losers, pair the survivors
python3 bracket.py status                   # alive and eliminated, per round
python3 bracket.py winner                   # the survivor, the attacks it survived, the rounds
```

The tests run a full 100-agent tournament through that command line with random winners and check
it ends with exactly one survivor, plus 16, 7 and 1 agents, the dealer's guarantees, and every
phase from spawn to the final check with stand-in sub-agents:

```bash
python3 -m unittest discover -s tests -v
```

## The fine print

**"100 versions of Claude" means 100 sub-agents of the model you are running.** Not 100 different
models. What makes them different is the card. The dealer guarantees that no two agents get the
same card, that every reasoning mode, workflow and strategy is dealt as evenly as possible, and that
up to 144 agents, no two agents even share two of their three parts.

**A competitor is its card plus its solution file.** Sub-agents do not remember anything between
calls, so when competitor a017 attacks in round 3, that is a fresh sub-agent handed a017's card and
a017's latest solution. 100 competitors, 595 calls.

**"The best answer" means the one that survived every match.** The judges are Claude too, scoring
against a written rubric that is in this repo for you to read and change. What you get is the
strongest answer this tournament found, not a proof that it is right. That is why it shows you the
attacks it survived, and why it tells you straight when the answer you rejected scored higher.

**100 agents do not all run at the same moment.** Claude Code runs at most 10 tool calls at once by
default (the `CLAUDE_CODE_MAX_TOOL_USE_CONCURRENCY` setting), so the arena runs in waves of 10. The
spawn is 10 waves, the whole 100-agent run is 70, and it takes a while. If you raise that limit,
pass `--wave` to match.

**Expect permission prompts unless you allow edits.** Every sub-agent writes a file into `.arena/`,
and in the default permission mode that is one approval per file. Run it in accept-edits mode
(Shift+Tab).

**Sub-agents cannot see your chat.** The skill writes a standalone task file, and that file is all
100 agents ever know. If a requirement never made it into the file, all 100 miss it. It is at
`.arena/<run>/task.md` if you want to check.

**It never edits your project.** Code changes come back as a diff or as full files inside the
winning answer. Applying them is your call, and the skill asks.

**The same seed gives the same cards and the same bracket.** Not the same answers. The model is not
deterministic.

**It does not fix a bad task.** Vague task in, 100 flavours of vague out.

## Files

```
skills/arena/SKILL.md          the orchestration steps and the exact brief every sub-agent gets
skills/arena/bracket.py        the tournament state machine, standard library only
skills/arena/run_models.py     plays an arena between different models, from any provider
skills/arena/strategies.json   15 reasoning modes, 12 workflows, 12 strategies. Edit freely
skills/arena/rubric.md         the five criteria every judge scores on
examples/bedrock_runner.py     a runner for Amazon Bedrock
tests/                         the tests
```

## Credit

Made by Jake Schincariol, [opusjake.ai](https://opusjake.ai).

## License

MIT. Take it, change it, ship it.
