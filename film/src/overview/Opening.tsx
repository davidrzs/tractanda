import React from 'react';
import {AbsoluteFill, interpolate, random, useCurrentFrame} from 'remotion';
import {Brand, INK, MAP_LAKE, MAP_NONE, MAP_STEPS, MUTED, PAPER, ramp, swiss, Up} from '../theme';
import {copy, SceneProps} from './copy';
import {cantons, communes, height, lakes, width, withDocuments} from './map';

// The film opens on the name, which moves up into the corner as on the site; the map of the
// communes comes in beside the site's own headline. Frame 0 is also the last frame of the film.

// "über 2'000 Gemeinden": the communes with documents, rounded down to the thousand
const OVER = swiss(Math.floor(withDocuments / 1000) * 1000);
export const OPENING_DUR = 180;

export const BRAND_START = 56; // size of the mark in the first and the last frame
const MOVE = [22, 52];
const MAP_IN = [34, 58];
const SWEEP = 56;
const SPREAD = 72;

// The communes take their shade from west to east, with a little noise so the front is not a
// ruler line. Each switches at once: a fade would pass through pale, pink tints of the red. The
// order is for the picture only.
const delay = new Map(
  communes.map((c) => [
    c.id,
    SWEEP + ((c.cx / width) * 0.85 + (c.cy / height) * 0.15) * SPREAD + random(`d${c.id}`) * 12,
  ]),
);

const SwissMap: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <svg viewBox={`0 0 ${width} ${height}`} style={{width: '100%', height: '100%', display: 'block'}}>
      <defs>
        <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
          <line x1="0" y1="0" x2="0" y2="6" stroke="rgb(24 24 27 / 0.4)" strokeWidth={1} />
        </pattern>
      </defs>
      {cantons.map((d, i) => (
        <path key={i} d={d} fill={MAP_NONE} />
      ))}
      {communes.map((c) => {
        const on = frame >= delay.get(c.id)!;
        return (
          <g key={c.id}>
            <path d={c.d} fill={on ? MAP_STEPS[c.level] : MAP_NONE} stroke={PAPER} strokeWidth={0.3} strokeLinejoin="round" />
            {c.restricted && on ? <path d={c.d} fill="url(#hatch)" /> : null}
          </g>
        );
      })}
      {lakes.map((d, i) => (
        <path key={i} d={d} fill={MAP_LAKE} />
      ))}
      {cantons.map((d, i) => (
        <path key={i} d={d} fill="none" stroke={PAPER} strokeWidth={1.1} strokeLinejoin="round" />
      ))}
    </svg>
  );
};

const Key: React.FC<{color: string; border?: boolean; hatch?: boolean}> = ({color, border, hatch}) => (
  <span
    style={{
      width: 11,
      height: 11,
      borderRadius: 2,
      background: hatch ? `repeating-linear-gradient(125deg, rgb(24 24 27 / 0.4) 0 1px, ${color} 1px 4px)` : color,
      display: 'inline-block',
      boxShadow: border ? 'inset 0 0 0 1px #e4e4e7' : undefined,
    }}
  />
);

const Legend: React.FC<SceneProps> = ({lang}) => (
  <div style={{display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 18px', fontSize: 13, color: MUTED}}>
    <span style={{display: 'inline-flex', alignItems: 'center', gap: 8}}>
      {copy[lang].legend.shade}
      <span style={{display: 'inline-flex', gap: 4}}>
        {MAP_STEPS.slice(1).map((c) => (
          <Key key={c} color={c} />
        ))}
      </span>
    </span>
    <span style={{display: 'inline-flex', alignItems: 'center', gap: 6}}>
      <Key color={MAP_NONE} border />
      {copy[lang].legend.none}
    </span>
    <span style={{display: 'inline-flex', alignItems: 'center', gap: 6}}>
      <Key color={MAP_STEPS[3]} hatch />
      {copy[lang].legend.restricted}
    </span>
    <span>{copy[lang].legend.borders}</span>
  </div>
);

export const Opening: React.FC<SceneProps> = ({lang}) => {
  const frame = useCurrentFrame();
  const m = ramp(frame, MOVE[0], MOVE[1]);
  const size = interpolate(m, [0, 1], [BRAND_START, 26]);
  const mapIn = ramp(frame, MAP_IN[0], MAP_IN[1]);
  return (
    <AbsoluteFill style={{color: INK}}>
      {/* the name: centred at first, then in the corner */}
      <div
        style={{
          position: 'absolute',
          left: interpolate(m, [0, 1], [640, 60]),
          top: interpolate(m, [0, 1], [360, 46]),
          transform: `translate(${-50 * (1 - m)}%, -50%)`,
        }}
      >
        <Brand size={size} />
      </div>

      <div style={{position: 'absolute', left: 60, top: 236, width: 450}}>
        <Up at={44} style={{fontSize: 44, fontWeight: 600, letterSpacing: '-0.025em', lineHeight: 1.12, width: 500}}>
          {copy[lang].title[0]}
          <br />
          {copy[lang].title[1]}
        </Up>
        <Up at={54} style={{marginTop: 22, fontSize: 19, lineHeight: 1.55, color: '#52525b'}}>
          {copy[lang].lead(OVER)}
        </Up>
      </div>

      <div
        style={{
          position: 'absolute',
          left: 548,
          top: 132,
          width: 672,
          height: (672 * height) / width,
          opacity: mapIn,
          transform: `scale(${0.97 + 0.03 * mapIn})`,
          transformOrigin: '50% 50%',
        }}
      >
        <SwissMap />
      </div>
      <Up at={128} style={{position: 'absolute', left: 548, top: 610, width: 672}}>
        <Legend lang={lang} />
      </Up>
    </AbsoluteFill>
  );
};
