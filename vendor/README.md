# Vendored third-party source

## OpenHuman (`openhuman/`)

Upstream: [https://github.com/tinyhumansai/openhuman](https://github.com/tinyhumansai/openhuman)  
License: **GNU GPL-3.0** (see `openhuman/LICENSE`)

This tree is a **source snapshot** of the OpenHuman Rust core, Tauri app, and tooling. Omniboard does **not** replace its stack wholesale; we vendor it so you can:

1. Build and run `openhuman-core` as a **sidecar** (JSON-RPC on `http://127.0.0.1:7788/rpc` by default).
2. Read architecture and port patterns into the Python API incrementally.

Refresh the snapshot:

```bash
bash /Users/j.pebalemaurice/Omniboard/scripts/vendor-openhuman.sh
```

Do not commit `node_modules/` or `target/` under `vendor/openhuman/` (gitignored).
