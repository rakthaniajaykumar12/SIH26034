from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import cv2
import pytesseract
import os
import re

# --------------------------------------------------
# TESSERACT OCR PATH
# --------------------------------------------------
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------
app = FastAPI(
    title="Smart Package Compliance Checker",
    description="Legal Metrology Compliance Checker",
    version="1.0"
)

# --------------------------------------------------
# CORS - ALLOW REACT FRONTEND
# --------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------
# UPLOAD FOLDER
# --------------------------------------------------
UPLOAD_FOLDER = "uploads"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# --------------------------------------------------
# HOME
# --------------------------------------------------
@app.get("/")
def home():
    return {
        "message": "Smart Package Compliance Checker Backend is Running!"
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------
@app.get("/health")
def health():
    return {
        "status": "OK"
    }


# --------------------------------------------------
# OCR FUNCTION
# --------------------------------------------------
def extract_text(image_path):
    image = cv2.imread(image_path)

    if image is None:
        return ""

    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Improve image for OCR
    gray = cv2.resize(
        gray,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC
    )

    # Threshold
    _, thresh = cv2.threshold(
        gray,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    # OCR
    text = pytesseract.image_to_string(thresh)

    return text


# --------------------------------------------------
# COMPLIANCE CHECK FUNCTION
# --------------------------------------------------
def check_compliance(text):

    text_lower = text.lower()

    checks = {}

    # MRP
    mrp_found = bool(
        re.search(r"\bmrp\b", text_lower)
        or re.search(r"₹\s*\d+", text_lower)
        or re.search(r"rs\.?\s*\d+", text_lower)
    )

    checks["MRP"] = mrp_found

    # Net Quantity
    quantity_found = bool(
        re.search(
            r"\b(net\s*(wt|weight|quantity)|net\s*qty)\b",
            text_lower
        )
        or re.search(r"\b\d+\s*(g|kg|ml|l)\b", text_lower)
    )

    checks["Net Quantity"] = quantity_found

    # Manufacturer Details
    manufacturer_found = bool(
        "manufactured by" in text_lower
        or "manufactured" in text_lower
        or "manufacturer" in text_lower
        or "mfg" in text_lower
    )

    checks["Manufacturer Details"] = manufacturer_found

    # Date of Manufacture / Packing
    date_found = bool(
        "mfg date" in text_lower
        or "mfg." in text_lower
        or "manufacturing date" in text_lower
        or "date of manufacture" in text_lower
        or "packed on" in text_lower
        or "date of packing" in text_lower
        or "exp" in text_lower
        or "expiry" in text_lower
    )

    checks["Date of Manufacture/Packing"] = date_found

    # Consumer Care Details
    consumer_found = bool(
        "customer care" in text_lower
        or "consumer care" in text_lower
        or "customer service" in text_lower
        or "helpline" in text_lower
        or "toll free" in text_lower
        or "email" in text_lower
        or "contact us" in text_lower
    )

    checks["Consumer Care Details"] = consumer_found

    # Find missing fields
    missing_fields = [
        field
        for field, status in checks.items()
        if not status
    ]

    # Overall result
    if len(missing_fields) == 0:
        overall_result = "COMPLIANT"
    else:
        overall_result = "NEEDS REVIEW"

    return checks, missing_fields, overall_result


# --------------------------------------------------
# CHECK PACKAGE
# --------------------------------------------------
@app.post("/check")
async def check_package(file: UploadFile = File(...)):

    # Create file path
    file_path = os.path.join(
        UPLOAD_FOLDER,
        file.filename
    )

    # Save uploaded image
    contents = await file.read()

    with open(file_path, "wb") as f:
        f.write(contents)

    # Extract OCR text
    extracted_text = extract_text(file_path)

    # Check compliance
    checks, missing_fields, overall_result = check_compliance(
        extracted_text
    )

    # Return result
    return {
        "filename": file.filename,
        "extracted_text": extracted_text,
        "overall_result": overall_result,
        "checks": checks,
        "missing_fields": missing_fields
    }