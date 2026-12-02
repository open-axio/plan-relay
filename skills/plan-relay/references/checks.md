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
8. **An evidence check must have produced its artifact once, from a cold start, before freezing.** "Fails now" has to mean *the comparison* fails, not that the capture never got there. Run the `produce` step against the current build with the target app freshly restarted (force-stop it, open in a new task) and look at the artifact. Capture scripts that drive another app break on state the planner didn't have: the host already open on a different screen, a leftover selection, a dialog. Make the script reset that state itself, retry once, and save a screenshot of where it got stuck when it gives up.
9. **Check the preconditions outside the task first.** Local quotas and journals, login state, a backend that answers, a device on the expected page. The capture script should test them up front and name the one that failed, so neither the executor nor the intake mistakes an environment failure for a failure of the work.
10. **Test every state probe offline before it goes to a device.** A capture script decides things from screenshots ("are we on page X", "is the panel still up"). Run each probe against at least one saved screenshot where the answer is yes and one where it is no, and print the measured value. Single pixels get fooled by look-alikes (a dark glyph on another page reads like a dark button); area probes must avoid icons inside the target (a white mic inside a black pill); a threshold must sit well away from the values you measured, not on them. One untested probe costs a whole device round, and the round reports the wrong thing as the result.
11. **Re-check state right before any input that follows a wait.** After a sleep, the UI may have moved under the planned tap (a panel closed when a backend answered, a toast appeared). Probe first, act only if the state is still the expected one, and aim the tap where a miss is harmless. A stray tap can change persistent state (the selected page, a setting) and poison every later capture in the run.
12. **Manual is a last resort.** Say why it cannot be automated. If the answer is "no time", it is not a manual check, it is a gap — list it under `gaps`.

## Matching a reference visually

When the goal is "look like X" (a competitor app, a design file, a previous version):

1. **Capture the reference once, at plan time**, into `.plan-dossier/refs/`, on the same device / viewport / scale the executor will use. Name files by state: `refs/keyboard_longpress_i.png`.
2. **Write down how to reproduce the state**: which screen, which input, which gesture. Put it in `produce`.
3. **Compare regions, not whole screens.** Status bars, clocks, cursors and content differ for reasons unrelated to the task. Use `--region x,y,w,h` (reference pixels) for the parts that matter, and `--mask` for parts that must be ignored inside them.
4. **Pick the tolerance from measurement.** Capture the reference twice and compare it with itself; set `--tol` a little above that noise. Antialiasing usually needs 4–10 (mean absolute difference, 0–255).
5. **Geometry beats pixels for layout.** When size and position matter more than color, measure them (element bounds from a UI dump, a DOM query, or connected components in the screenshot) and assert numbers with a tolerance in a small script. Pixel diffs fail on a one-pixel shift that nobody can see; geometry checks don't.
6. **Specify the shape model, not the bounding box.** Put the measured model on the card or in the ledger: what kind of shape (rounded rect, ring segment, circle sharing a center with something else), its centre, radii, angles, stroke width, corner radii, every color and gradient stop, font sizes worked out from glyph widths. A box alone lets the executor satisfy the box with the wrong shape — straight pills where the reference has arcs. Before freezing, render your numbers yourself (a few lines of PIL over the reference) and check the edges coincide: if your own model doesn't match, the executor's won't either.
7. **Keep text out of geometric features.** Text rendering differs between apps on the same device (font, weight, hinting). Compare text as line bands (top and bottom of each row) with a tolerance; don't count strokes that a probe line crosses inside glyphs, and mask text interiors from any per-pixel feature. Otherwise the check fails on fonts and the executor chases noise.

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

## Gestures and input

Unit tests of a gesture's pure rules (thresholds, hit zones) pass while the gesture is broken on a device, because event delivery has its own semantics:

- A finger held still produces **no events**. A time threshold ("open after a long press") evaluated only when an event arrives never fires. The rule needs a timer.
- State that should **latch** for the rest of the gesture (a menu that has opened) must not be recomputed from the current position.
- Positions are relative to *something*: the touch-down point, the control's centre, the window. Write down which one the reference measures from; the two differ by up to half the control's size.
- Movement that is neither a tap nor the gesture (a sideways drag) needs an outcome too.

So give gesture cards an `evidence` check that drives the gesture with injected events (`adb shell input motionevent DOWN … MOVE … UP`, Playwright `mouse.down/move/up`), **including a stationary hold**, and captures the state mid-gesture. And treat the reference's timing as a fact to find during grilling: frameworks have fixed defaults that ignore system settings (React Native's long press is 500 ms), so "use the system long-press timeout" is a decision, not a neutral default.

## Motion and timing

Screenshots cannot check animation. Options, best first:

- Assert the parameters in code (durations, spring constants, curves) against values measured from the reference, with a unit test.
- Record both (`adb shell screenrecord`, `simctl io recordVideo`), extract frames at fixed times with ffmpeg, compare frames with `image_diff.py`.
- If neither works, it is `manual`, with the reference recording in `refs/` so the person compares like with like.
