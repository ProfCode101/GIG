import io
import os
import re
from PIL import Image
import subprocess
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from io import BytesIO
from os import getenv
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Timer
from uuid import UUID, uuid4

from cryptography.fernet import Fernet
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.verification.models import ConfirmedNid
from app.modules.verification.schema import ConfirmNidInput, FaceComparison, NidStatus, VerificationFailure, VerificationStatus

MAX_IMAGE_BYTES = 5 * 1024 * 1024
FACE_THRESHOLD = 0.363
ATTEMPT_TTL = timedelta(minutes=15)
DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
NUMBER_RUN = r"[0-9]+(?:[ \t-]+[0-9]+)*"
NID_LABEL = (
    r"(?:\b(?:national[ \t]+id|n[. \t]*i[. \t]*d|id)(?:[ \t]*(?:no\.?|number))?\b"
    r"|জাতীয়[ \t]+পরিচয়পত্র[ \t]+নম্বর|আইডি[ \t]*নম্বর)"
)
DOB_LABEL = r"(?:\bdate[ \t]+of[ \t]+birth\b|\bd\.?[ \t]*o\.?[ \t]*b\b|জন্ম[ \t]*তারিখ)"
FATHER_LABEL = r"(?:father(?:['’]?s)?(?:[ \t]+name)?|পিতা(?:র[ \t]+নাম)?)"
MOTHER_LABEL = r"(?:mother(?:['’]?s)?(?:[ \t]+name)?|মাতা(?:র[ \t]+নাম)?)"
FIELD_LABELS = f"(?:{FATHER_LABEL}|{MOTHER_LABEL}|{NID_LABEL}|{DOB_LABEL}|name|নাম)"
FIELD_BOUNDARY = r"(?=[ \t.:：ঃ#-]|$)"
LABEL_SEPARATOR = r"[ \t.:：ঃ#-]*(?:\n[ \t]*)?"
DATE_VALUE = (
    r"(?<![0-9])(?:[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2]"
    r"|[0-9]{1,2}[-./][0-9]{1,2}[-./][0-9]{4}"
    r"|[0-9]{1,2}[ \t-]+[A-Za-z]{3,9}[ \t-]+[0-9]{4})(?![0-9])"
)


class InvalidImage(ValueError):
    pass


class InvalidDocument(ValueError):
    pass


class ProcessorUnavailable(RuntimeError):
    pass


class SubmissionMissing(LookupError):
    pass


class SubmissionConflict(RuntimeError):
    pass


@dataclass
class Submission:
    id: UUID
    expires_at: datetime
    nid_status: NidStatus
    nid_confirmed: bool = False
    face_matched: bool | None = None
    liveliness_passed: bool | None = None
    face_revision: int = 0
    timer: Timer | None = None


