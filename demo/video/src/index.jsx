import { registerRoot, Composition } from "remotion";
import { Film } from "./Film";

export const RemotionRoot = () => (
  <Composition
    id="NankuruIntro"
    width={1920}
    height={1080}
    fps={30}
    durationInFrames={2280}
    component={Film}
  />
);

registerRoot(RemotionRoot);
