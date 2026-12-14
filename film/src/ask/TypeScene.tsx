import React from 'react';
import {staticFile, useCurrentFrame} from 'remotion';
import site from '../../public/ask/manifest.json';
import {Caption, INK, lerpView, ramp, Pointer, Shot, Url, View, Window} from '../theme';

// The English start page (scripts/capture-ask.mjs): the question typed into "Search or ask", one still
// per letter, then a click on Search.

const FULL: View = {x: 0, y: 0, w: 1280};
// from just above the label "Search or ask"; below the captured 640 pixels the page is white
const CLOSE: View = {x: 0, y: 412, w: 560};
const T0 = 28; // the first letter
const Q: string = site.question;
// the frame each still starts: one frame a letter, one more after a space
const at: number[] = [0];
let t = T0;
for (let i = 1; i <= Q.length; i++) {
  at.push(t);
  t += Q[i - 1] === ' ' ? 2 : 1;
}
const TYPED = t;
const CLICK = TYPED + 20;
export const TYPE_DUR = CLICK + 10;

// the input scrolls once the text is longer than the box: the caret stays at its right edge,
// before the clear button
const CARET_MAX = site.input.x + site.input.w - 28;
// the Search button, beside the input
const BUTTON = {x: site.input.x + site.input.w + 56, y: site.input.y + site.input.h / 2};

export const TypeScene: React.FC = () => {
  const frame = useCurrentFrame();
  let typed = 0;
  while (typed + 1 < at.length && at[typed + 1] <= frame) typed++;
  const step = site.typing[typed];
  const view = lerpView(FULL, CLOSE, ramp(frame, 12, 36));
  const caretOn = frame <= TYPED + 4 || Math.floor((frame - TYPED) / 12) % 2 === 1;
  const input = site.input;

  // the pointer comes in from below right and presses Search
  const move = ramp(frame, TYPED + 2, CLICK - 2);
  const px = BUTTON.x + 140 * (1 - move);
  const py = BUTTON.y + 4 + 110 * (1 - move);
  const press = frame >= CLICK - 2 && frame < CLICK + 4 ? 1 : 0;

  return (
    <>
      <Caption a="Ask in plain words" b="in English, German, French or Italian" />
      <Window url={<Url host="www.tractanda.ch" path="/en" />}>
        <Shot src={staticFile(step.file)} height={site.view.height} view={view}>
          {caretOn ? (
            <div
              style={{
                position: 'absolute',
                left: Math.min(step.caret, CARET_MAX) + 1,
                top: input.y + 14,
                width: 1.5,
                height: input.h - 28,
                background: INK,
              }}
            />
          ) : null}
          {frame >= TYPED + 2 ? <Pointer x={px} y={py} view={view} press={press} /> : null}
        </Shot>
      </Window>
    </>
  );
};
