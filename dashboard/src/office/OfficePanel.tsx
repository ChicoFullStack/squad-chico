import { Component, lazy, Suspense, type ErrorInfo, type ReactNode } from "react";
import { useSquadStore } from "@/store/useSquadStore";

const PhaserGame = lazy(() =>
  import("./PhaserGame").then((module) => ({ default: module.PhaserGame })),
);

export function OfficePanel() {
  const isConnected = useSquadStore((state) => state.isConnected);

  if (!isConnected) {
    return <OfficePlaceholder label="Connecting to squad state…" />;
  }

  return (
    <OfficeErrorBoundary>
      <Suspense fallback={<OfficePlaceholder label="Loading virtual office…" />}>
        <PhaserGame />
      </Suspense>
    </OfficeErrorBoundary>
  );
}

class OfficeErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Virtual office failed to load", error, info);
  }

  render() {
    if (this.state.failed) {
      return <OfficePlaceholder label="Virtual office unavailable. Reload to try again." />;
    }
    return this.props.children;
  }
}

function OfficePlaceholder({ label }: { label: string }) {
  return (
    <div
      data-testid="office-canvas"
      role="status"
      aria-live="polite"
      style={{
        flex: 1,
        display: "grid",
        placeItems: "center",
        overflow: "hidden",
        color: "var(--text-secondary)",
        background: "#1a1420",
        fontSize: 12,
      }}
    >
      {label}
    </div>
  );
}
