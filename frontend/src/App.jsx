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
      const response = await fetch(
        "https://sih26034-backend-tbqt.onrender.com/check",
        {
          method: "POST",
          body: formData,
        }
      );

      if (!response.ok) {
        throw new Error("Backend request failed");
      }

      const data = await response.json();
      setResult(data);
    } catch (error) {
      console.error(error);

      setResult({
        error: "Could not connect to the backend.",
      });
    }

    setLoading(false);
  };

  const presentCount = result?.checks
    ? Object.values(result.checks).filter(Boolean).length
    : 0;

  const totalCount = result?.checks
    ? Object.keys(result.checks).length
    : 0;

  const isPass =
    result?.overall_result?.toLowerCase().includes("pass");

  return (
    <div className="app">

      {/* HEADER */}
      <header className="header">
        <div className="header-content">

          <div className="badge">
            AI-POWERED INSPECTION
          </div>

          <h1>
            Smart Package Compliance Checker
          </h1>

          <p>
            Automated Legal Metrology compliance verification
            using package-label analysis.
          </p>

        </div>
      </header>

      <main>

        {/* UPLOAD SECTION */}
        <div className="card upload-card">

          <div className="section-heading">

            <h2>
              Check Package
            </h2>

            <p>
              Upload a clear image of the package label
              to verify mandatory information.
            </p>

          </div>

          <div className="upload-box">

            <div className="upload-icon">
              ↑
            </div>

            <h3>
              Upload Package Image
            </h3>

            <p>
              Select a JPG, JPEG or PNG image.
            </p>

            <input
              type="file"
              accept="image/*"
              onChange={(e) => {
                setFile(e.target.files[0]);
                setResult(null);
              }}
            />

          </div>

          {file && (
            <div className="selected-file">

              <div>

                <span className="file-label">
                  Selected file
                </span>

                <strong>
                  {file.name}
                </strong>

              </div>

              <span className="file-check">
                ✓
              </span>

            </div>
          )}

          <button
            className="check-button"
            onClick={checkPackage}
            disabled={loading}
          >

            {loading ? (
              <>
                <span className="spinner"></span>
                Analyzing Package...
              </>
            ) : (
              "Check Compliance →"
            )}

          </button>

        </div>

        {/* RESULT */}
        {result && (

          <div className="result">

            {result.error ? (

              <div className="error-box">

                <h3>
                  Unable to complete analysis
                </h3>

                <p>
                  {result.error}
                </p>

              </div>

            ) : (

              <>

                {/* RESULT HEADER */}
                <div className="result-title">

                  <div>

                    <span className="result-label">
                      INSPECTION REPORT
                    </span>

                    <h2>
                      Compliance Analysis
                    </h2>

                  </div>

                </div>

                {/* BIG STATUS */}
                <div
                  className={`result-status ${
                    isPass
                      ? "result-pass"
                      : "result-fail"
                  }`}
                >

                  <div className="status-icon">
                    {isPass ? "✓" : "✕"}
                  </div>

                  <div className="status-content">

                    <span>
                      OVERALL RESULT
                    </span>

                    <strong>
                      {result.overall_result}
                    </strong>

                    <p>
                      {isPass
                        ? "The package satisfies the checked compliance requirements."
                        : "The package has compliance issues that require attention."
                      }
                    </p>

                  </div>

                </div>

                {/* SUMMARY */}
                <div className="summary-grid">

                  <div className="summary-card">

                    <span>
                      Fields Checked
                    </span>

                    <strong>
                      {totalCount}
                    </strong>

                  </div>

                  <div className="summary-card summary-success">

                    <span>
                      Present
                    </span>

                    <strong>
                      {presentCount}
                    </strong>

                  </div>

                  <div className="summary-card summary-danger">

                    <span>
                      Missing
                    </span>

                    <strong>
                      {totalCount - presentCount}
                    </strong>

                  </div>

                </div>

                {/* FIELD CHECKS */}
                {result.checks && (

                  <div className="checks-section">

                    <h3>
                      Mandatory Field Checks
                    </h3>

                    <div className="checks-grid">

                      {Object.entries(result.checks).map(
                        ([key, value]) => (

                          <div
                            className={`check-item ${
                              value
                                ? "check-present"
                                : "check-missing"
                            }`}
                            key={key}
                          >

                            <div className="check-icon">
                              {value ? "✓" : "✕"}
                            </div>

                            <div className="check-text">

                              <strong>
                                {key}
                              </strong>

                              <span>
                                {value
                                  ? "Present"
                                  : "Missing"
                                }
                              </span>

                            </div>

                          </div>

                        )
                      )}

                    </div>

                  </div>

                )}

                {/* MISSING INFORMATION */}
                {result.missing_fields &&
                  result.missing_fields.length > 0 && (

                    <div className="missing-section">

                      <div className="missing-heading">

                        <div className="warning-icon">
                          !
                        </div>

                        <div>

                          <h3>
                            Missing Information
                          </h3>

                          <p>
                            The following mandatory details
                            were not detected.
                          </p>

                        </div>

                      </div>

                      <ul>

                        {result.missing_fields.map(
                          (field) => (

                            <li key={field}>

                              <span>
                                !
                              </span>

                              {field}

                            </li>

                          )
                        )}

                      </ul>

                    </div>

                  )}

              </>

            )}

          </div>

        )}

      </main>

      <footer>
        Smart Package Compliance Checker • Legal Metrology
      </footer>

    </div>
  );
}

export default App;