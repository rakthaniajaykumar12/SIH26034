import os
import re
import uuid

import cv2
import numpy as np
import pytesseract

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware


# ============================================================
# TESSERACT CONFIGURATION
# ============================================================

WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

if os.path.exists(WINDOWS_TESSERACT):
    pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="Smart Package Compliance Checker",
    description="Legal Metrology Compliance Checker using Image Processing, OCR and Rule-Based Validation",
    version="1.0"
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# BASIC ENDPOINTS
# ============================================================

@app.get("/")
def root():
    return {
        "message": "Smart Package Compliance Checker Backend is Running!"
    }


@app.get("/health")
def health():
    return {
        "status": "OK"
    }


# ============================================================
# IMAGE PREPROCESSING
# ============================================================

def preprocess_image(image):
    """
    Image processing pipeline:
    1. Convert image to grayscale
    2. Resize image
    3. Improve contrast
    4. Reduce noise
    5. Apply thresholding
    """

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Enlarge image for better OCR
    gray = cv2.resize(
        gray,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC
    )

    # Improve contrast
    gray = cv2.equalizeHist(gray)

    # Remove small noise
    gray = cv2.GaussianBlur(gray, (3, 3), 0)

    # Adaptive threshold
    threshold = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11
    )

    return gray, threshold


# ============================================================
# OCR
# ============================================================

def perform_ocr(image):
    """
    Runs OCR on multiple image versions.
    The result with the most useful text is selected.
    """

    gray, threshold = preprocess_image(image)

    images = [
        image,
        gray,
        threshold
    ]

    results = []

    for img in images:

        try:
            text = pytesseract.image_to_string(
                img,
                config="--oem 3 --psm 6"
            )

            if text:
                results.append(text)

        except Exception as error:
            print("OCR error:", error)

    if not results:
        return ""

    # Select OCR result containing the most characters
    best_result = max(
        results,
        key=lambda value: len(value.strip())
    )

    return best_result.strip()


# ============================================================
# TEXT CLEANING
# ============================================================

def clean_text(text):
    """
    Cleans OCR output while preserving useful package information.
    """

    if not text:
        return ""

    text = text.replace("\r", "\n")

    lines = []

    for line in text.split("\n"):

        line = re.sub(r"[ \t]+", " ", line)
        line = line.strip()

        if line:
            lines.append(line)

    return "\n".join(lines)


# ============================================================
# MRP EXTRACTION
# ============================================================

def extract_mrp(text):

    patterns = [
        r"(?:M\.?\s*R\.?\s*P\.?|MRP)"
        r"\s*(?:RS\.?|INR|₹)?"
        r"\s*[:\-]?\s*"
        r"(\d+(?:\.\d{1,2})?)",

        r"(?:MAXIMUM\s+RETAIL\s+PRICE)"
        r"\s*(?:RS\.?|INR|₹)?"
        r"\s*[:\-]?\s*"
        r"(\d+(?:\.\d{1,2})?)"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE
        )

        if match:
            return f"₹{match.group(1)}"

    return None


# ============================================================
# NET QUANTITY EXTRACTION
# ============================================================

def extract_quantity(text):

    patterns = [

        # Net Quantity: 500 g
        r"(?:NET\s+QUANTITY|NET\s+QTY|NET)"
        r"\s*[:\-]?\s*"
        r"(\d+(?:\.\d+)?)\s*"
        r"(kg|g|gm|gms|mg|l|litre|liter|ml)",

        # 500 g
        r"\b(\d+(?:\.\d+)?)\s*"
        r"(kg|g|gm|gms|mg|l|litre|liter|ml)\b"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE
        )

        if match:

            value = match.group(1)
            unit = match.group(2)

            return f"{value} {unit}"

    return None


# ============================================================
# MANUFACTURER EXTRACTION
# ============================================================

def extract_manufacturer(text):

    patterns = [
        r"(?:MANUFACTURED\s+BY|MANUFACTURER|MFG\.?\s+BY)"
        r"\s*[:\-]?\s*(.+)",

        r"(?:MARKETED\s+BY)"
        r"\s*[:\-]?\s*(.+)"
    ]

    lines = text.split("\n")

    for line in lines:

        line = line.strip()

        if not line:
            continue

        for pattern in patterns:

            match = re.search(
                pattern,
                line,
                flags=re.IGNORECASE
            )

            if match:

                value = match.group(1).strip()

                if len(value) >= 3:
                    return value

    return None


# ============================================================
# PRODUCT NAME EXTRACTION
# ============================================================

def extract_product_name(text):

    lines = text.split("\n")

    ignored_words = {
        "mrp",
        "m.r.p",
        "net",
        "quantity",
        "qty",
        "manufactured",
        "manufacturer",
        "manufactured by",
        "marketed by",
        "batch",
        "batch no",
        "barcode",
        "date",
        "expiry",
        "packed",
        "packed on",
        "best before",
        "maximum retail price"
    }

    for line in lines:

        line = line.strip()

        if not line:
            continue

        cleaned = re.sub(
            r"[^A-Za-z0-9₹&().,\- ]",
            "",
            line
        ).strip()

        if len(cleaned) < 3:
            continue

        lower_line = cleaned.lower()

        # Skip obvious technical/package information
        if any(
            word in lower_line
            for word in ignored_words
        ):
            continue

        # Skip lines that are mostly numbers
        letters = sum(
            char.isalpha()
            for char in cleaned
        )

        numbers = sum(
            char.isdigit()
            for char in cleaned
        )

        if letters < 3:
            continue

        if numbers > letters:
            continue

        return cleaned

    return None


