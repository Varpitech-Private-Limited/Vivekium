/**
 * The site's illustrations. Every scene is an inline SVG React component
 * with this signature. `title` is the brief's alt text and becomes the SVG's
 * accessible name. Scenes draw at an 800 x 560 viewBox unless noted, scale
 * to their container's width, and read the illustration palette
 * (`palette.tsx`), so they recolour in the dark theme.
 *
 * Scenes are composed from the silhouette library (`people/`) and the props
 * (`props/`); reuse those for any new drawing.
 */
export type { SceneProps } from "./palette";

export { StepUnderstand, StepAgree, StepTalk, StepWeigh, StepRead } from "./scenes/steps";
export { RoleCeo, RoleChro, RoleManager, RoleRecruiter } from "./scenes/roles";
/** `LabScene` is 1200 x 520: the wide picture under the Lab's opening section. */
/** `CityScape` is 1200 x 640: the city behind the sign-in and registration forms. */
export { LabScene, DemoCall, CityScape } from "./scenes/wide";
