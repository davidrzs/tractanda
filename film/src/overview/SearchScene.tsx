import React from 'react';
import {staticFile, useCurrentFrame} from 'remotion';
import {Caption, INK, lerpView, ramp, Shot, Url, View, Window} from '../theme';
import {copy, SceneProps, site} from './copy';

// The search on the live site (scripts/capture-overview.mjs): "Tempo 30" typed into the search page, one
// still per letter, then the page of results.

const TYPE = 14; // first letter
const PER = 3; // frames per letter
const ENTER = 50;
export const SEARCH_DUR = 160;

// the edges of each view fall between lines of text
const CLOSE: View = {x: 0, y: 30, w: 560};
const FULL: View = {x: 0, y: 0, w: 1280};

export const SearchScene: React.FC<SceneProps> = ({lang}) => {
  const frame = useCurrentFrame();
  const {typing, input, results} = site[lang];
  const typed = Math.max(0, Math.min(typing.length - 1, Math.floor((frame - TYPE) / PER) + 1));
  const done = frame >= ENTER;

  let view = CLOSE;
  if (frame >= 58) view = lerpView(CLOSE, FULL, ramp(frame, 58, 86));
  // the first hit, from just above its line to the links under it
  const hit: View = {x: results.first.x - 22, y: results.first.y - 8, w: results.first.w + 44};
  if (frame >= 100) view = lerpView(FULL, hit, ramp(frame, 100, 130));

  // the caret: steady while typing, then blinking
  const lastKey = TYPE + (typing.length - 2) * PER;
  const caretOn = !done && (frame <= lastKey + 4 || Math.floor((frame - lastKey) / 14) % 2 === 1);
  const step = typing[typed];

  return (
    <>
      <Caption a={copy[lang].search[0]} b={copy[lang].search[1]} />
      <Window url={<Url host="www.tractanda.ch" path={`/${lang}/suche${done ? '?q=Tempo+30' : ''}`} />}>
        {done ? (
          <Shot src={staticFile(results.file)} height={results.height} view={view} />
        ) : (
          <Shot src={staticFile(step.file)} height={step.height} view={view}>
            {caretOn ? (
              <div
                style={{
                  position: 'absolute',
                  left: step.caret + 1,
                  top: input.y + 12,
                  width: 1.5,
                  height: input.h - 24,
                  background: INK,
                }}
              />
            ) : null}
          </Shot>
        )}
      </Window>
    </>
  );
};
