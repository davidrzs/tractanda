import {Composition} from 'remotion';
import {loadFont} from '@remotion/fonts';
import inter from '@fontsource-variable/inter/files/inter-latin-wght-normal.woff2';
import {Ask, DURATION as ASK} from './ask/Ask';
import {Overview, DURATION as OVERVIEW} from './overview/Overview';

// the site's font: Inter Variable (@fontsource-variable/inter, as the front end), Latin subset
loadFont({family: 'Inter Variable', url: inter, weight: '100 900'});

const SIZE = {fps: 30, width: 1280, height: 720};

export const Root = () => (
  <>
    <Composition id="overview-de" component={Overview} durationInFrames={OVERVIEW} {...SIZE} defaultProps={{lang: 'de'}} />
    <Composition id="overview-en" component={Overview} durationInFrames={OVERVIEW} {...SIZE} defaultProps={{lang: 'en'}} />
    <Composition id="ask" component={Ask} durationInFrames={ASK} {...SIZE} />
  </>
);
