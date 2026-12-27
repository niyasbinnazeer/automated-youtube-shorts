/**
 * DealCircuit Short: one deal, four scenes timed to the voiceover.
 *   hook (product, short phrase, price) -> up to 3 features -> price drop -> link in bio
 * Everything on screen comes from the props that pipeline/remotion_render.py writes.
 */
import { loadFont } from "@remotion/fonts";
import { Audio } from "@remotion/media";
import React from "react";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  Easing,
  Img,
  Interactive,
  interpolate,
  random,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export type Feature = { big: string; unit: string; text: string };
export type Line = { file: string; text: string; start: number; dur: number };
export type DealProps = {
  brand: string;
  model: string;
  kicker: string; // short phrase over the price, e.g. "Flagship silence, now"
  price: number;
  mrp: number | null; // null when there is no trustworthy MRP; then no strike, no % and no savings
  features: Feature[]; // 0 to 3
  lines: Line[]; // [hook, one per feature, price, call to action], files in public/
  product: string; // transparent cut-out (or product card) in public/
  music: string | null;
  musicStart: number; // seconds into the music track to start from
  label: string; // small label on the last scene
};

export const FPS = 30;

const fontFiles: [string, string, string, string][] = [
  ["Inter Tight", "fonts/InterTight-500-normal.ttf", "500", "normal"],
  ["Inter Tight", "fonts/InterTight-600-normal.ttf", "600", "normal"],
  ["Inter Tight", "fonts/InterTight-800-normal.ttf", "800", "normal"],
  ["Instrument Serif", "fonts/InstrumentSerif-400-italic.ttf", "400", "italic"],
  ["JetBrains Mono", "fonts/JetBrainsMono-500-normal.ttf", "500", "normal"],
  ["JetBrains Mono", "fonts/JetBrainsMono-700-normal.ttf", "700", "normal"],
];
fontFiles.forEach(([family, file, weight, style]) => loadFont({ family, url: staticFile(file), weight, style }));
const SANS = "'Inter Tight', sans-serif";
const SERIF = "'Instrument Serif', serif";
const MONO = "'JetBrains Mono', monospace";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.bezier(0.22, 1, 0.36, 1);
const soft = Easing.bezier(0.65, 0, 0.35, 1);

const INK = "#F4F1EA";
const MUTED = "rgba(244,241,234,0.55)";
const AMBER = "#F5B544";
const GREEN = "#4ADE80";

const inr = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
// Shrinks a line of type so long names and big prices still fit the frame
const fit = (text: string, max: number, width: number, perChar: number) =>
  Math.min(max, Math.floor(width / Math.max(1, text.length * perChar)));

type Timeline = {
  vo: (Line & { from: number; frames: number })[];
  hook: number;
  feat: number | null;
  price: number;
  cta: number;
  total: number;
  featureAt: number[];
};

const timeline = (p: DealProps): Timeline => {
  const vo = p.lines.map((l) => ({ ...l, from: Math.round(l.start * FPS), frames: Math.ceil(l.dur * FPS) }));
  const nf = Math.min(p.features.length, 3);
  const priceIdx = 1 + nf;
  const ctaIdx = priceIdx + 1;
  const last = vo[vo.length - 1];
  return {
    vo,
    hook: 0,
    feat: nf > 0 ? vo[1].from - 3 : null,
    price: vo[priceIdx].from - 4,
    cta: vo[ctaIdx].from - 4,
    total: last.from + last.frames + 20,
    featureAt: p.features.slice(0, 3).map((_, i) => vo[1 + i].from),
  };
};

export const calculateMetadata: CalculateMetadataFunction<DealProps> = ({ props }) => ({
  durationInFrames: timeline(props).total,
});

/* ---------- building blocks ---------- */

const Reveal: React.FC<{ at: number; children: React.ReactNode; style?: React.CSSProperties; name: string }> = ({
  at,
  children,
  style,
  name,
}) => {
  const f = useCurrentFrame();
  return (
    <Interactive.Div name={name} style={{ overflow: "hidden", paddingBottom: "0.08em", ...style }}>
      <div
        style={{
          translate: interpolate(f, [at, at + 14], ["0px 110%", "0px 0%"], { ...clamp, easing: ease }),
          filter: `blur(${interpolate(f, [at, at + 10], [8, 0], clamp)}px)`,
        }}
      >
        {children}
      </div>
    </Interactive.Div>
  );
};

