# Demo video

Makes `static/demo.mp4` (website), `static/demo-poster.jpg` and `docs/demo.gif` (README).

The video shows the **real extension code**: the side panel and the content script run in
two iframes on a stage page (`stage.html`), with small stand-ins for Chrome's extension APIs.
The chat is a made-up class group (`chat.html`) with the same message structure as WhatsApp
Web. The summary and translations are **real answers from the Bhashify API**, recorded once
in `recording.json` and replayed, so every render is identical.

`director.js` is the script of the video: camera zooms and pans, the cursor, clicks and
captions, all as functions of time. `record.cjs` advances Playwright's fake clock exactly
one frame at a time and takes a screenshot, so motion is smooth regardless of machine speed.

## Make it

```bash
npm i playwright@1.49.1          # anywhere; run node with NODE_PATH pointing at its node_modules
pip install imageio-ffmpeg       # an ffmpeg build
python -m http.server 8010       # from the repo root, serves the stage
uvicorn app.main:app --port 8000 # only needed to record new answers
```

```bash
node tools/demo/record.cjs record              # (re)record API answers into recording.json
node tools/demo/record.cjs render frames 30    # screenshot every frame at 30 fps
python tools/demo/make_video.py frames --poster 30
```

`record` only calls the API for answers that aren't recorded yet (or failed). Delete
`recording.json` to record everything again. If a model's free daily quota is used up, set
`DEMO_MODEL=gemini-flash-lite-latest` to ask Bhashify for another model. Check the recorded
summary before rendering: the model can get things wrong (one take called Saturday 28 Nov
"Friday"), and that shouldn't end up in a demo.
