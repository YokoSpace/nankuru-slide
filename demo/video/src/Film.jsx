import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
} from "remotion";
import { Audio } from "@remotion/media";

const FPS = 24;
const FONT =
  "'Hiragino Sans','Hiragino Kaku Gothic ProN','Yu Gothic','Noto Sans JP',sans-serif";
const PAPER = "#f7f2e7";
const CARD = "#fffdf6";
const CHARCOAL = "#2e3134";
const TEAL = "#155e63";
const PENCIL = "#c73e1d";

const ease = (frame, start, dur = 12) =>
  interpolate(frame, [start, start + dur], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

const pop = (frame, start) =>
  spring({ frame: Math.max(0, frame - start), fps: FPS, config: { damping: 200 } });

const Paper = ({ children }) => (
  <AbsoluteFill style={{ background: PAPER, fontFamily: FONT }}>
    <div
      style={{ position: "absolute", top: 0, left: 0, right: 0, height: 10, background: PENCIL }}
    />
    {children}
  </AbsoluteFill>
);

const Still = ({ src, x, y, w, opacity = 1, scale = 1, origin = "50% 50%", children }) => (
  <div
    style={{
      position: "absolute",
      left: x,
      top: y,
      width: w,
      background: "#ffffff",
      padding: 10,
      boxShadow: "0 12px 32px rgba(46,49,52,0.20)",
      opacity,
      scale,
      transformOrigin: origin,
    }}
  >
    <Img src={staticFile(src)} style={{ width: "100%", display: "block" }} />
    {children}
  </div>
);

const Tab = ({ children, color, delay = 0, style = {} }) => {
  const frame = useCurrentFrame();
  const p = pop(frame, delay);
  return (
    <div
      style={{
        position: "absolute",
        top: -18,
        right: 14,
        ...style,
        opacity: p,
        translate: `0px ${(1 - p) * 10}px`,
        background: color,
        color: "#fffdf6",
        borderRadius: 8,
        padding: "8px 16px",
        fontSize: 26,
        fontWeight: 700,
      }}
    >
      {children}
    </div>
  );
};

const Pencil = ({ x, y, w, delay = 0 }) => {
  const frame = useCurrentFrame();
  const p = pop(frame, delay);
  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        width: `${w * p}%`,
        height: 8,
        borderRadius: 4,
        background: PENCIL,
        opacity: 0.9,
        rotate: "-1.4deg",
      }}
    />
  );
};

const Cap = ({ children, delay = 8 }) => {
  const frame = useCurrentFrame();
  const o = ease(frame, delay, 10);
  return (
    <div
      style={{
        position: "absolute",
        left: 60,
        bottom: 36,
        opacity: o,
        translate: `0px ${(1 - o) * 14}px`,
        background: "rgba(255,253,246,0.96)",
        border: `2px solid ${CHARCOAL}`,
        borderRadius: 10,
        padding: "10px 22px",
        fontSize: 30,
        fontWeight: 700,
        color: CHARCOAL,
      }}
    >
      {children}
    </div>
  );
};

const SceneOpen = () => {
  const frame = useCurrentFrame();
  const o1 = ease(frame, 6);
  const o2 = ease(frame, 34);
  const o3 = ease(frame, 80);
  return (
    <Paper>
      <div
        style={{
          position: "absolute",
          left: 60,
          top: 150,
          fontSize: 86,
          fontWeight: 700,
          color: CHARCOAL,
          opacity: o1,
          translate: `0px ${(1 - o1) * 24}px`,
        }}
      >
        英語なら、全部直す？
      </div>
      <div
        style={{
          position: "absolute",
          left: 60,
          top: 296,
          fontSize: 48,
          fontWeight: 700,
          color: TEAL,
          opacity: o2,
          translate: `0px ${(1 - o2) * 20}px`,
        }}
      >
        8枚の図書館資料で試す
      </div>
      <div style={{ position: "absolute", left: 60, bottom: 148, display: "flex", gap: 14 }}>
        {Array.from({ length: 8 }, (_, i) => {
          const p = ease(frame, 52 + i * 5, 10);
          return (
            <div
              key={i}
              style={{
                width: 126,
                opacity: p,
                translate: `0px ${(1 - p) * 30}px`,
                background: "#fff",
                padding: 4,
                boxShadow: "0 6px 14px rgba(46,49,52,0.18)",
              }}
            >
              <Img src={staticFile(`slides/slide-${i + 1}.png`)} style={{ width: "100%", display: "block" }} />
            </div>
          );
        })}
      </div>
      <div
        style={{
          position: "absolute",
          left: 60,
          bottom: 66,
          fontSize: 28,
          color: TEAL,
          fontWeight: 700,
          opacity: o3,
        }}
      >
        専門用語以外の英語を無駄に使わない
      </div>
    </Paper>
  );
};

