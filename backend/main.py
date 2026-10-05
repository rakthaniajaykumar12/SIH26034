import os
import re

import cv2
import numpy as np
import pytesseract

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware


# ============================================================
# TESSERACT CONFIGURATION
# ============================================================

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="Smart Package Compliance Checker",
    description="Legal Metrology Compliance Checker",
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
# ROOT
# ============================================================

@app.get("/")
def root():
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

def preprocess_image(image_bytes):
    """
    Prepare uploaded package image for OCR.
    """

    image_array = np.frombuffer(
        image_bytes,
        np.uint8
    )

    image = cv2.imdecode(
        image_array,
        cv2.IMREAD_COLOR
    )

    if image is None:
        raise ValueError("Could not read image")

    # Resize very large images
    height, width = image.shape[:2]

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

    # Convert to grayscale
    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    # Reduce noise
    gray = cv2.GaussianBlur(
        gray,
        (3, 3),
        0
    )

    # Improve contrast
    processed = cv2.threshold(
        gray,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )[1]

    return processed


# ============================================================
# OCR
# ============================================================

def perform_ocr(processed_image):
    """
    OCR with automatic orientation detection.

    Tries:
    0 degree
    90 degree clockwise
    180 degree
    90 degree counter-clockwise
    """

    def run_ocr(
        image,
        config="--oem 3 --psm 6"
    ):

        text = pytesseract.image_to_string(
            image,
            config=config,
            lang="eng"
        )

        return text.strip()


    def score_text(text):

        if not text:
            return 0

        lower = text.lower()

        keywords = [
            "mrp",
            "net quantity",
            "net qty",
            "manufactured",
            "manufactured by",
            "marketed",
            "marketed by",
            "packed",
            "batch",
            "best before",
            "expiry",
            "quantity",
            "water",
            "juice",
            "milk",
            "drink",
            "ml",
            "kg",
            "fssai",
            "rs"
        ]

        score = 0

        for keyword in keywords:

            if keyword in lower:
                score += 2

        characters = len(
            re.sub(
                r"[^A-Za-z0-9]",
                "",
                text
            )
        )

        if characters >= 20:
            score += 2

        if characters >= 50:
            score += 2

        if characters >= 100:
            score += 2

        return score


    # --------------------------------------------------------
    # ORIGINAL ORIENTATION
    # --------------------------------------------------------

    best_text = run_ocr(
        processed_image
    )

    best_score = score_text(
        best_text
    )


    # --------------------------------------------------------
    # ROTATED IMAGES
    # --------------------------------------------------------

    rotations = [

        cv2.rotate(
            processed_image,
            cv2.ROTATE_90_CLOCKWISE
        ),

        cv2.rotate(
            processed_image,
            cv2.ROTATE_180
        ),

        cv2.rotate(
            processed_image,
            cv2.ROTATE_90_COUNTERCLOCKWISE
        )
    ]


    for rotated_image in rotations:

        rotated_text = run_ocr(
            rotated_image
        )

        rotated_score = score_text(
            rotated_text
        )

        if rotated_score > best_score:

            best_text = rotated_text
            best_score = rotated_score


    # --------------------------------------------------------
    # FALLBACK OCR
    # --------------------------------------------------------

    if len(
        re.sub(
            r"[^A-Za-z0-9]",
            "",
            best_text
        )
    ) < 15:

        fallback_text = run_ocr(
            processed_image,
            "--oem 3 --psm 11"
        )

        if len(
            fallback_text
        ) > len(best_text):

            best_text = fallback_text


    return best_text


# ============================================================
# TEXT CLEANING
# ============================================================

def clean_text(text):

    if not text:
        return ""

    text = text.replace(
        "\r",
        "\n"
    )

    # Remove excessive spaces
    text = re.sub(
        r"[ \t]+",
        " ",
        text
    )

    # Remove excessive blank lines
    text = re.sub(
        r"\n+",
        "\n",
        text
    )

    return text.strip()


def lines_from_text(text):

    return [
        line.strip()
        for line in text.split("\n")
        if line.strip()
    ]


