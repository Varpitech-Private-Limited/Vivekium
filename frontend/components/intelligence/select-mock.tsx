// Test only. Radix Select has no jsdom story; a native select with the
// trigger's own label keeps the same onValueChange contract.
import * as React from "react";

type Trigger = React.ReactElement<{ "aria-label"?: string; id?: string }>;

export const selectMock = {
  Select: ({ value, onValueChange, children }: { value: string; onValueChange: (value: string) => void; children: React.ReactNode }) => {
    const [trigger, content] = React.Children.toArray(children) as [Trigger, React.ReactNode];
    return (
      <select id={trigger.props.id} aria-label={trigger.props["aria-label"]} value={value} onChange={(event) => onValueChange(event.target.value)}>
        <option value="">Choose</option>
        {content}
      </select>
    );
  },
  SelectTrigger: () => null,
  SelectValue: () => null,
  SelectContent: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SelectItem: ({ value, children }: { value: string; children: React.ReactNode }) => <option value={value}>{children}</option>,
};
