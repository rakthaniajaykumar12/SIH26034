import { useState } from "react";
import "./App.css";

function App() {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const checkPackage = async () => {
    if (!file) {
      alert("Please select a package image first.");
      return;
    }

    setLoading(true);
    setResult(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch("http://127.0.0.1:8000/check", {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      setResult(data);
    } catch (error) {
      setResult({
        error: "Could not connect to the backend.",
      });
    }

    setLoading(false);
  };

  return (
    <div className="app">
      <header>
        <h1>Smart Package Compliance Checker</h1>
        <p>Legal Metrology Compliance Checker</p>
      </header>

      <main>
        <div className="card">
          <h2>Check Package</h2>

          <input
            type="file"
            accept="image/*"
            onChange={(e) => setFile(e.target.files[0])}
          />

          {file && (
            <p className="filename">
              Selected: {file.name}
            </p>
          )}

          <button onClick={checkPackage} disabled={loading}>
            {loading ? "Checking..." : "Check Compliance"}
          </button>
        </div>

        {result && (
          <div className="result">
            <h2>Compliance Result</h2>

            {result.error ? (
              <p>{result.error}</p>
            ) : (
              <>
                <p>
                  <strong>Overall Result:</strong>{" "}
                  {result.overall_result}
                </p>

                <h3>Checks</h3>

                {result.checks &&
                  Object.entries(result.checks).map(([key, value]) => (
                    <p key={key}>
                      <strong>{key}:</strong>{" "}
                      {value ? "✓ Present" : "✗ Missing"}
                    </p>
                  ))}

                {result.missing_fields &&
                  result.missing_fields.length > 0 && (
                    <>
                      <h3>Missing Fields</h3>
                      <ul>
                        {result.missing_fields.map((field) => (
                          <li key={field}>{field}</li>
                        ))}
                      </ul>
                    </>
                  )}
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;