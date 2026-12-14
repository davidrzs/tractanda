import React from 'react';
import {staticFile, useCurrentFrame} from 'remotion';
import {Caption, lerpView, Pointer, ramp, Shot, Url, View, Window} from '../theme';
import {copy, SceneProps, site} from './copy';

// The page of a commune (scripts/capture-overview.mjs): its latest decisions, where the pointer
// opens the source of one.

export const COMMUNE_DUR = 156;
const TOP: View = {x: 0, y: 0, w: 1280};
const CLICK = 144;

export const CommuneScene: React.FC<SceneProps> = ({lang}) => {
  const frame = useCurrentFrame();
  const c = site[lang].commune;
  const tabs: View = {x: 0, y: c.tab.y - 10, w: 1280};
  const card: View = {x: c.card.x - 40, y: c.card.y - 170, w: c.card.w + 64};
  let view = lerpView(TOP, tabs, ramp(frame, 24, 58));
  if (frame >= 90) view = lerpView(tabs, card, ramp(frame, 90, 120));

  const move = ramp(frame, 116, CLICK - 4);
  const px = c.link.x + 70 + 180 * (1 - move);
  const py = c.link.y + 8 + 70 * (1 - move);
  const press = frame >= CLICK - 2 && frame < CLICK + 5 ? 1 : 0;

  return (
    <>
      <Caption a={copy[lang].commune[0]} b={copy[lang].commune[1]} />
      <Window url={<Url host="www.tractanda.ch" path={`/${lang}/gemeinden/2937`} />}>
        <Shot src={staticFile(c.file)} height={c.height} view={view}>
          {frame >= 116 ? <Pointer x={px} y={py} view={view} press={press} opacity={ramp(frame, 116, 124)} /> : null}
        </Shot>
      </Window>
    </>
  );
};
