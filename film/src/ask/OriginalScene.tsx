import React from 'react';
import {Img, staticFile, useCurrentFrame} from 'remotion';
import {Caption, lerpView, Marker, ramp, Url, View, WIN, Window} from '../theme';

// The link "proposal, p. 1" opens the original where the commune publishes it: Traktandum-4.pdf on
// fischbach-goeslikon.ch, page 1 (the archive's copy, sha256 9ba513a3…, rendered with pdftoppm at
// 200 dpi). The page names no private person. The marked words, "Erhöhung von 109 % auf 118 %",
// stand at 171.3–326.6 × 314.3–324.5 pt (pdftotext -bbox) on an A4 page.

export const ORIGINAL_DUR = 126;
const PT = {w: 595.2, h: 841.92};
const PW = 560;
const S = PW / PT.w;
const PH = PT.h * S;
const LEFT = (WIN.w - PW) / 2;
const TOP = 18;
const at = (x: number, y: number) => ({x: LEFT + x * S, y: TOP + y * S});
const a = at(171.3, 314.3);
const b = at(326.6, 324.5);

const PAGE: View = {x: 0, y: 0, w: WIN.w};
const W = 520;
const CLOSE: View = {x: (a.x + b.x) / 2 - W / 2, y: (a.y + b.y) / 2 - 150, w: W};

export const OriginalScene: React.FC = () => {
  const frame = useCurrentFrame();
  const view = lerpView(PAGE, CLOSE, ramp(frame, 16, 54));
  const k = WIN.w / view.w;
  return (
    <>
      <Caption a="Straight to the source" b="the municipality’s own PDF, at the page cited" />
      <Window background="#e4e4e7" url={<Url host="www.fischbach-goeslikon.ch" path="/wp-content/uploads/Traktandum-4.pdf#page=1" />}>
        <div
          style={{
            position: 'absolute',
            left: 0,
            top: 0,
            transformOrigin: '0 0',
            transform: `scale(${k}) translate(${-view.x}px, ${-view.y}px)`,
          }}
        >
          <div style={{position: 'absolute', left: LEFT, top: TOP, width: PW, height: PH}}>
            <Img
              src={staticFile('ask/original-1.jpg')}
              style={{
                width: PW,
                height: PH,
                display: 'block',
                boxShadow: '0 1px 3px rgb(0 0 0 / 0.16), 0 6px 16px rgb(0 0 0 / 0.06)',
              }}
            />
          </div>
          <Marker x={a.x - 2} y={a.y - 1.5} w={b.x - a.x + 4} h={b.y - a.y + 3} from={58} />
        </div>
      </Window>
    </>
  );
};
