/**
 * Electron main process — owns window lifetime, tray, shortcuts, and IPC.
 *
 * WHY keep privileged HTTP in main: one choke-point for logging + policy while
 * the preload stays a narrow `contextBridge` surface for the renderer.
 */

import {
  app,
  BrowserWindow,
  globalShortcut,
  ipcMain,
  Menu,
  nativeImage,
  screen,
  session,
  shell,
  systemPreferences,
  Tray,
} from "electron";
import fs from "node:fs";
import path from "node:path";

import { API_URL, fetchJson, fetchJsonOrNull, withIpcLogging } from "./api";
import { loadRepoEnv } from "./loadEnv";
import { debugLog } from "./logger";
import { getPorcupineWake } from "./porcupineWake";

loadRepoEnv();

/** Menu / process title. macOS Privacy → Microphone still lists the dev binary as "Electron" until you ship a signed .app (see electron-builder productName). */
app.setName("Omniboard");

let mainWindow: BrowserWindow | null = null;
let overlayWindow: BrowserWindow | null = null;
let overlaySuppressedForMain = false;
/** Single voice thread id shared between main window and overlay. */
let sharedActiveConversationId: string | null = null;
let tray: Tray | null = null;
let healthPollTimer: ReturnType<typeof setInterval> | null = null;
let orbWatchdogTimer: ReturnType<typeof setInterval> | null = null;

const OVERLAY_WIDTH = 520;
const OVERLAY_HEIGHT = 200;
const OVERLAY_MARGIN_RIGHT = 20;
const OVERLAY_MARGIN_BOTTOM = 88;

/** Default summon shortcut — macOS uses Command+Option+O style accelerators. */
const SUMMON_SHORTCUT = process.env.OMNIBOARD_GLOBAL_SHORTCUT || "Command+Alt+O";

function runtimeStatePath() {
  return path.join(app.getPath("userData"), "data", "runtime-state.json");
}

function writeRuntimeState(patch: Record<string, unknown>) {
  try {
    const target = runtimeStatePath();
    fs.mkdirSync(path.dirname(target), { recursive: true });
    let prev: Record<string, unknown> = {};
    if (fs.existsSync(target)) {
      prev = JSON.parse(fs.readFileSync(target, "utf8")) as Record<string, unknown>;
    }
    const next = { ...prev, ...patch, updatedAt: new Date().toISOString() };
    fs.writeFileSync(target, JSON.stringify(next, null, 2), "utf8");
  } catch (err) {
    debugLog("runtime state write failed", err);
  }
}

function notifyWakeMainApp() {
  mainWindow?.webContents.send("omniboard:wake-resume");
  overlayWindow?.webContents.send("omniboard:wake-yield");
}

/** Only one renderer should open the conversation mic at a time. */
function broadcastVoiceLeader() {
  const mainActive =
    Boolean(mainWindow && !mainWindow.isDestroyed() && mainWindow.isVisible());
  mainWindow?.webContents.send("omniboard:voice-leader", mainActive);
  overlayWindow?.webContents.send("omniboard:voice-leader", !mainActive);
}

function forwardVoiceActivateToMain(): boolean {
  if (!mainWindow || mainWindow.isDestroyed()) return false;
  if (!mainWindow.isVisible()) {
    summonMainWindow();
  }
  mainWindow.webContents.send("omniboard:voice-activate");
  return true;
}

function broadcastActiveConversation(conversationId: string | null) {
  mainWindow?.webContents.send("omniboard:conversation-active", conversationId);
  overlayWindow?.webContents.send("omniboard:conversation-active", conversationId);
}

function emitPorcupineWake() {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  mainWindow.webContents.send("omniboard:porcupine-wake");
}

async function startPorcupineIfConfigured() {
  const porcupine = getPorcupineWake();
  porcupine.setOnWake(() => emitPorcupineWake());
  const ok = await porcupine.start();
  if (!ok && porcupine.status().available) {
    debugLog("porcupine_wake_unavailable", porcupine.status().error);
  }
}

