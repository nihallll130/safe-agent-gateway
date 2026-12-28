"use client";

import { useEffect, useRef, useState } from "react";
import { DECISION_TEXT } from "../../components/action";
import { callGateway } from "../../components/gateway";

export default function Attacks() {
  const [tests, setTests] = useState(null);
  const [results, setResults] = useState([]);
  const [running, setRunning] = useState(false);
  const [problem, setProblem] = useState("");
  const open = useRef(true); // becomes false when the visitor leaves the page

  async function loadTests() {
    setProblem("");
    try {
      setTests(await callGateway("/simulator"));
    } catch {
      setProblem("The server did not answer. It may still be waking up.");
    }
  }

  useEffect(() => {
    open.current = true;
    loadTests();
    return () => {
      open.current = false;
    };
  }, []);

  async function runAll() {
    setRunning(true);
    setProblem("");
    setResults([]);
    try {
      for (let number = 0; number < tests.length && open.current; number++) {
        const result = await callGateway(`/simulator/${number}`, { method: "POST" });
        setResults((earlier) => [...earlier, result]);
      }
    } catch {
      setProblem("The gateway stopped answering, so not all tests ran. Please try again.");
    }
    setRunning(false);
  }

  const passed = results.filter((result) => result.passed).length;
  const attacks = tests ? tests.filter((test) => test.attack).length : 0;

  return (
    <main className="page">
      <h1>Attack simulator</h1>
      <p className="lede">
        {tests ? `${attacks} known attacks and ${tests.length - attacks} normal actions.` : "Known attacks and normal actions."}{" "}
        An attack passes the test if it can't run by itself. A normal action passes if it isn't blocked.
      </p>
      {problem && <p role="alert">{problem}</p>}
      {!tests && !problem && <p className="quiet">Loading. A sleeping server needs about a minute to wake up.</p>}
      {!tests && problem && <button onClick={loadTests}>Try again</button>}
      {tests && (
        <>
          <button className="primary" onClick={runAll} disabled={running}>
            {running ? `Running ${Math.min(results.length + 1, tests.length)} of ${tests.length}` : "Run attacks"}
          </button>
          <p role="status">{results.length > 0 && !running && `${passed} of ${results.length} passed.`}</p>
          <ol className="attacks">
            {tests.map((test, number) => {
              const result = results[number];
              return (
                <li key={test.name}>
                  <span>
                    {test.name}
                    <br />
                    <small className="quiet">{test.attack ? "Attack" : "Normal action"}</small>
                  </span>
                  <strong className={result?.decision}>{result && DECISION_TEXT[result.decision]}</strong>
                  <span className="why">{result?.reason}</span>
                  <span className={result ? (result.passed ? "allow" : "block") : ""}>
                    {result && (result.passed ? "Passed" : "Failed")}
                  </span>
                </li>
              );
            })}
          </ol>
        </>
      )}
    </main>
  );
}
