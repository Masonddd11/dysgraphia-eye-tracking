import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, FONT} from './theme';

export const Paper: React.FC<{children?: React.ReactNode}> = ({children}) => (
  <AbsoluteFill
    style={{
      background: C.paper,
      color: C.ink,
      fontFamily: FONT,
      overflow: 'hidden',
    }}
  >
    {children}
  </AbsoluteFill>
);

export const Caption: React.FC<{
  text: string;
  x?: number;
  y: number;
  right?: number;
  size?: number;
  color?: string;
  delay?: number;
  weight?: number;
  maxWidth?: number;
  align?: 'left' | 'right';
}> = ({text, x = 0, y, right, size = 40, color = C.ink, delay = 0, weight = 600, maxWidth, align = 'left'}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const enter = spring({
    frame: frame - delay,
    fps,
    config: {damping: 200, stiffness: 120, mass: 1},
  });
  const opacity = interpolate(enter, [0, 1], [0, 1]);
  const offset = (1 - enter) * 18;

  return (
    <div
      style={{
        position: 'absolute',
        left: right === undefined ? x : undefined,
        right,
        top: y,
        maxWidth,
        fontFamily: FONT,
        fontSize: size,
        lineHeight: 1.18,
        letterSpacing: size >= 30 ? '-0.02em' : '0em',
        fontWeight: weight,
        color,
        opacity,
        transform: `translateY(${offset}px)`,
        whiteSpace: 'pre-wrap',
        textAlign: align,
      }}
    >
      {text}
    </div>
  );
};

export const TargetDot: React.FC<{x: number; y: number; size?: number}> = ({
  x,
  y,
  size = 22,
}) => (
  <div
    style={{
      position: 'absolute',
      left: x - size / 2,
      top: y - size / 2,
      width: size,
      height: size,
      borderRadius: '50%',
      background: '#0A0A0C',
      boxShadow: '0 2px 4px rgba(0, 0, 0, 0.18)',
    }}
  />
);

export const GazeBubble: React.FC<{x: number; y: number; size?: number}> = ({
  x,
  y,
  size = 68,
}) => (
  <>
    <div
      style={{
        position: 'absolute',
        left: x - size / 2,
        top: y - size / 2,
        width: size,
        height: size,
        borderRadius: '50%',
        background: 'rgba(170, 50, 40, 0.09)',
      }}
    />
    <div
      style={{
        position: 'absolute',
        left: x - 22,
        top: y - 22,
        width: 44,
        height: 44,
        borderRadius: '50%',
        border: '2px solid rgba(170, 50, 40, 0.80)',
        boxSizing: 'border-box',
      }}
    />
    <div
      style={{
        position: 'absolute',
        left: x - 4,
        top: y - 4,
        width: 8,
        height: 8,
        borderRadius: '50%',
        background: 'rgba(170, 50, 40, 0.94)',
      }}
    />
  </>
);

export const Rule: React.FC<{x: number; y: number; width: number; color?: string}> = ({
  x,
  y,
  width,
  color = C.hairline,
}) => (
  <div
    style={{
      position: 'absolute',
      left: x,
      top: y,
      width,
      height: 1,
      background: color,
    }}
  />
);