function dismissOverlayForMainApp() {
  if (!overlayWindow || overlayWindow.isDestroyed() || !overlayWindow.isVisible()) return;
  overlaySuppressedForMain = true;
  overlayWindow.webContents.send("omniboard:overlay-dismiss");
  setTimeout(() => {
    if (overlayWindow && !overlayWindow.isDestroyed()) {
      overlayWindow.hide();
    }
    setTimeout(() => {
      overlaySuppressedForMain = false;
    }, 2500);
  }, 580);
  broadcastVoiceLeader();
}

function summonMainWindow() {
  if (!mainWindow) return;
  dismissOverlayForMainApp();
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
  notifyWakeMainApp();
  writeRuntimeState({ phase: "visible", summonShortcut: SUMMON_SHORTCUT });
}

function positionOverlay(win: BrowserWindow) {
  const cursor = screen.getCursorScreenPoint();
  const display = screen.getDisplayNearestPoint(cursor);
  const { width, height } = display.workAreaSize;
  const { x, y } = display.workArea;
  win.setBounds({
    x: x + width - OVERLAY_WIDTH - OVERLAY_MARGIN_RIGHT,
    y: y + height - OVERLAY_HEIGHT - OVERLAY_MARGIN_BOTTOM,
    width: OVERLAY_WIDTH,
    height: OVERLAY_HEIGHT,
  });
}

function setTrayPhase(phase: string) {
  if (!tray) return;
  const labels: Record<string, string> = {
    idle: "Omniboard — idle",
    listening: "Omniboard — listening",
    working: "Omniboard — working",
  };
  tray.setToolTip(labels[phase] ?? "Omniboard");
}

function summonOverlay() {
  if (!overlayWindow || overlayWindow.isDestroyed()) {
    createOverlayWindow();
    overlayWindow?.webContents.once("did-finish-load", () => {
      showPersistentOrb();
      overlayWindow?.focus();
    });
    writeRuntimeState({ phase: "overlay_visible", summonShortcut: SUMMON_SHORTCUT });
    return;
  }
  showPersistentOrb();
  overlayWindow.focus();
  writeRuntimeState({ phase: "overlay_visible", summonShortcut: SUMMON_SHORTCUT });
}

function hideOverlay() {
  /** Orb stays visible — persistent overlay mode (no dismiss on blur/home). */
  showPersistentOrb();
}

function toggleOverlay() {
  summonOverlay();
}

function createTray() {
  try {
    // Tiny transparent PNG — replace with a real Template asset when packaging.
    const icon = nativeImage.createFromDataURL(
      "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
    );
    tray = new Tray(icon);
    tray.setToolTip("Omniboard");

    const menu = Menu.buildFromTemplate([
      {
        label: "Summon assistant",
        click: () => summonOverlay(),
      },
      {
        label: "Open Omniboard",
        click: () => summonMainWindow(),
      },
      {
        label: "Show / Hide main window",
        click: () => {
          if (!mainWindow) return;
          if (mainWindow.isVisible()) mainWindow.hide();
          else summonMainWindow();
        },
      },
      { type: "separator" },
      {
        label: "Quit",
        click: () => app.quit(),
      },
    ]);
    tray.setContextMenu(menu);
    tray.on("click", () => summonOverlay());
  } catch (err) {
    debugLog("tray init failed", err);
  }
}

function registerGlobalShortcut() {
  try {
    const ok = globalShortcut.register(SUMMON_SHORTCUT, () => {
      debugLog("globalShortcut fired", SUMMON_SHORTCUT);
      summonOverlay();
    });
    if (!ok) {
      debugLog("globalShortcut registration failed", SUMMON_SHORTCUT);
    }
  } catch (err) {
    debugLog("globalShortcut registration threw", err);
  }
}

async function syncLoginFromSettingsApi() {
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 900);
    const res = await fetch(`${API_URL}/settings/${encodeURIComponent("ui.open_at_login")}`, { signal: ctrl.signal });
    clearTimeout(timer);
    if (!res.ok) return;
    const data = (await res.json()) as { value?: string };
    if (data.value === "true") {
      app.setLoginItemSettings({
        openAtLogin: true,
        openAsHidden: process.env.OMNIBOARD_START_MINIMIZED === "true",
      });
      debugLog("loginItemSettings synced from API ui.open_at_login");
    }
  } catch {
    /* ignore */
  }
}

