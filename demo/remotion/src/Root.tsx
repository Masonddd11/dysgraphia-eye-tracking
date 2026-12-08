import {Composition} from 'remotion';
import {LaunchVideo} from './LaunchVideo';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Launch"
      component={LaunchVideo}
      durationInFrames={675}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
