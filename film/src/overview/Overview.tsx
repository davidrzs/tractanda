import React from 'react';
import {AbsoluteFill, Sequence} from 'remotion';
import {Fade, FEATURES, FONT, INK, PAPER} from '../theme';
import {CommuneScene, COMMUNE_DUR} from './CommuneScene';
import {SceneProps} from './copy';
import {FinanceScene, FINANCE_DUR} from './FinanceScene';
import {McpScene, MCP_DUR} from './McpScene';
import {Opening, OPENING_DUR} from './Opening';
import {OriginalScene, ORIGINAL_DUR} from './OriginalScene';
import {Outro, OUTRO_DUR} from './Outro';
import {SearchScene, SEARCH_DUR} from './SearchScene';

// The site in about 30 seconds: the map, the search, a commune's decisions, the source of one, its
// finances, and the archive in an AI assistant.
// `overlap`: the frames a scene cross-fades with the one before; shorter between the screens of
// the browser window, where the two pictures differ most
const SCENES: {name: string; dur: number; overlap: number; Scene: React.FC<SceneProps>}[] = [
  {name: 'Opening', dur: OPENING_DUR, overlap: 0, Scene: Opening},
  {name: 'Search', dur: SEARCH_DUR, overlap: 12, Scene: SearchScene},
  {name: 'Commune', dur: COMMUNE_DUR, overlap: 8, Scene: CommuneScene},
  {name: 'Original', dur: ORIGINAL_DUR, overlap: 8, Scene: OriginalScene},
  {name: 'Finances', dur: FINANCE_DUR, overlap: 8, Scene: FinanceScene},
  {name: 'MCP', dur: MCP_DUR, overlap: 12, Scene: McpScene},
  {name: 'Outro', dur: OUTRO_DUR, overlap: 12, Scene: Outro},
];
const starts: number[] = [];
SCENES.reduce((t, s) => {
  starts.push(t - s.overlap);
  return t - s.overlap + s.dur;
}, 0);
export const DURATION = starts[starts.length - 1] + OUTRO_DUR;

// The first and the last frame are the same (the name, centred): the film loops.
export const Overview: React.FC<SceneProps> = ({lang}) => (
  <AbsoluteFill style={{backgroundColor: PAPER, fontFamily: FONT, fontFeatureSettings: FEATURES, color: INK}}>
    {SCENES.map(({name, dur, overlap, Scene}, i) => (
      <Sequence key={name} name={name} from={starts[i]} durationInFrames={dur}>
        <Fade dur={dur} fadeIn={overlap} fadeOut={SCENES[i + 1]?.overlap ?? 0}>
          <Scene lang={lang} />
        </Fade>
      </Sequence>
    ))}
  </AbsoluteFill>
);
