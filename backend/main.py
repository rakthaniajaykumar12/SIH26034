import os
import re
import uuid
from pathlib import Path

import cv2
import pytesseract
from PIL import Image

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware


# ============================================================
# SETTINGS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


# ============================================================
# TESSERACT OCR
# ============================================================

WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

if os.path.exists(WINDOWS_TESSERACT):
    pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT


# ============================================================
# FASTAPI
# ============================================================

app = FastAPI(
    title="Smart Package Compliance Checker",
    description="Legal Metrology Package Compliance Checker",
    version="1.0"
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# HOME
# ============================================================

@app.get("/")
def home():
    return {
        "message": "Smart Package Compliance Checker Backend is Running!"
    }


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
def health():
    return {
        "status": "OK"
    }


# ============================================================
# IMAGE PREPROCESSING
# ============================================================

def preprocess_image(image_path):

    image = cv2.imread(str(image_path))

    if image is None:
        raise ValueError("Unable to read uploaded image.")

    # Make text larger
    image = cv2.resize(
        image,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC
    )

    # Convert to grayscale
    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    # Remove noise
    gray = cv2.GaussianBlur(
        gray,
        (3, 3),
        0
    )

    # Improve text
    processed = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11
    )

    return processed


# ============================================================
# OCR
# ============================================================

def run_ocr(image_path):

    processed = preprocess_image(image_path)

    # Extract text
    text = pytesseract.image_to_string(
        processed,
        config="--oem 3 --psm 6"
    )

    # OCR confidence
    data = pytesseract.image_to_data(
        processed,
        config="--oem 3 --psm 6",
        output_type=pytesseract.Output.DICT
    )

    confidence_values = []

    for value in data["conf"]:

        try:
            value = float(value)

            if value >= 0:
                confidence_values.append(value)

        except Exception:
            pass

    if confidence_values:

        ocr_confidence = (
            sum(confidence_values)
            /
            len(confidence_values)
        )

    else:

        ocr_confidence = 0

    return (
        text,
        round(ocr_confidence, 1)
    )


# ============================================================
# PRODUCT NAME
# ============================================================