class VerificationStore:
    """Short-lived demo state and re-encoded portraits, local to one API process."""

    def __init__(self):
        self._directory = TemporaryDirectory(prefix="trustgig-verification-")
        self._submissions: dict[UUID, Submission] = {}
        self._lock = Lock()

    def _portrait(self, user_id: UUID) -> Path:
        return Path(self._directory.name) / f"temp_{user_id}_nid.png"

    def _expire(self, now: datetime) -> None:
        for user_id, attempt in list(self._submissions.items()):
            if now >= attempt.expires_at:
                self._portrait(user_id).unlink(missing_ok=True)
                if attempt.timer:
                    attempt.timer.cancel()
                del self._submissions[user_id]

    def _expire_later(self) -> None:
        with self._lock:
            self._expire(datetime.now(timezone.utc))

    def _require(self, user_id: UUID, submission_id: UUID) -> Submission:
        self._expire(datetime.now(timezone.utc))
        attempt = self._submissions.get(user_id)
        if attempt is None or attempt.id != submission_id:
            raise SubmissionMissing("Verification submission is missing or expired")
        return attempt

    def start(self, user_id: UUID, portrait: bytes | None) -> UUID:
        with self._lock:
            now = datetime.now(timezone.utc)
            self._expire(now)
            attempt = Submission(uuid4(), now + ATTEMPT_TTL, "invalid" if portrait is None else "ocr_only")
            image = self._portrait(user_id)
            if portrait is None:
                image.unlink(missing_ok=True)
            else:
                staging = image.with_suffix(".partial")
                try:
                    staging.write_bytes(portrait)
                    staging.replace(image)
                finally:
                    staging.unlink(missing_ok=True)
            previous = self._submissions.get(user_id)
            if previous and previous.timer:
                previous.timer.cancel()
            self._submissions[user_id] = attempt
            attempt.timer = Timer(ATTEMPT_TTL.total_seconds(), self._expire_later)
            attempt.timer.daemon = True
            attempt.timer.start()
            return attempt.id

    def confirm_nid(self, db: Session, user_id: UUID, data: ConfirmNidInput) -> None:
        with self._lock:
            attempt = self._require(user_id, data.submission_id)
            if attempt.nid_status != "ocr_only":
                raise SubmissionConflict("Analyze a valid NID image before confirming its details.")
            save_confirmed_nid(db, user_id, data)
            attempt.nid_confirmed = True

    def begin_face(self, user_id: UUID, submission_id: UUID) -> tuple[bytes, int]:
        with self._lock:
            attempt = self._require(user_id, submission_id)
            image = self._portrait(user_id)
            if not image.is_file():
                raise SubmissionConflict("Portrait was removed. Analyze the card again.")
            if not attempt.nid_confirmed:
                raise SubmissionConflict("Confirm your NID details before the face check.")
            attempt.face_revision += 1
            attempt.face_matched = attempt.liveliness_passed = None
            return image.read_bytes(), attempt.face_revision

    def save_face(self, user_id: UUID, submission_id: UUID, revision: int, matched: bool) -> None:
        with self._lock:
            attempt = self._require(user_id, submission_id)
            if attempt.face_revision != revision:
                raise SubmissionConflict("A newer face check has started")
            attempt.face_matched = matched

    def save_liveliness(self, user_id: UUID, submission_id: UUID, revision: int, passed: bool) -> None:
        with self._lock:
            attempt = self._require(user_id, submission_id)
            if not self._portrait(user_id).is_file():
                raise SubmissionConflict("This verification submission is complete")
            if attempt.face_revision != revision:
                raise SubmissionConflict("A newer face check has started")
            if attempt.face_matched is not True:
                raise SubmissionConflict("A successful face check is required first")
            attempt.liveliness_passed = passed

    @staticmethod
    def _demo_verified(attempt: Submission | None, email_verified: bool) -> bool:
        if getenv("VERIFICATION_DEMO_AUTO_VERIFY") != "1":  # [rabeya] an admin approves verification now
            return False
        return bool(email_verified and attempt and attempt.face_matched and attempt.liveliness_passed)

    def is_demo_verified(self, user_id: UUID, *, email_verified: bool) -> bool:
        with self._lock:
            self._expire(datetime.now(timezone.utc))
            return self._demo_verified(self._submissions.get(user_id), email_verified)

    def status(
        self, user_id: UUID, *, email_verified: bool, account_verified: bool
    ) -> VerificationStatus:
        with self._lock:
            self._expire(datetime.now(timezone.utc))
            attempt = self._submissions.get(user_id)
            demo_verified = self._demo_verified(attempt, email_verified)
            succeeded = account_verified or demo_verified
            if succeeded:
                self._portrait(user_id).unlink(missing_ok=True)

            reasons: list[VerificationFailure] = []
            if attempt and not succeeded:
                if attempt.nid_status == "invalid":
                    reasons.append("invalid_nid")
                if attempt.face_matched is False:
                    reasons.append("face_mismatch")
                if attempt.liveliness_passed is False:
                    reasons.append("liveliness_failed")

            return VerificationStatus(
                submission_id=attempt.id if attempt else None,
                email_verified=email_verified,
                nid_status=attempt.nid_status if attempt else "not_submitted",
                nid_confirmed=bool(attempt and attempt.nid_confirmed),
                face_matched=attempt.face_matched if attempt else None,
                liveliness_passed=attempt.liveliness_passed if attempt else None,
                demo_verified=demo_verified,
                account_verified=account_verified,
                status="succeeded" if succeeded else "failed" if reasons else "pending",
                fail_reasons=reasons,
            )


