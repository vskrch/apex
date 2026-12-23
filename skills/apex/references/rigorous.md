# Rigorous work

Read when a change alters behaviour in a risk area listed in `SKILL.md`. This adds independent proof to `implement.md`; it does not replace it. Also open `security.md` for auth, secrets, untrusted input, personal data, dependencies or agent tooling.

## Sequence

1. **Contract.** `apex status`, then `apex contract init --mode Rigorous --task '…' --source '…' --scope 'src/,tests/'`. Resume a matching contract; never overwrite an unrelated one. Add one row per observable behaviour: `apex contract set AC1 --criterion '…' --oracle '<command>'`. Include the forbidden or failure case and what must not change.
2. **Independent tests.** Have a fresh context (`apex-oracle` where available) write failing tests from the requirement, without seeing your approach. Check they fail for the right reason, then `apex oracle lock --files <paths>`. If a locked test is wrong, say why and have it changed openly; never edit around it.
3. **Build** in slices. Record the red and green runs: `apex run --expect-fail --expect-match '<failure>' -- <test>` before, `apex run --label AC1 -- <test>` after. Batch these calls.
4. **Attack it.** Try the negative path. For Python run `apex mutate -- <test>` and kill the survivors that matter. Rehearse rollback for data or production changes.
5. **Close the rows.** Finish editing first, because every edit makes evidence stale. Rerun the proof on the final tree, run `apex diff`, and set each row: `apex contract set AC1 --status PASS --evidence E1,E2`, citing the red and the green run.
6. **Review, then gate.** A verdict is bound to the tree and the contract, so do this last. Run `apex review-brief` and give a fresh reviewer (`apex-reviewer`, or `apex review-run --reviewer <name>` if one is configured) only the brief's path, never your own opinion. Record its verdict word for word with `apex review-record --file <verdict> --reviewer <name>`, then run `apex check`.

## An oracle must be able to fail

A criterion is only as good as its command. `git status` exits 0 on a dirty tree, so it proves nothing about cleanliness; `test -z "$(git status --porcelain)"` does. Before accepting an oracle, ask what would make it go red. A document saying "done" is not an oracle.

## Close or abandon explicitly

A contract covers one task. When scope moves on, finish it or start a new one; do not leave rows at TODO while commits claim success. If a criterion cannot be proven here, leave it `TODO` or `BLOCKED`, explain under `## Proof limits`, and report it as unverified.

On REJECT, fix the blocking findings, rerun affected proof, update the rows and review the new snapshot. If two rounds add nothing material, stop and report what remains. An AI approval does not replace human sign-off on a release.
