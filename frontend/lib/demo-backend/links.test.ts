// @vitest-environment jsdom
// @vitest-environment-options {"url": "http://demo.localhost/"}
// An image whose address is an API route never asks the network for it.
import { expect, it, vi } from "vitest";
import { installDemoLinks } from "./links";

it("answers an API image from the demo, and gives a missing one its error", async () => {
  const fetched = vi.fn(async (url: string) => (url.includes("photo") ? new Response("face") : new Response(null, { status: 404 })));
  vi.stubGlobal("fetch", fetched);
  URL.createObjectURL = () => "blob:demo";
  URL.revokeObjectURL = () => undefined;
  installDemoLinks();

  const photo = document.createElement("img");
  photo.setAttribute("src", "/api/v1/portal/me/photo");
  expect(photo.getAttribute("src")).toBeNull();
  await vi.waitFor(() => expect(photo.getAttribute("src")).toBe("blob:demo"));

  const logo = document.createElement("img");
  const failed = vi.fn();
  logo.addEventListener("error", failed);
  logo.src = "/api/v1/companies/logos/none";
  await vi.waitFor(() => expect(failed).toHaveBeenCalled());
  expect(logo.getAttribute("src")).toBeNull();

  const plain = document.createElement("img");
  plain.src = "/demo/picture.png";
  expect(plain.getAttribute("src")).toBe("/demo/picture.png");
  expect(fetched).toHaveBeenCalledTimes(2);
});
