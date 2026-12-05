import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Skeleton } from "./Skeleton";
import { StateView } from "./StateView";

function mediaQuery(matches: boolean): MediaQueryList {
  return {
    matches,
    media: "(prefers-reduced-motion: reduce)",
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  } as unknown as MediaQueryList;
}

beforeEach(() => {
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => mediaQuery(false)),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("state components", () => {
  it("renders loading skeletons with a busy status", () => {
    render(<StateView state="loading" title="Loading data" />);

    expect(screen.getByRole("status", { name: "Loading data" })).toHaveAttribute(
      "aria-busy",
      "true",
    );
  });

  it("renders the empty state and runs its action", async () => {
    const onAction = vi.fn();
    render(
      <StateView
        state="empty"
        title="Nothing here"
        description="No rows to show."
        actionLabel="Refresh"
        onAction={onAction}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
    expect(onAction).toHaveBeenCalledOnce();
  });

  it("renders an error as an alert and retries", async () => {
    const onAction = vi.fn();
    render(
      <StateView
        state="error"
        title="Something went wrong"
        actionLabel="Try again"
        onAction={onAction}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onAction).toHaveBeenCalledOnce();
  });

  it("renders the offline state", () => {
    render(<StateView state="offline" title="You are offline" />);
    expect(screen.getByText("You are offline")).toBeInTheDocument();
  });

  it("adds the pulse animation when motion is allowed", () => {
    render(<Skeleton data-testid="skeleton" />);
    expect(screen.getByTestId("skeleton")).toHaveClass("animate-pulse");
  });

  it("removes the pulse animation when reduced motion is requested", () => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => mediaQuery(true)),
    );
    render(<Skeleton data-testid="skeleton" />);

    const skeleton = screen.getByTestId("skeleton");
    expect(skeleton).not.toHaveClass("animate-pulse");
    expect(skeleton).toHaveAttribute("data-reduced-motion", "true");
  });
});
