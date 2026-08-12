import type { Plugin, ViteDevServer } from "vite";
import { WebSocketServer, WebSocket } from "ws";
import type { Server, IncomingMessage } from "node:http";
import type { Duplex } from "node:stream";
import fs from "node:fs";
import fsp from "node:fs/promises";
import { watch as chokidarWatch } from "chokidar";
import path from "node:path";
import { parse as parseYaml } from "yaml";
import type { SquadInfo, SquadState, WsMessage } from "../types/state";

export function resolveSquadsDir(): string {
  const configuredDir = process.env.OPENSQUAD_SQUADS_DIR?.trim();
  if (configuredDir) return path.resolve(configuredDir);

  const candidates = [
    path.resolve(process.cwd(), "../squads"),  // started from dashboard/
    path.resolve(process.cwd(), "squads"),     // started from project root
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return path.resolve(process.cwd(), "../squads"); // default (will be created on demand)
}

function defaultSquadInfo(code: string): SquadInfo {
  return {
    code,
    name: code,
    description: "",
    icon: "\u{1F4CB}",
    agents: [],
  };
}

export function parseSquadInfo(raw: string, fallbackCode: string): SquadInfo {
  try {
    const parsed = parseYaml(raw);
    const parsedRecord = parsed && typeof parsed === "object"
      ? parsed as Record<string, unknown>
      : undefined;
    const nestedConfig = parsedRecord?.squad;
    const candidate = nestedConfig && typeof nestedConfig === "object"
      ? nestedConfig as Record<string, unknown>
      : parsedRecord;

    if (!candidate) return defaultSquadInfo(fallbackCode);

    return {
      code: typeof candidate.code === "string" ? candidate.code : fallbackCode,
      name: typeof candidate.name === "string" ? candidate.name : fallbackCode,
      description: typeof candidate.description === "string" ? candidate.description : "",
      icon: typeof candidate.icon === "string" ? candidate.icon : "\u{1F4CB}",
      agents: Array.isArray(candidate.agents)
        ? candidate.agents.filter((agent): agent is string => typeof agent === "string")
        : [],
    };
  } catch {
    return defaultSquadInfo(fallbackCode);
  }
}

async function discoverSquads(squadsDir: string): Promise<SquadInfo[]> {
  let entries;
  try {
    entries = await fsp.readdir(squadsDir, { withFileTypes: true });
  } catch {
    return [];
  }

  const squads: SquadInfo[] = [];

  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    if (entry.name.startsWith(".") || entry.name.startsWith("_")) continue;

    const yamlPath = path.join(squadsDir, entry.name, "squad.yaml");
    try {
      const raw = await fsp.readFile(yamlPath, "utf-8");
      squads.push(parseSquadInfo(raw, entry.name));
      continue;
    } catch {
      // No squad.yaml or invalid YAML — fall through to default
    }

    squads.push(defaultSquadInfo(entry.name));
  }

  return squads;
}

export function isValidState(data: unknown): data is SquadState {
  if (!data || typeof data !== "object") return false;
  const d = data as Record<string, unknown>;
  const step = d.step && typeof d.step === "object"
    ? d.step as Record<string, unknown>
    : undefined;
  const validSquadStatuses = new Set(["idle", "running", "completed", "checkpoint", "failed", "aborted"]);
  const validAgentStatuses = new Set(["idle", "working", "delivering", "done", "checkpoint", "failed"]);
  const failure = d.failure && typeof d.failure === "object"
    ? d.failure as Record<string, unknown>
    : undefined;
  const validFailure = d.failure === undefined || d.failure === null || (
    failure !== undefined &&
    typeof failure.stepId === "string" &&
    (failure.agentId === null || typeof failure.agentId === "string") &&
    typeof failure.causeCode === "string" &&
    typeof failure.summary === "string" &&
    typeof failure.recoveryAction === "string" &&
    typeof failure.occurredAt === "string"
  );

  return (
    typeof d.squad === "string" &&
    (d.runId === undefined || typeof d.runId === "string") &&
    typeof d.status === "string" && validSquadStatuses.has(d.status) &&
    step !== undefined &&
    typeof step.current === "number" && Number.isInteger(step.current) && step.current >= 0 &&
    typeof step.total === "number" && Number.isInteger(step.total) && step.total >= 0 &&
    typeof step.label === "string" &&
    Array.isArray(d.agents) && d.agents.every((agent) => {
      if (!agent || typeof agent !== "object") return false;
      const a = agent as Record<string, unknown>;
      const desk = a.desk && typeof a.desk === "object"
        ? a.desk as Record<string, unknown>
        : undefined;
      return (
        typeof a.id === "string" &&
        typeof a.name === "string" &&
        typeof a.icon === "string" &&
        typeof a.status === "string" && validAgentStatuses.has(a.status) &&
        desk !== undefined &&
        typeof desk.col === "number" && Number.isFinite(desk.col) &&
        typeof desk.row === "number" && Number.isFinite(desk.row)
      );
    }) &&
    validFailure &&
    (d.startedAt === null || typeof d.startedAt === "string") &&
    typeof d.updatedAt === "string"
  );
}

