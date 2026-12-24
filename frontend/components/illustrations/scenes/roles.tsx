import { useId } from "react";

import { f, Scene, st, url, useScenePrefix, type SceneProps, type Tone } from "../palette";
import { Bust, HoldHand, PEOPLE, PROFILES, Profile, type Look } from "../people";
import { CheckCard, City, Desk, GlassWall, GrowthLine, Pile, QuestionCard, ReportSheet } from "../props";

/** The chief executive before the city, the line of the business rising on the glass. */
export function RoleCeo({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <GlassWall u={u} x={30} y={30} w={740} h={500} panes={4} blinds={0.1}>
        <City u={u} y={500} w={740} h={420} seed={23} rise={0.5} layers={["far", "mid", "near"]} />
        <GrowthLine u={u} x={400} y={80} w={290} h={170} />
      </GlassWall>
      <Bust u={u} look={PEOPLE.ceo} x={250} y={566} s={1.75} />
    </Scene>
  );
}

const CHIPS: Tone[] = ["vio", "mid", "midHi", "rule"];

/** One person's card: a portrait, a name, the same four parameters with a word chip each. */
function PersonCard({ u, x, y, who, grades, tone }: { u: string; x: number; y: number; who: Look; grades: number[]; tone: "ink" | "vio" }) {
  const clip = u + "pc" + useId().replace(/[^a-zA-Z0-9]/g, "");
  return (
    <g transform={`translate(${x} ${y})`} filter={`url(#${u}lift)`}>
      <rect width={160} height={200} rx={16} style={f("paper")} />
      <clipPath id={clip}>
        <circle cx={40} cy={42} r={24} />
      </clipPath>
      <circle cx={40} cy={42} r={24} style={f("midHi")} />
      <g clipPath={`url(#${clip})`}>
        <Bust u={u} look={who} x={40} y={74} s={0.27} tone={tone} rim={false} />
      </g>
      <rect x={74} y={32} width={66} height={8} rx={4} style={f("ink", 0.7)} />
      <rect x={74} y={46} width={44} height={6} rx={3} style={f("ink", 0.22)} />
      {grades.map((g, i) => (
        <g key={i}>
          <rect x={18} y={88 + i * 26} width={58} height={6} rx={3} style={f("ink", 0.2)} />
          <rect x={96} y={83 + i * 26} width={46} height={15} rx={7.5} style={f(CHIPS[g])} />
        </g>
      ))}
    </g>
  );
}

/** The HR leader, and every person read on the same four parameters. */
export function RoleChro({ title, className }: SceneProps) {
  const u = useScenePrefix();
  const cards: [Look, number[], "ink" | "vio"][] = [
    [PEOPLE.candidate, [0, 1, 0, 2], "ink"],
    [PEOPLE.candidateWoman, [1, 0, 1, 1], "vio"],
    [PEOPLE.managerKurta, [2, 1, 0, 1], "vio"],
    [PEOPLE.designer, [0, 0, 1, 2], "ink"],
  ];
  return (
    <Scene u={u} title={title} className={className}>
      <circle cx={210} cy={360} r={230} style={f("midHi", 0.5)} />
      {cards.map(([who, g, t], i) => (
        <PersonCard key={i} u={u} x={410 + (i % 2) * 186} y={56 + Math.floor(i / 2) * 226} who={who} grades={g} tone={t} />
      ))}
      <Bust u={u} look={PEOPLE.chro} x={205} y={566} s={1.6} tone="vio" />
    </Scene>
  );
}

/** Across a table, the manager holds the evidence and the open questions. */
export function RoleManager({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <rect x={0} y={0} width={800} height={330} style={f("bg2", 0.45)} />
      <path d="M0,330H800" style={st("rule", 2)} />
      <GlassWall u={u} x={300} y={40} w={200} h={130} panes={2} blinds={0.22}>
        <City u={u} y={130} w={200} h={100} seed={3} layers={["far", "mid"]} />
      </GlassWall>
      <Profile u={u} look={PROFILES.managerWoman} pose="hold" x={165} y={452} s={1.45} tone="vio" />
      <Profile u={u} look={PROFILES.kurta} pose="gesture" x={640} y={452} s={1.45} flip />
      <ReportSheet u={u} x={236} y={226} w={130} h={170} rot={8} />
      <HoldHand u={u} x={165} y={452} s={1.45} tone="vio" />
      <CheckCard u={u} x={410} y={270} w={104} h={60} rot={-4} />
      <QuestionCard u={u} x={438} y={196} w={84} h={64} rot={5} />
      <Desk u={u} x={30} y={440} w={740} />
      <rect x={520} y={414} width={30} height={26} rx={5} style={url(u, "vioB")} />
      <path d="M550,421C561,421 561,434 550,434" style={st("vio", 4)} />
      <path d="M300,432L380,424" style={st("dev", 4)} />
    </Scene>
  );
}

/** The pile set aside, one clear analysis carried to the leaders. */
export function RoleRecruiter({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <circle cx={600} cy={300} r={220} style={f("midHi", 0.5)} />
      <Pile u={u} x={70} y={336} s={0.9} />
      <Profile u={u} look={PROFILES.recruiter} pose="hold" x={320} y={470} s={1.5} tone="vio" />
      <ReportSheet u={u} x={398} y={182} w={170} h={224} rot={6} />
      <HoldHand u={u} x={320} y={470} s={1.5} tone="vio" />
      <path d="M584,270C624,268 650,290 664,330" style={st("vioHi", 3)} strokeDasharray="2 8" />
      <path d="M654,322L665,334L672,318" style={st("vioHi", 3)} />
      <Bust u={u} look={PEOPLE.ceo} x={712} y={562} s={0.92} />
      <Bust u={u} look={PEOPLE.director} x={604} y={562} s={0.84} tone="vio" />
    </Scene>
  );
}
