import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {Brand, BRAND, INK, MUTED, ramp, Up} from '../theme';

// The name, centred (the last frame of the film too); it moves up and the news comes in under it.
export const BRAND_START = 56;
export const OPENING_DUR = 96;

export const Opening: React.FC = () => {
  const frame = useCurrentFrame();
  const m = ramp(frame, 10, 32);
  return (
    <AbsoluteFill style={{color: INK}}>
      <div
        style={{
          position: 'absolute',
          left: 640,
          top: interpolate(m, [0, 1], [360, 214]),
          transform: 'translate(-50%, -50%)',
        }}
      >
        <Brand size={interpolate(m, [0, 1], [BRAND_START, 40])} />
      </div>
      <div style={{position: 'absolute', left: 140, right: 140, top: 268, textAlign: 'center'}}>
        <Up at={24}>
          <span
            style={{
              display: 'inline-block',
              fontSize: 17,
              fontWeight: 600,
              color: BRAND,
              background: '#fdf0f1',
              border: '1px solid #ecd3d5',
              borderRadius: 999,
              padding: '4px 14px',
            }}
          >
            New · Beta
          </span>
        </Up>
        <Up at={28} style={{marginTop: 20, fontSize: 58, fontWeight: 600, letterSpacing: '-0.03em', lineHeight: 1.08}}>
          Ask the archive
        </Up>
        <Up at={36} style={{marginTop: 20, fontSize: 24, lineHeight: 1.45, color: MUTED}}>
          A question in plain words, answered from the minutes and budgets
          <br />
          of over 2’000 Swiss municipalities, with a link to every page.
        </Up>
      </div>
    </AbsoluteFill>
  );
};
