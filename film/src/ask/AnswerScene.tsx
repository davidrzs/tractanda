import React from 'react';
import {staticFile, useCurrentFrame} from 'remotion';
import site from '../../public/ask/manifest.json';
import {Caption, lerpView, Marker, Pointer, ramp, Shot, Url, View, Window} from '../theme';

// The search page after Enter (scripts/capture-ask.mjs): the answer box preparing, the two searches
// the model made (German, then French words), then the answer, 14 seconds after Enter. The
// waiting is shortened; the stills are as captured.

const P = site.progress;
// frames at which each still of the progress starts
const SHOW = [0, 8, 24, 38];
export const DONE = 78; // the answer
const STEPS: View = {x: 0, y: 96, w: 860};
const ANSWER: View = {x: 30, y: 196, w: 1210};
const MARK = DONE + 34; // the first line marked
const EVERY = 16;
const link = site.answer.links[0];
const TARGET = {x: link.x + link.w / 2, y: link.y + link.h / 2};
const POINT = MARK + 4 * EVERY + 8;
const CLICK = POINT + 22;
export const ANSWER_DUR = CLICK + 10;

// the lines of the list: from the bullet to the end of the link and its ")."
const lines = site.answer.items.slice(1).map((it, i) => {
  const l = site.answer.links[i];
  return {x: it.x - 5, y: it.y + 1, w: l.x + l.w + 12 - (it.x - 5), h: it.h - 2};
});

export const AnswerScene: React.FC = () => {
  const frame = useCurrentFrame();
  const done = frame >= DONE;
  let still = 0;
  while (still + 1 < SHOW.length && SHOW[still + 1] <= frame) still++;

  let view = STEPS;
  if (frame >= DONE + 6) view = lerpView(STEPS, ANSWER, ramp(frame, DONE + 6, DONE + 30));

  const move = ramp(frame, POINT, CLICK - 2);
  const px = TARGET.x + 260 * (1 - move);
  const py = TARGET.y + 150 * (1 - move);
  const press = frame >= CLICK - 2 && frame < CLICK + 5 ? 1 : 0;

  return (
    <>
      <Caption a="It searches the archive" b="the text of every page, in German and French" at={10} until={DONE - 4} />
      <Caption a="An answer in 14 seconds" b="every line links to the page it rests on" at={DONE + 8} />
      <Window url={<Url host="www.tractanda.ch" path="/en/suche?q=Which+municipalities+plan+to+raise+their+tax+rate+for+2027%3F" />}>
        {done ? (
          <Shot src={staticFile(site.final.file)} height={site.final.height} view={view}>
            {lines.map((l, i) => (
              <Marker key={i} {...l} from={MARK + i * EVERY} />
            ))}
            {frame >= POINT ? <Pointer x={px} y={py} view={view} press={press} /> : null}
          </Shot>
        ) : (
          <Shot src={staticFile(P[still].file)} height={site.view.height} view={view} />
        )}
      </Window>
    </>
  );
};
