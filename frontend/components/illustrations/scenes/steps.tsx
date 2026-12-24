import { f, Scene, Shadow, st, url, useScenePrefix, type SceneProps } from "../palette";
import { HoldHand, PROFILES, Profile, StandingBack } from "../people";
import {
  Bubble,
  CheckCard,
  City,
  Desk,
  Floor,
  GlassWall,
  GrowthLine,
  LaptopAngled,
  Lock,
  Magnifier,
  Plant,
  QuestionCard,
  ReportSheet,
  Scales,
  Sheet,
  Wave,
} from "../props";

/** Step 1: a leader at the glass, the city below, the line of the business rising on it. */
export function StepUnderstand({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <GlassWall u={u} x={40} y={34} w={720} h={430} panes={3} blinds={0.12}>
        <City u={u} y={430} w={720} h={360} seed={11} rise={0.45} layers={["far", "mid", "near"]} />
        <GrowthLine u={u} x={110} y={92} w={500} h={190} />
      </GlassWall>
      <Floor u={u} y={470} w={800} h={90} />
      {/* Window light pooled on the floor. */}
      <path d="M140,470H330L300,560H40Z M370,470H560L600,560H380Z" style={f("glow", 0.45)} />
      <Shadow u={u} cx={300} cy={540} rx={90} />
      <StandingBack u={u} x={300} y={316} s={0.55} grey hair="receding" />
      <Plant u={u} x={705} y={548} s={1.1} />
    </Scene>
  );
}

/** Step 2: two leaders shake on the role, the agreed brief locked behind them. */
export function StepAgree({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <circle cx={400} cy={230} r={250} style={f("midHi", 0.45)} />
      <Sheet u={u} x={315} y={40} w={170} h={230} lines={0}>
        {[0, 1, 2, 3].map((i) => (
          <g key={i}>
            <rect x={22} y={62 + i * 36} width={84} height={8} rx={4} style={f("ink", 0.2)} />
            <path d={`M122,${66 + i * 36}l6,6l12,-13`} style={st("vioHi", 3)} />
          </g>
        ))}
      </Sheet>
      <Lock u={u} x={400} y={292} s={0.82} />
      <Profile u={u} look={PROFILES.leaderWoman} pose="shake" x={235} y={472} s={1.4} tone="vio" />
      <Profile u={u} look={PROFILES.manager} pose="shake" x={565} y={472} s={1.4} flip />
    </Scene>
  );
}

/** Step 3: a candidate talks with the interviewer on her laptop, at ease. */
export function StepTalk({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <GlassWall u={u} x={60} y={50} w={200} h={230} panes={2} blinds={0.24}>
        <City u={u} y={230} w={200} h={170} seed={17} layers={["far", "mid"]} />
      </GlassWall>
      <Profile u={u} look={PROFILES.candidateWoman} pose="gesture" x={235} y={436} s={1.55} tone="vio" />
      <Desk u={u} x={-20} y={430} w={840} />
      <LaptopAngled u={u} x={520} y={430} s={0.95}>
        <rect width={162} height={158} rx={4} style={f("paper")} />
        <circle cx={81} cy={58} r={30} style={f("midHi")} />
        <Wave x={44} y={58} n={7} gap={11} tone="vio" />
        <rect x={30} y={112} width={102} height={8} rx={4} style={f("ink", 0.2)} />
        <rect x={50} y={128} width={62} height={8} rx={4} style={f("ink", 0.12)} />
      </LaptopAngled>
      <Bubble u={u} x={440} y={60} w={270} h={104} tail="left">
        <Wave x={58} y={52} n={13} gap={12} />
      </Bubble>
      <Bubble u={u} x={350} y={196} w={210} h={74} tail="left" tone="vio">
        <rect x={26} y={24} width={150} height={9} rx={4.5} style={f("paper", 0.95)} />
        <rect x={26} y={42} width={96} height={9} rx={4.5} style={f("paper", 0.55)} />
      </Bubble>
    </Scene>
  );
}

/** Step 4: evidence on one pan, open questions on the other. */
export function StepWeigh({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <rect x={0} y={448} width={800} height={112} style={f("paper", 0.85)} />
      <path d="M0,448H800" style={st("rule", 2)} />
      <Sheet u={u} x={52} y={432} w={140} h={90} rot={-6} lines={3} />
      <Magnifier u={u} x={652} y={482} s={0.62} rot={-30} />
      <Scales
        u={u}
        x={400}
        y={88}
        s={1.05}
        tilt={-7}
        left={
          <>
            <CheckCard u={u} x={0} y={0} w={110} h={58} />
            <CheckCard u={u} x={-6} y={-60} w={104} h={56} rot={-4} />
          </>
        }
        right={<QuestionCard u={u} x={0} y={0} w={100} h={74} rot={3} />}
      />
    </Scene>
  );
}

/** Step 5: a leader at a desk, one clear report in hand. */
export function StepRead({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <GlassWall u={u} x={470} y={40} w={290} h={300} panes={2} blinds={0.2}>
        <City u={u} y={300} w={290} h={240} seed={5} layers={["far", "mid"]} />
      </GlassWall>
      <Plant u={u} x={720} y={448} s={0.9} />
      <Profile u={u} look={PROFILES.leader} pose="hold" x={200} y={470} s={1.55} />
      <ReportSheet u={u} x={272} y={168} w={190} h={250} rot={7} />
      <HoldHand u={u} x={200} y={470} s={1.55} />
      <Desk u={u} x={-20} y={440} w={840} />
      <rect x={560} y={414} width={34} height={28} rx={5} style={url(u, "vioB")} />
      <path d="M594,422C606,422 606,436 594,436" style={st("vio", 4)} />
    </Scene>
  );
}