# ============================================================
# PRODUCT NAME
# ============================================================

def extract_product_name(text):

    lines = lines_from_text(text)

    # Strong labelled patterns
    patterns = [

        r"(?:product\s*name|product)\s*[:\-]\s*(.+)",

        r"(?:name)\s*[:\-]\s*(.+)"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            value = match.group(1).strip()

            if is_valid_product_name(value):

                return value


    # Words that should not be treated as product names
    invalid_phrases = [

        "no added sugar",
        "sugar free",
        "zero sugar",
        "low fat",
        "low calorie",
        "best before",
        "use before",
        "expiry",
        "mrp",
        "net quantity",
        "net qty",
        "manufactured by",
        "marketed by",
        "batch",
        "fssai",
        "ingredients",
        "nutrition"
    ]


    candidates = []


    for line in lines:

        cleaned = line.strip()

        if len(cleaned) < 3:
            continue

        if len(cleaned) > 60:
            continue

        lower = cleaned.lower()

        if any(
            phrase in lower
            for phrase in invalid_phrases
        ):
            continue

        alpha_count = sum(
            c.isalpha()
            for c in cleaned
        )

        if alpha_count < 3:
            continue

        # Skip dates
        if re.search(
            r"\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}",
            cleaned
        ):
            continue

        # Skip MRP lines
        if re.search(
            r"\bmrp\b",
            lower
        ):
            continue

        candidates.append(
            cleaned
        )


    # Prefer common product words
    product_keywords = [

        "water",
        "juice",
        "drink",
        "milk",
        "oil",
        "biscuit",
        "cookie",
        "chocolate",
        "snack",
        "rice",
        "flour",
        "tea",
        "coffee",
        "shampoo",
        "soap",
        "cream",
        "paste",
        "food"
    ]


    for candidate in candidates:

        lower = candidate.lower()

        if any(
            word in lower
            for word in product_keywords
        ):

            return candidate


    if candidates:

        return candidates[0]


    return None


def is_valid_product_name(value):

    if not value:
        return False

    lower = value.lower()

    bad_terms = [

        "best before",
        "use before",
        "expiry",
        "mrp",
        "net quantity",
        "manufactured by",
        "marketed by",
        "no added sugar",
        "ingredients"
    ]

    if any(
        term in lower
        for term in bad_terms
    ):
        return False

    alpha_count = sum(
        c.isalpha()
        for c in value
    )

    return alpha_count >= 3


# ============================================================
# MRP
# ============================================================

def extract_mrp(text):

    patterns = [

        r"mrp\s*(?:rs\.?|₹)?\s*[:\-]?\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d{1,2})?)",

        r"maximum\s*retail\s*price\s*(?:rs\.?|₹)?\s*[:\-]?\s*(\d+(?:\.\d{1,2})?)",

        r"max\.?\s*retail\s*price\s*(?:rs\.?|₹)?\s*[:\-]?\s*(\d+(?:\.\d{1,2})?)"
    ]


    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            value = match.group(1)

            return "₹" + value


    # Line-by-line MRP search
    for line in lines_from_text(text):

        lower = line.lower()

        if "mrp" not in lower:
            continue

        match = re.search(
            r"(?:₹|rs\.?|mrp)?\s*(\d+(?:\.\d{1,2})?)",
            line,
            re.IGNORECASE
        )

        if match:

            number = match.group(1)

            try:

                amount = float(number)

                if 1 <= amount <= 100000:

                    return "₹" + number

            except ValueError:
                pass


    return None


# ============================================================
# NET QUANTITY
# ============================================================

def extract_net_quantity(text):

    labelled_pattern = (
        r"(?:net\s*(?:quantity|qty)|net\s*content)"
        r"\s*[:\-]?\s*"
        r"(\d+(?:\.\d+)?)"
        r"\s*(kg|g|mg|l|ml)"
    )


    match = re.search(
        labelled_pattern,
        text,
        re.IGNORECASE
    )

    if match:

        return (
            f"{match.group(1)} "
            f"{match.group(2)}"
        )


    # General quantity detection
    for line in lines_from_text(text):

        match = re.search(
            r"\b(\d+(?:\.\d+)?)\s*(kg|g|mg|l|ml)\b",
            line,
            re.IGNORECASE
        )

        if match:

            number = match.group(1)

            unit = match.group(2).lower()

            # Avoid dates
            if "/" in line:
                continue

            return (
                f"{number} {unit}"
            )


    return None


# ============================================================
# MANUFACTURER
# ============================================================

def extract_manufacturer(text):

    lines = lines_from_text(text)

    patterns = [

        r"(?:manufactured\s*by|manufactured\s*&\s*marketed\s*by|manufactured\s+and\s+marketed\s+by)\s*[:\-]?\s*(.+)",

        r"(?:marketed\s*by)\s*[:\-]?\s*(.+)",

        r"(?:packed\s*by|packed\s*&\s*marketed\s*by)\s*[:\-]?\s*(.+)",

        r"(?:manufactured\s*for)\s*[:\-]?\s*(.+)"
    ]


    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            value = match.group(1).strip()

            value = clean_manufacturer(
                value
            )

            if value:

                return value


    # Check individual lines
    for index, line in enumerate(lines):

        lower = line.lower()

        keywords = [

            "manufactured by",

            "marketed by",

            "packed by",

            "manufactured & marketed by",

            "manufactured and marketed by"
        ]


        if any(
            keyword in lower
            for keyword in keywords
        ):

            after = re.sub(
                r".*?(manufactured\s*by|marketed\s*by|packed\s*by)",
                "",
                line,
                flags=re.IGNORECASE
            ).strip(" :-")


            if after:

                value = clean_manufacturer(
                    after
                )

                if value:

                    return value


            if index + 1 < len(lines):

                next_line = clean_manufacturer(
                    lines[index + 1]
                )

                if next_line:

                    return next_line


    return None


def clean_manufacturer(value):

    if not value:
        return None

    value = value.strip()

    bad_terms = [

        "best before",
        "use before",
        "expiry",
        "expires",
        "expiry date",
        "mrp",
        "net quantity",
        "net qty",
        "batch"
    ]

    lower = value.lower()

    if any(
        term in lower
        for term in bad_terms
    ):
        return None


    # Reject date-only values
    if re.fullmatch(
        r"[\s\-:]*\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}[\s\-:]*",
        value
    ):
        return None


    alpha_count = sum(
        c.isalpha()
        for c in value
    )

    if alpha_count < 3:
        return None


    return value


# ============================================================
# BATCH NUMBER
# ============================================================

def extract_batch_number(text):

    patterns = [

        r"(?:batch\s*(?:no|number|code)?|lot\s*(?:no|number)?)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,})"
    ]


    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            value = match.group(1).strip()

            if re.fullmatch(
                r"\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}",
                value
            ):
                continue

            return value


    return None


# ============================================================
# EXPIRY / BEST BEFORE
# ============================================================

def extract_expiry_date(text):

    patterns = [

        r"(?:best\s*before|use\s*before|expiry\s*date|exp\.?\s*date|expires?)\s*[:\-]?\s*([0-9]{1,2}[\/\-][0-9]{1,2}[\/\-][0-9]{2,4})",

        r"(?:best\s*before|use\s*before|expiry\s*date|exp\.?\s*date|expires?)\s*[:\-]?\s*([0-9]{1,2}[\/\-][A-Za-z]{3,9}[\/\-][0-9]{2,4})"
    ]


    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            return match.group(1)


    return None


# ============================================================
# EXTRACT ALL INFORMATION
# ============================================================

def extract_information(text):

    product_name = extract_product_name(
        text
    )

    mrp = extract_mrp(
        text
    )

    net_quantity = extract_net_quantity(
        text
    )

    manufacturer = extract_manufacturer(
        text
    )

    batch_number = extract_batch_number(
        text
    )

    expiry_date = extract_expiry_date(
        text
    )


    return {

        "product_name": product_name,

        "mrp": mrp,

        "net_quantity": net_quantity,

        "manufacturer": manufacturer,

        "manufacturer_details": manufacturer,

        "batch_number": batch_number,

        "expiry_date": expiry_date
    }


# ============================================================
# COMPLIANCE CHECK
# ============================================================

def create_compliance_result(info):

    checks = []


    # --------------------------------------------------------
    # PRODUCT NAME
    # --------------------------------------------------------

    if info.get("product_name"):

        checks.append({

            "field": "Product Name",

            "status": "PASS",

            "message": "Product Name detected"
        })

    else:

        checks.append({

            "field": "Product Name",

            "status": "FAIL",

            "message": "Product Name not detected"
        })


    # --------------------------------------------------------
    # MRP
    # --------------------------------------------------------

    if info.get("mrp"):

        checks.append({

            "field": "MRP",

            "status": "PASS",

            "message": "MRP detected"
        })

    else:

        checks.append({

            "field": "MRP",

            "status": "FAIL",

            "message": "MRP not detected"
        })


    # --------------------------------------------------------
    # NET QUANTITY
    # --------------------------------------------------------

    if info.get("net_quantity"):

        checks.append({

            "field": "Net Quantity",

            "status": "PASS",

            "message": "Net Quantity detected"
        })

    else:

        checks.append({

            "field": "Net Quantity",

            "status": "FAIL",

            "message": "Net Quantity not detected"
        })


    # --------------------------------------------------------
    # MANUFACTURER
    # --------------------------------------------------------

    if info.get("manufacturer"):

        checks.append({

            "field": "Manufacturer Details",

            "status": "PASS",

            "message": "Manufacturer Details detected"
        })

    else:

        checks.append({

            "field": "Manufacturer Details",

            "status": "FAIL",

            "message": "Manufacturer Details not detected"
        })


    # --------------------------------------------------------
    # CALCULATE SCORE
    # --------------------------------------------------------

    passed_checks = sum(

        1
        for check in checks
        if check["status"] == "PASS"
    )


    total_checks = len(
        checks
    )


    percentage = round(

        (passed_checks / total_checks) * 100
    )


    if passed_checks == total_checks:

        status = "COMPLIANT"

    else:

        status = "NON-COMPLIANT"


    missing_fields = [

        check["field"]
        for check in checks
        if check["status"] == "FAIL"
    ]


    return {

        "checks": checks,

        "compliance_percentage": percentage,

        "status": status,

        "passed_checks": passed_checks,

        "total_checks": total_checks,

        "missing_fields": missing_fields
    }


# ============================================================
# CHECK PACKAGE ENDPOINT
# ============================================================

@app.post("/check")
async def check_package(
    file: UploadFile = File(...)
):

    try:

        # ----------------------------------------------------
        # READ IMAGE
        # ----------------------------------------------------

        image_bytes = await file.read()


        if not image_bytes:

            return {

                "success": False,

                "message": "Empty image uploaded"
            }


        # ----------------------------------------------------
        # PREPROCESS IMAGE
        # ----------------------------------------------------

        processed_image = preprocess_image(
            image_bytes
        )


        # ----------------------------------------------------
        # OCR
        # ----------------------------------------------------

        ocr_text = perform_ocr(
            processed_image
        )


        # ----------------------------------------------------
        # CLEAN OCR TEXT
        # ----------------------------------------------------

        ocr_text = clean_text(
            ocr_text
        )


        # ----------------------------------------------------
        # EXTRACT INFORMATION
        # ----------------------------------------------------

        information = extract_information(
            ocr_text
        )


        # ----------------------------------------------------
        # COMPLIANCE VALIDATION
        # ----------------------------------------------------

        validation = create_compliance_result(
            information
        )


        # ----------------------------------------------------
        # RETURN RESULT
        # ----------------------------------------------------

        return {

            "success": True,

            "filename": file.filename,

            "ocr_text": ocr_text,

            "extracted_information": information,

            "validation": validation
        }


    except Exception as e:

        return {

            "success": False,

            "filename": file.filename,

            "message": str(e)
        }


# ============================================================
# END
# ============================================================