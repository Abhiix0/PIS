import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import Privacy from "./Privacy";

it("does not present privacy actions before their API exists", () => {
  render(<Privacy />);

  expect(screen.getByRole("heading", { name: "Privacy requests are not available yet" })).toBeInTheDocument();
  expect(screen.getByText(/No request has been sent/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /download my data|delete my account/i })).toBeNull();
});
