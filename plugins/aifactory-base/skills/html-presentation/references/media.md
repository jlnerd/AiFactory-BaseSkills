# Demo clips and narration

## Recording

Show the real product. Keep the step script in the deck folder so a clip can be re-recorded after
the product changes. Keep clips under 20 seconds, show one action each, and use a small viewport
(960×540) or zoom so text is readable on a phone.

**Web apps and sites:**

```js
// presentations/<slug>/demo-tour.cjs
module.exports = async page => {
  await page.goto('http://localhost:5173/');
  await page.getByRole('button', { name: 'Run' }).click();
  await page.waitForTimeout(3000);
};
```

```bash
node <skill>/scripts/record_demo.cjs demo-tour.cjs media/tour.mp4 --size 960x540 --trim 1
```

**Desktop apps** (run the app's demo mode on a virtual display and capture it):

```bash
xvfb-run -a -s "-screen 0 1280x720x24" bash -c '
  ./app --demo & APP=$!; sleep 3
  ffmpeg -loglevel error -f x11grab -framerate 30 -video_size 1280x720 -t 10 -i $DISPLAY \
    -c:v libx264 -crf 28 -pix_fmt yuv420p -movflags +faststart media/app.mp4; kill $APP'
```

**Command-line tools:** run the command, save its real output, and record an HTML page that
types the command and prints that output.

Watch every clip (or extract frames) before using it.

## Narration

`narrate.py` voices the notes with the [podcast skill](../../podcast/SKILL.md)'s engines and
caches audio by text and voice, so only edited slides are re-voiced. Kokoro is local and free.
`openai` and `elevenlabs` may sound more natural, cost money and send the notes out: use them only
when the user asks (`--allow-cloud`, key via the credential tool), never for confidential material
without their say-so. Don't imitate a real person's voice.

Fix mangled names with `pronounce`. You cannot hear the result, so ask the user to listen.
