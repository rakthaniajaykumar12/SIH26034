import { useRef, useState } from "react";
import "./App.css";

const API_URL =
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000";

function App() {

  const fileInputRef = useRef(null);

  const [selectedFile, setSelectedFile] = useState(null);
  const [preview, setPreview] = useState(null);

  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState("upload");

  const [result, setResult] = useState(null);
  const [error, setError] = useState("");


  // ==========================================================
  // SELECT IMAGE
  // ==========================================================

  const handleFile = (file) => {

    if (!file) return;

    setSelectedFile(file);

    setPreview(
      URL.createObjectURL(file)
    );

    setResult(null);
    setError("");
    setStage("preview");
  };


  // ==========================================================
  // FILE INPUT
  // ==========================================================

  const handleFileChange = (event) => {

    const file = event.target.files?.[0];

    handleFile(file);
  };


  // ==========================================================
  // DRAG & DROP
  // ==========================================================

  const handleDrop = (event) => {

    event.preventDefault();

    const file = event.dataTransfer.files?.[0];

    handleFile(file);
  };


  // ==========================================================
  // CHECK COMPLIANCE
  // ==========================================================

  const checkCompliance = async () => {

    if (!selectedFile) {
      setError("Please upload a package image first.");
      return;
    }

    setLoading(true);
    setError("");
    setStage("scanning");

    const formData = new FormData();

    formData.append(
      "file",
      selectedFile
    );

    try {

      // Small delay so scanning screen is visible
      await new Promise(
        resolve => setTimeout(resolve, 800)
      );

      setStage("analysis");

      const response = await fetch(
        `${API_URL}/check`,
        {
          method: "POST",
          body: formData
        }
      );

      const data = await response.json();

      if (!response.ok) {

        throw new Error(
          data.detail ||
          "Unable to process image."
        );
      }

      setResult(data);

      setStage("result");

    } catch (err) {

      setError(
        err.message ||
        "Something went wrong."
      );

      setStage("preview");

    } finally {

      setLoading(false);
    }
  };


  // ==========================================================
  // RESET
  // ==========================================================

  const resetScan = () => {

    setSelectedFile(null);
    setPreview(null);
    setResult(null);
    setError("");
    setStage("upload");

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };


  // ==========================================================
  // UPLOAD SCREEN
  // ==========================================================

  if (stage === "upload") {

    return (

      <div className="app">

        <header className="header">

          <div className="brand-icon">
            ✓
          </div>

          <div>
            <h1>
              Smart Package
            </h1>

            <p>
              Compliance Checker
            </p>
          </div>

        </header>


        <main className="home">

          <div className="hero">

            <span className="badge">
              AI-POWERED OCR
            </span>

            <h2>
              Check Package
              <br />
              Compliance
            </h2>

            <p>
              Upload a package image and
              automatically verify important
              declaration details.
            </p>

          </div>


          <div
            className="upload-card"
            onDragOver={(e) =>
              e.preventDefault()
            }
            onDrop={handleDrop}
            onClick={() =>
              fileInputRef.current?.click()
            }
          >

            <div className="upload-icon">
              ↑
            </div>

            <h3>
              Scan Package
            </h3>

            <p>
              Take a photo or upload
              a package image
            </p>

            <button
              className="primary-button"
              type="button"
            >
              Choose Image
            </button>

            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              hidden
              onChange={handleFileChange}
            />

          </div>


          <div className="features">

            <div>
              <span>✓</span>
              OCR Text Extraction
            </div>

            <div>
              <span>✓</span>
              Automated Checks
            </div>

            <div>
              <span>✓</span>
              Compliance Score
            </div>

          </div>

        </main>

      </div>
    );
  }


  // ==========================================================
  // PREVIEW / SCANNING
  // ==========================================================

  if (
    stage === "preview" ||
    stage === "scanning" ||
    stage === "analysis"
  ) {

    return (

      <div className="app">

        <header className="scan-header">

          <button
            onClick={resetScan}
            className="back-button"
          >
            ←
          </button>

          <h2>
            Scan Package
          </h2>

          <div />

        </header>


        <main className="scan-page">

          <div className="camera-frame">

            {preview && (
              <img
                src={preview}
                alt="Package"
              />
            )}

            <div className="scan-corners" />

            {loading && (
              <div className="scan-overlay">

                <div className="scanner-line" />

                <div className="loading-circle">
                  ◌
                </div>

                <strong>
                  {stage === "scanning"
                    ? "Scanning package..."
                    : "Analyzing package..."
                  }
                </strong>

                <span>
                  Reading package information
                </span>

              </div>
            )}

          </div>


          {!loading && (

            <div className="bottom-panel">

              <h3>
                Package image ready
              </h3>

              <p>
                Make sure the package text
                is clearly visible.
              </p>

              <button
                className="primary-button full"
                onClick={checkCompliance}
              >
                Check Compliance
              </button>

              <button
                className="secondary-button full"
                onClick={resetScan}
              >
                Choose Another Image
              </button>

            </div>

          )}

        </main>

      </div>
    );
  }


  // ==========================================================
  // RESULT SCREEN
  // ==========================================================

  const validation =
    result?.validation || {};

  const fields =
    result?.fields || {};

  const checks =
    validation.checks || [];


  return (

    <div className="app">

      <header className="scan-header">

        <button
          onClick={resetScan}
          className="back-button"
        >
          ←
        </button>

        <h2>
          Compliance Result
        </h2>

        <div />

      </header>


      <main className="result-page">

        <div className="result-title">

          <span className="small-badge">
            ANALYSIS COMPLETE
          </span>

          <h2>
            Compliance Result
          </h2>

          <p>
            Package information extracted
            using OCR.
          </p>

        </div>


        {/* ================================================= */}
        {/* PACKAGE IMAGE */}
        {/* ================================================= */}

        {preview && (

          <div className="result-image-card">

            <img
              src={preview}
              alt="Scanned package"
            />

          </div>

        )}


        {/* ================================================= */}
        {/* EXTRACTED INFORMATION */}
        {/* ================================================= */}

        <div className="card">

          <div className="card-title">
            Extracted Information
          </div>


          <div className="field">

            <div>
              <span>
                Product Name
              </span>

              <strong>
                {fields.product_name ||
                  "Not detected"}
              </strong>
            </div>

            <span className={
              fields.product_name
                ? "check"
                : "cross"
            }>
              {fields.product_name
                ? "✓"
                : "×"}
            </span>

          </div>


          <div className="field">

            <div>
              <span>
                MRP
              </span>

              <strong>
                {fields.mrp ||
                  "Not detected"}
              </strong>
            </div>

            <span className={
              fields.mrp
                ? "check"
                : "cross"
            }>
              {fields.mrp
                ? "✓"
                : "×"}
            </span>

          </div>


          <div className="field">

            <div>
              <span>
                Net Quantity
              </span>

              <strong>
                {fields.net_quantity ||
                  "Not detected"}
              </strong>
            </div>

            <span className={
              fields.net_quantity
                ? "check"
                : "cross"
            }>
              {fields.net_quantity
                ? "✓"
                : "×"}
            </span>

          </div>


          <div className="field">

            <div>
              <span>
                Manufacturer Details
              </span>

              <strong>
                {fields.manufacturer ||
                  "Not detected"}
              </strong>
            </div>

            <span className={
              fields.manufacturer
                ? "check"
                : "cross"
            }>
              {fields.manufacturer
                ? "✓"
                : "×"}
            </span>

          </div>

        </div>


        {/* ================================================= */}
        {/* CHECKLIST */}
        {/* ================================================= */}

        <div className="card">

          <div className="card-title">
            Compliance Checks
          </div>

          {checks.map(
            (check, index) => (

              <div
                className="check-row"
                key={index}
              >

                <span
                  className={
                    check.passed
                      ? "check"
                      : "cross"
                  }
                >
                  {check.passed
                    ? "✓"
                    : "×"}
                </span>

                <div>

                  <strong>
                    {check.name}
                  </strong>

                  <small>
                    {check.message}
                  </small>

                </div>

              </div>

            )
          )}

        </div>


        {/* ================================================= */}
        {/* SCORE */}
        {/* ================================================= */}

        <div
          className={
            validation.status === "COMPLIANT"
              ? "status-card compliant"
              : "status-card review"
          }
        >

          <div className="status-heading">

            <span>
              STATUS
            </span>

            <strong>
              {validation.status}
            </strong>

          </div>


          <div className="score-area">

            <div className="score-circle">

              <span>
                {validation.compliance_percentage}%
              </span>

            </div>


            <div>

              <h3>
                Compliance Score
              </h3>

              <p>
                {validation.passed_checks}
                {" / "}
                {validation.total_checks}
                {" checks passed"}
              </p>

            </div>

          </div>


          <div className="confidence">

            OCR Confidence:
            <strong>
              {result?.ocr_confidence ?? 0}%
            </strong>

          </div>


          {validation.missing_fields?.length > 0 && (

            <div className="missing">

              <strong>
                Missing Information
              </strong>

              {validation.missing_fields.map(
                (item, index) => (

                  <span key={index}>
                    • {item}
                  </span>

                )
              )}

            </div>

          )}

        </div>


        <button
          className="primary-button full"
          onClick={resetScan}
        >
          Scan Another Package
        </button>


        <p className="demo-note">
          Demo rule set. Results are based on
          information detected by OCR.
        </p>

      </main>

    </div>
  );
}

export default App;