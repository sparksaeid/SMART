import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import i18n from "../../lib/i18n";
import { RiskProfileForm } from "./RiskProfileForm";
import { CAPS, STANDARD, type RiskProfile } from "./types";

function Harness({ onSave }: { onSave?: () => void }) {
  const [profile, setProfile] = useState<RiskProfile>({ ...STANDARD });
  return <RiskProfileForm profile={profile} caps={CAPS} onChange={setProfile} onSave={onSave} />;
}

describe("RiskProfileForm", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("renders every flat field and the preset controls", () => {
    render(<Harness />);

    expect(screen.getByText("Your limits")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Preset" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Sizing mode" })).toBeInTheDocument();
    expect(screen.getAllByRole("spinbutton")).toHaveLength(17);
    expect(screen.getByLabelText("Max risk per trade (%)")).toHaveValue(1);
    expect(screen.getByLabelText("Allowed symbols")).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Require a stop loss" })).toBeInTheDocument();
  });

  it("switches presets and explains platform caps", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "Aggressive" }));
    expect(screen.getByLabelText("Max risk per trade (%)")).toHaveValue(2);

    const risk = screen.getByLabelText("Max risk per trade (%)");
    fireEvent.change(risk, { target: { value: "7" } });
    expect(await screen.findByText("Platform caps applied")).toBeInTheDocument();
    expect(screen.getByText(/7 → 2/)).toBeInTheDocument();
  });

  it("calls save and renders in Persian", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn();
    render(<Harness onSave={onSave} />);
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    expect(onSave).toHaveBeenCalled();

    await i18n.changeLanguage("fa");
    render(<Harness />);
    expect(screen.getAllByText("محدودیت‌های شما").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("حداکثر ریسک هر معامله (٪)").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("الزام حد ضرر").length).toBeGreaterThanOrEqual(1);
  });
});
