import { Composition } from "remotion";
import { calculateMetadata, DealProps, DealShort, FPS } from "./DealShort";
import { calculatePresenterMetadata, Presenter, PresenterProps } from "./Presenter";
import sample from "./sample-props.json";

const presenterSample: PresenterProps = { segs: [], product: "", music: null, musicStart: 0 };

export const RemotionRoot: React.FC = () => {
  return (
    <>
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
      <Composition
        id="Presenter"
        component={Presenter}
        durationInFrames={300}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={presenterSample}
        calculateMetadata={calculatePresenterMetadata}
      />
    </>
  );
};
