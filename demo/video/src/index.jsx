import { registerRoot, Composition } from "remotion";
import { Film } from "./Film";

export const RemotionRoot = () => (
  <Composition
    id="SlideReview"
    width={1280}
    height={720}
    fps={24}
    durationInFrames={1440}
    component={Film}
  />
);

registerRoot(RemotionRoot);
