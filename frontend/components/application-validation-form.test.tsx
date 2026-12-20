// @vitest-environment jsdom
//
// The per-job questions on the application (owner 2026-12-21).

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApplicationValidationForm,
  missingValidationFields,
  type ValidationFieldSpec,
} from "./application-validation-form";

afterEach(cleanup);

const FIELDS: ValidationFieldSpec[] = [
  { key: "role_interest", label: "Why does this role interest you?", type: "textarea" },
];

describe("application questions", () => {
  it("asks only the per-job question, with no scored-or-shared helper line", () => {
    render(<ApplicationValidationForm fields={FIELDS} values={{}} onChange={() => {}} />);
    expect(screen.getByLabelText(/why does this role interest you/i)).toBeTruthy();
    expect(screen.queryByText(/nothing here is scored/i)).toBeNull();
    expect(screen.queryByText(/document readiness/i)).toBeNull();
    expect(screen.queryByText(/current ctc/i)).toBeNull();
  });

  it("reports each change", () => {
    const onChange = vi.fn();
    render(<ApplicationValidationForm fields={FIELDS} values={{}} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText(/why does this role/i), {
      target: { value: "Because" },
    });
    expect(onChange).toHaveBeenCalledWith({ role_interest: "Because" });
  });

  it("flags a missing or one-word answer before submitting", () => {
    expect(missingValidationFields(FIELDS, {})).toEqual(["Why does this role interest you?"]);
    expect(missingValidationFields(FIELDS, { role_interest: "money" })).toHaveLength(1);
    expect(
      missingValidationFields(FIELDS, {
        role_interest: "The platform work matches what I have built for four years.",
      })
    ).toEqual([]);
  });
});
