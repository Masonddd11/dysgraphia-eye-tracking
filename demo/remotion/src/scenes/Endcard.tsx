import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Caption, Paper} from '../components';
import {C} from '../theme';

export const Endcard: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const dotScale = spring({
    frame: frame - 10,
    fps,
    config: {damping: 12, stiffness: 130},
  });
  const t = frame / fps;
  const dotX = 1440 + 110 * Math.sin(2 * Math.PI * 0.13 * t);
  const dotY = 600 + 34 * Math.sin(2 * Math.PI * 0.09 * t + 1.1);
  const pillOpacity = interpolate(frame, [8, 22], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <Paper>
      <Caption text="Follow the target." x={144} y={352} size={76} delay={-20} />
      <Caption
        text="Oculomotor screening for therapist review."
        x={144}
        y={482}
        size={32}
        color={C.muted}
        weight={400}
        delay={-8}
      />
      <div
        style={{
          position: 'absolute',
          left: 144,
          top: 570,
          border: `1px solid ${C.teal}`,
          borderRadius: 999,
          padding: '13px 26px',
          color: C.teal,
          fontSize: 28,
          letterSpacing: '0.005em',
          opacity: pillOpacity,
          transform: `translateY(${(1 - pillOpacity) * 10}px)`,
        }}
      >
        Trial build · no scores yet
      </div>
      <div
        style={{
          position: 'absolute',
          left: dotX,
          top: dotY,
          width: 22,
          height: 22,
          borderRadius: '50%',
          background: '#0A0A0C',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.18)',
          transform: `translate(-50%, -50%) scale(${dotScale})`,
        }}
      />
    </Paper>
  );
};
