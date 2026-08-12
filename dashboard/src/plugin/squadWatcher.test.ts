import { afterEach, describe, expect, it } from "vitest";
import { isValidState, parseSquadInfo, resolveSquadsDir } from "./squadWatcher";

const validState = {
  squad: "fixture",
  status: "idle",
  step: { current: 0, total: 2, label: "" },
  agents: [],
  handoff: null,
  startedAt: null,
  updatedAt: "2026-08-12T00:00:00-03:00",
};

describe("parseSquadInfo", () => {
  it("parses flat squad manifests", () => {
    const squad = parseSquadInfo(`
code: content-squad
name: Content Squad
description: Produces content
icon: "🧪"
agents:
  - agents/writer.agent.md
  - 42
`, "fallback");

    expect(squad).toEqual({
      code: "content-squad",
      name: "Content Squad",
      description: "Produces content",
      icon: "🧪",
      agents: ["agents/writer.agent.md"],
    });
  });

  it("accepts legacy nested manifests and safe defaults", () => {
    expect(parseSquadInfo("squad:\n  name: Nested Squad", "nested-code")).toEqual({
      code: "nested-code",
      name: "Nested Squad",
      description: "",
      icon: "📋",
      agents: [],
    });
    expect(parseSquadInfo("not: [valid", "broken").code).toBe("broken");
  });
});

describe("state and path boundaries", () => {
  const previousDir = process.env.OPENSQUAD_SQUADS_DIR;

  afterEach(() => {
    if (previousDir === undefined) delete process.env.OPENSQUAD_SQUADS_DIR;
    else process.env.OPENSQUAD_SQUADS_DIR = previousDir;
  });

  it("uses the explicit squads directory for isolated environments", () => {
    process.env.OPENSQUAD_SQUADS_DIR = "./test-results/runtime-squads";
    expect(resolveSquadsDir()).toMatch(/test-results[\\/]runtime-squads$/);
  });

  it("rejects snapshots without the minimum state contract", () => {
    expect(isValidState(validState)).toBe(true);
    expect(isValidState({ ...validState, step: null })).toBe(false);
    expect(isValidState({ ...validState, step: {} })).toBe(false);
    expect(isValidState({ ...validState, status: "unknown" })).toBe(false);
    expect(isValidState({ ...validState, agents: "invalid" })).toBe(false);
  });

  it("accepts structured failures and rejects incomplete diagnoses", () => {
    const failure = {
      stepId: "write",
      agentId: "writer",
      causeCode: "OUTPUT_MISSING",
      summary: "O artefato não foi criado.",
      recoveryAction: "Verificar a entrada e iniciar um novo run.",
      occurredAt: "2026-08-12T00:01:00-03:00",
    };
    expect(isValidState({ ...validState, runId: "2026-08-12-000000", status: "failed", failure })).toBe(true);
    expect(isValidState({ ...validState, status: "failed", failure: { causeCode: "BROKEN" } })).toBe(false);
  });
});
