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
# PROJECT SETTINGS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


# ============================================================
# TESSERACT OCR
# ============================================================

WINDOWS_TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

if os.path.exists(WINDOWS_TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT_PATH


# ============================================================
# FASTAPI APPLICATION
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
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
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
# HEALTH CHECK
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
        raise ValueError(
            "Unable to read the uploaded image."
        )

    image = cv2.resize(
        image,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC
    )

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    gray = cv2.GaussianBlur(
        gray,
        (3, 3),
        0
    )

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

    processed_image = preprocess_image(
        image_path
    )

    text = pytesseract.image_to_string(
        processed_image,
        config="--oem 3 --psm 6"
    )

    data = pytesseract.image_to_data(
        processed_image,
        config="--oem 3 --psm 6",
        output_type=pytesseract.Output.DICT
    )

    confidence_values = []

    for value in data["conf"]:
        try:
            confidence = float(value)

            if confidence >= 0:
                confidence_values.append(
                    confidence
                )

        except Exception:
            pass

    if confidence_values:
        average_confidence = (
            sum(confidence_values)
            /
            len(confidence_values)
        )
    else:
        average_confidence = 0

    return (
        text,
        round(average_confidence, 1)
    )


# ============================================================
# EXTRACT PACKAGE INFORMATION
# ============================================================

def extract_package_information(text):

    lines = text.splitlines()

    clean_lines = []

    for line in lines:

        line = re.sub(
            r"\s+",
            " ",
            line
        ).strip()

        if line:
            clean_lines.append(line)

    # PRODUCT NAME

    product_name = None

    for line in clean_lines:

        if re.search(
            r"PRODUCT\s*NAME",
            line,
            re.IGNORECASE
        ):

            product_name = re.sub(
                r"PRODUCT\s*NAME\s*[:\-]?",
                "",
                line,
                flags=re.IGNORECASE
            ).strip()

            break

    if not product_name:

        ignored_words = [
            "MRP",
            "MAXIMUM RETAIL",
            "NET QUANTITY",
            "NET QTY",
            "MANUFACTURED",
            "MANUFACTURER",
            "BATCH",
            "EXPIRY",
            "BEST BEFORE",
            "INGREDIENTS",
            "FSSAI",
            "CUSTOMER CARE"
        ]

        for line in clean_lines:

            upper_line = line.upper()

            if any(
                word in upper_line
                for word in ignored_words
            ):
                continue

            if len(line) >= 3:
                product_name = line
                break

    # MRP

    mrp = None

    mrp_patterns = [

        r"M\.?\s*R\.?\s*P\.?\s*[:\-]?\s*(?:RS\.?|INR|₹)?\s*([0-9]+(?:\.[0-9]+)?)",

        r"MAXIMUM\s+RETAIL\s+PRICE\s*[:\-]?\s*(?:RS\.?|INR|₹)?\s*([0-9]+(?:\.[0-9]+)?)",

        r"₹\s*([0-9]+(?:\.[0-9]+)?)"

    ]

    for pattern in mrp_patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            mrp = "₹" + match.group(1)

            break

    # NET QUANTITY

    net_quantity = None

    quantity_pattern = (
        r"(?:NET\s*(?:QTY|QUANTITY|WT|WEIGHT)|NET)"
        r"\s*[:\-]?\s*"
        r"([0-9]+(?:\.[0-9]+)?)"
        r"\s*"
        r"(KG|G|GM|GRAMS?|MG|ML|L|LTR|LITRE|LITRES?|"
        r"PCS?|PIECES?|OZ|LB)"
    )

    quantity_match = re.search(
        quantity_pattern,
        text,
        re.IGNORECASE
    )

    if quantity_match:

        number = quantity_match.group(1)
        unit = quantity_match.group(2).upper()

        net_quantity = (
            number
            + " "
            + unit
        )

    # MANUFACTURER

    manufacturer = None

    for index, line in enumerate(clean_lines):

        if re.search(
            r"MANUFACTURED\s+BY|"
            r"MANUFACTURER|"
            r"MFD\.?\s*BY",
            line,
            re.IGNORECASE
        ):

            manufacturer = re.sub(
                r"^(MANUFACTURED\s+BY|MANUFACTURER|MFD\.?\s*BY)"
                r"\s*[:\-]?",
                "",
                line,
                flags=re.IGNORECASE
            ).strip()

            if not manufacturer:

                if index + 1 < len(clean_lines):

                    manufacturer = (
                        clean_lines[index + 1]
                    )

            break

    return {

        "product_name":
            product_name,

        "mrp":
            mrp,

        "net_quantity":
            net_quantity,

        "manufacturer":
            manufacturer

    }


# ============================================================
# COMPLIANCE VALIDATION
# ============================================================

def validate_package(
    package_information,
    ocr_confidence
):

    checks = []

    # Product Name

    product_ok = bool(
        package_information["product_name"]
    )

    checks.append({

        "name":
            "Product Name",

        "passed":
            product_ok,

        "message":
            "Product name detected"
            if product_ok
            else
            "Product name not detected"

    })

    # MRP

    mrp_ok = bool(
        package_information["mrp"]
    )

    checks.append({

        "name":
            "MRP",

        "passed":
            mrp_ok,

        "message":
            "MRP detected"
            if mrp_ok
            else
            "MRP not detected"

    })

    # Net Quantity

    quantity_ok = bool(
        package_information["net_quantity"]
    )

    checks.append({

        "name":
            "Net Quantity",

        "passed":
            quantity_ok,

        "message":
            "Net quantity detected"
            if quantity_ok
            else
            "Net quantity not detected"

    })

    # Manufacturer

    manufacturer_ok = bool(
        package_information["manufacturer"]
    )

    checks.append({

        "name":
            "Manufacturer Details",

        "passed":
            manufacturer_ok,

        "message":
            "Manufacturer details detected"
            if manufacturer_ok
            else
            "Manufacturer details not detected"

    })

    # CALCULATE SCORE

    passed_checks = sum(
        1
        for check in checks
        if check["passed"]
    )

    total_checks = len(checks)

    field_score = (
        passed_checks
        /
        total_checks
    ) * 100

    confidence_score = round(
        (
            field_score * 0.75
        )
        +
        (
            ocr_confidence * 0.25
        )
    )

    # FINAL STATUS

    if passed_checks == total_checks:
        status = "COMPLIANT"
    else:
        status = "REVIEW REQUIRED"

    return {

        "status":
            status,

        "confidence_score":
            confidence_score,

        "checks":
            checks,

        "note":
            "Demo rule set: required package "
            "declaration fields detected by OCR."

    }


# ============================================================
# MAIN CHECK API
# ============================================================

@app.post("/check")
@app.post("/api/check")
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
        file.filename
        or ""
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

    # CREATE UNIQUE FILE NAME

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

        # SAVE IMAGE

        file_content = await file.read()

        image_path.write_bytes(
            file_content
        )

        # VERIFY IMAGE

        with Image.open(image_path) as image:
            image.verify()

        # OCR

        text, ocr_confidence = run_ocr(
            image_path
        )

        # EXTRACT INFORMATION

        package_information = (
            extract_package_information(
                text
            )
        )

        # VALIDATE

        validation = validate_package(
            package_information,
            ocr_confidence
        )

        # SEND RESULT TO FRONTEND

        return {

            "success":
                True,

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


# ============================================================
# END
# ============================================================