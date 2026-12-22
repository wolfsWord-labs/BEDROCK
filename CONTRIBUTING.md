# Contributing

Corrections and improvements are welcome, particularly anything that shows a
number here to be wrong.

## Before a change

Run the checks:

```bash
python tests/verifyBedrock.py
```

All of them should pass before and after your change. If a change is *meant* to
move a number, say which check moved and why in the pull request; do not adjust
the expected value without explaining it.

If you are reporting a discrepancy rather than fixing one, an issue with the
input that produced it (synthetic, not patient data) is the most useful thing
you can send.

## House style

- Match the surrounding code. Names are camelCase, including function names.
- Every module stays runnable on its own, with no import from the others. The
  duplication that costs is deliberate.
- Constants belong in `core/bedrockConfig.yaml` and in each module's `DEFAULTS`,
  never hard-coded at the point of use.
- A calculation that departs from its source paper needs a comment saying so and
  why, and a check in `tests/` that pins the behaviour down.

## Please do not send patient data

Not in issues, not in pull requests, not in test fixtures. Anything needed to
reproduce a problem can be synthesised; see [`examples/README.md`](examples/README.md).

## Copyright in contributions: contributor licence agreement (CLA)

BEDROCK is under AGPL-3.0-or-later, and the author also grants commercial
licences to those who cannot meet the AGPL's terms (see
[`COMMERCIAL.md`](COMMERCIAL.md)). Granting those licences requires holding the
rights to the whole of the code.

So by opening a pull request you agree to this contributor licence agreement
(CLA), and confirm that:

1. the contribution is your own work, and you have the right to submit it;
2. you are not submitting it under an employment or funding arrangement that
   gives someone else a claim to it, or if you are, you have their permission;
3. you license it to the author under AGPL-3.0-or-later, **and** you grant the
   author permission to license your contribution on other terms as part of
   BEDROCK, including commercially.

Point 3 is what keeps the commercial licence possible. Without it, a single
merged contribution would make BEDROCK impossible to license to anyone who needs
terms other than the AGPL. You keep the copyright in what you wrote; this is
permission, not an assignment.

If you would rather not agree to the CLA, say so in the pull request. The change can
still be useful: described in an issue, it can be reimplemented independently.

## Generative AI

If a generative AI model helped you produce a contribution, say so in the pull
request, and confirm that you have read and checked what it produced. The same
statement applies to this repository as a whole; see the acknowledgements in
[`README.md`](README.md).
