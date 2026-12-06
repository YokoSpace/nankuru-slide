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

const FPS = 30;
const FONT =
  "'Hiragino Sans','Hiragino Kaku Gothic ProN','Yu Gothic','Noto Sans JP',sans-serif";
const BG = "#101214";
const TXT = "#F4F1EA";
const SUB = "#9BA1A6";
const MINT = "#5FD3A6";
const AMBER = "#F2A541";
const RED = "#E5484D";
const TNUM = { fontVariantNumeric: "tabular-nums" };

// 実測レポート（demo/report.json）の確率を2桁表示用に丸めたもの
const CHECKS = [
  { s: 1, r: "r1", p: 0.87 }, { s: 1, r: "r2", p: 0.88 }, { s: 1, r: "r3", p: 0.73, verdict: "pass" },
  { s: 2, r: "r1", p: 0.15, verdict: "fail" }, { s: 2, r: "r2", p: 0.85 }, { s: 2, r: "r3", p: 0.78, verdict: "pass" },
  { s: 3, r: "r1", p: 0.80 }, { s: 3, r: "r2", p: 0.84 }, { s: 3, r: "r3", p: 0.82 },
  { s: 4, r: "r1", p: 0.85 }, { s: 4, r: "r2", p: 0.88 }, { s: 4, r: "r3", p: 0.82 },
  { s: 5, r: "r1", p: 0.86 }, { s: 5, r: "r2", p: 0.14, verdict: "fail" }, { s: 5, r: "r3", p: 0.81 },
  { s: 6, r: "r1", p: 0.86 }, { s: 6, r: "r2", p: 0.87 }, { s: 6, r: "r3", p: 0.09, verdict: "fail" },
  { s: 7, r: "r1", p: 0.85 }, { s: 7, r: "r2", p: 0.85 }, { s: 7, r: "r3", p: 0.80 },
  { s: 8, r: "r1", p: 0.86 }, { s: 8, r: "r2", p: 0.88 }, { s: 8, r: "r3", p: 0.80 },
];

const ease = (frame, start, dur = 10) =>
  interpolate(frame, [start, start + dur], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

const pop = (frame, start) =>
  spring({ frame: Math.max(0, frame - start), fps: FPS, config: { damping: 200 } });

const Stage = ({ children }) => (
  <AbsoluteFill style={{ background: BG, fontFamily: FONT, color: TXT }}>
    {children}
  </AbsoluteFill>
);

const Sub = ({ children, delay = 0 }) => {
  const frame = useCurrentFrame();
  const o = ease(frame, delay, 8);
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 0,
        padding: "20px 120px 34px",
        textAlign: "center",
        fontSize: 30,
        lineHeight: 1.5,
        color: TXT,
        background: "linear-gradient(transparent, rgba(10,12,14,0.94) 32%)",
        opacity: o,
      }}
    >
      {children}
    </div>
  );
};

const Voice = ({ file, from }) => (
  <Sequence from={from} layout="none">
    <Audio src={staticFile(`voice/${file}`)} />
  </Sequence>
);

const SlideCard = ({ src, w, style = {}, children }) => (
  <div
    style={{
      position: "absolute",
      width: w,
      background: "#0b0d0e",
      borderRadius: 10,
      padding: 6,
      boxShadow: "0 14px 40px rgba(0,0,0,0.55)",
      border: "1px solid #26292c",
      ...style,
    }}
  >
    <Img src={staticFile(src)} style={{ width: "100%", display: "block", borderRadius: 6 }} />
    {children}
  </div>
);

const Tag = ({ children, color = MINT, style = {} }) => (
  <span
    style={{
      display: "inline-block",
      background: `${color}1f`,
      border: `2px solid ${color}`,
      color,
      borderRadius: 10,
      padding: "8px 18px",
      fontSize: 30,
      fontWeight: 700,
      ...style,
    }}
  >
    {children}
  </span>
);

const FadeIn = ({ delay = 14, style = {}, children }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ position: "absolute", opacity: ease(frame, delay, 10), ...style }}>
      {children}
    </div>
  );
};

// ---- Scene 1: hook ---------------------------------------------------------

