import React from "react";
import { createRoot } from "react-dom/client";

function App() {
  const [count, setCount] = React.useState(0);
  return (
    <main style={{ fontFamily: "system-ui", textAlign: "center", padding: "4rem" }}>
      <h1>Counter</h1>
      <button onClick={() => setCount(count + 1)}>clicked {count} times</button>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
