import React from 'react';
import {AbsoluteFill, Easing, Img, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

// Colours and type of the website (frontend/src/app.css): white, zinc greys, one dark red.
export const INK = '#18181b';
export const MUTED = '#71717a';
export const PAPER = '#ffffff';
export const BAND = '#f4f4f5';
export const LINE = '#e4e4e7';
export const INPUT = '#d4d4d8';
export const BRAND = '#b3121c';
export const CODE_BG = '#09090b'; // zinc-950, the start page's command line
export const FONT = "'Inter Variable', ui-sans-serif, system-ui, sans-serif";
export const FEATURES = "'cv11', 'ss01'";
export const MONO = "'DejaVu Sans Mono', ui-monospace, monospace";

// the map (frontend/src/lib/Map.svelte): no documents, lakes, and five steps of the brand red
// mixed with white (color-mix in srgb, 56 to 96 per cent)
export const MAP_NONE = '#f4f4f5';
export const MAP_LAKE = '#e3edf4';
const mix = (hex: string, p: number) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return `#${c.map((v) => Math.round(v * p + 255 * (1 - p)).toString(16).padStart(2, '0')).join('')}`;
};
export const MAP_STEPS = [MAP_NONE, ...[0.56, 0.66, 0.76, 0.86, 0.96].map((p) => mix(BRAND, p))];

export const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const ease = Easing.inOut(Easing.cubic);
// 0 to 1 between two frames, eased
export const ramp = (frame: number, from: number, to: number) =>
  interpolate(frame, [from, to], [0, 1], {...clamp, easing: ease});

const swissFormat = new Intl.NumberFormat('de-CH');
export const swiss = (n: number) => swissFormat.format(n);

// fades in and rises a little from frame `at`
export const Up: React.FC<{at: number; children: React.ReactNode; style?: React.CSSProperties}> = ({
  at,
  children,
  style,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame: frame - at, fps, config: {damping: 200}, durationInFrames: 20});
  return <div style={{opacity: s, transform: `translateY(${(1 - s) * 14}px)`, ...style}}>{children}</div>;
};

// a scene's fade in and out, for the overlap between scenes
export const Fade: React.FC<{dur: number; fadeIn: number; fadeOut: number; children: React.ReactNode}> = ({
  dur,
  fadeIn,
  fadeOut,
  children,
}) => {
  const frame = useCurrentFrame();
  const a = fadeIn ? interpolate(frame, [0, fadeIn], [0, 1], clamp) : 1;
  const b = fadeOut ? interpolate(frame, [dur - fadeOut, dur], [1, 0], clamp) : 1;
  return <AbsoluteFill style={{opacity: Math.min(a, b)}}>{children}</AbsoluteFill>;
};

// The mark (frontend/src/lib/components/Brand.svelte): an agenda of three items.
export const Mark: React.FC<{size: number; color?: string}> = ({size, color = BRAND}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" style={{display: 'block', flex: 'none'}}>
    <rect x="2" y="3.5" width="3" height="3" fill={color} />
    <rect x="8" y="4" width="14" height="2" fill={color} />
    <rect x="2" y="9.5" width="3" height="3" fill={color} />
    <rect x="8" y="10" width="14" height="2" fill={color} />
    <rect x="2" y="15.5" width="3" height="3" fill={color} />
    <rect x="8" y="16" width="9" height="2" fill={color} />
  </svg>
);

// the mark and the name, as in the site's header (mark size-6, gap-2.5, text semibold tight)
export const Brand: React.FC<{size: number}> = ({size}) => (
  <div style={{display: 'flex', alignItems: 'center', gap: size * 0.42}}>
    <Mark size={size} />
    <span style={{fontSize: size * 0.8, fontWeight: 600, letterSpacing: '-0.025em', color: INK, lineHeight: 1}}>
      Tractanda
    </span>
  </div>
);

// The browser window of the screen scenes. The site is shown at 1280 CSS pixels wide.
export const WIN = {x: 60, y: 76, w: 1160, h: 580, bar: 34};
export const SITE_W = 1280;
export const SITE_SCALE = WIN.w / SITE_W;

