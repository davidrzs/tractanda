import React from 'react';
import {spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {BAND, BRAND, Caption, CODE_BG, INK, LINE, Mark, MONO, MUTED, PAPER, Up, WIN} from '../theme';
import {copy, Lang, SceneProps, site} from './copy';

// The command from the start page, then an assistant using the archive. The tool call is real:
// scripts/capture-overview.mjs makes it and keeps the communes of the answer. The reply is written
// from the pages it found.

export const MCP_DUR = 138;
const COMMAND = 'claude mcp add --transport http tractanda https://www.tractanda.ch/mcp';
for (const lang of Object.keys(copy) as Lang[])
  for (const [name] of copy[lang].items)
    if (!site[lang].mcp.communes.includes(name)) throw new Error(`${name} is not in the MCP answer`);

// local frames
const TYPE = 14;
const PER_FRAME = 3;
const CARD = 40;
const ASK = 46;
const CALL = 60;
const CALL_DONE = 76;
const REPLY = 82;
const LIST = 90;

const Pop: React.FC<{at: number; children: React.ReactNode; style?: React.CSSProperties}> = ({at, children, style}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame: frame - at, fps, config: {damping: 200}, durationInFrames: 14});
  return <div style={{opacity: s, transform: `translateY(${(1 - s) * 10}px)`, ...style}}>{children}</div>;
};

const Spinner: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <svg width={18} height={18} viewBox="0 0 18 18" style={{transform: `rotate(${frame * 14}deg)`}}>
      <circle cx={9} cy={9} r={7} fill="none" stroke={LINE} strokeWidth={2.2} />
      <path d="M9 2 A7 7 0 0 1 16 9" fill="none" stroke={BRAND} strokeWidth={2.2} strokeLinecap="round" />
    </svg>
  );
};

const Check: React.FC = () => (
  <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke={BRAND} strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round">
    <path d="M20 6 9 17l-5-5" />
  </svg>
);

export const McpScene: React.FC<SceneProps> = ({lang}) => {
  const t = copy[lang];
  const call = site[lang].mcp.arguments;
  const frame = useCurrentFrame();
  const typed = COMMAND.slice(0, Math.max(0, Math.floor((frame - TYPE) * PER_FRAME)));
  const typing = typed.length < COMMAND.length;
  const caret = typing || Math.floor(frame / 14) % 2 === 0;
  return (
    <>
      <Caption a={t.mcp[0]} b={t.mcp[1]} />
      <div style={{position: 'absolute', left: WIN.x, top: 78, width: WIN.w}}>
        <Up at={8} style={{fontSize: 14, color: MUTED}}>
          {t.connect}
        </Up>
        <Up
          at={8}
          style={{
            marginTop: 8,
            background: CODE_BG,
            borderRadius: 8,
            height: 46,
            display: 'flex',
            alignItems: 'center',
            padding: '0 18px',
            fontFamily: MONO,
            fontSize: 16,
            color: '#f4f4f5',
            whiteSpace: 'pre',
          }}
        >
          <span style={{color: '#71717a', marginRight: 12}}>$</span>
          {typed}
          <span style={{width: 9, height: 19, background: caret ? '#d4d4d8' : 'transparent', marginLeft: 1}} />
        </Up>
      </div>

      <Up
        at={CARD}
        style={{
          position: 'absolute',
          left: WIN.x,
          top: 190,
          width: WIN.w,
          boxSizing: 'border-box',
          border: `1px solid ${LINE}`,
          borderRadius: 12,
          background: PAPER,
          padding: '26px 32px 18px',
          display: 'flex',
          flexDirection: 'column',
          gap: 18,
          boxShadow: '0 18px 50px rgb(24 24 27 / 8%)',
        }}
      >
        <Pop at={ASK} style={{alignSelf: 'flex-end'}}>
          <div style={{background: BAND, borderRadius: 14, padding: '12px 22px', fontSize: 20, lineHeight: 1.35}}>
            {t.question}
          </div>
        </Pop>

        <Pop at={CALL}>
          <div
            style={{
              border: `1px solid ${LINE}`,
              borderRadius: 10,
              padding: '10px 16px',
              display: 'inline-flex',
              alignItems: 'center',
              gap: 14,
            }}
          >
            <Mark size={22} />
            <span style={{fontSize: 16, fontWeight: 600}}>tractanda</span>
            <span style={{fontFamily: MONO, fontSize: 14, color: MUTED}}>search_text</span>
            <span style={{fontFamily: MONO, fontSize: 14, color: INK}}>{`{ q: "${call.q}", year: ${call.year}, section: "${call.section}" }`}</span>
            <span style={{width: 18, height: 18, marginLeft: 6}}>{frame >= CALL_DONE ? <Check /> : <Spinner />}</span>
          </div>
        </Pop>

        <Pop at={REPLY} style={{fontSize: 20, lineHeight: 1.4}}>
          {t.answer}
        </Pop>

        <div style={{display: 'flex', flexDirection: 'column', marginTop: -6}}>
          {t.items.map(([name, canton, what, amount, month], i) => (
            <Pop key={name} at={LIST + i * 6}>
              <div
                style={{
                  display: 'flex',
                  alignItems: 'baseline',
                  gap: 14,
                  fontSize: 18,
                  lineHeight: 1.4,
                  padding: '12px 0',
                  borderBottom: i < t.items.length - 1 ? `1px solid ${LINE}` : 'none',
                }}
              >
                <span style={{fontWeight: 600, width: 220, flex: 'none'}}>
                  {name} <span style={{fontSize: 13, color: MUTED, fontWeight: 400}}>{canton}</span>
                </span>
                <span style={{flex: 1}}>{what}</span>
                <span style={{fontWeight: 600, width: 130, flex: 'none', textAlign: 'right', whiteSpace: 'nowrap'}}>{amount}</span>
                <span style={{color: MUTED, width: 160, flex: 'none', textAlign: 'right'}}>{month}</span>
                <span style={{color: BRAND, fontSize: 15, fontWeight: 500, marginLeft: 10}}>Original ↗</span>
              </div>
            </Pop>
          ))}
        </div>
      </Up>
    </>
  );
};