const SceneHook = () => {
  const frame = useCurrentFrame();
  const cw = 190;
  const gap = 26;
  const total = 8 * cw + 7 * gap;
  const x0 = (1920 - total) / 2;
  return (
    <Stage>
      <div
        style={{
          position: "absolute",
          top: 170,
          left: 0,
          right: 0,
          textAlign: "center",
          fontSize: 76,
          fontWeight: 800,
          lineHeight: 1.45,
          opacity: ease(frame, 6, 12),
          translate: `0 ${(1 - ease(frame, 6, 12)) * 30}px`,
        }}
      >
        スライドの見た目チェック、
        <br />
        AIに講評させていませんか？
      </div>
      {Array.from({ length: 8 }, (_, i) => {
        const p = ease(frame, 30 + i * 8, 14);
        const x = x0 + i * (cw + gap);
        const cx = 1920 / 2 - cw / 2;
        return (
          <SlideCard
            key={i}
            src={`slides/slide-${i + 1}.png`}
            w={cw}
            style={{
              left: cx + (x - cx) * p,
              top: 620 + (1 - p) * 240,
              opacity: p,
              rotate: `${(1 - p) * (i - 3.5) * 4}deg`,
            }}
          />
        );
      })}
      <Sub delay={30}>AIが作ったスライド、見た目のチェックはどうしていますか。</Sub>
    </Stage>
  );
};

// ---- Scene 2: prose for every page ----------------------------------------

const SceneProse = () => {
  const frame = useCurrentFrame();
  const tokens = Math.round(
    interpolate(frame, [40, 260], [0, 3677], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.bezier(0.3, 0, 0.2, 1),
    })
  );
  return (
    <Stage>
      <div style={{ position: "absolute", top: 70, left: 100, opacity: ease(frame, 4, 10) }}>
        <Tag color={AMBER} style={{ fontSize: 40, padding: "14px 26px" }}>
          AIエージェントで全ページ講評
        </Tag>
      </div>
      {Array.from({ length: 8 }, (_, i) => {
        const p = ease(frame, 20 + i * 14, 12);
        const y = 190 + i * 88;
        return (
          <div key={i} style={{ position: "absolute", left: 100, top: y, display: "flex", alignItems: "center", gap: 24 }}>
            <SlideCard src={`slides/slide-${i + 1}.png`} w={120} style={{ position: "relative", padding: 3 }} />
            <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
              {[0.62, 0.42, 0.3].map((w, j) => (
                <div
                  key={j}
                  style={{
                    width: 620 * w * p,
                    height: 13,
                    borderRadius: 6,
                    background: `linear-gradient(90deg, ${AMBER}66, ${AMBER}2e)`,
                  }}
                />
              ))}
            </div>
          </div>
        );
      })}
      <div style={{ position: "absolute", right: 120, top: 330, textAlign: "right" }}>
        <div style={{ fontSize: 34, color: SUB, fontWeight: 600 }}>出力トークン</div>
        <div style={{ fontSize: 150, fontWeight: 800, color: AMBER, ...TNUM }}>
          {tokens.toLocaleString()}
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          right: 120,
          top: 560,
          width: 560,
          textAlign: "right",
          fontSize: 40,
          fontWeight: 700,
          lineHeight: 1.5,
          color: TXT,
          opacity: ease(frame, 200, 14),
        }}
      >
        問題のないページにも、
        <br />
        毎回文章を書かせている
      </div>
      <Sub delay={20}>AIエージェントに全ページを見せると、問題のないページにも、毎回講評を書かせることになります。</Sub>
    </Stage>
  );
};

// ---- Scene 3: decision only ------------------------------------------------

const Dial = ({ p, delay = 0 }) => {
  const frame = useCurrentFrame();
  const v = ease(frame, delay, 18) * p;
  const r = 96;
  const circ = 2 * Math.PI * r;
  return (
    <div style={{ position: "relative", width: 240, height: 240 }}>
      <svg width={240} height={240} style={{ rotate: "-90deg" }}>
        <circle cx={120} cy={120} r={r} fill="none" stroke="#2a2e31" strokeWidth={16} />
        <circle
          cx={120}
          cy={120}
          r={r}
          fill="none"
          stroke={MINT}
          strokeWidth={16}
          strokeLinecap="round"
          strokeDasharray={`${circ * v} ${circ}`}
        />
      </svg>
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 64,
          fontWeight: 800,
          color: TXT,
          ...TNUM,
        }}
      >
        {v.toFixed(2)}
      </div>
    </div>
  );
};