function applyLoginItemSettings() {
  if (process.env.OMNIBOARD_OPEN_AT_LOGIN !== "true") return;
  try {
    app.setLoginItemSettings({
      openAtLogin: true,
      openAsHidden: process.env.OMNIBOARD_START_MINIMIZED === "true",
    });
    debugLog("loginItemSettings enabled");
  } catch (err) {
    debugLog("loginItemSettings failed", err);
  }
}

async function shouldStartHidden(): Promise<boolean> {
  if (process.env.OMNIBOARD_START_MINIMIZED === "true") return true;
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 900);
    const res = await fetch(`${API_URL}/settings/${encodeURIComponent("ui.start_minimized")}`, {
      signal: ctrl.signal,
    });
    clearTimeout(timer);
    if (!res.ok) return false;
    const data = (await res.json()) as { value?: string };
    return data.value === "true";
  } catch {
    return false;
  }
}

function createWindow() {
  const fullScreenUi = process.env.OMNIBOARD_UI_FULLSCREEN !== "false";
  const workArea = screen.getPrimaryDisplay().workArea;
  mainWindow = new BrowserWindow({
    width: fullScreenUi ? workArea.width : 760,
    height: fullScreenUi ? workArea.height : 640,
    minWidth: 620,
    minHeight: 520,
    x: fullScreenUi ? workArea.x : undefined,
    y: fullScreenUi ? workArea.y : undefined,
    frame: false,
    transparent: false,
    backgroundColor: "#09090b",
    alwaysOnTop: !fullScreenUi,
    resizable: true,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  const devUrl = "http://127.0.0.1:5173";
  if (!app.isPackaged) {
    void mainWindow.loadURL(devUrl);
    mainWindow.webContents.openDevTools({ mode: "detach" });
  } else {
    void mainWindow.loadFile(path.join(__dirname, "../dist/index.html"));
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });

  mainWindow.on("focus", () => {
    notifyWakeMainApp();
    broadcastVoiceLeader();
  });
  mainWindow.on("show", () => {
    notifyWakeMainApp();
    broadcastVoiceLeader();
  });
  mainWindow.on("hide", () => broadcastVoiceLeader());

  mainWindow.webContents.once("did-finish-load", () => {
    void (async () => {
      const hidden = await shouldStartHidden();
      if (!mainWindow) return;
      if (hidden) {
        mainWindow.hide();
        debugLog("started hidden per env/settings");
      } else {
        if (fullScreenUi) mainWindow.maximize();
        mainWindow.show();
        notifyWakeMainApp();
      }
      broadcastVoiceLeader();
    })();
  });
}

function configurePersistentOverlay(win: BrowserWindow) {
  win.setAlwaysOnTop(true, "screen-saver");
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  win.setFullScreenable(false);
  if (process.platform === "darwin") {
    win.setHiddenInMissionControl(false);
  }
}

function showPersistentOrb() {
  if (!overlayWindow || overlayWindow.isDestroyed()) return;
  positionOverlay(overlayWindow);
  configurePersistentOverlay(overlayWindow);
  if (!overlayWindow.isVisible()) {
    overlayWindow.showInactive();
  }
  broadcastVoiceLeader();
  writeRuntimeState({ phase: "orb_persistent" });
}

function createOverlayWindow() {
  overlayWindow = new BrowserWindow({
    width: OVERLAY_WIDTH,
    height: OVERLAY_HEIGHT,
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
    alwaysOnTop: true,
    resizable: false,
    movable: false,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    skipTaskbar: true,
    hasShadow: false,
    show: false,
    focusable: true,
    ...(process.platform === "darwin"
      ? {
          type: "panel",
        }
      : {}),
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  configurePersistentOverlay(overlayWindow);

  const devUrl = "http://127.0.0.1:5173/overlay.html";
  if (!app.isPackaged) {
    void overlayWindow.loadURL(devUrl);
  } else {
    void overlayWindow.loadFile(path.join(__dirname, "../dist/overlay.html"));
  }

  overlayWindow.on("closed", () => {
    overlayWindow = null;
  });

  overlayWindow.on("hide", () => {
    if (overlaySuppressedForMain) return;
    setImmediate(() => showPersistentOrb());
  });
}

function ensureOverlayPreloaded() {
  if (!overlayWindow || overlayWindow.isDestroyed()) {
    createOverlayWindow();
    overlayWindow?.webContents.once("did-finish-load", () => showPersistentOrb());
    return;
  }
  showPersistentOrb();
}

async function ensureMacMicrophoneAccess(): Promise<"granted" | "denied" | "restricted" | "not-determined" | "unknown"> {
  if (process.platform !== "darwin") return "granted";
  try {
    let status = systemPreferences.getMediaAccessStatus("microphone");
    debugLog("microphone access status", status);
    if (status === "not-determined") {
      await systemPreferences.askForMediaAccess("microphone");
      status = systemPreferences.getMediaAccessStatus("microphone");
      debugLog("microphone access status after prompt", status);
    }
    return status;
  } catch (err) {
    debugLog("microphone access request failed", err);
    return "unknown";
  }
}

function configureMediaPermissions() {
  const allow = new Set(["media", "microphone", "audioCapture"]);
  session.defaultSession.setPermissionRequestHandler((_wc, permission, callback) => {
    callback(allow.has(permission));
  });
  session.defaultSession.setPermissionCheckHandler((_wc, permission) => {
    return allow.has(permission);
  });
}

app.whenReady().then(() => {
  writeRuntimeState({ phase: "starting", summonShortcut: SUMMON_SHORTCUT, pid: process.pid });
  configureMediaPermissions();
  void ensureMacMicrophoneAccess();
  applyLoginItemSettings();
  void syncLoginFromSettingsApi();
  void startPorcupineIfConfigured();
  createWindow();
  createTray();
  registerGlobalShortcut();
  ensureOverlayPreloaded();

  orbWatchdogTimer = setInterval(() => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const mainVisible = Boolean(mainWindow && !mainWindow.isDestroyed() && mainWindow.isVisible());
    if (mainVisible || overlaySuppressedForMain) return;
    if (!overlayWindow.isVisible()) showPersistentOrb();
  }, 1500);

  healthPollTimer = setInterval(() => {
    void (async () => {
      try {
        const health = await fetchJson<{ status: string }>("/health");
        if (tray && health.status === "ok") {
          const tip = tray.getToolTip() ?? "";
          if (!tip.includes("API")) {
            tray.setToolTip(`${tip} · API ok`);
          }
        }
      } catch {
        if (tray) tray.setToolTip("Omniboard — API offline");
      }
    })();
  }, 60_000);

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
    else summonOverlay();
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

app.on("before-quit", () => {
  if (healthPollTimer) clearInterval(healthPollTimer);
  if (orbWatchdogTimer) clearInterval(orbWatchdogTimer);
  void getPorcupineWake().stop();
  writeRuntimeState({ phase: "stopping" });
  globalShortcut.unregisterAll();
  tray?.destroy();
  tray = null;
});

ipcMain.handle(
  "desktop:restart",
  () =>
    withIpcLogging("desktop:restart", async () => {
      writeRuntimeState({ phase: "restarting" });
      app.relaunch();
      app.exit(0);
      return true;
    }),
);

ipcMain.handle("window:minimize", () =>
  withIpcLogging("window:minimize", async () => {
    mainWindow?.minimize();
  }),
);

ipcMain.handle("window:close", () =>
  withIpcLogging("window:close", async () => {
    mainWindow?.close();
  }),
);

ipcMain.handle(
  "window:show",
  () => withIpcLogging("window:show", async () => {
    summonMainWindow();
    return true;
  }),
);

ipcMain.handle(
  "window:hide",
  () => withIpcLogging("window:hide", async () => {
    mainWindow?.hide();
    return true;
  }),
);

ipcMain.handle(
  "window:toggle",
  () => withIpcLogging("window:toggle", async () => {
    if (!mainWindow) return false;
    if (mainWindow.isVisible()) mainWindow.hide();
    else summonMainWindow();
    return true;
  }),
);

ipcMain.handle(
  "overlay:show",
  () =>
    withIpcLogging("overlay:show", async () => {
      summonOverlay();
      return true;
    }),
);

ipcMain.handle(
  "overlay:hide",
  () =>
    withIpcLogging("overlay:hide", async () => {
      hideOverlay();
      return true;
    }),
);

ipcMain.handle(
  "overlay:toggle",
  () =>
    withIpcLogging("overlay:toggle", async () => {
      toggleOverlay();
      return true;
    }),
);

ipcMain.handle(
  "overlay:reportPhase",
  (_evt, phase: string) =>
    withIpcLogging("overlay:reportPhase", async () => {
      setTrayPhase(phase);
      return true;
    }),
);

ipcMain.handle("voice:ensureMicAccess", () =>
  withIpcLogging("voice:ensureMicAccess", async () => {
    const status = await ensureMacMicrophoneAccess();
    return { granted: status === "granted", status };
  }),
);

/** Second chance after renderer getUserMedia fails — re-syncs TCC with Chromium. */
ipcMain.handle("voice:retryMicAccess", () =>
  withIpcLogging("voice:retryMicAccess", async () => {
    const status = await ensureMacMicrophoneAccess();
    return { granted: status === "granted", status };
  }),
);

ipcMain.handle("voice:openSystemMicSettings", () =>
  withIpcLogging("voice:openSystemMicSettings", async () => {
    if (process.platform === "darwin") {
      await shell.openExternal(
        "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
      );
    }
    return true;
  }),
);

ipcMain.handle("voice:delegateActivate", () =>
  withIpcLogging("voice:delegateActivate", async () => forwardVoiceActivateToMain()),
);

ipcMain.handle("conversation:getActive", () =>
  withIpcLogging("conversation:getActive", async () => sharedActiveConversationId),
);

ipcMain.handle("conversation:setActive", (_evt, conversationId: string | null) =>
  withIpcLogging("conversation:setActive", async () => {
    const next =
      typeof conversationId === "string" && conversationId.trim()
        ? conversationId.trim()
        : null;
    sharedActiveConversationId = next;
    broadcastActiveConversation(next);
    return true;
  }),
);

ipcMain.handle("voice:isMainLeader", () =>
  withIpcLogging("voice:isMainLeader", async () =>
    Boolean(mainWindow && !mainWindow.isDestroyed() && mainWindow.isVisible()),
  ),
);

ipcMain.handle("porcupine:status", () =>
  withIpcLogging("porcupine:status", async () => getPorcupineWake().status()),
);

ipcMain.handle("porcupine:pause", () =>
  withIpcLogging("porcupine:pause", async () => {
    getPorcupineWake().pause();
    return true;
  }),
);

ipcMain.handle("porcupine:resume", () =>
  withIpcLogging("porcupine:resume", async () => {
    getPorcupineWake().resume();
    return true;
  }),
);

/**
 * Optional manual drag hook — Linux-friendly path uses `-webkit-app-region`
 * in CSS for v0.1; this IPC exists for future custom drag logic.
 */
ipcMain.handle("window:dragMove", () => withIpcLogging("window:dragMove", async () => true));

ipcMain.handle(
  "shell:openExternal",
  (_evt, url: string) =>
    withIpcLogging("shell:openExternal", async () => {
      if (!/^https?:\/\//i.test(url)) {
        throw new Error("Only http(s) URLs are allowed");
      }
      await shell.openExternal(url);
      return true;
    }),
);

ipcMain.handle("settings:get", (_evt, key: string) =>
  withIpcLogging("settings:get", async () => fetchJsonOrNull(`/settings/${encodeURIComponent(key)}`)),
);

ipcMain.handle(
  "settings:set",
  (_evt, payload: { key: string; value: string }) =>
    withIpcLogging("settings:set", async () => {
      await fetchJson("/settings", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      return true;
    }),
);

ipcMain.handle(
  "chat:send",
  (_evt, body: { messages: { role: string; content: string }[]; model?: string; stream?: boolean }) =>
    withIpcLogging("chat:send", async () =>
      fetchJson("/chat", {
        method: "POST",
        body: JSON.stringify({ ...body, stream: false }),
      }),
    ),
);

ipcMain.handle("diagnostics:run", () =>
  withIpcLogging("diagnostics:run", async () => {
    const health = await fetchJson<{ status: string; version: string }>("/health");
    const diagnostics = await fetchJson<Record<string, unknown>>("/diagnostics");
    return { health, diagnostics };
  }),
);
