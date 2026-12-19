import { describe, expect, it } from "vitest";

import { ApiError } from "./api";
import { apiErrorMessage } from "./validation-errors";

describe("apiErrorMessage", () => {
  it("renders FastAPI 422 field paths and reasons", () => {
    const error = new ApiError(422, {
      detail: [
        {
          loc: ["body", "jd", "reportees"],
          msg: "Input should be a valid integer",
        },
      ],
    });
    expect(apiErrorMessage(error)).toBe(
      "jd.reportees: Input should be a valid integer",
    );
  });
});

it.each(["Missing capability: view_staff", "Not permitted: publish_job"])("never shows a reader the name in %s", (detail) => {
  const error = new ApiError(403, { detail });
  expect(apiErrorMessage(error)).toBe(
    "This is not part of your access. Ask an administrator to grant it."
  );
});

it("drops the validator's prefix and names no field for a whole-form rule", () => {
  const detail = [
    { loc: ["body"], msg: "Value error, The minimum is above the maximum." },
    { loc: ["body", "title"], msg: "Value error, Too short." },
  ];
  expect(apiErrorMessage({ status: 422, detail: { detail } })).toBe(
    "The minimum is above the maximum. · title: Too short."
  );
});