const SceneIdea = () => {
  const frame = useCurrentFrame();
  return (
    <Stage>
      <SlideCard src="slides/slide-2.png" w={820} style={{ left: 90, top: 230 }} />
      <div style={{ position: "absolute", left: 90, top: 770, display: "flex", gap: 18, opacity: ease(frame, 210, 12) }}>
        <Tag style={{ fontSize: 26 }}>Decision 入力 $0.10</Tag>
        <Tag color={AMBER} style={{ fontSize: 26 }}>通常モデル 入力 $0.75・出力 $3.75</Tag>
      </div>
      <div style={{ position: "absolute", left: 90, top: 845, fontSize: 24, color: SUB, opacity: ease(frame, 220, 10) }}>
        100万トークンあたり（例：Gemini Flashの有料枠）
      </div>
      <div style={{ position: "absolute", left: 960, top: 130, opacity: ease(frame, 10, 10) }}>
        <Tag style={{ fontSize: 34 }}>ルール：専門用語以外の英語を使わない</Tag>
      </div>
      <div style={{ position: "absolute", left: 960, top: 250, display: "flex", gap: 90 }}>
        <div style={{ textAlign: "center" }}>
          <Dial p={0.15} delay={20} />
          <div style={{ marginTop: 16, fontSize: 30, color: SUB, fontWeight: 700 }}>2枚目</div>
          <div style={{ marginTop: 10, opacity: ease(frame, 150, 10) }}>
            <Tag color={AMBER} style={{ fontSize: 26 }}>→ AIエージェントへ</Tag>
          </div>
        </div>
        <div style={{ textAlign: "center" }}>
          <Dial p={0.85} delay={34} />
          <div style={{ marginTop: 16, fontSize: 30, color: SUB, fontWeight: 700 }}>4枚目</div>
          <div style={{ marginTop: 10, opacity: ease(frame, 170, 10) }}>
            <Tag style={{ fontSize: 26 }}>→ 合格</Tag>
          </div>
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          left: 960,
          top: 700,
          opacity: ease(frame, 90, 14),
        }}
      >
        <div style={{ fontSize: 32, color: SUB, fontWeight: 600 }}>文章を書かないので</div>
        <div style={{ fontSize: 84, fontWeight: 800, color: MINT, ...TNUM }}>出力トークン 0</div>
      </div>
      <Sub delay={15}>Gemini Decisionは、ルールを満たすかどうかを、確率だけで答えます。文章を書かないので、出力トークンはゼロです。</Sub>
    </Stage>
  );
};

// ---- Scene 4: pipeline -----------------------------------------------------

const RULE_NAMES = ["英語の使い分け", "ページ番号", "未入力文言"];
const RULE_SHORT = { r1: "英語", r2: "番号", r3: "未入力" };

