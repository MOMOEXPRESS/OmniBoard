import { AssistantPanel } from "./components/AssistantPanel";

/**
 * Root React tree — full-window shell for the main Omniboard panel.
 */
export default function App() {
  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#09090b]">
      <AssistantPanel />
    </div>
  );
}
