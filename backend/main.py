import os
import re
import time
import asyncio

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
    version="1.0",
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
async def root():
    return {
        "message": "Smart Package Compliance Checker Backend is Running!"
    }


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
async def health():
    return {
        "status": "OK"
    }


# ============================================================
# RESIZE IMAGE
# ============================================================

def resize_image(image, max_dimension=1400):
    """
    Resize large images so OCR remains fast.
    """

    height, width = image.shape[:2]

    largest = max(height, width)

    if largest <= max_dimension:
        return image

    scale = max_dimension / largest

    new_width = int(width * scale)
    new_height = int(height * scale)

    return cv2.resize(
        image,
        (new_width, new_height),
        interpolation=cv2.INTER_AREA
    )


# ============================================================
# ROTATE IMAGE
# ============================================================

def rotate_image(image, angle):
    """
    Rotate image.
    """

    if angle == 0:
        return image

    if angle == 90:
        return cv2.rotate(
            image,
            cv2.ROTATE_90_CLOCKWISE
        )

    if angle == 180:
        return cv2.rotate(
            image,
            cv2.ROTATE_180
        )

    if angle == 270:
        return cv2.rotate(
            image,
            cv2.ROTATE_90_COUNTERCLOCKWISE
        )

    return image


# ============================================================
# OCR ORIENTATION SCORE
# ============================================================

def orientation_score(image):
    """
    Performs a SMALL and FAST OCR scan.

    This is NOT the final OCR.

    It is only used to determine which direction
    contains the most readable package text.
    """

    height, width = image.shape[:2]

    max_dimension = 650

    if max(height, width) > max_dimension:

        scale = max_dimension / max(height, width)

        image = cv2.resize(
            image,
            (
                int(width * scale),
                int(height * scale)
            ),
            interpolation=cv2.INTER_AREA
        )

    # Grayscale
    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    # Improve contrast
    gray = cv2.normalize(
        gray,
        None,
        0,
        255,
        cv2.NORM_MINMAX
    )

    try:

        data = pytesseract.image_to_data(
            gray,
            config="--oem 3 --psm 11",
            lang="eng",
            output_type=pytesseract.Output.DICT
        )

        total_confidence = 0
        confidence_count = 0

        readable_words = 0
        useful_words = 0
        useful_numbers = 0

        keywords = [
            "mrp",
            "price",
            "net",
            "quantity",
            "qty",
            "product",
            "manufacturer",
            "manufactured",
            "manufacturing",
            "ingredients",
            "batch",
            "expiry",
            "expire",
            "best",
            "before",
            "packed",
            "packaged",
            "marketed",
            "food",
            "beverage",
            "water",
            "natural",
            "private",
            "limited",
            "pvt",
            "ltd",
            "india",
            "contents",
            "volume"
        ]

        for i in range(len(data["text"])):

            raw_text = data["text"][i]

            if raw_text is None:
                continue

            word = raw_text.strip()

            try:
                confidence = float(
                    data["conf"][i]
                )
            except Exception:
                confidence = -1

            if not word:
                continue

            if confidence >= 0:

                total_confidence += confidence
                confidence_count += 1

            # Readable words
            alphabetic = re.sub(
                r"[^A-Za-z]",
                "",
                word
            )

            if len(alphabetic) >= 2:
                readable_words += 1

            # Useful package words
            lower_word = word.lower()

            for keyword in keywords:

                if keyword in lower_word:

                    useful_words += 1
                    break

            # Numbers
            if re.search(
                r"\d",
                word
            ):
                useful_numbers += 1

        if confidence_count == 0:
            return 0

        average_confidence = (
            total_confidence /
            confidence_count
        )

        # Score
        score = 0

        score += average_confidence * 0.45

        score += min(
            readable_words * 2.5,
            30
        )

        score += min(
            useful_words * 12,
            36
        )

        score += min(
            useful_numbers * 2,
            12
        )

        return score

    except Exception as error:

        print(
            f"Orientation OCR error: {error}"
        )

        return 0


# ============================================================
# DETECT IMAGE ORIENTATION
# ============================================================

def detect_orientation(image):
    """
    Tests all four directions using SMALL OCR.

    Only the best direction is sent to the final OCR.

    0   = normal
    90  = clockwise
    180 = upside down
    270 = counter-clockwise
    """

    start = time.time()

    candidates = {
        0: image,
        90: rotate_image(image, 90),
        180: rotate_image(image, 180),
        270: rotate_image(image, 270)
    }

    scores = {}

    for angle, candidate in candidates.items():

        score = orientation_score(
            candidate
        )

        scores[angle] = score

        print(
            f"Orientation {angle}° score: "
            f"{score:.2f}"
        )

    best_angle = max(
        scores,
        key=scores.get
    )

    best_score = scores[best_angle]

    score_values = sorted(
        scores.values(),
        reverse=True
    )

    if len(score_values) >= 2:

        difference = (
            score_values[0] -
            score_values[1]
        )

        if best_score < 15 and difference < 3:
            best_angle = 0

    rotated_image = rotate_image(
        image,
        best_angle
    )

    elapsed = time.time() - start

    print(
        f"Detected orientation: "
        f"{best_angle}°"
    )

    print(
        f"Orientation detection: "
        f"{elapsed:.2f}s"
    )

    return rotated_image, best_angle


