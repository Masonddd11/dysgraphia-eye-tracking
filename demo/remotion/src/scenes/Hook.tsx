import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {C, FONT} from '../theme';

const P0 = {x: 1080, y: 800};
const C1 = {x: 1280, y: 720};
const C2 = {x: 1450, y: 880};
const P3 = {x: 1660, y: 690};
const SAMPLES = 80;

const cubic = (t: number) => {
  const u = 1 - t;
  return {
    x: u ** 3 * P0.x + 3 * u * u * t * C1.x + 3 * u * t * t * C2.x + t ** 3 * P3.x,
    y: u ** 3 * P0.y + 3 * u * u * t * C1.y + 3 * u * t * t * C2.y + t ** 3 * P3.y,
  };
};

const POINTS = Array.from({length: SAMPLES}, (_, i) => cubic(i / (SAMPLES - 1)));
const MID = cubic(0.5);

export const Hook: React.FC = () => {
  const frame = useCurrentFrame();
  const progress = interpolate(frame, [10, 66], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const drawn = Math.max(2, Math.round(progress * (SAMPLES - 1)) + 1);
  const shown = POINTS.slice(0, drawn);
  const tip = shown[shown.length - 1];
  const d = shown.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
  const labelOpacity = interpolate(progress, [0.55, 0.8], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill
      style={{
        background: C.paper,
        fontFamily: FONT,
        color: C.ink,
        overflow: 'hidden',
      }}
    >
      <svg width={1920} height={1080} style={{position: 'absolute', inset: 0, opacity: 0.9}}>
        <path
          d={d}
          fill="none"
          stroke={C.teal}
          strokeWidth={3}
          strokeLinecap="round"
          strokeLinejoin="round"
          opacity={0.75}
        />
        <circle
          cx={tip.x}
          cy={tip.y}
          r={6}
          fill={C.teal}
          opacity={frame >= 10 ? 1 : 0}
        />
      </svg>

      <div
        style={{
          position: 'absolute',
          left: MID.x - 46,
          top: MID.y + 28,
          fontSize: 28,
          letterSpacing: '0.005em',
          color: C.muted,
          opacity: labelOpacity,
        }}
      >
        Pen test
      </div>

      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 300,
          fontSize: 62,
          lineHeight: 1.16,
          letterSpacing: '-0.025em',
          fontWeight: 600,
          opacity: interpolate(frame, [2, 20], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
          transform: `translateY(${interpolate(frame, [2, 20], [22, 0], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          })}px)`,
        }}
      >
        A pen test shows the writing.
      </div>
      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 412,
          fontSize: 62,
          lineHeight: 1.16,
          letterSpacing: '-0.025em',
          fontWeight: 600,
          color: C.teal,
          opacity: interpolate(frame, [14, 26], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
          transform: `translateY(${interpolate(frame, [14, 26], [22, 0], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          })}px)`,
        }}
      >
        It cannot show the tracking.
      </div>
    </AbsoluteFill>
  );
};
