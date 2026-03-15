import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import CameraFeed from "./components/CameraFeed";
import MicButton from "./components/MicButton";
import TriagePanel from "./components/TriagePanel";

const BACKEND_HTTP_URL = import.meta.env.VITE_BACKEND_HTTP_URL || "http://localhost:8080";
const BACKEND_WS_URL = import.meta.env.VITE_BACKEND_WS_URL || "ws://localhost:8080/ws/triage";

const defaultTriage = {
  urgency_level: "Standard",
  reasoning: "Waiting for triage request.",
  suggested_immediate_actions: [],
  input_summary: "",
};

function playAudioChunk(base64Audio, mimeType = "audio/wav") {
  try {
    const byteCharacters = atob(base64Audio);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i += 1) {
      byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    const blob = new Blob([byteArray], { type: mimeType });
    const audioUrl = URL.createObjectURL(blob);
    const audio = new Audio(audioUrl);
    audio.play().catch(() => undefined);
    audio.onended = () => URL.revokeObjectURL(audioUrl);
  } catch (error) {
    console.error("Audio playback error:", error);
  }
}

export default function App() {
  const socketRef = useRef(null);
  const [connectionState, setConnectionState] = useState("connecting");
  const [partialText, setPartialText] = useState("");
  const [triage, setTriage] = useState(defaultTriage);
  const [history, setHistory] = useState([]);
  const [triageBusy, setTriageBusy] = useState(false);

  const urgencyColorClass = useMemo(() => {
    if (triage.urgency_level === "Critical") return "status-critical";
    if (triage.urgency_level === "Urgent") return "status-urgent";
    return "status-standard";
  }, [triage.urgency_level]);

  const sendSocketEvent = useCallback((payload) => {
    const socket = socketRef.current;
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(payload));
    }
  }, []);

  const loadHistory = useCallback(async () => {
    try {
      const response = await fetch(`${BACKEND_HTTP_URL}/sessions?limit=30`);
      if (!response.ok) return;
      const items = await response.json();
      setHistory(items);
    } catch (error) {
      console.error("Failed to fetch session history:", error);
    }
  }, []);

  useEffect(() => {
    const socket = new WebSocket(BACKEND_WS_URL);
    socketRef.current = socket;

    socket.onopen = () => setConnectionState("connected");

    socket.onmessage = (event) => {
      const payload = JSON.parse(event.data);

      if (payload.type === "triage.partial_text") {
        setPartialText(payload.text || "");
      }

      if (payload.type === "triage.result") {
        setTriage(payload.triage || defaultTriage);
        setTriageBusy(false);
      }

      if (payload.type === "audio.output" && payload.audio_base64) {
        playAudioChunk(payload.audio_base64, payload.mime_type);
      }

      if (payload.type === "turn.complete") {
        setTriageBusy(false);
      }
    };

    socket.onerror = () => setConnectionState("error");
    socket.onclose = () => setConnectionState("disconnected");

    loadHistory();

    return () => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: "session.end" }));
      }
      socket.close();
    };
  }, [loadHistory]);

  const handleAudioChunk = (chunk) => {
    sendSocketEvent({ type: "audio.chunk", ...chunk });
  };

  const handleFrame = (frame) => {
    sendSocketEvent({ type: "image.frame", ...frame });
  };

  const handleRequestTriage = () => {
    setTriageBusy(true);
    sendSocketEvent({ type: "triage.request" });

    setTimeout(() => {
      loadHistory();
    }, 1500);
  };

  return (
    <div className="app-root">
      <header className="topbar">
        <div>
          <h1>Novavo — ER Triage Agent</h1>
          <p className="subtext">Gemini Live voice + vision triage for emergency intake</p>
        </div>
        <div className={`connection-pill ${urgencyColorClass}`}>
          {connectionState === "connected" ? "Live" : connectionState}
        </div>
      </header>

      <main className="layout-grid">
        <aside className="sidebar">
          <h3>Session History</h3>
          <div className="history-list">
            {history.length ? (
              history.map((item) => (
                <div key={item.id} className="history-item">
                  <div className="history-top">
                    <span className={`history-level level-${(item.triage_level || "standard").toLowerCase()}`}>
                      {item.triage_level}
                    </span>
                    <span className="history-time">{new Date(item.timestamp).toLocaleString()}</span>
                  </div>
                  <p>{item.input_summary || item.reasoning}</p>
                </div>
              ))
            ) : (
              <p>No triage sessions yet.</p>
            )}
          </div>
        </aside>

        <section className="main-panel">
          <div className="controls-row">
            <MicButton onAudioChunk={handleAudioChunk} disabled={connectionState !== "connected"} />
          </div>

          <div className="panels-row">
            <CameraFeed onFrame={handleFrame} disabled={connectionState !== "connected"} />
            <TriagePanel
              triage={triage}
              partialText={partialText}
              onRequestTriage={handleRequestTriage}
              busy={triageBusy}
            />
          </div>
        </section>
      </main>
    </div>
  );
}
