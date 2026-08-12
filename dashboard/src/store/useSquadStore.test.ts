import { beforeEach, describe, expect, it } from "vitest";
import { useSquadStore } from "./useSquadStore";
import type { SquadInfo, SquadState } from "@/types/state";

const squad: SquadInfo = {
  code: "fixture",
  name: "Fixture Squad",
  description: "",
  icon: "🧪",
  agents: [],
};

const state: SquadState = {
  squad: "fixture",
  status: "idle",
  step: { current: 0, total: 2, label: "" },
  agents: [],
  handoff: null,
  startedAt: null,
  updatedAt: "2026-08-12T00:00:00-03:00",
};

describe("squad store", () => {
  beforeEach(() => useSquadStore.setState(useSquadStore.getInitialState(), true));

  it("hydrates maps from a snapshot", () => {
    useSquadStore.getState().setSnapshot([squad], { fixture: state });
    expect(useSquadStore.getState().squads.get("fixture")).toEqual(squad);
    expect(useSquadStore.getState().activeStates.get("fixture")).toEqual(state);
  });

  it("clears selection when the selected squad becomes inactive", () => {
    const store = useSquadStore.getState();
    store.setSnapshot([squad], { fixture: state });
    store.selectSquad("fixture");
    useSquadStore.getState().setSquadInactive("fixture");

    expect(useSquadStore.getState().activeStates.has("fixture")).toBe(false);
    expect(useSquadStore.getState().selectedSquad).toBeNull();
  });
});