# ============================================================
# PACKAGE INFORMATION EXTRACTION
# ============================================================

def extract_package_information(text):

    product_name = extract_product_name(text)

    mrp = extract_mrp(text)

    quantity = extract_quantity(text)

    manufacturer = extract_manufacturer(text)

    return {
        "product_name": product_name,
        "mrp": mrp,
        "net_quantity": quantity,
        "manufacturer_details": manufacturer
    }


# ============================================================
# RULE-BASED VALIDATION
# ============================================================

def validate_package(package_info):

    checks = []

    # --------------------------------------------------------
    # PRODUCT NAME
    # --------------------------------------------------------

    product_name = package_info["product_name"]

    checks.append({
        "field": "Product Name",
        "passed": bool(product_name),
        "message": (
            "Product name detected"
            if product_name
            else "Product name not detected"
        )
    })

    # --------------------------------------------------------
    # MRP
    # --------------------------------------------------------

    mrp = package_info["mrp"]

    checks.append({
        "field": "MRP",
        "passed": bool(mrp),
        "message": (
            "MRP detected"
            if mrp
            else "MRP not detected"
        )
    })

    # --------------------------------------------------------
    # NET QUANTITY
    # --------------------------------------------------------

    quantity = package_info["net_quantity"]

    checks.append({
        "field": "Net Quantity",
        "passed": bool(quantity),
        "message": (
            "Net quantity detected"
            if quantity
            else "Net quantity not detected"
        )
    })

    # --------------------------------------------------------
    # MANUFACTURER
    # --------------------------------------------------------

    manufacturer = package_info["manufacturer_details"]

    checks.append({
        "field": "Manufacturer Details",
        "passed": bool(manufacturer),
        "message": (
            "Manufacturer details detected"
            if manufacturer
            else "Manufacturer details not detected"
        )
    })

    # --------------------------------------------------------
    # CALCULATE RESULT
    # --------------------------------------------------------

    total_checks = len(checks)

    passed_checks = sum(
        1
        for check in checks
        if check["passed"]
    )

    compliance_percentage = round(
        (passed_checks / total_checks) * 100,
        2
    )

    missing_fields = [
        check["field"]
        for check in checks
        if not check["passed"]
    ]

    if compliance_percentage == 100:
        status = "COMPLIANT"
    else:
        status = "REVIEW REQUIRED"

    return {
        "status": status,
        "passed_checks": passed_checks,
        "total_checks": total_checks,
        "compliance_percentage": compliance_percentage,
        "missing_fields": missing_fields,
        "checks": checks
    }


# ============================================================
# MAIN CHECK ENDPOINT
# ============================================================

@app.post("/check")
async def check_package(
    file: UploadFile = File(...)
):

    # --------------------------------------------------------
    # VALIDATE FILE
    # --------------------------------------------------------

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No image file selected"
        )

    allowed_extensions = {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp"
    }

    extension = os.path.splitext(
        file.filename
    )[1].lower()

    if extension not in allowed_extensions:

        raise HTTPException(
            status_code=400,
            detail="Please upload a JPG, JPEG, PNG or WEBP image"
        )

    # --------------------------------------------------------
    # READ IMAGE
    # --------------------------------------------------------

    try:

        image_bytes = await file.read()

        if not image_bytes:
            raise HTTPException(
                status_code=400,
                detail="Uploaded image is empty"
            )

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8
        )

        image = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if image is None:
            raise HTTPException(
                status_code=400,
                detail="Unable to read uploaded image"
            )

    except HTTPException:
        raise

    except Exception as error:

        raise HTTPException(
            status_code=400,
            detail=f"Image processing error: {str(error)}"
        )

    # --------------------------------------------------------
    # OCR
    # --------------------------------------------------------

    try:

        raw_text = perform_ocr(image)

        cleaned_text = clean_text(raw_text)

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"OCR processing failed: {str(error)}"
        )

    # --------------------------------------------------------
    # CHECK OCR RESULT
    # --------------------------------------------------------

    if not cleaned_text:

        return {
            "success": False,
            "message": "No readable text detected in the image",
            "ocr_text": "",
            "extracted_information": {
                "product_name": None,
                "mrp": None,
                "net_quantity": None,
                "manufacturer_details": None
            },
            "validation": {
                "status": "REVIEW REQUIRED",
                "passed_checks": 0,
                "total_checks": 4,
                "compliance_percentage": 0,
                "missing_fields": [
                    "Product Name",
                    "MRP",
                    "Net Quantity",
                    "Manufacturer Details"
                ],
                "checks": []
            }
        }

    # --------------------------------------------------------
    # EXTRACT INFORMATION
    # --------------------------------------------------------

    package_info = extract_package_information(
        cleaned_text
    )

    # --------------------------------------------------------
    # RULE-BASED VALIDATION
    # --------------------------------------------------------

    validation = validate_package(
        package_info
    )

    # --------------------------------------------------------
    # CONFIDENCE SCORE
    # --------------------------------------------------------

    confidence_score = validation[
        "compliance_percentage"
    ]

    # --------------------------------------------------------
    # FINAL RESPONSE
    # --------------------------------------------------------

    return {
        "success": True,

        "message": "Package processed successfully",

        "ocr_text": cleaned_text,

        "extracted_information": package_info,

        "validation": validation,

        "confidence_score": confidence_score
    }