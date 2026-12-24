/**
 * CONTRACT STUB, replaced by the illustration library lane.
 *
 * Every scene is an inline SVG React component with this signature. `title`
 * is the brief's alt text and becomes the SVG's accessible name. Scenes draw
 * at an 800 x 560 viewBox unless noted, scale to their container's width, and
 * read the brand tokens so they recolour in the dark theme.
 */
export type SceneProps = { title: string; className?: string };

function Stub({ title, className }: SceneProps) {
  return (
    <svg viewBox="0 0 800 560" role="img" aria-label={title} className={className}>
      <rect width="800" height="560" rx="24" className="fill-violet-50" />
    </svg>
  );
}

export const StepUnderstand = Stub;
export const StepAgree = Stub;
export const StepTalk = Stub;
export const StepWeigh = Stub;
export const StepRead = Stub;
export const RoleCeo = Stub;
export const RoleChro = Stub;
export const RoleManager = Stub;
export const RoleRecruiter = Stub;
/** 1200 x 520 viewBox: the wide picture under the Lab's opening section. */
export const LabScene = Stub;
export const DemoCall = Stub;
/** 1200 x 640 viewBox: the city behind the sign-in and registration forms. */
export const CityScape = Stub;
