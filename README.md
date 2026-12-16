# Task Handoff Review

Help a new operator recover the state of a partly completed local task without reading the original conversation. The bundled example tracks a fictional course file by a checked digest, distinguishes an unknown result after a disconnect, and makes a goal change previewable and reversible without erasing the earlier direction.

[中文快速开始](QUICKSTART.zh-CN.md) · [Release notes](RELEASE_NOTES.md) · [Boundaries](BOUNDARIES.md) · [MIT License](LICENSE)

## Try a real offline exercise

Use Python 3.12 or 3.13. From the trusted extracted source directory:

```sh
python -B examples/demo.py HARMONY_DEMO
```

Open `HARMONY_DEMO/00-start.html`. You can navigate the exercise with the keyboard, inspect the disconnection, preview without changing direction, confirm in the rehearsal, and reverse the rehearsal while viewing both older paths. It displays records from actual CLI operations on fictional inputs. **The page itself does not update a workspace or resume a real task.** It uses no server; refresh resets the exercise. The status and receipts remain accessible without page scripts, and the terminal is the actual operational interface.

The CLI path demonstrates registering bytes, explicit digest confirmation, snapshot restoration, inspection of scope changes, exact draft approval, and a new revision restoring a prior direction. The student view does not copy teacher-scoped material. Completed labels are confirmations of bytes by the operator, not a guarantee of educational quality. Planning units are not money, effort spent, or predictions of wall time.

## Use the actual terminal interface

From a trusted source checkout:

```sh
python -B tools/portable.py build . Harmony.pyz
python -B tools/portable.py install Harmony.pyz TRUSTED_SHA256 NEW_INSTALL_DIR
```

Use a digest from your trusted local build or another independently trusted digest. Installation refuses an existing directory and does not modify PATH. For a later install, use a new dedicated directory. When offered by this portable utility, `uninstall INSTALL_DIR TRUSTED_SHA256` removes only its exact dedicated files.

Move to a **private local directory outside all Git checkouts** before using real material. Keep sources, workspaces, drafts, outputs, and snapshots there, separate from the installation. Use the installed archive with an absolute path. Run `console WS PROJECT` to view the current direction, last recorded confirmation, task proofs, remaining planning units, and actual operation choices.

- An interrupted signal means the actual state outside the saved workspace is unknown. `resume` verifies the saved ledger; it does not accept an unconfirmed file.
- `propose` writes a sealed draft; it does not change the active direction. Console option 4 applies only a chosen draft with its exact SHA-256 and current base. A change to the workspace can invalidate older drafts. Check the kept and reworked tasks first.
- `undo` requires the current recorded event number, restores the prior direction as a new revision, and leaves old paths visible. It does not return time or money already spent.
- `recover` copies confirmed bytes of a named revision and task to a new private directory. A saved but unconfirmed file cannot be exported by that command. `freeze` and `restore` move private history, not a sanitized share.

Only share a reviewed projection, not the whole workspace or snapshot. The command documentation and [Chinese quick start](QUICKSTART.zh-CN.md) cover the local sequence. No model or ongoing job is launched, no telemetry or networking is used, and no real novice, recovery or time savings was measured.