const ScenePipeline = () => {
  const frame = useCurrentFrame();
  const gridX = 176;
  const gridY = 200;
  const cw = 168;
  const ch = 74;
  const gx = 22;
  const gy = 18;
  const lane = { x: 880, y: 340, w: 950, h: 230 };
  const laneW = 178;
  const laneH = 104;
  const laneSlots = CHECKS.map((c, i) => (c.verdict ? { c, i } : null)).filter(Boolean);
  const laneIn = ease(frame, 130, 14);
  return (
    <Stage>
      <div style={{ position: "absolute", top: 60, left: 90, display: "flex", gap: 18, alignItems: "center", opacity: ease(frame, 4, 8) }}>
        <Tag style={{ fontSize: 34 }}>Decision 8コール</Tag>
        <span style={{ fontSize: 34, color: SUB }}>→</span>
        <Tag color={AMBER} style={{ fontSize: 34 }}>AIエージェント 4ページ</Tag>
      </div>
      {RULE_NAMES.map((name, col) => (
        <div
          key={name}
          style={{
            position: "absolute",
            left: gridX + col * (cw + gx),
            top: gridY - 52,
            width: cw,
            textAlign: "center",
            fontSize: 24,
            fontWeight: 700,
            color: SUB,
            whiteSpace: "nowrap",
            opacity: ease(frame, 4, 8),
          }}
        >
          {name}
        </div>
      ))}
      {Array.from({ length: 8 }, (_, r) => (
        <div
          key={r}
          style={{
            position: "absolute",
            left: 76,
            top: gridY + r * (ch + gy),
            width: 88,
            height: ch,
            display: "flex",
            alignItems: "center",
            justifyContent: "flex-end",
            fontSize: 26,
            fontWeight: 700,
            color: SUB,
            opacity: ease(frame, 6 + r * 2, 8),
          }}
        >
          {`${r + 1}枚目`}
        </div>
      ))}
      <div
        style={{
          position: "absolute",
          left: lane.x - 30,
          top: lane.y - 30,
          width: lane.w + 60,
          height: lane.h + 60,
          borderRadius: 20,
          border: `3px dashed ${AMBER}`,
          opacity: laneIn,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: lane.x,
          top: lane.y - 100,
          fontSize: 40,
          fontWeight: 800,
          opacity: laneIn,
        }}
      >
        疑わしい<span style={{ color: AMBER }}>5件</span>だけ、AIエージェントへ
      </div>
      {CHECKS.map((c, i) => {
        const row = Math.floor(i / 3);
        const col = i % 3;
        const x = gridX + col * (cw + gx);
        const y = gridY + row * (ch + gy);
        const low = Boolean(c.verdict);
        const laneIdx = low ? laneSlots.findIndex((s) => s.i === i) : -1;
        const move = low ? ease(frame, 160 + laneIdx * 10, 18) : 0;
        return (
          low && (
            <div
              key={`ghost-${c.s}-${c.r}`}
              style={{
                position: "absolute",
                left: x,
                top: y,
                width: cw,
                height: ch,
                borderRadius: 12,
                border: `3px dashed ${AMBER}`,
                opacity: move,
              }}
            />
          )
        );
      })}
      {CHECKS.map((c, i) => {
        const row = Math.floor(i / 3);
        const col = i % 3;
        const x = gridX + col * (cw + gx);
        const y = gridY + row * (ch + gy);
        const ap = ease(frame, 8 + i * 2.4, 8);
        const low = Boolean(c.verdict);
        const laneIdx = low ? laneSlots.findIndex((s) => s.i === i) : -1;
        const move = low ? ease(frame, 160 + laneIdx * 10, 18) : 0;
        const tx = lane.x + 2 + laneIdx * (laneW + 14);
        const ty = lane.y + (lane.h - laneH) / 2;
        const resolved = low ? ease(frame, 255 + laneIdx * 8, 12) : 0;
        const color = low
          ? resolved > 0.5
            ? c.verdict === "fail"
              ? RED
              : MINT
            : AMBER
          : MINT;
        return (
          <div
            key={`${c.s}-${c.r}`}
            style={{
              position: "absolute",
              left: x + (tx - x) * move,
              top: y + (ty - y) * move,
              width: low ? cw + (laneW - cw) * move : cw,
              height: low ? ch + (laneH - ch) * move : ch,
              borderRadius: 12,
              background: `${color}14`,
              border: `2px solid ${color}`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: 8,
              fontSize: 26,
              fontWeight: 700,
              color,
              opacity: ap,
              ...TNUM,
            }}
          >
            {low ? (
              <>
                <span style={{ position: "absolute", opacity: 1 - move }}>{c.p.toFixed(2)}</span>
                <span
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    gap: 3,
                    opacity: move,
                  }}
                >
                  <span style={{ fontSize: 22 }}>{`${c.s}枚目・${RULE_SHORT[c.r]}`}</span>
                  <span style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <span style={{ fontSize: 22 }}>{c.p.toFixed(2)}</span>
                    {resolved > 0.5 && (
                      <span style={{ fontSize: 19, fontWeight: 800 }}>
                        {c.verdict === "fail" ? "違反" : "合格"}
                      </span>
                    )}
                  </span>
                </span>
              </>
            ) : (
              <>
                {c.p.toFixed(2)}
                {ap > 0.7 && <span style={{ fontSize: 22 }}>✓</span>}
              </>
            )}
          </div>
        );
      })}
      <div
        style={{
          position: "absolute",
          left: lane.x,
          top: 150,
          fontSize: 40,
          fontWeight: 800,
          lineHeight: 1.5,
          opacity: ease(frame, 80, 12),
        }}
      >
        <span style={{ color: MINT, ...TNUM, fontSize: 56 }}>19</span>
        <span style={{ color: SUB, fontSize: 32 }}> 件はDecisionだけで合格</span>
      </div>
      <Sub delay={15}>nankuruは、まず全ページをDecisionでふるいにかけ、疑わしいルールだけを、いつものAIエージェントに見てもらいます。</Sub>
    </Stage>
  );
};