export const Window: React.FC<{url: React.ReactNode; children: React.ReactNode; background?: string}> = ({
  url,
  children,
  background = PAPER,
}) => (
  <div
    style={{
      position: 'absolute',
      left: WIN.x,
      top: WIN.y,
      width: WIN.w,
      borderRadius: 10,
      overflow: 'hidden',
      border: `1px solid ${LINE}`,
      boxShadow: '0 18px 50px rgb(24 24 27 / 12%), 0 2px 6px rgb(24 24 27 / 6%)',
      background,
    }}
  >
    <div
      style={{
        height: WIN.bar,
        background: BAND,
        borderBottom: `1px solid ${LINE}`,
        display: 'flex',
        alignItems: 'center',
        padding: '0 14px',
        gap: 7,
      }}
    >
      {[0, 1, 2].map((i) => (
        <div key={i} style={{width: 10, height: 10, borderRadius: 5, background: INPUT}} />
      ))}
      <div style={{flex: 1, display: 'flex', justifyContent: 'center', marginRight: 51}}>
        <div
          style={{
            background: PAPER,
            border: `1px solid ${LINE}`,
            borderRadius: 6,
            padding: '2px 16px',
            fontSize: 13,
            color: MUTED,
            minWidth: 420,
            maxWidth: 760,
            textAlign: 'center',
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
          }}
        >
          {url}
        </div>
      </div>
    </div>
    <div style={{height: WIN.h, position: 'relative', overflow: 'hidden'}}>{children}</div>
  </div>
);

// an address as the browser shows it: the host dark, the rest grey
export const Url: React.FC<{host: string; path?: string}> = ({host, path = ''}) => (
  <>
    <span style={{color: INK}}>{host}</span>
    {path}
  </>
);

// the line above a window: what the scene shows, in two parts. It comes in at `at` (once the scene
// before has faded out, so two captions never overlap) and, with `until`, fades out there.
export const Caption: React.FC<{a: string; b: string; at?: number; until?: number}> = ({a, b, at = 14, until}) => {
  const frame = useCurrentFrame();
  const out = until === undefined ? 1 : interpolate(frame, [until, until + 8], [1, 0], clamp);
  return (
    <div
      style={{
        position: 'absolute',
        left: WIN.x,
        top: 22,
        display: 'flex',
        gap: 12,
        fontSize: 26,
        lineHeight: 1.2,
        opacity: out,
        whiteSpace: 'nowrap',
      }}
    >
      <Up at={at} style={{fontWeight: 600, color: INK, letterSpacing: '-0.015em'}}>
        {a}
      </Up>
      <Up at={at + 4} style={{color: MUTED}}>
        {b}
      </Up>
    </div>
  );
};

// a highlighter stroke over a line of a screenshot (page coordinates), drawn from left to right
// between frames `from` and `from + 10`
export const Marker: React.FC<{x: number; y: number; w: number; h: number; from: number}> = ({x, y, w, h, from}) => {
  const frame = useCurrentFrame();
  const p = ramp(frame, from, from + 10);
  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        width: w * p,
        height: h,
        background: '#fde047',
        opacity: p > 0 ? 0.55 : 0,
        mixBlendMode: 'multiply',
        borderRadius: 3,
      }}
    />
  );
};

// A screenshot of the site (CSS width 1280, captured at 2x) seen through a camera: `view` is the
// part of the page in the window, x and y its top left corner and w its width in CSS pixels; the
// height follows from the window. Children are drawn in page coordinates on top.
export type View = {x: number; y: number; w: number};
export const lerpView = (a: View, b: View, p: number): View => ({
  x: a.x + (b.x - a.x) * p,
  y: a.y + (b.y - a.y) * p,
  // the width moves in log space, so zooming feels even
  w: Math.exp(Math.log(a.w) + (Math.log(b.w) - Math.log(a.w)) * p),
});

export const Shot: React.FC<{
  src: string;
  height: number;
  view: View;
  children?: React.ReactNode;
}> = ({src, height, view, children}) => {
  const k = WIN.w / view.w;
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        top: 0,
        width: SITE_W,
        height,
        transformOrigin: '0 0',
        transform: `scale(${k}) translate(${-view.x}px, ${-view.y}px)`,
      }}
    >
      <Img src={src} style={{width: SITE_W, height, display: 'block'}} />
      {children}
    </div>
  );
};

// a mouse pointer, at a point in page coordinates (inside a Shot), drawn at screen size
export const Pointer: React.FC<{x: number; y: number; view: View; press?: number; opacity?: number}> = ({
  x,
  y,
  view,
  press = 0,
  opacity = 1,
}) => {
  const k = WIN.w / view.w;
  return (
    <svg
      width={22}
      height={28}
      viewBox="0 0 22 28"
      style={{
        position: 'absolute',
        left: x,
        top: y,
        transformOrigin: '0 0',
        transform: `scale(${(1 - press * 0.12) / k})`,
        filter: 'drop-shadow(0 1px 1.5px rgb(0 0 0 / 0.35))',
        opacity,
      }}
    >
      <path d="M1.5 1.5 L1.5 21 L6.6 16.4 L10 24.6 L13.6 23.1 L10.2 15.1 L17.2 15.1 Z" fill="#111" stroke="#fff" strokeWidth={1.4} strokeLinejoin="round" />
    </svg>
  );
};
