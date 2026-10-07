import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000";

function App() {
  const [screen, setScreen] = useState("home");
  const [selectedImage, setSelectedImage] = useState(null);
  const [preview, setPreview] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraError, setCameraError] = useState("");

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const fileInputRef = useRef(null);

  // =========================================================
  // FILE UPLOAD
  // =========================================================

  const handleFile = (file) => {
    if (!file) return;

    if (!file.type.startsWith("image/")) {
      setError("Please select an image file.");
      return;
    }

    setError("");

    const imageUrl = URL.createObjectURL(file);

    setSelectedImage(file);
    setPreview(imageUrl);
    setScreen("preview");
  };

  const handleFileChange = (event) => {
    const file = event.target.files?.[0];

    if (file) {
      handleFile(file);
    }
  };

  // =========================================================
  // CAMERA
  // =========================================================

  const openCamera = async () => {
    setError("");
    setCameraError("");

    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError(
          "Camera is not supported by this browser."
        );
        return;
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: {
            ideal: "environment",
          },
          width: {
            ideal: 1280,
          },
          height: {
            ideal: 720,
          },
        },
        audio: false,
      });

      streamRef.current = stream;

      setCameraOpen(true);

      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play();
        }
      }, 100);
    } catch (err) {
      console.error(err);

      setCameraError(
        "Camera permission was denied or the camera is unavailable."
      );
    }
  };

  const closeCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => {
        track.stop();
      });

      streamRef.current = null;
    }

    setCameraOpen(false);
  };

  const capturePhoto = () => {
    const video = videoRef.current;

    if (!video) return;

    const canvas = document.createElement("canvas");

    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;

    const context = canvas.getContext("2d");

    context.drawImage(
      video,
      0,
      0,
      canvas.width,
      canvas.height
    );

    canvas.toBlob(
      (blob) => {
        if (!blob) return;

        const file = new File(
          [blob],
          "camera-package.jpg",
          {
            type: "image/jpeg",
          }
        );

        closeCamera();

        handleFile(file);
      },
      "image/jpeg",
      0.95
    );
  };

  // =========================================================
  // START SCAN
  // =========================================================

  const startScan = async () => {
    if (!selectedImage) {
      setError(
        "Please upload or capture a package image first."
      );
      return;
    }

    setError("");
    setScreen("scanning");

    try {
      const formData = new FormData();

      formData.append("file", selectedImage);

      const response = await fetch(
        `${API_URL}/check`,
        {
          method: "POST",
          body: formData,
        }
      );

      if (!response.ok) {
        const text = await response.text();

        throw new Error(
          text || `Server error: ${response.status}`
        );
      }

      const data = await response.json();

      console.log("Backend response:", data);

      setResult(data);

      setScreen("result");
    } catch (err) {
      console.error(err);

      setError(
        "Unable to connect to the compliance server. Please try again."
      );

      setScreen("preview");
    }
  };

  // =========================================================
  // RESET
  // =========================================================

  const resetApp = () => {
    closeCamera();

    if (preview) {
      URL.revokeObjectURL(preview);
    }

    setSelectedImage(null);
    setPreview("");
    setResult(null);
    setError("");
    setCameraError("");

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }

    setScreen("home");
  };

  // =========================================================
  // CLEANUP CAMERA
  // =========================================================

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => {
          track.stop();
        });
      }
    };
  }, []);

  // =========================================================
  // HOME SCREEN
  // =========================================================

  if (screen === "home") {
    return (
      <div className="app">
        <div className="background-glow glow-one"></div>
        <div className="background-glow glow-two"></div>

        <header className="topbar">
          <div className="brand">
            <div className="brand-icon">✓</div>

            <div>
              <div className="brand-name">
                COMPLICHECK
              </div>

              <div className="brand-subtitle">
                SMART PACKAGE COMPLIANCE
              </div>
            </div>
          </div>

          <div className="secure-badge">
            <span>●</span> SECURE OCR
          </div>
        </header>

        <main className="home-container">

          <section className="hero">

            <div className="hero-badge">
              AI + OCR + IMAGE PROCESSING
            </div>

            <h1>
              Smart Package
              <br />
              <span>Compliance Checker</span>
            </h1>

            <p>
              Scan a product package and automatically
              check essential compliance information
              using OCR and rule-based validation.
            </p>

            <div className="feature-row">

              <div>
                <span>✓</span>
                OCR Extraction
              </div>

              <div>
                <span>✓</span>
                Image Processing
              </div>

              <div>
                <span>✓</span>
                Rule-Based Validation
              </div>

            </div>

          </section>

          <section className="scanner-card">

            <div className="scanner-header">

              <div>
                <h2>Scan Package</h2>

                <p>
                  Upload an image or use your camera
                </p>
              </div>

              <div className="scanner-status">
                READY
              </div>

            </div>

            <div className="upload-area">

              <div className="upload-icon">
                ↑
              </div>

              <h3>
                Upload Package Image
              </h3>

              <p>
                JPG, JPEG, PNG or WEBP
              </p>

              <div className="action-buttons">

                <button
                  className="primary-button"
                  onClick={() =>
                    fileInputRef.current?.click()
                  }
                >
                  <span>＋</span>
                  Upload Image
                </button>

                <button
                  className="camera-button"
                  onClick={openCamera}
                >
                  <span>◉</span>
                  Open Camera
                </button>

              </div>

              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                onChange={handleFileChange}
                hidden
              />

              <div className="or-line">
                <span>OR</span>
              </div>

              <button
                className="camera-link"
                onClick={openCamera}
              >
                Take a photo using your device camera
              </button>

            </div>

          </section>

          <section className="info-cards">

            <div className="info-card">

              <div className="info-icon">◎</div>

              <h3>OCR Extraction</h3>

              <p>
                Automatically extracts package
                information from the image.
              </p>

            </div>

            <div className="info-card">

              <div className="info-icon">✓</div>

              <h3>Smart Validation</h3>

              <p>
                Checks important package information
                using predefined rules.
              </p>

            </div>

            <div className="info-card">

              <div className="info-icon">▣</div>

              <h3>Instant Results</h3>

              <p>
                View compliance status and detected
                information instantly.
              </p>

            </div>

          </section>

          {error && (
            <div className="error-box">
              {error}
            </div>
          )}

        </main>

        {cameraOpen && (
          <CameraModal
            videoRef={videoRef}
            cameraError={cameraError}
            onCapture={capturePhoto}
            onClose={closeCamera}
          />
        )}

        <footer>
          Smart Package Compliance Checker
          <span> • </span>
          AI + OCR + Image Processing
        </footer>
      </div>
    );
  }

  // =========================================================
  // PREVIEW SCREEN
  // =========================================================

  if (screen === "preview") {
    return (
      <div className="app">

        <header className="topbar">

          <div className="brand">

            <div className="brand-icon">
              ✓
            </div>

            <div>

              <div className="brand-name">
                COMPLICHECK
              </div>

              <div className="brand-subtitle">
                PACKAGE SCANNER
              </div>

            </div>

          </div>

          <button
            className="small-reset"
            onClick={resetApp}
          >
            Start Over
          </button>

        </header>

        <main className="process-container">

          <div className="process-title">

            <div className="step-label">
              STEP 01
            </div>

            <h1>
              Review Package Image
            </h1>

            <p>
              Make sure the package information is
              clearly visible before scanning.
            </p>

          </div>

          <div className="preview-card">

            <div className="preview-image-wrapper">

              {preview && (
                <img
                  src={preview}
                  alt="Package preview"
                  className="preview-image"
                />
              )}

              <div className="scan-corners">
                <span></span>
                <span></span>
                <span></span>
                <span></span>
              </div>

            </div>

            <div className="preview-actions">

              <button
                className="secondary-button"
                onClick={() =>
                  fileInputRef.current?.click()
                }
              >
                Change Image
              </button>

              <button
                className="primary-button large"
                onClick={startScan}
              >
                Scan & Check →
              </button>

              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                onChange={handleFileChange}
                hidden
              />

            </div>

            {error && (
              <div className="error-box">
                {error}
              </div>
            )}

          </div>

        </main>
      </div>
    );
  }

  // =========================================================
  // SCANNING SCREEN
  // =========================================================

  if (screen === "scanning") {
    return (
      <div className="app scanning-screen">

        <div className="scan-content">

          <div className="scan-animation">

            <div className="scan-ring">

              <div className="scan-ring-inner">
                <span>⌁</span>
              </div>

            </div>

            <div className="scan-line"></div>

          </div>

          <div className="step-label">
            STEP 02
          </div>

          <h1>
            Analyzing Package
          </h1>

          <p>
            Image processing and OCR are extracting
            package information.
          </p>

          <div className="processing-list">

            <div className="processing-item active">
              <span>✓</span>
              Image Processing
            </div>

            <div className="processing-item active">
              <span>✓</span>
              OCR Text Extraction
            </div>

            <div className="processing-item active">
              <span>✓</span>
              Package Information Detection
            </div>

            <div className="processing-item">
              <span className="loading-dot">●</span>
              Rule-Based Validation
            </div>

          </div>

        </div>

      </div>
    );
  }

  // =========================================================
  // RESULT SCREEN
  // =========================================================

  // Backend returns the extracted information directly
  const information = result || {};

  // Backend returns compliance inside result.compliance
  const compliance = result?.compliance || {};

  // Backend returns checks as an object
  const backendChecks = compliance?.checks || {};

  // Convert backend checks object into an array
  const normalizedChecks = Object.entries(
    backendChecks
  ).map(([field, passed]) => ({
    field,
    passed: passed === true,
    message: passed
      ? `${field} detected successfully`
      : `${field} was not detected`,
  }));

  // Use backend's actual numbers
  const passedChecks =
    Number.isFinite(compliance?.passed)
      ? compliance.passed
      : normalizedChecks.filter(
          (check) => check.passed
        ).length;

  const totalChecks =
    Number.isFinite(compliance?.total)
      ? compliance.total
      : normalizedChecks.length || 4;

  const percentage =
    Number.isFinite(compliance?.percentage)
      ? compliance.percentage
      : totalChecks > 0
        ? Math.round(
            (passedChecks / totalChecks) * 100
          )
        : 0;

  const compliant =
    compliance?.status === "COMPLIANT" ||
    percentage === 100;

  const missingFields = normalizedChecks
    .filter((check) => !check.passed)
    .map((check) => check.field);

  return (
    <div className="app">

      <header className="topbar">

        <div className="brand">

          <div className="brand-icon">
            ✓
          </div>

          <div>

            <div className="brand-name">
              COMPLICHECK
            </div>

            <div className="brand-subtitle">
              COMPLIANCE RESULT
            </div>

          </div>

        </div>

        <button
          className="small-reset"
          onClick={resetApp}
        >
          Scan Another
        </button>

      </header>

      <main className="result-container">

        <div className="step-label">
          STEP 03
        </div>

        <h1>
          Compliance Result
        </h1>

        <p className="result-description">
          Package information extracted using OCR
          and evaluated using rule-based checks.
        </p>

        <section className="result-grid">

          {/* =================================================
              SCORE
          ================================================= */}

          <div
            className={`score-card ${
              compliant
                ? "success"
                : "warning"
            }`}
          >

            <div className="score-circle">

              <div className="score-number">
                {percentage}%
              </div>

              <div className="score-text">
                CHECKED
              </div>

            </div>

            <div
              className={`status-badge ${
                compliant
                  ? "status-good"
                  : "status-warning"
              }`}
            >
              {compliant
                ? "✓ COMPLIANT"
                : "⚠ REVIEW REQUIRED"}
            </div>

            <p>
              {passedChecks} of {totalChecks} checks passed
            </p>

          </div>

          {/* =================================================
              INFORMATION
          ================================================= */}

          <div className="information-card">

            <div className="card-heading">

              <div>

                <h2>
                  Extracted Information
                </h2>

                <p>
                  Detected from package image
                </p>

              </div>

              <span>
                OCR
              </span>

            </div>

            <InfoRow
              label="Product Name"
              value={information.product_name}
            />

            <InfoRow
              label="MRP"
              value={information.mrp}
            />

            <InfoRow
              label="Net Quantity"
              value={information.net_quantity}
            />

            <InfoRow
              label="Manufacturer Details"
              value={information.manufacturer}
            />

            <InfoRow
              label="Batch Number"
              value={information.batch}
            />

            <InfoRow
              label="Expiry / Best Before"
              value={information.expiry}
            />

            <InfoRow
              label="Rotation Detected"
              value={
                information.rotation !== undefined
                  ? `${information.rotation}°`
                  : undefined
              }
            />

          </div>

        </section>

        {/* =================================================
            COMPLIANCE CHECKS
        ================================================= */}

        <section className="checks-card">

          <div className="card-heading">

            <div>

              <h2>
                Compliance Checks
              </h2>

              <p>
                Rule-based validation results
              </p>

            </div>

            <span>
              {normalizedChecks.length || 4} CHECKS
            </span>

          </div>

          <div className="checks-list">

            {normalizedChecks.map(
              (check, index) => (

                <div
                  className="check-row"
                  key={index}
                >

                  <div
                    className={`check-icon ${
                      check.passed
                        ? "check-pass"
                        : "check-fail"
                    }`}
                  >
                    {check.passed
                      ? "✓"
                      : "!"}
                  </div>

                  <div className="check-content">

                    <strong>
                      {check.field}
                    </strong>

                    <span>
                      {check.message}
                    </span>

                  </div>

                  <div
                    className={`check-status ${
                      check.passed
                        ? "passed"
                        : "failed"
                    }`}
                  >
                    {check.passed
                      ? "PASSED"
                      : "MISSING"}
                  </div>

                </div>

              )
            )}

          </div>

        </section>

        {/* =================================================
            MISSING INFORMATION
        ================================================= */}

        {!compliant &&
          missingFields.length > 0 && (

            <div className="missing-box">

              <strong>
                Information requiring review
              </strong>

              <div className="missing-tags">

                {missingFields.map(
                  (field) => (
                    <span key={field}>
                      {field}
                    </span>
                  )
                )}

              </div>

            </div>
          )}

        {/* =================================================
            RAW OCR
        ================================================= */}

        {result?.ocr_text && (

          <details className="ocr-card">

            <summary>
              View Raw OCR Text
            </summary>

            <pre>
              {result.ocr_text}
            </pre>

          </details>

        )}

        {/* =================================================
            BOTTOM ACTION
        ================================================= */}

        <div className="bottom-actions">

          <button
            className="primary-button large"
            onClick={resetApp}
          >
            Scan Another Package
          </button>

        </div>

      </main>

      <footer>
        Smart Package Compliance Checker
        <span> • </span>
        AI + OCR + Image Processing
      </footer>

    </div>
  );
}

