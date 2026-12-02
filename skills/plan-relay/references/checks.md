# Writing checks

A check is what turns "done" from an opinion into a result. The executor runs it, the planner reruns it at intake, and both see the same answer.

## Kinds

| Kind | Use when | Must have |
|---|---|---|
| `command` | Behaviour can be asserted by a program: tests, builds, linters, greps, curl, a script | `run`, `expects` |
| `evidence` | The result is an artifact that has to be captured first: a screenshot, a recording, an exported file, a log | `produce` (what to capture, how, where to save), `run` (the comparison), `expects` |
| `manual` | Only a person can judge it | `text`, `why_manual` |

`expects` is `exit 0` unless stated otherwise ("exit 1", "stdout contains X"). `dossier.py check` only automates `exit N`; anything else is printed for the reader.

## Rules

1. **Run it before freezing.** A new-feature check should fail now; a regression guard should pass now. Record which in the ledger if it is not obvious. A check you never ran may be wrong in ways nobody will notice.
2. **Paths relative to the repo root.** The executor runs checks from there.
3. **Fast first.** Put the seconds-long checks on the card; the minutes-long ones in global acceptance.
4. **One assertion per check** where practical, so a failure says what broke.
5. **Excluded approaches get detectors.** If an approach broke something before, write the check that would have caught it and reference it in `excluded[].detect`.
6. **A check must fail when the thing it checks does not exist.** Many runners pass on an empty selection: Gradle with several `--tests` filters exits 0 if any one of them matches, pytest `-k` with no match only warns in some setups. Guard such commands with an existence test (`test -f path/To/NewTest.kt && …`) or run the new test in its own invocation.
7. **Detectors guard the present, not the future.** An `excluded[].detect` check is run on every task, so it must pass at freeze. Don't point a detector at a test a later task will write; that makes every earlier task report `partial`. Let the later task's acceptance cover it instead.
8. **Manual is a last resort.** Say why it cannot be automated. If the answer is "no time", it is not a manual check, it is a gap — list it under `gaps`.

## Matching a reference visually

When the goal is "look like X" (a competitor app, a design file, a previous version):

1. **Capture the reference once, at plan time**, into `.plan-dossier/refs/`, on the same device / viewport / scale the executor will use. Name files by state: `refs/keyboard_longpress_i.png`.
2. **Write down how to reproduce the state**: which screen, which input, which gesture. Put it in `produce`.
3. **Compare regions, not whole screens.** Status bars, clocks, cursors and content differ for reasons unrelated to the task. Use `--region x,y,w,h` (reference pixels) for the parts that matter, and `--mask` for parts that must be ignored inside them.
4. **Pick the tolerance from measurement.** Capture the reference twice and compare it with itself; set `--tol` a little above that noise. Antialiasing usually needs 4–10 (mean absolute difference, 0–255).
5. **Geometry beats pixels for layout.** When size and position matter more than color, measure them (element bounds from a UI dump, a DOM query, or connected components in the screenshot) and assert numbers with a tolerance in a small script. Pixel diffs fail on a one-pixel shift that nobody can see; geometry checks don't.

Capture commands that work well:

| Platform | Capture |
|---|---|
| Android | `adb exec-out screencap -p > out.png`; layout: `adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml` |
| iOS simulator | `xcrun simctl io booted screenshot out.png` |
| Web | `npx playwright screenshot --viewport-size=1440,900 URL out.png` |
| Desktop macOS | `screencapture -x -R x,y,w,h out.png` |

`scripts/image_diff.py` (copy it to `.plan-dossier/bin/`) compares two images:

```
python .plan-dossier/bin/image_diff.py REF ACTUAL [--region x,y,w,h ...] [--mask x,y,w,h ...]
       [--tol 6] [--max-bad 0.01] [--pixel-tol 40] [--diff out.png]
```

It scales ACTUAL to REF's size if they differ, then for each region reports the mean absolute difference and the share of pixels differing by more than `--pixel-tol`. It exits 1 if any region exceeds `--tol` or `--max-bad`, and writes a highlighted diff image when asked. Needs Pillow and NumPy.

## Motion and timing

Screenshots cannot check animation. Options, best first:

- Assert the parameters in code (durations, spring constants, curves) against values measured from the reference, with a unit test.
- Record both (`adb shell screenrecord`, `simctl io recordVideo`), extract frames at fixed times with ffmpeg, compare frames with `image_diff.py`.
- If neither works, it is `manual`, with the reference recording in `refs/` so the person compares like with like.
