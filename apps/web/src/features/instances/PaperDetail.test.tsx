import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import i18n from "../../lib/i18n";
import { PaperDetail } from "./PaperDetail";
import type {
  InstanceDetail,
  InstanceEventList,
  InstanceUpdate,
  LiveEligibility,
  PaperClient,
} from "./types";

const DETAIL: InstanceDetail = {
  id: "instance-1",
  name: "Smart EURUSD",
  strategy_key: "smart",
  version: "1.0.0",
  symbols: ["EURUSD"],
  timeframe: "M15",
  status: "active",
  mode: "paper",
  paper_status: "running",
  virtual_balance: "10000.00000000",
  paper_started_at: "2026-12-07T09:00:00Z",
  created_at: "2026-12-07T08:00:00Z",
};

const EVENTS: InstanceEventList = {
  items: [
    {
      id: "event-1",
      type: "started",
      message: "Paper run started",
      payload: {},
      created_at: "2026-12-07T09:00:00Z",
    },
  ],
};

const UPDATE: InstanceUpdate = {
  type: "instance",
  id: "instance-1",
  mode: "paper",
  status: "active",
  paper_status: "running",
  virtual_balance: "10000.00000000",
  balance: "10010.00000000",
  equity: "10012.00000000",
  positions: [
    {
      symbol: "EURUSD",
      side: "buy",
      volume: "0.10",
      open_price: "1.10000",
      open_time: "2026-12-07T09:15:00Z",
    },
  ],
  decisions: [
    {
      id: "event-2",
      type: "position_opened",
      message: "Position opened EURUSD",
      created_at: "2026-12-07T09:15:00Z",
    },
  ],
  as_of: "2026-12-07T09:20:00Z",
};

class FakeSocket {
  static OPEN = 1;
  static CLOSED = 3;
  static instances: FakeSocket[] = [];

  readyState = 0;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(readonly url: string) {
    FakeSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = FakeSocket.CLOSED;
    this.onclose?.();
  }

  open() {
    this.readyState = FakeSocket.OPEN;
    this.onopen?.();
  }
}

const ELIGIBILITY: LiveEligibility = {
  eligible: false,
  paper_days: 2.5,
  remaining_days: 4.5,
  missing_items: ["paper_days", "checklist"],
  checklist_version: "1",
  checklist_accepted: false,
  risk_disclosure_accepted: true,
  checklist: [
    {
      key: "loss",
      en: "Trading can lose the account.",
      fa: "معامله می‌تواند حساب را از بین ببرد.",
    },
    { key: "small", en: "Start small.", fa: "کوچک شروع کنید." },
  ],
};

function makeClient(overrides: Partial<PaperClient> = {}): PaperClient {
  return {
    get: vi.fn(async () => DETAIL),
    events: vi.fn(async () => EVENTS),
    control: vi.fn(async () => ({
      id: DETAIL.id,
      name: DETAIL.name,
      status: "active",
      mode: "paper",
      paper_status: "stopped" as const,
      virtual_balance: DETAIL.virtual_balance,
      paper_started_at: DETAIL.paper_started_at,
    })),
    eligibility: vi.fn(async () => ELIGIBILITY),
    acceptChecklist: vi.fn(async () => ({
      ...ELIGIBILITY,
      checklist_accepted: true,
      missing_items: ["paper_days"],
    })),
    emergencyStop: vi.fn(async () => ({
      id: DETAIL.id,
      name: DETAIL.name,
      status: "active",
      mode: "paper",
      paper_status: "paused" as const,
      virtual_balance: DETAIL.virtual_balance,
      paper_started_at: DETAIL.paper_started_at,
      flatten_requested: true,
    })),
    ...overrides,
  };
}

function renderScreen(client: PaperClient) {
  return render(
    <MemoryRouter>
      <PaperDetail client={client} token="token" instanceId="instance-1" />
    </MemoryRouter>,
  );
}

describe("PaperDetail", () => {
  beforeEach(async () => {
    FakeSocket.instances = [];
    vi.stubGlobal("WebSocket", FakeSocket);
    await i18n.changeLanguage("en");
  });

  it("shows the PAPER badge, streamed equity, positions and decisions", async () => {
    renderScreen(makeClient());
    await screen.findByText("Smart EURUSD");
    expect(screen.getByText("PAPER")).toBeInTheDocument();
    expect(screen.getByText("Running")).toBeInTheDocument();
    expect(screen.getByText("Paper run started")).toBeInTheDocument();

    const socket = FakeSocket.instances[0];
    socket.open();
    socket.onmessage?.({ data: JSON.stringify(UPDATE) } as MessageEvent);

    expect(await screen.findByText("10,012 USD")).toBeInTheDocument();
    expect(screen.getAllByText("EURUSD").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("0.10 @ 1.10000")).toBeInTheDocument();
    expect(screen.getByText("Position opened EURUSD")).toBeInTheDocument();
  });

  it("confirms stop and calls the control endpoint", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);
    await screen.findByText("Smart EURUSD");

    await user.click(screen.getByRole("button", { name: "Stop" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Stop the paper run?")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Stop paper run" }));

    await waitFor(() => expect(client.control).toHaveBeenCalledWith("token", "instance-1", "stop"));
    expect(await screen.findByText("Stopped")).toBeInTheDocument();
  });

  it("renders the paper state in Persian with the badge intact", async () => {
    await i18n.changeLanguage("fa");
    renderScreen(makeClient());
    await screen.findByText("Smart EURUSD");

    expect(screen.getByText("PAPER")).toBeInTheDocument();
    expect(screen.getByText("در حال اجرا")).toBeInTheDocument();
    expect(screen.getByText("حساب آزمایشی")).toBeInTheDocument();
  });

  it("accepts the live checklist and shows the remaining gate", async () => {
    const user = userEvent.setup();
    const client = makeClient();
    renderScreen(client);
    await screen.findByText("Smart EURUSD");

    expect(screen.getByText("Live eligibility")).toBeInTheDocument();
    expect(screen.getByText("4.5 days remaining")).toBeInTheDocument();
    expect(screen.getByText("Accept the live checklist.")).toBeInTheDocument();

    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Accept checklist" }));

    await waitFor(() =>
      expect(client.acceptChecklist).toHaveBeenCalledWith("token", "instance-1", "1"),
    );
    expect(await screen.findByText("Checklist accepted")).toBeInTheDocument();
  });

  it("shows a retryable error", async () => {
    const client = makeClient({
      get: vi.fn(async () => {
        throw new Error("network");
      }),
    });
    renderScreen(client);

    expect(await screen.findByText("Could not load the paper run")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
