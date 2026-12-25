import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

function App() {
  const [health, setHealth] = useState<Record<string, string>>({});
  useEffect(() => {
    fetch("/api/health")
      .then((response) => {
        if (!response.ok) throw new Error("Health request failed");
        return response.json();
      })
      .then(setHealth)
      .catch(() => setHealth({ backend: "unavailable" }));
  }, []);
  return (
    <main>
      <h1>Gambit</h1>
      <p>Personal chess trainer</p>
      <h2>Environment status</h2>
      {Object.keys(health).length === 0 ? <p>Checking services…</p> :
        <ul>{Object.entries(health).map(([key, value]) =>
          <li key={key}>{key}: {value}</li>)}</ul>}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
