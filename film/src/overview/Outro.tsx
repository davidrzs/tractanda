import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {BRAND_START} from './Opening';
import {Brand, BRAND, clamp, MUTED, Up} from '../theme';
import {copy, SceneProps} from './copy';

// The name, the address and the site's footer line; then only the name is left, centred as in
// the first frame, so the film loops without a cut.
export const OUTRO_DUR = 92;

export const Outro: React.FC<SceneProps> = ({lang}) => {
  const frame = useCurrentFrame();
  const out = interpolate(frame, [68, 84], [1, 0], clamp);
  return (
    <AbsoluteFill>
      {/* comes in after the cross-fade, so it never stands on the scene before */}
      <div
        style={{
          position: 'absolute',
          left: 640,
          top: 360,
          transform: 'translate(-50%, -50%)',
          opacity: interpolate(frame, [10, 24], [0, 1], clamp),
        }}
      >
        <Brand size={BRAND_START} />
      </div>
      <div style={{position: 'absolute', left: 0, right: 0, top: 418, textAlign: 'center', opacity: out}}>
        <Up at={20} style={{fontSize: 26, fontWeight: 500, color: BRAND}}>
          www.tractanda.ch
        </Up>
        <Up at={28} style={{marginTop: 12, fontSize: 18, color: MUTED}}>
          {copy[lang].outro}
        </Up>
      </div>
    </AbsoluteFill>
  );
};