const SceneRules = () => {
  const frame = useCurrentFrame();
  const rules = ["英語の使い分け", "右下のページ番号", "未入力文言"];
  return (
    <Paper>
      <div style={{ position: "absolute", left: 60, top: 52, opacity: ease(frame, 4, 8) }}>
        <span
          style={{
            background: TEAL,
            color: "#fffdf6",
            borderRadius: 8,
            padding: "10px 20px",
            fontSize: 32,
            fontWeight: 700,
          }}
        >
          8枚 × 3ルール
        </span>
      </div>
      <div
        style={{
          position: "absolute",
          left: 60,
          top: 128,
          display: "grid",
          gridTemplateColumns: "repeat(4, 264px)",
          gap: 16,
        }}
      >
        {Array.from({ length: 8 }, (_, i) => {
          const p = ease(frame, 10 + i * 6, 10);
          return (
            <div
              key={i}
              style={{
                opacity: p,
                translate: `0px ${(1 - p) * 26}px`,
                background: "#fff",
                padding: 5,
                boxShadow: "0 8px 18px rgba(46,49,52,0.16)",
              }}
            >
              <Img src={staticFile(`slides/slide-${i + 1}.png`)} style={{ width: "100%", display: "block" }} />
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", left: 60, top: 520, display: "flex", gap: 18 }}>
        {rules.map((t, i) => {
          const p = pop(frame, 60 + i * 14);
          return (
            <div
              key={t}
              style={{
                width: 350,
                opacity: p,
                translate: `0px ${(1 - p) * 18}px`,
                background: CARD,
                borderLeft: `8px solid ${TEAL}`,
                borderRadius: 8,
                padding: "18px 20px",
                fontSize: 30,
                fontWeight: 700,
                color: CHARCOAL,
                boxShadow: "0 6px 16px rgba(46,49,52,0.10)",
              }}
            >
              {t}
            </div>
          );
        })}
      </div>
      <Cap delay={96}>一次判定 → 疑わしい項目だけ詳しく</Cap>
    </Paper>
  );
};

const ScenePair = () => {
  const frame = useCurrentFrame();
  const swap = ease(frame, 150, 18);
  const verdict = frame < 150;
  return (
    <Paper>
      <Still src="slides/slide-2.png" x={60} y={110} w={680} opacity={1 - swap}>
        <Tab color={PENCIL} delay={14}>
          2枚目：表記違反
        </Tab>
        <Pencil x="25.5%" y="46.5%" w={12} delay={42} />
        <Pencil x="20.5%" y="63%" w={8} delay={72} />
      </Still>
      <Still src="slides/slide-4.png" x={60} y={110} w={680} opacity={swap}>
        <Tab color={TEAL} delay={160}>
          4枚目：表記は合格
        </Tab>
      </Still>
      <div style={{ position: "absolute", left: 800, top: 150, width: 420 }}>
        {[
          ["Check", "確認"],
          ["Update", "更新"],
        ].map(([from, to], i) => {
          const p = ease(frame, 46 + i * 34, 14);
          return (
            <div
              key={from}
              style={{
                opacity: p,
                translate: `0px ${(1 - p) * 20}px`,
                display: "flex",
                alignItems: "baseline",
                gap: 16,
                marginBottom: 34,
                fontSize: 48,
                fontWeight: 700,
              }}
            >
              <span style={{ color: PENCIL, textDecoration: "line-through" }}>{from}</span>
              <span style={{ color: CHARCOAL, fontSize: 40 }}>→</span>
              <span style={{ color: TEAL }}>{to}</span>
            </div>
          );
        })}
        <div
          style={{
            marginTop: 10,
            fontSize: 30,
            fontWeight: 700,
            color: verdict ? PENCIL : TEAL,
            opacity: ease(frame, 110, 12),
          }}
        >
          {verdict ? "表記違反として検出" : "言い換え後は合格"}
        </div>
      </div>
      <Cap delay={10}>{verdict ? "2枚目：表記違反" : "4枚目：表記は合格"}</Cap>
    </Paper>
  );
};

const SceneTech = () => {
  const frame = useCurrentFrame();
  const z = interpolate(frame, [14, 176], [1, 1.45], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.4, 0, 0.2, 1),
  });
  return (
    <Paper>
      <div
        style={{
          position: "absolute",
          left: 60,
          top: 90,
          width: 860,
          height: 484,
          overflow: "hidden",
          boxShadow: "0 12px 32px rgba(46,49,52,0.20)",
        }}
      >
        <Still src="slides/slide-3.png" x={0} y={0} w={840} scale={z} origin="30% 38%" />
      </div>
      {[
        ["QRコード", 150, 60],
        ["API", 236, 88],
      ].map(([t, y, delay]) => {
        const p = pop(frame, delay);
        return (
          <div
            key={t}
            style={{
              position: "absolute",
              left: 960,
              top: y,
              opacity: p,
              scale: 0.7 + p * 0.3,
              background: CARD,
              border: `3px solid ${TEAL}`,
              borderRadius: 10,
              padding: "12px 26px",
              fontSize: 40,
              fontWeight: 700,
              color: TEAL,
              boxShadow: "0 8px 18px rgba(46,49,52,0.12)",
            }}
          >
            {t}
          </div>
        );
      })}
      <Cap delay={16}>3枚目：専門用語は違反にしない</Cap>
    </Paper>
  );
};

const BeatReturn = () => {
  const frame = useCurrentFrame();
  const z = interpolate(frame, [8, 112], [1, 1.8], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.4, 0, 0.2, 1),
  });
  const ring = ease(frame, 46, 12);
  return (
    <Paper>
      <div
        style={{
          position: "absolute",
          left: 110,
          top: 80,
          width: 800,
          height: 450,
          overflow: "hidden",
          boxShadow: "0 12px 32px rgba(46,49,52,0.20)",
        }}
      >
        <Still src="slides/slide-5.png" x={0} y={0} w={780} scale={z} origin="91% 86%" />
        <div
          style={{
            position: "absolute",
            right: 16,
            bottom: 14,
            width: 150,
            height: 104,
            border: `5px dashed ${PENCIL}`,
            borderRadius: 14,
            opacity: ring,
            scale: 0.8 + ring * 0.2,
          }}
        />
      </div>
      <Tab color={PENCIL} delay={20} style={{ top: 56, right: 370 }}>
        5枚目
      </Tab>
      <Cap delay={26}>ページ番号がない</Cap>
    </Paper>
  );
};