const Label: React.FC<{ at: number; text: string; name: string }> = ({ at, text, name }) => {
  const f = useCurrentFrame();
  const size = fit(text, 38, 760, 0.9);
  return (
    <Interactive.Div
      name={name}
      style={{
        position: "absolute",
        top: 200,
        width: "100%",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        gap: 22,
        fontFamily: MONO,
        fontWeight: 500,
        fontSize: size,
        letterSpacing: "0.28em",
        color: AMBER,
        whiteSpace: "nowrap",
        opacity: interpolate(f, [at, at + 10], [0, 1], clamp),
      }}
    >
      <span style={{ width: interpolate(f, [at, at + 16], [0, 70], { ...clamp, easing: ease }), height: 2, background: AMBER }} />
      {text}
      <span style={{ width: interpolate(f, [at, at + 16], [0, 70], { ...clamp, easing: ease }), height: 2, background: AMBER }} />
    </Interactive.Div>
  );
};

const SceneOut: React.FC<{ dur: number; children: React.ReactNode; last?: boolean }> = ({ dur, children, last }) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill
      style={{
        opacity: interpolate(f, [dur - (last ? 8 : 7), dur], [1, 0], clamp),
        translate: last ? undefined : interpolate(f, [dur - 7, dur], ["0px 0px", "0px -40px"], { ...clamp, easing: soft }),
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

const Background: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: "#09090B" }}>
      <div
        style={{
          position: "absolute",
          width: 1300,
          height: 1300,
          borderRadius: 1300,
          left: -300,
          top: 0,
          background: "radial-gradient(circle, rgba(245,181,68,0.22), transparent 65%)",
          translate: `${Math.sin(f / 70) * 120}px ${Math.cos(f / 90) * 80}px`,
        }}
      />
      <div
        style={{
          position: "absolute",
          width: 1400,
          height: 1400,
          borderRadius: 1400,
          left: 200,
          top: 700,
          background: "radial-gradient(circle, rgba(99,102,241,0.20), transparent 65%)",
          translate: `${Math.cos(f / 80) * 140}px ${Math.sin(f / 60) * 90}px`,
        }}
      />
      {new Array(60).fill(0).map((_, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: random("gx" + i) * 1080,
            top: (((random("gy" + i) * 1920 - f * (0.4 + random("gv" + i))) % 1920) + 1920) % 1920,
            width: 3,
            height: 3,
            borderRadius: 3,
            background: INK,
            opacity: 0.12 + random("go" + i) * 0.15,
          }}
        />
      ))}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, transparent 50%, rgba(0,0,0,0.55) 100%)" }} />
    </AbsoluteFill>
  );
};

// One product layer for the whole video, gliding between scene positions
const Product: React.FC<{ src: string; t: Timeline; hasMrp: boolean }> = ({ src, t, hasMrp }) => {
  const f = useCurrentFrame();
  const priceX = hasMrp ? -110 : 0;
  // Keyframes for the scenes this Short has (a Short without features goes straight from the hook to the price)
  const stops: { at: number; y: number; size: number; x: number }[] = [{ at: 0, y: 610, size: 660, x: 0 }];
  if (t.feat !== null) stops.push({ at: t.feat, y: 470, size: 440, x: 0 });
  stops.push({ at: t.price, y: 520, size: 520, x: priceX });
  stops.push({ at: t.cta, y: 560, size: 560, x: 0 });
  const keys: number[] = [0];
  const ys: number[] = [stops[0].y];
  const sizes: number[] = [stops[0].size];
  const xsv: number[] = [stops[0].x];
  for (let i = 1; i < stops.length; i++) {
    const prev = stops[i - 1];
    const cur = stops[i];
    const a = Math.max(keys[keys.length - 1] + 1, cur.at - 4);
    const b = a + 12;
    keys.push(a, b);
    ys.push(prev.y, cur.y);
    sizes.push(prev.size, cur.size);
    xsv.push(prev.x, cur.x);
  }
  const y = interpolate(f, keys, ys, { ...clamp, easing: soft });
  const size = interpolate(f, keys, sizes, { ...clamp, easing: soft });
  const xs = interpolate(f, keys, xsv, { ...clamp, easing: soft });
  const url = staticFile(src);
  return (
    <Interactive.Div
      name="Product"
      style={{
        position: "absolute",
        left: 540 - size / 2 + xs,
        top: y - size / 2,
        width: size,
        height: size,
        opacity: interpolate(f, [0, 10], [0, 1], clamp),
        scale: interpolate(f, [0, 22], [0.86, 1], { ...clamp, easing: ease, output: "perceptual-scale" }),
        translate: `0px ${Math.sin(f / 16) * -16}px`,
        perspective: 1400,
      }}
    >
      <div
        style={{
          position: "absolute",
          left: "18%",
          right: "18%",
          bottom: -40,
          height: 50,
          borderRadius: "50%",
          background: "rgba(0,0,0,0.7)",
          filter: "blur(22px)",
          scale: `${1 - Math.sin(f / 16) * 0.06}`,
        }}
      />
      <div style={{ width: "100%", height: "100%", rotate: `y ${Math.sin(f / 22) * 12}deg` }}>
        <Img src={url} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
        <div
          style={{
            position: "absolute",
            inset: 0,
            overflow: "hidden",
            WebkitMaskImage: `url(${url})`,
            WebkitMaskSize: "contain",
            WebkitMaskRepeat: "no-repeat",
            WebkitMaskPosition: "center",
          }}
        >
          <div
            style={{
              position: "absolute",
              top: -300,
              width: 140,
              height: 1400,
              background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.35), transparent)",
              rotate: "18deg",
              translate: interpolate(f % 90, [0, 36], ["-400px 0px", "900px 0px"], clamp),
            }}
          />
        </div>
      </div>
    </Interactive.Div>
  );
};

