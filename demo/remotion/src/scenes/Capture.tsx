import React from 'react';
import {AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame} from 'remotion';
import {Caption} from '../components';
import {C} from '../theme';

export const CaptureScene: React.FC = () => {
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, 90], [1.0, 1.012]);

  return (
    <AbsoluteFill style={{overflow: 'hidden', background: C.paper}}>
      <Img
        src={staticFile('summary.png')}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          transform: `scale(${scale})`,
        }}
      />
      <Caption text="Target and gaze," right={144} align="right" y={336} size={44} delay={6} />
      <Caption
        text="already aligned."
        right={144}
        align="right"
        y={398}
        size={44}
        color={C.teal}
        delay={10}
      />
      <Caption
        text="One CSV per session  ·  150 Hz"
        right={144}
        align="right"
        y={490}
        size={28}
        color={C.muted}
        weight={400}
        delay={16}
      />
    </AbsoluteFill>
  );
};