const BeatVenue = () => {
  const frame = useCurrentFrame();
  const z = interpolate(frame, [8, 112], [1, 1.55], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.4, 0, 0.2, 1),
  });
  return (
    <Paper>
      <div
        style={{
          position: "absolute",
          left: 110,
          top: 80,
          width: 800,
          height: 450,
          overflow: "hidden",
          boxShadow: "0 12px 32px rgba(46,49,52,0.20)",
        }}
      >
        <Still src="slides/slide-6.png" x={0} y={0} w={780} scale={z} origin="46% 38%">
          <Pencil x="23.5%" y="46.5%" w={22} delay={48} />
        </Still>
      </div>
      <Tab color={PENCIL} delay={20} style={{ top: 56, right: 370 }}>
        6枚目
      </Tab>
      <Cap delay={26}>［会場名を入力］が残った</Cap>
    </Paper>
  );
};

const SceneLimit = () => {
  const frame = useCurrentFrame();
  return (
    <Paper>
      <div
        style={{
          position: "absolute",
          left: 60,
          top: 110,
          opacity: ease(frame, 8, 10),
        }}
      >
        <span
          style={{
            background: CHARCOAL,
            color: "#fffdf6",
            borderRadius: 8,
            padding: "10px 20px",
            fontSize: 34,
            fontWeight: 700,
          }}
        >
          要目視 5件
        </span>
      </div>
      <div
        style={{
          position: "absolute",
          left: 60,
          top: 206,
          width: 1160,
          fontSize: 46,
          fontWeight: 700,
          lineHeight: 1.5,
          color: CHARCOAL,
          opacity: ease(frame, 26, 14),
        }}
      >
        「全ページに番号があるか」という聞き方では、1枚の画像から断定できません。
      </div>
      <div
        style={{
          position: "absolute",
          left: 60,
          top: 430,
          width: 800,
          opacity: ease(frame, 76, 14),
          translate: `0px ${(1 - ease(frame, 76, 14)) * 18}px`,
        }}
      >
        <div style={{ fontSize: 26, fontWeight: 700, color: TEAL, marginBottom: 10 }}>
          改善案（聞き方を変えるだけ）
        </div>
        <div
          style={{
            background: CARD,
            border: `3px solid ${TEAL}`,
            borderRadius: 12,
            padding: "20px 26px",
            fontSize: 42,
            fontWeight: 700,
            color: TEAL,
            boxShadow: "0 8px 20px rgba(46,49,52,0.10)",
          }}
        >
          このページの右下に番号がある
        </div>
      </div>
    </Paper>
  );
};