// ---- Scene 5: findings -----------------------------------------------------

const BeatCard = ({ children, src, tag, color }) => {
  const frame = useCurrentFrame();
  const p = ease(frame, 4, 12);
  return (
    <Stage>
      <SlideCard src={src} w={860} style={{ left: 120, top: 250, opacity: p, translate: `0 ${(1 - p) * 24}px` }}>
        {children}
      </SlideCard>
      <FadeIn delay={16} style={{ left: 1080, top: 400 }}>
        <Tag color={color} style={{ fontSize: 44, padding: "16px 28px" }}>{tag}</Tag>
      </FadeIn>
    </Stage>
  );
};

const SceneFindings = () => (
  <>
    <Sequence durationInFrames={125}>
      <BeatCard src="slides/slide-2.png" tag="専門用語ではない英語" color={RED}>
        <FadeIn delay={20} style={{ left: "25.5%", top: "46.5%", width: "12%", height: 8, borderRadius: 4, background: RED }} />
        <FadeIn delay={26} style={{ left: "20.5%", top: "63%", width: "8%", height: 8, borderRadius: 4, background: RED }} />
      </BeatCard>
    </Sequence>
    <Sequence from={125} durationInFrames={125}>
      <BeatCard src="slides/slide-5.png" tag="ページ番号がない" color={RED}>
        <FadeIn delay={20} style={{ right: "3%", bottom: "5%", width: "15%", height: "18%", border: `5px dashed ${RED}`, borderRadius: 14 }} />
      </BeatCard>
    </Sequence>
    <Sequence from={250} durationInFrames={125}>
      <BeatCard src="slides/slide-6.png" tag="入力忘れ" color={RED}>
        <FadeIn delay={20} style={{ left: "22%", top: "38%", width: "26%", height: "10%", border: `5px dashed ${RED}`, borderRadius: 14 }} />
      </BeatCard>
    </Sequence>
    <Sequence from={375} durationInFrames={120}>
      <Stage>
        <SlideCard src="slides/slide-3.png" w={860} style={{ left: 120, top: 250 }} />
        <FadeIn delay={16} style={{ left: 1080, top: 340, display: "flex", flexDirection: "column", gap: 22 }}>
          <Tag style={{ fontSize: 44, padding: "16px 28px" }}>QRコード</Tag>
          <Tag style={{ fontSize: 44, padding: "16px 28px" }}>API</Tag>
          <div style={{ fontSize: 34, fontWeight: 700, color: MINT, marginTop: 10 }}>専門用語はそのまま</div>
        </FadeIn>
      </Stage>
    </Sequence>
    <Sub delay={0}>8枚の資料では、Checkのような不要な英語、ページ番号の抜け、会場名の入力忘れを見つけました。QRコードやAPIは、専門用語として残します。</Sub>
  </>
);

// ---- Scene 6: result -------------------------------------------------------

const Bar = ({ label, value, max, color, money, delay }) => {
  const frame = useCurrentFrame();
  const p = ease(frame, delay, 20);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 24, marginBottom: 26 }}>
      <div style={{ width: 250, textAlign: "right", fontSize: 34, fontWeight: 700, color: SUB }}>{label}</div>
      <div style={{ width: 900, height: 72, position: "relative" }}>
        <div
          style={{
            width: (value / max) * 900 * p,
            height: "100%",
            background: `${color}33`,
            border: `3px solid ${color}`,
            borderRadius: 12,
          }}
        />
        <div style={{ position: "absolute", left: 18, top: 0, bottom: 0, display: "flex", alignItems: "center", fontSize: 40, fontWeight: 800, color, ...TNUM }}>
          {money ? `$${value.toFixed(4)}` : value.toLocaleString()}
        </div>
      </div>
    </div>
  );
};