# ============================================================
# FINAL OCR
# ============================================================

def perform_ocr(image):
    """
    Final OCR.

    Orientation is detected first.

    Then ONLY ONE full OCR is performed.
    """

    start = time.time()

    # Resize
    image = resize_image(
        image,
        max_dimension=1400
    )

    # Detect orientation
    image, rotation = detect_orientation(
        image
    )

    # Grayscale
    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    # Mild noise reduction
    gray = cv2.GaussianBlur(
        gray,
        (3, 3),
        0
    )

    # Final OCR
    text = pytesseract.image_to_string(
        gray,
        config="--oem 3 --psm 6",
        lang="eng"
    )

    elapsed = time.time() - start

    print(
        f"Final OCR: {elapsed:.2f}s"
    )

    return text, rotation


# ============================================================
# CLEAN OCR TEXT
# ============================================================

def clean_text(text):

    if not text:
        return ""

    text = text.replace(
        "\x0c",
        " "
    )

    lines = []

    for line in text.splitlines():

        line = line.strip()

        if line:
            lines.append(line)

    return "\n".join(lines)


# ============================================================
# PRODUCT NAME
# ============================================================

def extract_product_name(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # Explicit Product Name
    for line in lines:

        if "product name" in line.lower():

            value = re.sub(
                r"product\s*name\s*[:\-]?\s*",
                "",
                line,
                flags=re.I
            ).strip()

            if value:
                return value

    # Coconut Water recognition
    for line in lines:

        lower = line.lower()

        if (
            "coconut" in lower
            and "water" in lower
        ):

            if "natural" in lower:
                return "Coconut Water Natural"

            return "Coconut Water"

    # General product recognition
    ignored = [
        "mrp",
        "price",
        "net quantity",
        "net qty",
        "quantity",
        "manufacturer",
        "manufactured",
        "manufacturing",
        "batch",
        "expiry",
        "best before",
        "ingredients",
        "packed",
        "packaged",
        "marketed"
    ]

    possible = []

    for line in lines:

        letters = re.sub(
            r"[^A-Za-z ]",
            "",
            line
        )

        if len(letters.strip()) < 3:
            continue

        if len(line) > 80:
            continue

        lower = line.lower()

        if any(
            word in lower
            for word in ignored
        ):
            continue

        if len(
            re.findall(
                r"[A-Za-z]",
                line
            )
        ) < 3:
            continue

        possible.append(line)

    if possible:
        return possible[0]

    return None


# ============================================================
# MRP EXTRACTION
# ============================================================

def extract_mrp(text):

    normalized = text

    normalized = re.sub(
        r"M[\s\.\-_]*R[\s\.\-_]*P",
        "MRP",
        normalized,
        flags=re.I
    )

    patterns = [

        r"MRP\s*[:\-]?\s*"
        r"(?:₹|Rs\.?|INR|\$)?\s*"
        r"(\d{1,5}(?:\.\d{1,2})?)",

        r"₹\s*"
        r"(\d{1,5}(?:\.\d{1,2})?)",

        r"Rs\.?\s*"
        r"(\d{1,5}(?:\.\d{1,2})?)",

        r"INR\s*"
        r"(\d{1,5}(?:\.\d{1,2})?)",

        r"\$\s*"
        r"(\d{1,5}(?:\.\d{1,2})?)"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            normalized,
            flags=re.I
        )

        if match:

            try:

                value = float(
                    match.group(1)
                )

                if 1 <= value <= 100000:

                    return f"₹{value:.2f}"

            except Exception:
                pass

    # Fallback
    for line in normalized.splitlines():

        if "mrp" not in line.lower():
            continue

        numbers = re.findall(
            r"\d+(?:\.\d{1,2})?",
            line
        )

        if numbers:

            try:

                value = float(
                    numbers[-1]
                )

                if 1 <= value <= 100000:

                    return f"₹{value:.2f}"

            except Exception:
                pass

    return None


# ============================================================
# NET QUANTITY
# ============================================================

def extract_net_quantity(text):

    explicit_pattern = (
        r"(?:net\s*(?:qty|quantity)|"
        r"net\s*content|"
        r"quantity)"
        r"\s*[:\-]?\s*"
        r"(\d+(?:\.\d+)?)"
        r"\s*"
        r"(ml|mL|L|litre|liter|g|gm|kg)"
    )

    matches = re.findall(
        explicit_pattern,
        text,
        flags=re.I
    )

    for value, unit in matches:

        try:

            number = float(value)

            unit_lower = unit.lower()

            if unit_lower == "ml":
                return f"{number:g} ml"

            if unit_lower == "l":
                return f"{number:g} L"

            if unit_lower in ["g", "gm"]:
                return f"{number:g} g"

            if unit_lower == "kg":
                return f"{number:g} kg"

        except Exception:
            pass

    # General quantity
    general_pattern = (
        r"\b"
        r"(\d+(?:\.\d+)?)"
        r"\s*"
        r"(ml|mL|L|litre|liter|g|gm|kg)"
        r"\b"
    )

    matches = re.findall(
        general_pattern,
        text,
        flags=re.I
    )

    for value, unit in matches:

        try:

            number = float(value)

            if number > 100000:
                continue

            unit_lower = unit.lower()

            if unit_lower == "ml":
                return f"{number:g} ml"

            if unit_lower == "l":
                return f"{number:g} L"

            if unit_lower in ["g", "gm"]:
                return f"{number:g} g"

            if unit_lower == "kg":
                return f"{number:g} kg"

        except Exception:
            pass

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

    # Explicit manufacturer
    for index, line in enumerate(lines):

        lower = line.lower()

        if "manufacturer" in lower:

            value = re.sub(
                r".*manufacturer"
                r"(?:\s+details?)?"
                r"\s*[:\-]?\s*",
                "",
                line,
                flags=re.I
            ).strip()

            if value:
                return value

            if index + 1 < len(lines):
                return lines[index + 1]

    # Manufactured & Marketed by
    for index, line in enumerate(lines):

        lower = line.lower()

        if (
            "manufactured & marketed by" in lower
            or "manufactured and marketed by" in lower
            or "manufactured & marketed" in lower
            or "manufactured and marketed" in lower
        ):

            value = re.sub(
                r".*manufactured\s*(?:&|and)\s*marketed\s*by\s*[:\-]?\s*",
                "",
                line,
                flags=re.I
            ).strip()

            if value and len(value) > 2:
                return value

            # Look at the next few lines for company name
            for next_index in range(
                index + 1,
                min(index + 4, len(lines))
            ):

                candidate = lines[next_index].strip()

                if (
                    candidate
                    and "customer" not in candidate.lower()
                    and "care" not in candidate.lower()
                ):
                    return candidate

    # Known company recognition
    for line in lines:

        lower = line.lower()

        if "storia" in lower:

            # Prefer company-style lines
            if (
                "beverages" in lower
                or "pvt" in lower
                or "limited" in lower
            ):
                return line

    # Pvt Ltd / Limited
    for line in lines:

        lower = line.lower()

        if (
            "pvt. ltd" in lower
            or "pvt ltd" in lower
            or "private limited" in lower
            or "limited" in lower
            or "beverages" in lower
        ):

            if (
                "customer" not in lower
                and "care" not in lower
                and "email" not in lower
            ):
                return line

    return None


# ============================================================
# BATCH NUMBER
# ============================================================

def extract_batch(text):

    patterns = [

        r"(?:batch\s*no|"
        r"batch\s*number|"
        r"batch|lot)"
        r"\s*[:\-]?\s*"
        r"(?:no\.?\s*)?"
        r"([A-Z0-9\/\-]+)"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            flags=re.I
        )

        if match:

            value = match.group(1).strip()

            # Avoid OCR returning only "No"
            if value.lower() == "no":
                continue

            return value

    return None


# ============================================================
# EXPIRY
# ============================================================

def extract_expiry(text):

    patterns = [

        # DD/MM/YYYY
        r"(?:expiry|exp|best\s*before)"
        r"\s*[:\-]?\s*"
        r"([0-9]{1,2}"
        r"[\/\-]"
        r"[0-9]{1,2}"
        r"[\/\-]"
        r"[0-9]{2,4})",

        # MM/YYYY
        r"(?:expiry|exp|best\s*before)"
        r"\s*[:\-]?\s*"
        r"([0-9]{1,2}"
        r"[\/\-]"
        r"[0-9]{2,4})",

        # Month YYYY
        r"(?:expiry|exp|best\s*before)"
        r"\s*[:\-]?\s*"
        r"([A-Za-z]{3,9}"
        r"\s*"
        r"[0-9]{2,4})"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            flags=re.I
        )

        if match:

            return match.group(1).strip()

    return None


# ============================================================
# COMPLIANCE
# ============================================================

def check_compliance(
    product_name,
    mrp,
    net_quantity,
    manufacturer
):

    checks = {

        "Product Name": bool(
            product_name
        ),

        "MRP": bool(
            mrp
        ),

        "Net Quantity": bool(
            net_quantity
        ),

        "Manufacturer Details": bool(
            manufacturer
        )
    }

    passed = sum(
        1
        for value in checks.values()
        if value
    )

    total = len(checks)

    percentage = int(
        (passed / total) * 100
    )

    if percentage == 100:
        status = "COMPLIANT"
    else:
        status = "NON-COMPLIANT"

    return (
        checks,
        passed,
        total,
        percentage,
        status
    )


# ============================================================
# BLOCKING IMAGE PROCESSING
# ============================================================
# IMPORTANT:
# OpenCV + Tesseract are blocking operations.
# We run this function inside asyncio.to_thread()
# so FastAPI remains responsive.
# ============================================================

def process_package(image):

    request_start = time.time()

    print()
    print("=" * 60)
    print("NEW PACKAGE CHECK")
    print("=" * 60)

    print(
        f"Image size: "
        f"{image.shape[1]} x "
        f"{image.shape[0]}"
    )

    # --------------------------------------------------------
    # OCR
    # --------------------------------------------------------

    raw_text, rotation = perform_ocr(
        image
    )

    raw_text = clean_text(
        raw_text
    )

    print()
    print("OCR TEXT:")
    print("-" * 40)
    print(raw_text)
    print("-" * 40)

    # --------------------------------------------------------
    # EXTRACT INFORMATION
    # --------------------------------------------------------

    product_name = extract_product_name(
        raw_text
    )

    mrp = extract_mrp(
        raw_text
    )

    net_quantity = extract_net_quantity(
        raw_text
    )

    manufacturer = extract_manufacturer(
        raw_text
    )

    batch = extract_batch(
        raw_text
    )

    expiry = extract_expiry(
        raw_text
    )

    # --------------------------------------------------------
    # COMPLIANCE
    # --------------------------------------------------------

    (
        checks,
        passed,
        total,
        percentage,
        status
    ) = check_compliance(
        product_name,
        mrp,
        net_quantity,
        manufacturer
    )

    total_time = (
        time.time()
        - request_start
    )

    # --------------------------------------------------------
    # PRINT RESULT
    # --------------------------------------------------------

    print()
    print("RESULT")
    print("-" * 40)

    print(
        f"Rotation: {rotation}°"
    )

    print(
        f"Product Name: "
        f"{product_name}"
    )

    print(
        f"MRP: {mrp}"
    )

    print(
        f"Net Quantity: "
        f"{net_quantity}"
    )

    print(
        f"Manufacturer: "
        f"{manufacturer}"
    )

    print(
        f"Batch: {batch}"
    )

    print(
        f"Expiry: {expiry}"
    )

    print(
        f"Compliance: "
        f"{percentage}%"
    )

    print(
        f"Status: {status}"
    )

    print(
        f"TOTAL TIME: "
        f"{total_time:.2f}s"
    )

    print("=" * 60)
    print()

    # --------------------------------------------------------
    # JSON RESPONSE
    # --------------------------------------------------------

    return {

        "success": True,

        "product_name": product_name,

        "mrp": mrp,

        "net_quantity": net_quantity,

        "manufacturer": manufacturer,

        "batch": batch,

        "expiry": expiry,

        "rotation": rotation,

        "compliance": {

            "percentage": percentage,

            "passed": passed,

            "total": total,

            "status": status,

            "checks": checks
        },

        "ocr_text": raw_text,

        "processing_time": round(
            total_time,
            2
        )
    }


# ============================================================
# ASYNC CHECK PACKAGE API
# ============================================================

@app.post("/check")
async def check_package(
    file: UploadFile = File(...)
):

    try:

        # ----------------------------------------------------
        # READ IMAGE ASYNC
        # ----------------------------------------------------

        contents = await file.read()

        if not contents:

            return {
                "success": False,
                "error": "Empty image uploaded"
            }

        # ----------------------------------------------------
        # DECODE IMAGE
        # ----------------------------------------------------

        image_array = np.frombuffer(
            contents,
            np.uint8
        )

        image = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if image is None:

            return {
                "success": False,
                "error": "Unable to read image"
            }

        # ----------------------------------------------------
        # RUN BLOCKING OCR IN BACKGROUND THREAD
        # ----------------------------------------------------
        #
        # This is the important async change.
        #
        # Tesseract/OpenCV can take time.
        # asyncio.to_thread() prevents them from blocking
        # FastAPI's event loop.
        # ----------------------------------------------------

        result = await asyncio.to_thread(
            process_package,
            image
        )

        return result

    except Exception as error:

        print()
        print(
            f"ERROR: {error}"
        )

        return {

            "success": False,

            "error": str(error)
        }


# ============================================================
# RUN WITH:
#
# python -m uvicorn main:app --reload
#
# OR:
#
# .\venv\Scripts\python.exe -m uvicorn main:app --reload
# ============================================================