const SceneClose = () => {
  const frame = useCurrentFrame();
  const o = ease(frame, 4, 10);
  const line = ease(frame, 54, 14);
  return (
    <Paper>
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 120,
          width: "100%",
          textAlign: "center",
          fontSize: 76,
          fontWeight: 700,
          color: CHARCOAL,
          opacity: o,
          translate: `0px ${(1 - o) * 20}px`,
        }}
      >
        24判定
      </div>
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 250,
          width: "100%",
          display: "flex",
          justifyContent: "center",
          gap: 28,
        }}
      >
        {[
          ["合格 16", TEAL, 18],
          ["違反 3", PENCIL, 34],
          ["要目視 5", CHARCOAL, 50],
        ].map(([t, c, d]) => {
          const p = pop(frame, d);
          return (
            <div
              key={t}
              style={{
                opacity: p,
                scale: 0.7 + p * 0.3,
                background: c,
                color: "#fffdf6",
                borderRadius: 12,
                padding: "16px 34px",
                fontSize: 44,
                fontWeight: 700,
              }}
            >
              {t}
            </div>
          );
        })}
      </div>
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 430,
          width: "100%",
          textAlign: "center",
          fontSize: 40,
          fontWeight: 700,
          color: TEAL,
          opacity: line,
          translate: `0px ${(1 - line) * 16}px`,
        }}
      >
        pstack-pptx｜まず、自分のルールを決める。
      </div>
    </Paper>
  );
};

const Voice = ({ file, from, duration }) => (
  <Sequence from={from} durationInFrames={duration}>
    <Sequence from={6}>
      <Audio src={staticFile(`voice/${file}`)} />
    </Sequence>
  </Sequence>
);

export const Film = () => (
  <AbsoluteFill style={{ background: PAPER, fontFamily: FONT }}>
    <Sequence durationInFrames={168}>
      <SceneOpen />
    </Sequence>
    <Sequence from={168} durationInFrames={216}>
      <SceneRules />
    </Sequence>
    <Sequence from={384} durationInFrames={288}>
      <ScenePair />
    </Sequence>
    <Sequence from={672} durationInFrames={192}>
      <SceneTech />
    </Sequence>
    <Sequence from={864} durationInFrames={240}>
      <Sequence durationInFrames={120}>
        <BeatReturn />
      </Sequence>
      <Sequence from={120} durationInFrames={120}>
        <BeatVenue />
      </Sequence>
    </Sequence>
    <Sequence from={1104} durationInFrames={192}>
      <SceneLimit />
    </Sequence>
    <Sequence from={1296} durationInFrames={144}>
      <SceneClose />
    </Sequence>
    <Voice file="s1.m4a" from={0} duration={168} />
    <Voice file="s2.m4a" from={168} duration={216} />
    <Voice file="s3.m4a" from={384} duration={288} />
    <Voice file="s4.m4a" from={672} duration={192} />
    <Voice file="s5.m4a" from={864} duration={240} />
    <Voice file="s6.m4a" from={1104} duration={192} />
    <Voice file="s7.m4a" from={1296} duration={144} />
  </AbsoluteFill>
);