def extract_product_name(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # Look for explicit Product Name
    for line in lines:

        match = re.search(
            r"PRODUCT\s*NAME\s*[:\-]?\s*(.+)",
            line,
            re.IGNORECASE
        )

        if match:
            return match.group(1).strip()

    # Otherwise use first useful line
    ignored = [
        "MRP",
        "MAXIMUM RETAIL PRICE",
        "NET QUANTITY",
        "NET QTY",
        "MANUFACTURED",
        "MANUFACTURER",
        "BATCH",
        "EXPIRY",
        "INGREDIENTS",
        "NUTRITION",
        "FSSAI"
    ]

    for line in lines:

        upper = line.upper()

        if any(word in upper for word in ignored):
            continue

        if len(line) >= 3:
            return line

    return None


# ============================================================
# MRP
# ============================================================

def extract_mrp(text):

    patterns = [

        r"(?:M\.?\s*R\.?\s*P\.?)\s*[:\-]?\s*"
        r"(?:₹|RS\.?|INR|\$)?\s*"
        r"([0-9]+(?:\.[0-9]+)?)",

        r"MAXIMUM\s+RETAIL\s+PRICE\s*[:\-]?\s*"
        r"(?:₹|RS\.?|INR|\$)?\s*"
        r"([0-9]+(?:\.[0-9]+)?)",

        r"₹\s*([0-9]+(?:\.[0-9]+)?)",

        r"\$\s*([0-9]+(?:\.[0-9]+)?)"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            value = match.group(1)

            if "$" in match.group(0):
                return "$" + value

            return "₹" + value

    return None


# ============================================================
# NET QUANTITY
# ============================================================

def extract_net_quantity(text):

    pattern = (
        r"(?:NET\s*(?:QTY|QUANTITY|WT|WEIGHT)|NET)"
        r"\s*[:\-]?\s*"
        r"([0-9]+(?:\.[0-9]+)?)"
        r"\s*"
        r"(KG|G|GM|GRAMS?|MG|ML|L|LTR|"
        r"LITRE|LITRES?|OZ|LB|"
        r"FL\s*OZ|PCS?|PIECES?)"
    )

    match = re.search(
        pattern,
        text,
        re.IGNORECASE
    )

    if match:

        number = match.group(1)
        unit = match.group(2).upper()

        return f"{number} {unit}"

    # Try common quantity formats
    fallback = re.search(
        r"\b([0-9]+(?:\.[0-9]+)?)\s*"
        r"(KG|G|GM|ML|L|OZ|LB|PCS)\b",
        text,
        re.IGNORECASE
    )

    if fallback:

        return (
            fallback.group(1)
            + " "
            + fallback.group(2).upper()
        )

    return None


# ============================================================
# MANUFACTURER
# ============================================================

def extract_manufacturer(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    for index, line in enumerate(lines):

        match = re.search(
            r"(?:MANUFACTURED\s*BY|"
            r"MANUFACTURER|"
            r"MFD\.?\s*BY|"
            r"MANUFACTURED\s*FOR)"
            r"\s*[:\-]?\s*(.*)",
            line,
            re.IGNORECASE
        )

        if match:

            value = match.group(1).strip()

            if value:
                return value

            if index + 1 < len(lines):
                return lines[index + 1]

    return None


# ============================================================
# EXTRACT ALL INFORMATION
# ============================================================

def extract_package_information(text):

    return {

        "product_name":
            extract_product_name(text),

        "mrp":
            extract_mrp(text),

        "net_quantity":
            extract_net_quantity(text),

        "manufacturer":
            extract_manufacturer(text)
    }


# ============================================================
# COMPLIANCE CHECK
# ============================================================

def validate_package(
    package_information,
    ocr_confidence
):

    checks = []

    # --------------------------------------------------------
    # PRODUCT NAME
    # --------------------------------------------------------

    product_ok = bool(
        package_information["product_name"]
    )

    checks.append({
        "name": "Product Name",
        "passed": product_ok,
        "message":
            "Product name detected"
            if product_ok
            else
            "Product name not detected"
    })


    # --------------------------------------------------------
    # MRP
    # --------------------------------------------------------

    mrp_ok = bool(
        package_information["mrp"]
    )

    checks.append({
        "name": "MRP",
        "passed": mrp_ok,
        "message":
            "MRP detected"
            if mrp_ok
            else
            "MRP not detected"
    })


    # --------------------------------------------------------
    # NET QUANTITY
    # --------------------------------------------------------

    quantity_ok = bool(
        package_information["net_quantity"]
    )

    checks.append({
        "name": "Net Quantity",
        "passed": quantity_ok,
        "message":
            "Net quantity detected"
            if quantity_ok
            else
            "Net quantity not detected"
    })


    # --------------------------------------------------------
    # MANUFACTURER
    # --------------------------------------------------------

    manufacturer_ok = bool(
        package_information["manufacturer"]
    )

    checks.append({
        "name": "Manufacturer Details",
        "passed": manufacturer_ok,
        "message":
            "Manufacturer details detected"
            if manufacturer_ok
            else
            "Manufacturer details not detected"
    })


    # --------------------------------------------------------
    # SCORE
    # --------------------------------------------------------

    passed_checks = sum(
        1
        for check in checks
        if check["passed"]
    )

    total_checks = len(checks)

    compliance_percentage = round(
        (passed_checks / total_checks) * 100
    )


    # Confidence score combines:
    # 75% field completeness
    # 25% OCR confidence

    confidence_score = round(
        (compliance_percentage * 0.75)
        +
        (ocr_confidence * 0.25)
    )


    # --------------------------------------------------------
    # STATUS
    # --------------------------------------------------------

    if passed_checks == total_checks:

        status = "COMPLIANT"

    else:

        status = "REVIEW REQUIRED"


    # --------------------------------------------------------
    # MISSING FIELDS
    # --------------------------------------------------------

    missing_fields = [
        check["name"]
        for check in checks
        if not check["passed"]
    ]


    return {

        "status":
            status,

        "compliance_percentage":
            compliance_percentage,

        "confidence_score":
            confidence_score,

        "passed_checks":
            passed_checks,

        "total_checks":
            total_checks,

        "missing_fields":
            missing_fields,

        "checks":
            checks,

        "note":
            "Demo rule set based on detected package declarations."
    }


# ============================================================
# CHECK API
# ============================================================

@app.post("/check")
async def check_package(
    file: UploadFile = File(...)
):

    allowed_extensions = {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp"
    }

    original_filename = (
        file.filename or ""
    )

    extension = Path(
        original_filename
    ).suffix.lower()

    if extension not in allowed_extensions:

        raise HTTPException(
            status_code=400,
            detail=
            "Please upload JPG, JPEG, PNG or WEBP image."
        )


    unique_filename = (
        uuid.uuid4().hex
        +
        extension
    )

    image_path = (
        UPLOAD_DIR
        /
        unique_filename
    )


    try:

        # Save image
        file_content = await file.read()

        image_path.write_bytes(
            file_content
        )


        # Verify image
        with Image.open(image_path) as image:
            image.verify()


        # OCR
        text, ocr_confidence = run_ocr(
            image_path
        )


        # Extract
        package_information = (
            extract_package_information(
                text
            )
        )


        # Compliance
        validation = validate_package(
            package_information,
            ocr_confidence
        )


        # Response
        return {

            "success": True,

            "filename":
                original_filename,

            "ocr_confidence":
                ocr_confidence,

            "raw_text":
                text,

            "fields":
                package_information,

            "validation":
                validation
        }


    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=
            f"Processing failed: {str(error)}"
        )


    finally:

        # Delete uploaded image after processing
        try:

            if image_path.exists():
                image_path.unlink()

        except Exception:
            pass