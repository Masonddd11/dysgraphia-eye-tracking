import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {Caption, TargetDot} from '../components';
import {C, FONT} from '../theme';

const SEGMENT = 50;
const L = 144;
const R = 1776;
const T = 243;
const B = 690;
const PATH_SECONDS = 12;

const PATHS = [
  {index: 1, label: 'Horizontal'},
  {index: 2, label: 'Vertical'},
  {index: 3, label: 'Diagonal'},
];
const NAMES = ['Horizontal', 'Vertical', 'Diagonal', 'H-pattern', 'Circle'];

export const PathsScene: React.FC = () => {
  const frame = useCurrentFrame();
  const idx = Math.min(PATHS.length - 1, Math.floor(frame / SEGMENT));
  const local = Math.min(1, (frame - idx * SEGMENT) / SEGMENT);
  const ease = 0.5 - 0.5 * Math.cos(Math.PI * local);

  let x = 960;
  let y = 466;
  if (idx === 0) {
    x = L + (R - L) * ease;
    y = 466;
  } else if (idx === 1) {
    x = 960;
    y = T + (B - T) * ease;
  } else {
    x = L + (R - L) * ease;
    y = T + (B - T) * ease;
  }

  const remaining = Math.max(PATH_SECONDS * (1 - ease), 0);
  const sessionProgress = 0.18 + 0.06 * idx + 0.06 * ease;
  const path = PATHS[idx];

  return (
    <AbsoluteFill
      style={{
        background: C.paper,
        fontFamily: FONT,
        color: C.ink,
        overflow: 'hidden',
      }}
    >
      <div style={{position: 'absolute', left: 144, top: 96, fontSize: 15, color: C.muted}}>
        Path {path.index} of 5
      </div>
      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 124,
          fontSize: 34,
          fontWeight: 600,
          letterSpacing: '-0.015em',
        }}
      >
        {path.label}
      </div>
      <div
        style={{
          position: 'absolute',
          right: 144,
          top: 128,
          fontSize: 20,
          color: C.muted,
          fontVariantNumeric: 'tabular-nums',
        }}
      >
        {remaining.toFixed(1).padStart(4, '0')}s
      </div>

      <TargetDot x={x} y={y} size={22} />

      <Caption
        text="Five clinical paths."
        x={144}
        y={736}
        size={42}
        color={C.teal}
        delay={4}
      />
      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 806,
          display: 'flex',
          alignItems: 'baseline',
          fontSize: 28,
          opacity: interpolate(frame, [10, 24], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
          transform: `translateY(${interpolate(frame, [10, 24], [16, 0], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          })}px)`,
        }}
      >
        {NAMES.map((name, i) => (
          <React.Fragment key={name}>
            <span
              style={{
                color: i === idx ? C.teal : C.muted,
                fontWeight: i === idx ? 600 : 400,
              }}
            >
              {name}
            </span>
            {i < NAMES.length - 1 ? (
              <span style={{color: C.muted, margin: '0 11px'}}>·</span>
            ) : null}
          </React.Fragment>
        ))}
      </div>

      <div
        style={{
          position: 'absolute',
          left: 144,
          right: 144,
          top: 975,
          height: 3,
          background: C.hairline,
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 975,
          width: (R - L) * ease,
          height: 3,
          background: C.teal,
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 144,
          right: 144,
          top: 1000,
          height: 1,
          background: C.hairline,
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 1000,
          width: (R - L) * sessionProgress,
          height: 2,
          background: '#BCD1CF',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 1031,
          display: 'flex',
          gap: 30,
          fontSize: 15,
          color: C.muted,
        }}
      >
        <span>G  live gaze, for the therapist</span>
        <span>Esc  stop</span>
      </div>
    </AbsoluteFill>
  );
};
