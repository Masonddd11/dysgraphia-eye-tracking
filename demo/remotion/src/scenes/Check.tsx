import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {Caption, GazeBubble, TargetDot} from '../components';
import {C, FONT} from '../theme';

const TRAIL = 34;
const STEP = 0.04;
const GRID = '#ECE9E3';
const L = 144;
const R = 1776;
const T = 243;
const B = 945;

const targetAt = (time: number) => ({
  x: 960 + 500 * Math.sin(2 * Math.PI * 0.085 * time),
  y: 480 + 110 * Math.sin(2 * Math.PI * 0.125 * time + 1.1),
});

const gazeAt = (time: number) => {
  const p = targetAt(time - 0.26);
  return {
    x: p.x + 9 * Math.sin(2 * Math.PI * 0.9 * time),
    y: p.y + 7 * Math.sin(2 * Math.PI * 1.15 * time + 0.6),
  };
};

export const CheckScene: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps + 2;
  const target = targetAt(t);
  const gaze = gazeAt(t);

  const trail = Array.from({length: TRAIL}, (_, i) => {
    const age = (TRAIL - 1 - i) * STEP;
    const p = gazeAt(t - age);
    return {...p, k: i / (TRAIL - 1)};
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
      {Array.from({length: 9}, (_, i) => {
        const gx = 192 * (i + 1);
        const gy = 108 * (i + 1);
        return (
          <React.Fragment key={i}>
            <div
              style={{
                position: 'absolute',
                left: gx,
                top: T,
                width: 1,
                height: B - T,
                background: GRID,
              }}
            />
            <div
              style={{
                position: 'absolute',
                left: L,
                top: gy,
                width: R - L,
                height: 1,
                background: GRID,
              }}
            />
          </React.Fragment>
        );
      })}

      <div style={{position: 'absolute', left: 960 - 18, top: 540, width: 36, height: 1, background: '#BCD1CF'}} />
      <div style={{position: 'absolute', left: 960, top: 540 - 18, width: 1, height: 36, background: '#BCD1CF'}} />

      <TargetDot x={target.x} y={target.y} size={22} />

      {trail.map((p, i) => {
        const r = 2 + 5 * p.k;
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: p.x - r,
              top: p.y - r,
              width: 2 * r,
              height: 2 * r,
              borderRadius: '50%',
              background: `rgba(170, 50, 40, ${0.1 + 0.24 * p.k})`,
            }}
          />
        );
      })}
      <GazeBubble x={gaze.x} y={gaze.y} size={68} />

      <div
        style={{
          position: 'absolute',
          left: L,
          top: 640,
          width: R - L,
          height: 440,
          background: `linear-gradient(180deg, rgba(247,246,242,0) 0%, ${C.paper} 22%, ${C.paper} 100%)`,
        }}
      />

      <div style={{position: 'absolute', left: 144, top: 98, fontSize: 34, fontWeight: 600, letterSpacing: '-0.015em'}}>
        Check tracking
      </div>
      <div style={{position: 'absolute', left: 144, top: 158, fontSize: 15, color: C.muted}}>
        Where the patient is looking. Ask them to look around the screen.
      </div>
      <div style={{position: 'absolute', right: 144, top: 104, fontSize: 15, color: C.muted}}>
        Gazepoint  ·  1920×1080
      </div>

      <Caption
        text="The tracking, made visible."
        x={144}
        y={736}
        size={42}
        color={C.teal}
        delay={4}
      />
      <Caption
        text="Live gaze and a trail, before every session."
        x={144}
        y={806}
        size={28}
        color={C.muted}
        weight={400}
        delay={10}
      />

      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 974,
          fontSize: 30,
          fontWeight: 500,
          color: C.ink,
          fontVariantNumeric: 'tabular-nums',
          letterSpacing: '0.005em',
        }}
      >
        x {Math.round(gaze.x)}   y {Math.round(gaze.y)}   valid 98%   150 Hz
      </div>
      <div style={{position: 'absolute', left: 144, top: 1022, fontSize: 15, color: C.muted}}>
        Esc  back to the menu
      </div>
    </AbsoluteFill>
  );
};
