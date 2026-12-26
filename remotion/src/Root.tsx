import { Composition } from "remotion";
import { calculateMetadata, DealProps, DealShort, FPS } from "./DealShort";
import sample from "./sample-props.json";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="DealShort"
      component={DealShort}
      durationInFrames={300}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={sample as DealProps}
      calculateMetadata={calculateMetadata}
    />
  );
};
