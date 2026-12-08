import React from 'react';
import {AbsoluteFill, Sequence, interpolate, useCurrentFrame} from 'remotion';
import {Hook} from './scenes/Hook';
import {MenuScene} from './scenes/Menu';
import {PathsScene} from './scenes/Paths';
import {CheckScene} from './scenes/Check';
import {CaptureScene} from './scenes/Capture';
import {Endcard} from './scenes/Endcard';
import {C} from './theme';

export const LaunchVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const dip = interpolate(frame, [69, 75, 81], [0, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill>
      <Sequence from={0} durationInFrames={75}>
        <Hook />
      </Sequence>
      <Sequence from={75} durationInFrames={90}>
        <MenuScene />
      </Sequence>
      <Sequence from={165} durationInFrames={150}>
        <PathsScene />
      </Sequence>
      <Sequence from={315} durationInFrames={180}>
        <CheckScene />
      </Sequence>
      <Sequence from={495} durationInFrames={90}>
        <CaptureScene />
      </Sequence>
      <Sequence from={585} durationInFrames={90}>
        <Endcard />
      </Sequence>
      <AbsoluteFill style={{background: C.paper, opacity: dip}} />
    </AbsoluteFill>
  );
};
