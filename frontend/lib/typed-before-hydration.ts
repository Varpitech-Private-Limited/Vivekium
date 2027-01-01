import * as React from "react";

/**
 * Keeps what a person typed, or the browser filled in, before React took over
 * a form the server rendered. The fields are controlled, so the first render
 * after that would write the empty state back over them. `fields` maps an
 * input's id to its setter.
 */
export function useTypedBeforeHydration(fields: Record<string, (value: string) => void>): void {
  const atMount = React.useRef(fields);
  React.useEffect(() => {
    for (const [id, set] of Object.entries(atMount.current)) {
      const input = document.getElementById(id);
      if (input instanceof HTMLInputElement && input.value) set(input.value);
    }
  }, []);
}
