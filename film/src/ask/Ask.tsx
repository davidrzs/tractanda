import React from 'react';
import {AbsoluteFill, Sequence} from 'remotion';
import {Opening, OPENING_DUR} from './Opening';
import {TypeScene, TYPE_DUR} from './TypeScene';
import {AnswerScene, ANSWER_DUR} from './AnswerScene';
import {OriginalScene, ORIGINAL_DUR} from './OriginalScene';
import {ContinueScene, CONTINUE_DUR} from './ContinueScene';
import {Outro, OUTRO_DUR} from './Outro';
import {Fade, FEATURES, FONT, INK, PAPER} from '../theme';

// The answer above the search results, in about 25 seconds: a question typed on the start page,
// the answer as it is written, the page it cites, and the way on into one's own assistant.
// `overlap`: the frames a scene cross-fades with the one before.
const SCENES: {name: string; dur: number; overlap: number; Scene: React.FC}[] = [
  {name: 'Opening', dur: OPENING_DUR, overlap: 0, Scene: Opening},
  {name: 'Type', dur: TYPE_DUR, overlap: 12, Scene: TypeScene},
  {name: 'Answer', dur: ANSWER_DUR, overlap: 6, Scene: AnswerScene},
  {name: 'Original', dur: ORIGINAL_DUR, overlap: 8, Scene: OriginalScene},
  {name: 'Continue', dur: CONTINUE_DUR, overlap: 8, Scene: ContinueScene},
  {name: 'Outro', dur: OUTRO_DUR, overlap: 12, Scene: Outro},
];
export const starts: number[] = [];
SCENES.reduce((t, s, i) => {
  const start = i ? t - s.overlap : 0;
  starts.push(start);
  return start + s.dur;
}, 0);
export const DURATION = starts[starts.length - 1] + SCENES[SCENES.length - 1].dur;

// The first and the last frame are the same (the name, centred): the film loops.
export const Ask: React.FC = () => (
  <AbsoluteFill style={{backgroundColor: PAPER, fontFamily: FONT, fontFeatureSettings: FEATURES, color: INK}}>
    {SCENES.map(({name, dur, overlap, Scene}, i) => (
      <Sequence key={name} name={name} from={starts[i]} durationInFrames={dur}>
        <Fade dur={dur} fadeIn={overlap} fadeOut={SCENES[i + 1]?.overlap ?? 0}>
          <Scene />
        </Fade>
      </Sequence>
    ))}
  </AbsoluteFill>
);
