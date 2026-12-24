import { f, Scene, Shadow, st, url, useScenePrefix, type SceneProps } from "../palette";
import { Bust, PEOPLE, PROFILES, Profile } from "../people";
import { Bubble, Bulb, CallWindow, City, Clock, GlassWall, Laptop, Magnifier, Monitor, ReportScreen, Sheet, Table } from "../props";

/** Leaders bring real challenges, the Lab studies them, a product takes shape. 1200 x 520. */
export function LabScene({ title, className }: SceneProps) {
  const u = useScenePrefix();
  const flow = (d: string) => <path d={d} style={st("vioHi", 3)} strokeDasharray="2 9" />;
  return (
    <Scene u={u} title={title} className={className} w={1200} h={520}>
      <circle cx={270} cy={330} r={300} style={f("midHi", 0.45)} />
      {/* The leaders and what they bring. */}
      <Bubble u={u} x={40} y={60} w={110} h={86}>
        <path d="M44,34C44,20 66,20 66,34C66,44 55,45 55,56" style={st("vio", 5)} />
        <circle cx={55} cy={68} r={3.6} style={f("vio")} />
      </Bubble>
      <Bubble u={u} x={180} y={40} w={130} h={92}>
        {[0, 1, 2, 3].map((i) => (
          <rect key={i} x={24 + i * 22} y={66 - i * 12} width={14} height={14 + i * 12} rx={3} style={f(i === 3 ? "vio" : i === 2 ? "vioHi" : "mid")} />
        ))}
      </Bubble>
      <Bubble u={u} x={340} y={60} w={140} h={80} tail="right" tone="vio">
        <rect x={22} y={26} width={96} height={9} rx={4.5} style={f("paper", 0.95)} />
        <rect x={22} y={44} width={60} height={9} rx={4.5} style={f("paper", 0.55)} />
      </Bubble>
      <Bust u={u} look={PEOPLE.bandhgala} x={88} y={450} s={0.98} />
      <Bust u={u} look={PEOPLE.managerSaree} x={212} y={450} s={0.92} tone="vio" />
      <Bust u={u} look={PEOPLE.sikhLeader} x={340} y={450} s={0.98} />
      <Bust u={u} look={PEOPLE.director} x={462} y={450} s={0.92} tone="vio" />
      <Table u={u} x={10} y={440} w={530} depth={40} inset={30} />
      {flow("M555,300C590,280 610,280 640,292")}
      {/* The Lab studies them. */}
      <rect x={640} y={90} width={250} height={190} rx={10} style={f("paper")} filter={`url(#${u}lift)`} />
      <rect x={640} y={90} width={250} height={190} rx={10} style={st("rule", 2)} />
      {[
        [660, 112, "midHi"],
        [730, 106, "mid"],
        [800, 116, "midHi"],
        [672, 190, "mid"],
        [752, 196, "midHi"],
      ].map(([x, y, t], i) => (
        <g key={i} transform={`rotate(${i % 2 ? 3 : -3} ${x} ${y})`}>
          <rect x={x as number} y={y as number} width={60} height={56} rx={3} style={f(t as "mid")} />
          <rect x={(x as number) + 10} y={(y as number) + 16} width={38} height={5} rx={2.5} style={f("ink", 0.3)} />
          <rect x={(x as number) + 10} y={(y as number) + 28} width={26} height={5} rx={2.5} style={f("ink", 0.2)} />
        </g>
      ))}
      <path d="M690,168C720,150 750,186 784,170" style={st("vio", 2)} />
      <Magnifier u={u} x={846} y={232} s={0.46} rot={-20} />
      <Profile u={u} look={PROFILES.sareeLeader} pose="point" x={724} y={460} s={1.05} tone="vio" />
      <Shadow u={u} cx={760} cy={516} rx={90} />
      {flow("M900,300C930,280 950,280 975,290")}
      {/* And a product takes shape. */}
      <Bulb u={u} x={1060} y={70} s={0.8} />
      <Monitor u={u} x={960} y={150} w={210} h={150}>
        <ReportScreen u={u} w={210} h={150} who={PEOPLE.candidateWoman} />
      </Monitor>
      <Shadow u={u} cx={1065} cy={384} rx={110} />
    </Scene>
  );
}

/** A leader at a desk, joining a half-hour video demo. */
export function DemoCall({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className}>
      <GlassWall u={u} x={520} y={46} w={230} h={170} panes={2} blinds={0.2}>
        <City u={u} y={170} w={230} h={130} seed={9} layers={["far", "mid"]} />
      </GlassWall>
      <Clock u={u} x={110} y={100} r={38} />
      <Laptop u={u} x={470} y={470} s={1.45}>
        <CallWindow
          u={u}
          x={0}
          y={0}
          w={236}
          h={148}
          who={PEOPLE.consultant}
          self={PEOPLE.founder}
          side={(pw, ph) => (
            <g>
              <rect width={pw} height={ph} rx={6} style={f("bg")} />
              {[0, 1, 2, 3].map((i) => (
                <g key={i}>
                  <rect x={8} y={14 + i * 18} width={pw * 0.38} height={4} rx={2} style={f("ink", 0.2)} />
                  <rect x={pw * 0.58} y={11 + i * 18} width={pw * 0.32} height={10} rx={5} style={f(i % 2 ? "mid" : "vio")} />
                </g>
              ))}
              <rect x={8} y={ph - 22} width={pw * 0.7} height={4} rx={2} style={f("ink", 0.14)} />
            </g>
          )}
        />
      </Laptop>
      <rect x={0} y={480} width={800} height={80} style={f("paper", 0.9)} />
      <path d="M0,480H800" style={st("rule", 2)} />
      <Sheet u={u} x={640} y={470} w={110} h={70} rot={-8} lines={2} />
      <Bust u={u} look={PEOPLE.founder} x={160} y={600} s={1.45} back />
    </Scene>
  );
}

/**
 * The city behind the sign-in and registration forms, in violet tints:
 * quiet and low to the left, rising to the right, open sky above. 1200 x 640.
 */
export function CityScape({ title, className }: SceneProps) {
  const u = useScenePrefix();
  return (
    <Scene u={u} title={title} className={className} w={1200} h={640} ground={false}>
      <ellipse cx={900} cy={330} rx={420} ry={240} style={url(u, "light")} opacity={0.7} />
      <City u={u} y={600} w={1200} h={300} seed={42} rise={0.9} layers={["far", "mid", "near"]} calm={[0, 380]} />
      <rect x={0} y={598} width={1200} height={42} style={f("midHi")} />
      <path d="M0,598H1200" style={st("mid", 2)} />
      <path d="M0,620H1200" style={st("paper", 2, 0.6)} strokeDasharray="26 22" />
    </Scene>
  );
}
