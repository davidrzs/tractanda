import React from 'react';
import {staticFile, useCurrentFrame} from 'remotion';
import site from '../../public/ask/manifest.json';
import {Caption, lerpView, Marker, ramp, Shot, Url, View, Window} from '../theme';

// Back on the answer: the line under it, to go on asking in one's own assistant over MCP.

export const CONTINUE_DUR = 96;
const c = site.answer.continue;
const FROM: View = {x: 30, y: 196, w: 1210};
const LINE: View = {x: c.x - 25, y: c.y - 150, w: 720};

export const ContinueScene: React.FC = () => {
  const frame = useCurrentFrame();
  const view = lerpView(FROM, LINE, ramp(frame, 6, 34));
  return (
    <>
      <Caption a="Keep asking in Claude or ChatGPT" b="the archive is an MCP server too" />
      <Window url={<Url host="www.tractanda.ch" path="/en/suche?q=Which+municipalities+plan+to+raise+their+tax+rate+for+2027%3F" />}>
        <Shot src={staticFile(site.final.file)} height={site.final.height} view={view}>
          <Marker x={c.x - 4} y={c.y + 12} w={562} h={18} from={38} />
        </Shot>
      </Window>
    </>
  );
};