verification_store = VerificationStore()


def save_confirmed_nid(db: Session, user_id: UUID, data: ConfirmNidInput) -> None:
    key = getenv("NID_DATA_ENCRYPTION_KEY")
    try:
        cipher = Fernet((key or "").encode())
    except ValueError as exc:
        raise ProcessorUnavailable("NID details storage is not configured.") from exc

    details = data.model_dump_json(exclude={"submission_id"}).encode()
    statement = insert(ConfirmedNid).values(
        user_id=user_id,
        submission_id=data.submission_id,
        details_encrypted=cipher.encrypt(details),
    )
    db.execute(statement.on_conflict_do_update(
        index_elements=[ConfirmedNid.user_id],
        set_={
            "submission_id": statement.excluded.submission_id,
            "details_encrypted": statement.excluded.details_encrypted,
            "updated_at": func.now(),
        },
    ))
    db.commit()


def decode_image(payload: bytes):
    import cv2
    import numpy as np
    from PIL import Image, ImageOps

    try:
        with Image.open(BytesIO(payload)) as source:
            if source.format not in {"JPEG", "PNG", "WEBP"}:
                raise InvalidImage("Use a JPEG, PNG or WebP image")
            if source.width * source.height > 16_000_000 or getattr(source, "n_frames", 1) != 1:
                raise InvalidImage("Upload a still image of at most 16 megapixels")
            rgb = np.asarray(ImageOps.exif_transpose(source).convert("RGB"))
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        if isinstance(exc, InvalidImage):
            raise
        raise InvalidImage("The upload could not be decoded as an image") from exc
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _png(image) -> bytes:
    import cv2

    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise InvalidImage("Could not encode the image")
    return encoded.tobytes()


logger = logging.getLogger(__name__)


def _ocr(card, *, languages: str | None = None) -> str:
    image = _png(card)

    # Downscale to limit Tesseract memory and CPU usage
    img = Image.open(io.BytesIO(image))
    max_size = 1200

    if max(img.size) > max_size:
        ratio = max_size / max(img.size)
        img = img.resize(
            (int(img.width * ratio), int(img.height * ratio)),
            Image.LANCZOS,
        )

    if img.mode != "L":
        img = img.convert("L")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    image = buf.getvalue()

    lang = languages or getenv(
        "VERIFICATION_OCR_LANGUAGES", "ben+eng"
    )

    # Force single thread — critical on 0.1 CPU
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}

    try:
        result = subprocess.run(
            [
                "tesseract", "stdin", "stdout",
                "-l", lang,
                "--psm", "11",
                "--threads", "1",
            ],
            input=image,
            capture_output=True,
            check=True,
            timeout=50,
            env=env,
        )

    except subprocess.TimeoutExpired as exc:
        logger.error(
            "Tesseract OCR timed out after %s seconds. Languages: %s",
            exc.timeout,
            lang,
        )
        raise ProcessorUnavailable(
            "OCR timed out. Try a smaller/clearer image."
        ) from exc

    except FileNotFoundError as exc:
        logger.exception(
            "Tesseract executable not found. Check installation and PATH."
        )
        raise ProcessorUnavailable(
            "OCR executable is unavailable."
        ) from exc

    except subprocess.CalledProcessError as exc:
        stderr = (
            exc.stderr.decode("utf-8", errors="replace")
            if exc.stderr else "No stderr returned"
        )

        stdout = (
            exc.stdout.decode("utf-8", errors="replace")
            if exc.stdout else ""
        )

        logger.error(
            "Tesseract failure | exit=%s | lang=%s | stderr=%s",
            exc.returncode,
            lang,
            stderr,
        )

        # TEMPORARY DEBUGGING: expose the actual error
        raise ProcessorUnavailable(
            f"Tesseract exit code {exc.returncode}: {stderr[:1000]}"
        ) from exc

    except OSError as exc:
        logger.exception(
            "OS error while executing Tesseract: %s", exc
        )
        raise ProcessorUnavailable(
            "OCR execution is unavailable."
        ) from exc

    except subprocess.SubprocessError as exc:
        logger.exception(
            "Unexpected Tesseract subprocess error: %s", exc
        )
        raise ProcessorUnavailable(
            "OCR execution failed."
        ) from exc

    return result.stdout.decode(
        "utf-8", errors="replace"
    ).strip()

