import { describe, expect, it } from "vitest";
import { findAgent, getWorkingAgent, sortAgentsByDesk } from "./normalizeState";
import type { Agent, SquadState } from "@/types/state";

const agents: Agent[] = [
  { id: "c", name: "C", icon: "C", status: "idle", desk: { col: 2, row: 2 } },
  { id: "a", name: "A", icon: "A", status: "working", desk: { col: 2, row: 1 } },
  { id: "b", name: "B", icon: "B", status: "idle", desk: { col: 1, row: 1 } },
];

const state: SquadState = {
  squad: "fixture",
  status: "running",
  step: { current: 1, total: 2, label: "Working" },
  agents,
  handoff: null,
  startedAt: null,
  updatedAt: "2026-08-12T00:00:00-03:00",
};

describe("state normalization", () => {
  it("sorts by desk position without mutating the source", () => {
    expect(sortAgentsByDesk(agents).map((agent) => agent.id)).toEqual(["b", "a", "c"]);
    expect(agents.map((agent) => agent.id)).toEqual(["c", "a", "b"]);
  });

  it("finds agents by id and working status", () => {
    expect(findAgent(state, "b")?.name).toBe("B");
    expect(findAgent(state, "missing")).toBeUndefined();
    expect(getWorkingAgent(state)?.id).toBe("a");
  });
});
