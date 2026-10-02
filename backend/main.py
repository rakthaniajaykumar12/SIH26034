import os
import re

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
    description="Legal Metrology Compliance Checker using OCR and Rule-Based Validation",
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

def prepare_images(image):
    """
    Creates only the useful OCR versions.

    The image is resized to a reasonable maximum size so OCR
    does not take unnecessarily long.
    """

    height, width = image.shape[:2]

    # Limit very large camera images.
    max_width = 1800

    if width > max_width:
        scale = max_width / width
        new_width = int(width * scale)
        new_height = int(height * scale)

        image = cv2.resize(
            image,
            (new_width, new_height),
            interpolation=cv2.INTER_AREA
        )

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Improve local contrast.
    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    enhanced = clahe.apply(gray)

    # Light sharpening.
    blurred = cv2.GaussianBlur(enhanced, (3, 3), 0)

    sharpened = cv2.addWeighted(
        enhanced,
        1.5,
        blurred,
        -0.5,
        0
    )

    # Threshold version.
    threshold = cv2.adaptiveThreshold(
        sharpened,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        10
    )

    return [
        sharpened,
        threshold
    ]


# ============================================================
# OCR
# ============================================================

def perform_ocr(image):
    """
    Runs OCR using a small number of useful configurations.

    This is intentionally limited to keep processing fast.
    """

    images = prepare_images(image)

    results = []

    configs = [
        "--oem 3 --psm 6",
        "--oem 3 --psm 11"
    ]

    for img in images:

        for config in configs:

            try:
                text = pytesseract.image_to_string(
                    img,
                    config=config,
                    timeout=12
                )

                if text and text.strip():
                    results.append(text)

            except Exception as error:
                print("OCR error:", error)

    if not results:
        return ""

    # Score OCR results based on useful package keywords,
    # not simply number of characters.
    useful_words = [
        "mrp",
        "maximum retail",
        "net",
        "quantity",
        "qty",
        "weight",
        "manufactured",
        "manufacturer",
        "marketed",
        "packed",
        "g",
        "kg",
        "ml",
        "l",
        "rs",
        "₹"
    ]

    def score_result(text):
        lower = text.lower()

        keyword_score = sum(
            1 for word in useful_words
            if word in lower
        )

        line_score = len(
            [line for line in text.splitlines() if line.strip()]
        )

        return keyword_score * 100 + min(len(text), 500) + line_score

    best_result = max(
        results,
        key=score_result
    )

    return best_result.strip()


# ============================================================
# TEXT CLEANING
# ============================================================

def clean_text(text):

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

    if not text:
        return None

    # Normalize common OCR mistakes.
    normalized = text

    normalized = normalized.replace("—", "-")
    normalized = normalized.replace("–", "-")

    patterns = [

        # MRP ₹249
        r"\bM\s*\.?\s*R\s*\.?\s*P\s*\.?"
        r"\s*[:\-]?\s*"
        r"(?:₹|RS\.?|INR)?\s*"
        r"(\d{1,6}(?:\.\d{1,2})?)",

        # MRP: Rs 249
        r"\bMRP\b"
        r"\s*[:\-]?\s*"
        r"(?:RS\.?|INR|₹)?\s*"
        r"(\d{1,6}(?:\.\d{1,2})?)",

        # MAXIMUM RETAIL PRICE 249
        r"MAXIMUM\s+RETAIL\s+PRICE"
        r"\s*[:\-]?\s*"
        r"(?:₹|RS\.?|INR)?\s*"
        r"(\d{1,6}(?:\.\d{1,2})?)",

        # Maximum Retail Price (Incl. of all taxes): Rs. 249
        r"RETAIL\s+PRICE"
        r".{0,40}?"
        r"(?:₹|RS\.?|INR)\s*"
        r"(\d{1,6}(?:\.\d{1,2})?)",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            normalized,
            flags=re.IGNORECASE
        )

        if match:
            value = match.group(1)

            return f"₹{value}"

    # OCR sometimes reads MRP and price on separate lines.
    lines = normalized.splitlines()

    for index, line in enumerate(lines):

        if re.search(
            r"\bM\s*\.?\s*R\s*\.?\s*P\b",
            line,
            re.IGNORECASE
        ):

            nearby = " ".join(
                lines[index:index + 3]
            )

            match = re.search(
                r"(?:₹|RS\.?|INR)?\s*"
                r"(\d{2,6}(?:\.\d{1,2})?)",
                nearby,
                re.IGNORECASE
            )

            if match:
                return f"₹{match.group(1)}"

    return None


# ============================================================
# NET QUANTITY EXTRACTION
# ============================================================

