import { build, context } from "esbuild";
import { fileURLToPath } from "node:url";
import path from "node:path";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(__dirname, "..");
const watch = process.argv.includes("--watch");

const apiUrl = process.env.VITE_API_URL || "http://127.0.0.1:8765";

const shared = {
  bundle: true,
  platform: "node",
  target: "node20",
  external: ["electron", "@picovoice/porcupine-node", "@picovoice/pvrecorder-node"],
  sourcemap: true,
  logLevel: "info",
  define: {
    __OMNIBOARD_API_URL__: JSON.stringify(apiUrl),
    __DEBUG_OMNIBOARD__: JSON.stringify(process.env.DEBUG_OMNIBOARD === "true"),
  },
};

async function bundleMain() {
  return build({
    ...shared,
    entryPoints: [path.join(root, "electron/main.ts")],
    outfile: path.join(root, "dist-electron/main.cjs"),
    format: "cjs",
  });
}

async function bundlePreload() {
  return build({
    ...shared,
    entryPoints: [path.join(root, "electron/preload.ts")],
    outfile: path.join(root, "dist-electron/preload.cjs"),
    format: "cjs",
  });
}

async function run() {
  if (watch) {
    const ctxMain = await context({
      ...shared,
      entryPoints: [path.join(root, "electron/main.ts")],
      outfile: path.join(root, "dist-electron/main.cjs"),
      format: "cjs",
    });
    const ctxPreload = await context({
      ...shared,
      entryPoints: [path.join(root, "electron/preload.ts")],
      outfile: path.join(root, "dist-electron/preload.cjs"),
      format: "cjs",
    });
    await Promise.all([ctxMain.watch(), ctxPreload.watch()]);
    return;
  }
  await bundleMain();
  await bundlePreload();
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
