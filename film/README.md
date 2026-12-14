# The films

Short films about the site, made with [Remotion](https://www.remotion.dev) from screenshots of the
live site: the scenes are React components in `src/`, what they show is captured by `scripts/`.
Remotion has its own licence, free for individuals, non-profits and small companies.

| Film | Length | Shows | Used |
|---|---|---|---|
| `overview-de`, `overview-en` | 31 s | map, search, a commune's decisions, the source of one, its finances, MCP | start page (`frontend/static/film/`), posts |
| `ask` | 24 s | a question, the answer above the search results, the page it cites | posts |

All are 16:9, 30 frames a second, without sound, and begin and end on the same picture, so they loop.

## Making a film

Needs Node 22, ffmpeg and poppler (`pdftoppm`). About 1 GB of memory; a film renders in about a minute.

```sh
npm ci
npx playwright-core install chromium-headless-shell
npm run capture                          # stills of the live site, German and English
npm run originals -- <raw archive>       # the pages of the PDFs the films open
npm run render -- overview-de            # out/overview-de.mp4 (1080p) and out/overview-de-web.mp4 (720p)
```

`npm run studio` previews a film in the browser, `npm run check` checks the types. Remotion downloads
its own headless browser at the first rendering.

The stills (`public/`) and the films (`out/`) are not in git: a new capture shows the site as it is
that day. To render exactly the same film again, keep `public/`.

`npm run capture:ask` asks the live chatbot one question in a visible browser window; see the script.

## After a change of the site

1. `npm run capture`. It stops when an element it measures is gone; the scenes take all positions
   from the manifest it writes.
2. Check what the film says against the originals: the decision and its page in `OriginalScene.tsx`,
   the three answers in `copy.ts`. The film must not show the name of a private person, and shows no
   document counts, which are soon out of date.
3. Render, then put the web versions on the start page:

   ```sh
   for lang in de en; do
     cp "out/overview-$lang-web.mp4" "../frontend/static/film/tractanda-$lang.mp4"
     npx remotion still src/index.ts "overview-$lang" "../frontend/static/film/tractanda-$lang-poster.jpg" --frame=165 --image-format=jpeg --jpeg-quality=82
   done
   ```