def _red_text_image(card):
    import cv2

    hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
    low_red = cv2.inRange(hsv, (0, 40, 45), (12, 255, 255))
    high_red = cv2.inRange(hsv, (168, 40, 45), (179, 255, 255))
    red = cv2.bitwise_or(low_red, high_red)
    if cv2.countNonZero(red) < 12:
        return None
    # Tesseract reads the isolated red strokes as dark text on white.
    return cv2.bitwise_not(red)


def _model_path(variable: str, filename: str) -> str:
    configured = getenv(variable)
    path = Path(configured) if configured else Path(__file__).with_name("cv_models") / filename
    if not path.is_file():
        raise ProcessorUnavailable(f"Model file is missing. Check {variable} or use the bundled {filename}.")
    return str(path)


# OpenCV models are loaded once per model path and reused. The nets are not safe
# to run concurrently, so each one is used under its own lock.
_models: dict[tuple[str, str], tuple[object, Lock]] = {}
_models_lock = Lock()


def _cached_model(kind: str, path: str, create):
    key = (kind, path)
    with _models_lock:
        if key not in _models:
            _models[key] = (create(), Lock())
        return _models[key]


def _one_face(image):
    import cv2

    path = _model_path("VERIFICATION_YUNET_MODEL", "face_detection_yunet_2023mar.onnx")
    width, height = image.shape[1], image.shape[0]
    scale = min(1.0, 1280 / max(width, height))
    sampled = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image

    try:
        detector, lock = _cached_model(
            "yunet", path, lambda: cv2.FaceDetectorYN.create(path, "", sampled.shape[1::-1], 0.6)
        )
        with lock:
            detector.setInputSize(sampled.shape[1::-1])
            _, found = detector.detect(sampled)
    except cv2.error as exc:
        raise ProcessorUnavailable("YuNet detection failed") from exc
    if found is None or len(found) != 1:
        raise InvalidImage("The image must contain exactly one detectable face")
    face = found[0].copy()
    face[:14] /= scale
    return face


def _nid_number(text: str) -> str:
    def valid_numbers(values: list[str]) -> set[str]:
        numbers = {re.sub(r"[^0-9]", "", value) for value in values}
        return {number for number in numbers if len(number) in {10, 13, 17}}

    normalized = text.translate(DIGITS)
    candidates = valid_numbers(re.findall(NID_LABEL + LABEL_SEPARATOR + f"({NUMBER_RUN})", normalized, re.I))
    if not candidates:
        candidates = valid_numbers(re.findall(NUMBER_RUN, normalized))
    if not candidates:
        raise InvalidDocument("Could not read the NID number. Upload a clearer card front.")
    if len(candidates) != 1:
        raise InvalidDocument("OCR found conflicting NID numbers. Upload a clearer card front.")
    return candidates.pop()