async function readActiveStates(squadsDir: string): Promise<Record<string, SquadState>> {
  const states: Record<string, SquadState> = {};

  let entries;
  try {
    entries = await fsp.readdir(squadsDir, { withFileTypes: true });
  } catch {
    return states;
  }

  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    const statePath = path.join(squadsDir, entry.name, "state.json");

    try {
      const raw = await fsp.readFile(statePath, "utf-8");
      const parsed = JSON.parse(raw);
      if (isValidState(parsed)) {
        states[entry.name] = parsed;
      }
    } catch {
      // Skip missing or invalid JSON
    }
  }

  return states;
}

async function buildSnapshot(squadsDir: string): Promise<WsMessage> {
  return {
    type: "SNAPSHOT",
    squads: await discoverSquads(squadsDir),
    activeStates: await readActiveStates(squadsDir),
  };
}

function broadcast(wss: WebSocketServer, msg: WsMessage) {
  const data = JSON.stringify(msg);
  for (const client of wss.clients) {
    if (client.readyState === WebSocket.OPEN) {
      try {
        client.send(data);
      } catch {
        // Client connection dying — ws library will clean it up
      }
    }
  }
}

export function squadWatcherPlugin(): Plugin {
  return {
    name: "squad-watcher",
    configureServer(server: ViteDevServer) {
      if (!server.httpServer) {
        server.config.logger.warn("[squad-watcher] no httpServer — skipping");
        return;
      }

      const squadsDir = resolveSquadsDir();
      server.config.logger.info(`[squad-watcher] squads dir: ${squadsDir}`);

      // Create WebSocket server with noServer to avoid intercepting Vite's HMR
      const wss = new WebSocketServer({ noServer: true });
      (server.httpServer as Server).on("upgrade", (req: IncomingMessage, socket: Duplex, head: Buffer) => {
        if (req.url === "/__squads_ws") {
          wss.handleUpgrade(req, socket, head, (ws) => {
            wss.emit("connection", ws, req);
          });
        }
        // Let Vite handle all other upgrade requests (HMR)
      });

      // Send snapshot on new connection
      wss.on("connection", async (ws) => {
        try {
          const snap = await buildSnapshot(squadsDir);
          ws.send(JSON.stringify(snap));
        } catch {
          // Connection may have closed before snapshot was ready
        }
      });

      // Ensure squads directory exists
      fsp.mkdir(squadsDir, { recursive: true }).catch((err) => {
        server.config.logger.error(`[squad-watcher] failed to create squads dir: ${err.message}`);
      });

      // REST API fallback — serves snapshot over HTTP for polling clients
      server.middlewares.use(async (req, res, next) => {
        if (req.url !== "/api/snapshot") return next();
        try {
          const snapshot = await buildSnapshot(squadsDir);
          res.setHeader("Content-Type", "application/json");
          res.setHeader("Cache-Control", "no-cache");
          res.end(JSON.stringify(snapshot));
        } catch {
          res.writeHead(500);
          res.end("Internal Server Error");
        }
      });

      // File watcher using chokidar — reliable cross-platform, handles partial writes
      const watcher = chokidarWatch(squadsDir, {
        ignoreInitial: true,
        awaitWriteFinish: { stabilityThreshold: 300, pollInterval: 50 },
        ignored: [/(^|[/\\])\./, /node_modules/, /output[/\\]/],
        depth: 2,
      });

      function handleFileChange(filePath: string) {
        const relative = path.relative(squadsDir, filePath).replace(/\\/g, "/");
        const parts = relative.split("/");
        if (parts.length < 2) return;

        const squadName = parts[0];
        const fileName = parts[1];

        if (fileName === "state.json") {
          fsp.readFile(filePath, "utf-8").then((raw) => {
            const parsed = JSON.parse(raw);
            if (!isValidState(parsed)) return;
            broadcast(wss, { type: "SQUAD_UPDATE", squad: squadName, state: parsed });
          }).catch(() => {
            // Invalid JSON — next change event will retry
          });
        } else if (fileName === "squad.yaml") {
          buildSnapshot(squadsDir).then((snap) => broadcast(wss, snap));
        }
      }

      function handleFileRemoval(filePath: string) {
        const relative = path.relative(squadsDir, filePath).replace(/\\/g, "/");
        const parts = relative.split("/");
        if (parts.length < 2) return;

        const squadName = parts[0];
        const fileName = parts[1];

        if (fileName === "state.json") {
          broadcast(wss, { type: "SQUAD_INACTIVE", squad: squadName });
        } else if (fileName === "squad.yaml") {
          buildSnapshot(squadsDir).then((snap) => broadcast(wss, snap));
        }
      }

      watcher.on("add", handleFileChange);
      watcher.on("change", handleFileChange);
      watcher.on("unlink", handleFileRemoval);

      server.httpServer.on("close", () => {
        watcher.close();
      });
    },
  };
}

