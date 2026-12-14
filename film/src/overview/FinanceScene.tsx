import React from 'react';
import {staticFile, useCurrentFrame} from 'remotion';
import {Caption, lerpView, Marker, Pointer, ramp, Shot, Url, View, Window} from '../theme';
import {copy, SceneProps, site} from './copy';

// Back on the commune's page (scripts/capture-overview.mjs): the pointer opens the tab with its
// finances, the view goes down to the tables and to the result of the year.

export const FINANCE_DUR = 148;
const CLICK = 34;

export const FinanceScene: React.FC<SceneProps> = ({lang}) => {
  const frame = useCurrentFrame();
  const {commune, finances} = site[lang];
  const open = frame >= CLICK + 2;

  // the tabs stand at the same place of the window before and after the click
  const ABOVE = 130;
  const before: View = {x: 0, y: commune.tab.y - ABOVE, w: 1280};
  const after: View = {x: 0, y: finances.tab.y - ABOVE, w: 1280};
  const tables: View = {x: 0, y: finances.table.y - 150, w: 1280};
  const result: View = {x: 0, y: finances.table.y - 12, w: 680};
  let view = open ? lerpView(after, tables, ramp(frame, 46, 74)) : before;
  if (frame >= 88) view = lerpView(tables, result, ramp(frame, 88, 114));

  const move = ramp(frame, 10, CLICK - 4);
  const px = commune.tab.x + 38 + 200 * (1 - move);
  const py = commune.tab.y + 22 + 130 * (1 - move);
  const press = frame >= CLICK - 2 ? 1 : 0;
  const r = finances.result;

  return (
    <>
      <Caption a={copy[lang].finances[0]} b={copy[lang].finances[1]} />
      <Window url={<Url host="www.tractanda.ch" path={`/${lang}/gemeinden/2937${open ? '/finanzen' : ''}`} />}>
        {open ? (
          <Shot src={staticFile(finances.file)} height={finances.height} view={view}>
            <Marker x={r.x + 10} y={r.y + 5} w={r.w - 18} h={r.h - 10} from={114} />
          </Shot>
        ) : (
          <Shot src={staticFile(commune.file)} height={commune.height} view={view}>
            <Pointer x={px} y={py} view={view} press={press} />
          </Shot>
        )}
      </Window>
    </>
  );
};
