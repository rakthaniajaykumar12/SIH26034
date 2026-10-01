import { useRef, useState } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";

function CheckIcon({ passed = true }) {
  return (
    <span className={`check-icon ${passed ? "pass" : "fail"}`}>
      {passed ? "✓" : "!"}
    </span>
  );
}

function App() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const inputRef = useRef(null);

  // Select image
  const chooseFile = (event) => {
    const selected = event.target.files?.[0];

    if (!selected) return;

    setFile(selected);
    setPreview(URL.createObjectURL(selected));
    setResult(null);
    setError("");
  };

  // Send image to FastAPI backend
  const scanProduct = async () => {
    if (!file) {
      setError("Please select a product image first.");
      return;
    }

    setLoading(true);
    setError("");

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(`${API_URL}/check`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to process image.");
      }

      setResult(data);
    } catch (err) {
      setError(
        `${err.message}. Make sure the FastAPI backend is running.`
      );
    } finally {
      setLoading(false);
    }
  };

  // Reset
  const reset = () => {
    setFile(null);
    setPreview("");
    setResult(null);
    setError("");

    if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  const fields = result?.fields;
  const checks = result?.validation?.checks || [];

  return (
    <div className="app-shell">

      {/* HEADER */}
      <header className="topbar">

        <div className="brand">

          <div className="brand-mark">
            ✓
          </div>

          <div>
            <div className="brand-title">
              Smart Package
            </div>

            <div className="brand-subtitle">
              Compliance Checker
            </div>
          </div>

        </div>

        <div className="connection">
          <span></span>
          Backend Connected
        </div>

      </header>


      <main className="main">

        {/* ================= HOME / UPLOAD PAGE ================= */}

        {!result ? (

          <>

            {/* HERO */}

            <section className="hero">

              <p className="eyebrow">
                AI + OCR + IMAGE PROCESSING
              </p>

              <h1>
                Check package compliance
                <br />
                in seconds.
              </h1>

              <p className="hero-copy">
                Upload a clear package label and automatically
                extract key declarations such as product name,
                MRP, net quantity and manufacturer details.
              </p>

            </section>


            {/* SCAN CARD */}

            <section className="scan-card">

              <div className="scan-card-head">

                <div>

                  <h2>
                    Scan Product
                  </h2>

                  <p>
                    Upload a package image to start the
                    compliance check.
                  </p>

                </div>

                <div className="step-badge">
                  01
                </div>

              </div>


              {/* FILE INPUT */}

              <input
                ref={inputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                onChange={chooseFile}
                hidden
              />


              {/* UPLOAD AREA */}

              {!preview ? (

                <button
                  className="dropzone"
                  onClick={() =>
                    inputRef.current?.click()
                  }
                >

                  <div className="upload-icon">
                    ↑
                  </div>

                  <strong>
                    Upload product image
                  </strong>

                  <span>
                    JPG, PNG or WEBP • clear label recommended
                  </span>

                </button>

              ) : (

                <div className="preview-wrap">

                  <img
                    src={preview}
                    alt="Selected package"
                  />

                  <button
                    className="change-btn"
                    onClick={() =>
                      inputRef.current?.click()
                    }
                  >
                    Change image
                  </button>

                </div>

              )}


              {/* ERROR */}

              {error && (
                <div className="error">
                  {error}
                </div>
              )}


              {/* SCAN BUTTON */}

              <button
                className="scan-btn"
                onClick={scanProduct}
                disabled={!file || loading}
              >

                {loading
                  ? "SCANNING..."
                  : "SCAN PRODUCT →"}

              </button>

            </section>


            {/* FEATURES */}

            <section className="feature-grid">

              <div className="feature">

                <span>◎</span>

                <div>
                  <b>Product & MRP</b>
                  <small>OCR extraction</small>
                </div>

              </div>


              <div className="feature">

                <span>◫</span>

                <div>
                  <b>Quantity Check</b>
                  <small>Declaration detection</small>
                </div>

              </div>


              <div className="feature">

                <span>▣</span>

                <div>
                  <b>Manufacturer</b>
                  <small>Label extraction</small>
                </div>

              </div>


              <div className="feature">

                <span>✓</span>

                <div>
                  <b>Rule Validation</b>
                  <small>Instant result</small>
                </div>

              </div>

            </section>

          </>

        ) : (

          /* ================= RESULT PAGE ================= */

          <>

            <section className="result-heading">

              <button
                className="back-btn"
                onClick={reset}
              >
                ← New Scan
              </button>

              <p className="eyebrow">
                COMPLIANCE RESULT
              </p>

              <h1>
                {result.validation.status}
              </h1>

              <p>
                OCR confidence:
                {" "}
                <b>
                  {Math.round(result.ocr_confidence)}%
                </b>
              </p>

            </section>


            {/* RESULT CARDS */}

            <section className="result-grid">

              {/* PACKAGE DETAILS */}

              <div className="result-card">

                <h3>
                  Detected Package Details
                </h3>


                <div className="detail-row">

                  <span>
                    Product Name
                  </span>

                  <b>
                    {fields.product_name ||
                      "Not detected"}
                  </b>

                </div>


                <div className="detail-row">

                  <span>
                    MRP
                  </span>

                  <b>
                    {fields.mrp ||
                      "Not detected"}
                  </b>

                </div>


                <div className="detail-row">

                  <span>
                    Net Quantity
                  </span>

                  <b>
                    {fields.net_quantity ||
                      "Not detected"}
                  </b>

                </div>


                <div className="detail-row">

                  <span>
                    Manufacturer Details
                  </span>

                  <b>
                    {fields.manufacturer ||
                      "Not detected"}
                  </b>

                </div>

              </div>


              {/* VALIDATION */}

              <div className="result-card">

                <h3>
                  Rule-Based Validation
                </h3>


                {checks.map((check) => (

                  <div
                    className="check-row"
                    key={check.name}
                  >

                    <CheckIcon
                      passed={check.passed}
                    />

                    <div>

                      <b>
                        {check.name}
                      </b>

                      <small>
                        {check.message}
                      </small>

                    </div>

                  </div>

                ))}


                <div
                  className={`status-box ${
                    result.validation.status ===
                    "COMPLIANT"
                      ? "good"
                      : "review"
                  }`}
                >

                  <strong>
                    STATUS:{" "}
                    {result.validation.status}
                  </strong>

                  <span>
                    Confidence Score:
                    {" "}
                    <b>
                      {
                        result.validation
                          .confidence_score
                      }%
                    </b>
                  </span>

                </div>

              </div>

            </section>


            {/* OCR TEXT */}

            <section className="raw-card">

              <div className="raw-head">

                <h3>
                  OCR Text
                </h3>

                <span>
                  AI + OCR
                </span>

              </div>


              <pre>
                {result.raw_text ||
                  "No readable text found."}
              </pre>


              <p className="note">
                {result.validation.note}
              </p>

            </section>


            {/* NEW SCAN */}

            <button
              className="scan-btn bottom-btn"
              onClick={reset}
            >
              SCAN ANOTHER PRODUCT →
            </button>

          </>

        )}

      </main>


      {/* FOOTER */}

      <footer>

        <span>
          Smart Package Compliance Checker
        </span>

        <span>
          Automated • Reliable • Scalable
        </span>

      </footer>

    </div>
  );
}

export default App;