// Captions that follow the voice word by word (word times are spread by word length)
const Captions: React.FC<{ t: Timeline }> = ({ t }) => {
  const f = useCurrentFrame();
  const seg = t.vo.find((v) => f >= v.from - 2 && f < v.from + v.frames + 4);
  if (!seg) return null;
  const words = seg.text.split(" ").filter(Boolean);
  const weights = words.map((w) => w.length + 2);
  const total = weights.reduce((a, b) => a + b, 0);
  let acc = 0;
  const starts = weights.map((w) => {
    const s = seg.from + (acc / total) * seg.frames;
    acc += w;
    return s;
  });
  return (
    <div
      style={{
        position: "absolute",
        top: 1395,
        left: 80,
        right: 140,
        textAlign: "center",
        fontFamily: SANS,
        fontWeight: 600,
        fontSize: 54,
        lineHeight: 1.25,
        color: INK,
        textShadow: "0 2px 18px rgba(0,0,0,0.6)",
      }}
    >
      {words.map((w, i) => {
        const on = f >= starts[i];
        const current = on && (i === words.length - 1 || f < starts[i + 1]);
        return (
          <span
            key={i}
            style={{
              display: "inline-block",
              marginRight: 14,
              color: current ? AMBER : INK,
              opacity: on ? 1 : 0.28,
              translate: `0px ${interpolate(f, [starts[i], starts[i] + 5], [8, 0], clamp)}px`,
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
};

/* ---------- scenes ---------- */

const Hook: React.FC<{ dur: number; p: DealProps; priceAt: number }> = ({ dur, p, priceAt }) => {
  const price = inr(p.price);
  return (
    <SceneOut dur={dur}>
      <Label name="Brand" at={2} text={`${p.brand} · ${p.model}`.toUpperCase()} />
      <Reveal
        name="HookLine"
        at={8}
        style={{
          position: "absolute",
          top: 945,
          width: "100%",
          textAlign: "center",
          fontFamily: SERIF,
          fontSize: fit(p.kicker, 104, 940, 0.42),
          color: INK,
          whiteSpace: "nowrap",
        }}
      >
        {p.kicker}
      </Reveal>
      <Reveal
        name="HookPrice"
        at={priceAt}
        style={{
          position: "absolute",
          top: 1050,
          width: "100%",
          textAlign: "center",
          fontFamily: SANS,
          fontWeight: 800,
          fontSize: fit(price, 210, 940, 0.56),
          letterSpacing: "-0.045em",
          color: INK,
        }}
      >
        {price}
      </Reveal>
    </SceneOut>
  );
};

const Features: React.FC<{ dur: number; p: DealProps; at: number[] }> = ({ dur, p, at }) => {
  const f = useCurrentFrame();
  return (
    <SceneOut dur={dur}>
      <Label name="WhyLabel" at={2} text="WHY IT'S WORTH IT" />
      {p.features.slice(0, 3).map((ft, i) => {
        const bigSize = ft.big.length <= 2 ? 150 : ft.big.length === 3 ? 118 : 96;
        const textSize = ft.text.length <= 18 ? 74 : 60;
        return (
          <div key={i} style={{ position: "absolute", left: 110, right: 110, top: 750 + i * 205, height: 190 }}>
            <div
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                height: 2,
                background: "rgba(244,241,234,0.18)",
                width: `${interpolate(f, [at[i], at[i] + 16], [0, 100], { ...clamp, easing: ease })}%`,
              }}
            />
            <Reveal name={`FeatureNum${i + 1}`} at={at[i] + 2} style={{ position: "absolute", top: 18 + (150 - bigSize) / 2, left: 0 }}>
              <span style={{ fontFamily: SANS, fontWeight: 800, fontSize: bigSize, letterSpacing: "-0.05em", color: INK, lineHeight: 1 }}>
                {ft.big}
              </span>
              {ft.unit ? (
                <span style={{ fontFamily: MONO, fontWeight: 700, fontSize: 38, letterSpacing: "0.16em", color: AMBER, marginLeft: 14 }}>
                  {ft.unit.toUpperCase()}
                </span>
              ) : null}
            </Reveal>
            <Reveal
              name={`FeatureText${i + 1}`}
              at={at[i] + 6}
              style={{ position: "absolute", top: textSize === 74 ? 50 : 40, left: 340, right: 0, fontFamily: SERIF, fontSize: textSize, color: INK, lineHeight: 1 }}
            >
              {ft.text}
            </Reveal>
          </div>
        );
      })}
    </SceneOut>
  );
};

const PriceDrop: React.FC<{ dur: number; p: DealProps; saveAt: number }> = ({ dur, p, saveAt }) => {
  const f = useCurrentFrame();
  const price = inr(p.price);
  const save = p.mrp ? p.mrp - p.price : 0;
  const pct = p.mrp ? Math.round((save / p.mrp) * 100) : 0;
  const saved = interpolate(f, [saveAt, saveAt + 24], [0, save], { ...clamp, easing: ease });
  return (
    <SceneOut dur={dur}>
      <Label name="TodayLabel" at={0} text="TODAY'S DEAL" />
      {p.mrp ? (
        <>
          <Interactive.Div
            name="PctBadge"
            style={{
              position: "absolute",
              left: 640,
              top: 400,
              width: 300,
              height: 300,
              borderRadius: 300,
              border: `3px solid ${AMBER}`,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              color: AMBER,
              scale: interpolate(f, [6, 20], [0.6, 1], { ...clamp, easing: ease, output: "perceptual-scale" }),
              opacity: interpolate(f, [6, 14], [0, 1], clamp),
              rotate: interpolate(f, [6, 20], ["-30deg", "0deg"], { ...clamp, easing: ease }),
            }}
          >
            <div style={{ fontFamily: SANS, fontWeight: 800, fontSize: 116, letterSpacing: "-0.05em", lineHeight: 1 }}>{pct}%</div>
            <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: 30, letterSpacing: "0.3em" }}>OFF</div>
          </Interactive.Div>
          <Interactive.Div
            name="Mrp"
            style={{
              position: "absolute",
              top: 860,
              width: "100%",
              textAlign: "center",
              fontFamily: SANS,
              fontWeight: 500,
              fontSize: 44,
              letterSpacing: "0.04em",
              color: MUTED,
              opacity: interpolate(f, [0, 8], [0, 1], clamp),
            }}
          >
            <span style={{ position: "relative" }}>
              MRP {inr(p.mrp)}
              <span
                style={{
                  position: "absolute",
                  left: -8,
                  top: "50%",
                  height: 3,
                  background: INK,
                  width: `${interpolate(f, [8, 18], [0, 106], { ...clamp, easing: ease })}%`,
                }}
              />
            </span>
          </Interactive.Div>
        </>
      ) : null}
      <Reveal
        name="DealPrice"
        at={12}
        style={{
          position: "absolute",
          top: 920,
          width: "100%",
          textAlign: "center",
          fontFamily: SANS,
          fontWeight: 800,
          fontSize: fit(price, 236, 940, 0.56),
          letterSpacing: "-0.05em",
          color: INK,
        }}
      >
        {price}
      </Reveal>
      {p.mrp ? (
        <Interactive.Div
          name="YouSave"
          style={{
            position: "absolute",
            top: 1210,
            width: "100%",
            display: "flex",
            justifyContent: "center",
            alignItems: "baseline",
            gap: 18,
            opacity: interpolate(f, [saveAt - 4, saveAt + 4], [0, 1], clamp),
            translate: interpolate(f, [saveAt - 4, saveAt + 8], ["0px 30px", "0px 0px"], { ...clamp, easing: ease }),
          }}
        >
          <span style={{ fontFamily: SERIF, fontSize: 66, color: INK }}>you save</span>
          <span style={{ fontFamily: SANS, fontWeight: 800, fontSize: 76, color: GREEN, letterSpacing: "-0.03em", fontVariantNumeric: "tabular-nums" }}>
            {inr(saved)}
          </span>
        </Interactive.Div>
      ) : null}
    </SceneOut>
  );
};

const Cta: React.FC<{ dur: number; label: string }> = ({ dur, label }) => {
  const f = useCurrentFrame();
  return (
    <SceneOut dur={dur} last>
      <Label name="CtaLabel" at={0} text={label.toUpperCase()} />
      <Reveal
        name="LinkInBio"
        at={4}
        style={{ position: "absolute", top: 930, width: "100%", textAlign: "center", fontFamily: SERIF, fontSize: 150, color: INK, lineHeight: 1 }}
      >
        Link in bio
      </Reveal>
      <Interactive.Div
        name="Site"
        style={{
          position: "absolute",
          top: 1130,
          width: "100%",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          gap: 20,
          fontFamily: MONO,
          fontWeight: 500,
          fontSize: 40,
          letterSpacing: "0.2em",
          color: MUTED,
          opacity: interpolate(f, [14, 24], [0, 1], clamp),
        }}
      >
        <Img src={staticFile("logo.png")} style={{ width: 64, height: 64 }} />
        DEALCIRCUIT.IN
      </Interactive.Div>
    </SceneOut>
  );
};

const Progress: React.FC = () => {
  const f = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        height: 6,
        background: AMBER,
        width: `${interpolate(f, [0, durationInFrames - 1], [0, 100], clamp)}%`,
      }}
    />
  );
};