def extract_quantity(text):

    if not text:
        return None

    normalized = text

    # Common OCR corrections.
    normalized = re.sub(
        r"\bNET\s*WT\b",
        "NET WEIGHT",
        normalized,
        flags=re.IGNORECASE
    )

    normalized = re.sub(
        r"\bNET\s*W\b",
        "NET WEIGHT",
        normalized,
        flags=re.IGNORECASE
    )

    units = r"(kg|kgs|g|gm|gms|mg|l|litre|liter|litres|liters|ml)"

    patterns = [

        # NET QUANTITY 50 g
        rf"\bNET\s+(?:QUANTITY|QTY|WEIGHT)\b"
        rf"\s*[:\-]?\s*"
        rf"(\d+(?:\.\d+)?)\s*{units}\b",

        # NET WT. 50 g
        rf"\bNET\s*WT\.?\b"
        rf"\s*[:\-]?\s*"
        rf"(\d+(?:\.\d+)?)\s*{units}\b",

        # 50 g / 50g
        rf"\b(\d+(?:\.\d+)?)\s*{units}\b"
    ]

    # First search specifically for NET quantity/weight.
    for pattern in patterns[:2]:

        match = re.search(
            pattern,
            normalized,
            flags=re.IGNORECASE
        )

        if match:

            value = match.group(1)
            unit = match.group(2)

            return f"{value} {unit}"

    # Search normal quantities.
    candidates = []

    for match in re.finditer(
        patterns[2],
        normalized,
        flags=re.IGNORECASE
    ):

        value = match.group(1)
        unit = match.group(2)

        try:
            numeric_value = float(value)
        except ValueError:
            continue

        # Ignore dates such as 2026.
        if numeric_value > 10000:
            continue

        candidates.append(
            (match.start(), value, unit)
        )

    if candidates:

        # Prefer a quantity near "NET".
        for position, value, unit in candidates:

            nearby_text = normalized[
                max(0, position - 60):position
            ]

            if re.search(
                r"\bNET\b|\bWEIGHT\b|\bQTY\b|\bQUANTITY\b",
                nearby_text,
                re.IGNORECASE
            ):
                return f"{value} {unit}"

        # Otherwise use the last reasonable package quantity.
        _, value, unit = candidates[-1]

        return f"{value} {unit}"

    return None


# ============================================================
# MANUFACTURER EXTRACTION
# ============================================================

def extract_manufacturer(text):

    if not text:
        return None

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    manufacturer_keywords = [
        r"MANUFACTURED\s+BY",
        r"MANUFACTURER",
        r"MFG\.?\s*BY",
        r"MADE\s+BY",
        r"MARKETED\s+BY",
        r"MANUFACTURED\s*&?\s*MARKETED\s+BY"
    ]

    # First: keyword and company on same line.
    for index, line in enumerate(lines):

        for keyword in manufacturer_keywords:

            pattern = (
                rf"(?:{keyword})"
                r"\s*[:\-]?\s*(.*)"
            )

            match = re.search(
                pattern,
                line,
                flags=re.IGNORECASE
            )

            if match:

                value = match.group(1).strip()

                # Remove obvious OCR punctuation.
                value = re.sub(
                    r"^[\s:,\-]+|[\s,;.\-]+$",
                    "",
                    value
                )

                if len(value) >= 3:
                    return value

                # Company name may be on the next line.
                if index + 1 < len(lines):

                    next_line = lines[index + 1].strip()

                    if len(next_line) >= 3:
                        return next_line

    # Second: keyword may be split across OCR lines.
    for index, line in enumerate(lines):

        if re.search(
            r"MANUFACTURED|MANUFACTURER|MFG|MARKETED",
            line,
            re.IGNORECASE
        ):

            combined = line

            if index + 1 < len(lines):
                combined += " " + lines[index + 1]

            match = re.search(
                r"(?:MANUFACTURED|MANUFACTURER|MFG|MARKETED)"
                r".{0,15}?"
                r"(?:BY)?\s*[:\-]?\s*(.{3,120})",
                combined,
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

    if not text:
        return None

    lines = text.splitlines()

    ignored_patterns = [
        r"\bMRP\b",
        r"M\.R\.P",
        r"MAXIMUM\s+RETAIL",
        r"\bNET\b",
        r"\bQUANTITY\b",
        r"\bQTY\b",
        r"\bWEIGHT\b",
        r"MANUFACTURED",
        r"MANUFACTURER",
        r"MARKETED\s+BY",
        r"\bBATCH\b",
        r"\bBATCH\s*NO",
        r"\bBARCODE\b",
        r"\bEXPIRY\b",
        r"\bEXPIRES\b",
        r"\bPACKED\b",
        r"\bBEST\s+BEFORE\b",
        r"\bINGREDIENTS\b",
        r"\bDIRECTIONS\b",
        r"\bHOW\s+TO\s+USE\b",
        r"\bCAUTION\b",
        r"\bWARNING\b",
        r"\bSTORAGE\b"
    ]

    candidates = []

    for index, line in enumerate(lines):

        line = line.strip()

        if not line:
            continue

        cleaned = re.sub(
            r"[^A-Za-z0-9₹&().,\- ]",
            "",
            line
        ).strip()

        if len(cleaned) < 4:
            continue

        lower_line = cleaned.lower()

        # Ignore technical information.
        if any(
            re.search(
                pattern,
                lower_line,
                re.IGNORECASE
            )
            for pattern in ignored_patterns
        ):
            continue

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

        # Ignore barcode-like lines.
        if numbers >= 6:
            continue

        # Ignore very long paragraphs.
        if len(cleaned) > 100:
            continue

        candidates.append(cleaned)

    if not candidates:
        return None

    # Product names are commonly near the beginning of OCR text.
    return candidates[0]


# ============================================================
# PACKAGE INFORMATION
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

    # Product Name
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

    # MRP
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

    # Net Quantity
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

    # Manufacturer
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
    # OCR RESULT CHECK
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
            },

            "confidence_score": 0
        }

    # --------------------------------------------------------
    # EXTRACT PACKAGE INFORMATION
    # --------------------------------------------------------

    package_info = extract_package_information(
        cleaned_text
    )

    # --------------------------------------------------------
    # VALIDATE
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