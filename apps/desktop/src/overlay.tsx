import React from "react";
import ReactDOM from "react-dom/client";
import { OverlayApp } from "./OverlayApp";
import "./styles/index.css";

/** No StrictMode — it unmounts once in dev and `useOrbVoice` releases the mic, leaving always-listen dead. */
ReactDOM.createRoot(document.getElementById("root")!).render(<OverlayApp />);