export const DealShort: React.FC<DealProps> = (p) => {
  const t = timeline(p);
  const speaking = (f: number) => t.vo.some((v) => f >= v.from && f < v.from + v.frames);
  const priceLine = t.vo[1 + Math.min(p.features.length, 3)];
  // "you save" appears roughly when the voice reaches it: just under half way through the price line
  const saveAt = 4 + Math.round(priceLine.frames * 0.45);
  // the hook's price appears with the second half of the first line ("... now just 19,989")
  const hookPriceAt = Math.max(12, Math.round(t.vo[0].frames * 0.45));
  const firstAfterHook = t.feat ?? t.price;
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Background />
      <Product src={p.product} t={t} hasMrp={Boolean(p.mrp)} />
      <Sequence name="Hook" from={t.hook} durationInFrames={firstAfterHook - t.hook} layout="absolute-fill">
        <Hook dur={firstAfterHook - t.hook} p={p} priceAt={hookPriceAt} />
      </Sequence>
      {t.feat !== null ? (
        <Sequence name="Features" from={t.feat} durationInFrames={t.price - t.feat} layout="absolute-fill">
          <Features dur={t.price - t.feat} p={p} at={t.featureAt.map((x) => x - (t.feat as number))} />
        </Sequence>
      ) : null}
      <Sequence name="Price" from={t.price} durationInFrames={t.cta - t.price} layout="absolute-fill">
        <PriceDrop dur={t.cta - t.price} p={p} saveAt={saveAt} />
      </Sequence>
      <Sequence name="CTA" from={t.cta} durationInFrames={t.total - t.cta} layout="absolute-fill">
        <Cta dur={t.total - t.cta} label={p.label} />
      </Sequence>
      <Captions t={t} />
      <Progress />

      {t.vo.map((v) => (
        <Sequence key={v.file} from={v.from} durationInFrames={v.frames + 2}>
          <Audio src={staticFile(v.file)} volume={1} />
        </Sequence>
      ))}
      {p.music ? <Audio src={staticFile(p.music)} trimBefore={Math.round(p.musicStart * FPS)} volume={(f) => (speaking(f) ? 0.13 : 0.3)} /> : null}
      {[t.feat, t.price, t.cta]
        .filter((x): x is number => x !== null)
        .map((at) => (
          <Sequence key={at} from={Math.max(0, at - 6)} durationInFrames={20}>
            <Audio src={staticFile("whoosh.wav")} volume={0.35} />
          </Sequence>
        ))}
      <Sequence from={t.price + 12} durationInFrames={15}>
        <Audio src={staticFile("boom.wav")} volume={0.6} />
      </Sequence>
      {p.mrp ? (
        <Sequence from={t.price + saveAt} durationInFrames={30}>
          <Audio src={staticFile("ding.mp3")} volume={0.45} />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};
