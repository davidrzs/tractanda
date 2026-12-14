import React from 'react';
import {Img, staticFile, useCurrentFrame} from 'remotion';
import {Caption, lerpView, Marker, ramp, Url, View, WIN, Window} from '../theme';
import {copy, SceneProps} from './copy';

// The source opens where the commune publishes it: the decisions of the Einwohnerrat of
// Neuhausen am Rheinfall of 5 November 2026, page 2 (scripts/originals.sh). The window never
// reaches the foot of the page, where members of the council are named. The marked words stand at
// the given points of the page (pdftotext -bbox).

export const ORIGINAL_DUR = 110;
const PW = 600;
const S = PW / 595.44;
const PH = 841.92 * S;
const LEFT = (WIN.w - PW) / 2;
const TOP = 18;
const box = (x0: number, y0: number, x1: number, y1: number) => ({
  x: LEFT + x0 * S - 2,
  y: TOP + y0 * S - 1,
  w: (x1 - x0) * S + 4,
  h: (y1 - y0) * S + 2,
});
// "Kredit von Fr. 361'000" and "13 zu 5 Stimmen bei einer Enthaltung zugestimmt."
const CREDIT = box(320.8, 375.9, 429.7, 388.3);
const VOTE = box(191.2, 413.8, 453.4, 426.2);

const PAGE: View = {x: 0, y: 0, w: WIN.w};
const CLOSE: View = {x: LEFT + 30, y: CREDIT.y - 150, w: 540};

export const OriginalScene: React.FC<SceneProps> = ({lang}) => {
  const frame = useCurrentFrame();
  const view = lerpView(PAGE, CLOSE, ramp(frame, 18, 54));
  const k = WIN.w / view.w;
  return (
    <>
      <Caption a={copy[lang].original[0]} b={copy[lang].original[1]} />
      <Window
        background="#e4e4e7"
        url={<Url host="neuhausen.ch" path="/fileupload/20261105 7. Sitzung Beschlussprotokoll neu.pdf#page=2" />}
      >
        <div
          style={{
            position: 'absolute',
            left: 0,
            top: 0,
            transformOrigin: '0 0',
            transform: `scale(${k}) translate(${-view.x}px, ${-view.y}px)`,
          }}
        >
          <Img
            src={staticFile('overview/original.jpg')}
            style={{
              position: 'absolute',
              left: LEFT,
              top: TOP,
              width: PW,
              height: PH,
              boxShadow: '0 1px 3px rgb(0 0 0 / 0.16), 0 6px 16px rgb(0 0 0 / 0.06)',
            }}
          />
          <Marker {...CREDIT} from={56} />
          <Marker {...VOTE} from={70} />
        </div>
      </Window>
    </>
  );
};