// =========================================================
// INFORMATION ROW
// =========================================================

function InfoRow({ label, value }) {
  return (
    <div className="info-row">

      <div className="info-label">
        {label}
      </div>

      <div
        className={`info-value ${
          value ? "" : "not-found"
        }`}
      >
        {value || "Not detected"}
      </div>

    </div>
  );
}

// =========================================================
// CAMERA MODAL
// =========================================================

function CameraModal({
  videoRef,
  cameraError,
  onCapture,
  onClose,
}) {
  return (
    <div className="camera-overlay">

      <div className="camera-modal">

        <div className="camera-header">

          <div>

            <h2>
              Scan Package
            </h2>

            <p>
              Position the package inside the frame
            </p>

          </div>

          <button
            className="camera-close"
            onClick={onClose}
          >
            ×
          </button>

        </div>

        <div className="camera-view">

          <video
            ref={videoRef}
            autoPlay
            muted
            playsInline
          />

          <div className="camera-frame">

            <span></span>
            <span></span>
            <span></span>
            <span></span>

            <div className="camera-scan-line"></div>

          </div>

        </div>

        {cameraError && (
          <div className="camera-error">
            {cameraError}
          </div>
        )}

        <div className="camera-controls">

          <button
            className="capture-button"
            onClick={onCapture}
            disabled={!!cameraError}
          >
            <span></span>
          </button>

        </div>

        <div className="camera-hint">
          Keep the package label clear and well lit
        </div>

      </div>

    </div>
  );
}

export default App;