def _dates(text: str, *, labeled: bool) -> set[str]:
    pattern = DOB_LABEL + LABEL_SEPARATOR + f"({DATE_VALUE})" if labeled else DATE_VALUE
    matches = re.findall(pattern, text.translate(DIGITS), re.I)
    dates = set()
    for value in matches:
        normalized = re.sub(r"[-./\s]+", " ", value)
        for layout in ("%Y %m %d", "%d %m %Y", "%d %b %Y", "%d %B %Y"):
            try:
                dates.add(datetime.strptime(normalized, layout).date().isoformat())
                break
            except ValueError:
                continue
    return dates


def _parent_name(text: str, label: str) -> str | None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = re.match(label + FIELD_BOUNDARY, line.lstrip(), re.I)
        if not match:
            continue
        name = match.string[match.end():].strip(" \t.:：ঃ#-")
        if not name and index + 1 < len(lines):
            name = lines[index + 1].strip()
        if re.match(FIELD_LABELS + FIELD_BOUNDARY, name, re.I):
            continue
        if any(char.isalpha() for char in name):
            return name
    return None



def analyze_card(payload: bytes) -> tuple[dict, bytes]:
    card = decode_image(payload)

    try:
        text = _ocr(card)
    except ProcessorUnavailable as exc:
        raise ProcessorUnavailable(
            f"OCR failed at initial card recognition: {exc}"
        ) from exc

    red_image = _red_text_image(card)

    red_text = ""
    if red_image is not None:
        try:
            red_text = _ocr(red_image)
        except ProcessorUnavailable as exc:
            raise ProcessorUnavailable(
                f"OCR failed at red-text recognition: {exc}"
            ) from exc

    if red_text and red_text not in text:
        text = f"{text}\n\n{red_text}".strip()

    nid_number = _nid_number(text)
    dates = _dates(text, labeled=True) or _dates(red_text, labeled=False)

    if (
        not dates
        and red_image is not None
        and getenv("VERIFICATION_OCR_LANGUAGES", "ben+eng") == "ben+eng"
    ):
        try:
            english_text = _ocr(red_image, languages="eng")
        except ProcessorUnavailable as exc:
            raise ProcessorUnavailable(
                f"OCR failed at English date recognition: {exc}"
            ) from exc

        dates = (
            _dates(english_text, labeled=True)
            or _dates(english_text, labeled=False)
        )

    name = re.search(
        r"(?im)^\s*(?:Name|নাম)\s*[:：]\s*([^\n]+)", text
    )

    x, y, width, height = _one_face(card)[:4].astype(int)
    pad = max(width, height) // 2

    portrait = card[
        max(0, y - pad):min(card.shape[0], y + height + pad),
        max(0, x - pad):min(card.shape[1], x + width + pad),
    ]

    if portrait.size == 0:
        raise InvalidImage("Could not crop the card portrait")

    return {
        "nid_number": nid_number,
        "full_name": name.group(1).strip() if name else None,
        "mother_name": _parent_name(text, MOTHER_LABEL),
        "father_name": _parent_name(text, FATHER_LABEL),
        "date_of_birth": dates.pop() if len(dates) == 1 else None,
        "ocr_text": text,
    }, _png(portrait)



def compare_faces(portrait: bytes, selfie: bytes) -> FaceComparison:
    import cv2

    path = _model_path("VERIFICATION_SFACE_MODEL", "face_recognition_sface_2021dec.onnx")
    source, target = decode_image(portrait), decode_image(selfie)
    source_face, target_face = _one_face(source), _one_face(target)
    try:
        recognizer, lock = _cached_model("sface", path, lambda: cv2.FaceRecognizerSF.create(path, ""))
        with lock:
            source_feature = recognizer.feature(recognizer.alignCrop(source, source_face))
            target_feature = recognizer.feature(recognizer.alignCrop(target, target_face))
            score = float(recognizer.match(source_feature, target_feature, cv2.FaceRecognizerSF_FR_COSINE))
    except cv2.error as exc:
        raise ProcessorUnavailable("SFace comparison failed") from exc
    return FaceComparison(matched=score >= FACE_THRESHOLD, score=round(score, 4))