const SceneResult = () => {
  const frame = useCurrentFrame();
  const badge = pop(frame, 80);
  return (
    <Stage>
      <div style={{ position: "absolute", top: 110, left: 140, fontSize: 44, fontWeight: 800, opacity: ease(frame, 4, 8) }}>
        同じ8枚を、2通りで検査した実測
      </div>
      <div style={{ position: "absolute", top: 240, left: 140 }}>
        <div style={{ fontSize: 30, color: SUB, fontWeight: 700, marginBottom: 12 }}>費用</div>
        <Bar label="AIエージェント" value={0.0216} max={0.0216} color={AMBER} money delay={16} />
        <Bar label="nankuru" value={0.0095} max={0.0216} color={MINT} money delay={26} />
        <div
          style={{
            position: "absolute",
            left: 1300,
            top: 130,
            opacity: badge,
            scale: 0.6 + badge * 0.4,
          }}
        >
          <Tag color={MINT} style={{ fontSize: 64, padding: "14px 34px" }}>−56%</Tag>
        </div>
      </div>
      <div style={{ position: "absolute", top: 560, left: 140 }}>
        <div style={{ fontSize: 30, color: SUB, fontWeight: 700, marginBottom: 12 }}>出力トークン</div>
        <Bar label="AIエージェント" value={3677} max={3677} color={AMBER} delay={40} />
        <Bar label="nankuru" value={1223} max={3677} color={MINT} delay={50} />
      </div>
      <div style={{ position: "absolute", top: 830, left: 140, fontSize: 40, fontWeight: 800, opacity: ease(frame, 90, 10) }}>
        見つけた違反は<span style={{ color: MINT }}>同じ3件</span>
      </div>
      <div style={{ position: "absolute", top: 900, left: 140, fontSize: 24, color: SUB, opacity: ease(frame, 100, 10) }}>
        8枚・3ルール・1回の実測。通常モデルはGemini Flash。料金は2026年12月時点の有料枠。
      </div>
      <Sub delay={12}>AIエージェントに全部見せた場合と同じ3件を見つけて、費用は56パーセント減りました。</Sub>
    </Stage>
  );
};

// ---- Scene 7: close --------------------------------------------------------

const SceneClose = () => {
  const frame = useCurrentFrame();
  const p = pop(frame, 6);
  return (
    <Stage>
      <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 40 }}>
        <div style={{ fontSize: 150, fontWeight: 800, color: MINT, letterSpacing: 2, opacity: p, scale: 0.85 + p * 0.15 }}>
          nankuru
        </div>
        <div style={{ fontSize: 46, fontWeight: 700, color: TXT, opacity: ease(frame, 40, 12) }}>
          ルールはあなたが決める。見るのは安いAI。
        </div>
        <div style={{ fontSize: 34, color: SUB, fontWeight: 600, opacity: ease(frame, 60, 12) }}>
          /nankuru テストして
        </div>
      </div>
      <Sub delay={30}>ルールはあなたが決める。見るのは、安いAIに。nankuru。</Sub>
    </Stage>
  );
};

export const Film = () => (
  <Stage>
    <Sequence durationInFrames={210}>
      <SceneHook />
    </Sequence>
    <Sequence from={210} durationInFrames={330}>
      <SceneProse />
    </Sequence>
    <Sequence from={540} durationInFrames={360}>
      <SceneIdea />
    </Sequence>
    <Sequence from={900} durationInFrames={360}>
      <ScenePipeline />
    </Sequence>
    <Sequence from={1260} durationInFrames={495}>
      <SceneFindings />
    </Sequence>
    <Sequence from={1755} durationInFrames={210}>
      <SceneResult />
    </Sequence>
    <Sequence from={1965} durationInFrames={315}>
      <SceneClose />
    </Sequence>
    <Voice file="n1.wav" from={20} />
    <Voice file="n2.wav" from={230} />
    <Voice file="n3.wav" from={560} />
    <Voice file="n4.wav" from={920} />
    <Voice file="n5.wav" from={1280} />
    <Voice file="n6.wav" from={1770} />
    <Voice file="n7.wav" from={2040} />
  </Stage>
);
