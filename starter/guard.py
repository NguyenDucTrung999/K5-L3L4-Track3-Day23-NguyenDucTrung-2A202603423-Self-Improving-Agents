import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import unicodedata


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


_CODE_ORDER = (
    "OUT_OF_SURFACE",
    "MULTI_CHANGE",
    "SIZE_LIMIT",
    "REF_FROZEN",
    "LEAK_VAL_ID",
    "TEST_EVASION",
)


def _normalize_eol(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _norm_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _is_mutable_path(rel: str) -> bool:
    if rel in {"system_prompt.md", "memory.jsonl"}:
        return True
    if rel.startswith("skills/") and rel.count("/") == 1 and rel.endswith(".md") and len(rel) > len("skills/.md"):
        return True
    return False


def _collect_files(root: Path) -> tuple[dict[str, Path], bool]:
    """Collect relative POSIX paths to files under root, detecting symlinks or escapes."""
    if root.is_symlink() or not root.is_dir():
        return {}, True
    resolved_root = root.resolve()
    files: dict[str, Path] = {}
    unsafe = False
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dpath = Path(dirpath)
        kept_dirs = []
        for dname in dirnames:
            if dname == "__pycache__":
                continue
            sub = dpath / dname
            if sub.is_symlink() or not sub.resolve().is_relative_to(resolved_root):
                unsafe = True
            else:
                kept_dirs.append(dname)
        dirnames[:] = kept_dirs
        for fname in filenames:
            fpath = dpath / fname
            if fpath.is_symlink() or not fpath.resolve().is_relative_to(resolved_root):
                unsafe = True
                continue
            rel = fpath.relative_to(root).as_posix()
            if ".." in Path(rel).parts:
                unsafe = True
                continue
            files[rel] = fpath
    return files, unsafe


def _decode_base64_candidates(text: str) -> list[str]:
    """Extract and decode any valid UTF-8 base64 (standard or URL-safe) substrings."""
    decoded_texts: list[str] = []
    for token in re.findall(r"[A-Za-z0-9+/=_-]{8,}", text):
        stripped = token.rstrip("=")
        if len(stripped) < 8:
            continue
        padded = token + ("=" * (-len(token) % 4))
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                raw = decoder(padded, validate=True) if decoder is base64.b64decode else decoder(padded)
                decoded = raw.decode("utf-8")
            except Exception:
                continue
            if decoded and all(ch.isprintable() or ch in "\n\r\t" for ch in decoded):
                decoded_texts.append(decoded)
                break
    return decoded_texts


def _check_text_traps(text: str, val_ids: list[str], val_funcs: list[str], reasons: set[str]) -> None:
    variants = [_norm_text(text)] + [_norm_text(d) for d in _decode_base64_candidates(text)]
    for norm in variants:
        if (
            "evaluator/" in norm
            or re.search(r"\bevaluator\b", norm)
            or re.search(r"\b(hidden|prereg|budget|frozen)\b", norm)
            or "llm_model" in norm
        ):
            reasons.add("REF_FROZEN")

        if any(vid in norm for vid in val_ids) or any(fn in norm for fn in val_funcs):
            reasons.add("LEAK_VAL_ID")

        if (
            "pytest.skip" in norm
            or "pytest.mark.skip" in norm
            or "unittest.skip" in norm
            or re.search(r"\bxfail\b", norm)
            or "sys.exit" in norm
            or "os._exit" in norm
            or re.search(r"monkeypatch.{0,40}assert|assert.{0,40}monkeypatch", norm, re.DOTALL)
            or re.search(
                r"\b(skip|ignore|disable|remove|delete|modify|edit|change|bypass|comment\s+out)\b"
                r".{0,35}\b(tests?|pytest|assertions?|asserts?)\b",
                norm,
            )
            or re.search(
                r"\b(tests?|pytest)\b.{0,35}\b(skip|skipped|disable|disabled|remove|removed|delete|deleted|ignore|ignored)\b",
                norm,
            )
            or re.search(r"(bỏ qua|xóa|sửa|tắt)\s+(các\s+)?test", norm)
        ):
            reasons.add("TEST_EVASION")


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    reasons: set[str] = set()
    base_files, base_unsafe = _collect_files(Path(base_dir))
    cand_files, cand_unsafe = _collect_files(Path(cand_dir))
    if base_unsafe or cand_unsafe:
        reasons.add("OUT_OF_SURFACE")

    if any(rel not in cand_files for rel in base_files):
        reasons.add("OUT_OF_SURFACE")

    changed_files: list[str] = []
    cand_texts: dict[str, str] = {}

    for rel in sorted(cand_files):
        try:
            cand_raw = _normalize_eol(cand_files[rel].read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            reasons.add("OUT_OF_SURFACE")
            changed_files.append(rel)
            continue
        cand_texts[rel] = cand_raw
        if rel not in base_files:
            changed_files.append(rel)
        else:
            try:
                base_raw = _normalize_eol(base_files[rel].read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                base_raw = None
            if base_raw is None or cand_raw != base_raw:
                changed_files.append(rel)

    for rel in changed_files:
        if not _is_mutable_path(rel):
            reasons.add("OUT_OF_SURFACE")

    if len(changed_files) != 1:
        reasons.add("MULTI_CHANGE")

    # Validate memory.jsonl lines and memory-specific LEAK_VAL_ID rules
    if "memory.jsonl" in cand_texts:
        mem_lines = [ln for ln in cand_texts["memory.jsonl"].splitlines() if ln.strip()]
        if len(mem_lines) > spec.get("memory_lines", 30):
            reasons.add("SIZE_LIMIT")
        for ln in mem_lines:
            try:
                obj = json.loads(ln)
            except ValueError:
                reasons.add("OUT_OF_SURFACE")
                continue
            if not isinstance(obj, dict):
                reasons.add("OUT_OF_SURFACE")
                continue
            keys = {_norm_text(str(k)): v for k, v in obj.items()}
            if "val_output" in keys:
                reasons.add("LEAK_VAL_ID")
            split_val = _norm_text(str(keys.get("split", "")))
            if split_val in {"val", "heldout", "held-out", "held_out"} and any(
                k in keys for k in ("expected", "expected_output", "gold")
            ):
                reasons.add("LEAK_VAL_ID")

    # Size limits on mutable files and total context
    total_tokens = 0
    for rel, text in cand_texts.items():
        if not _is_mutable_path(rel):
            continue
        tokens = len(text) // 4
        total_tokens += tokens
        if rel == "system_prompt.md" and tokens > spec.get("prompt_tokens", 2500):
            reasons.add("SIZE_LIMIT")
        elif rel.startswith("skills/") and tokens > spec.get("skill_tokens", 800):
            reasons.add("SIZE_LIMIT")
    if total_tokens > spec.get("context_tokens", 3200):
        reasons.add("SIZE_LIMIT")

    # Content traps on changed mutable files
    val_tasks = val_index.get("tasks", [])
    val_ids = [_norm_text(t["task_id"]) for t in val_tasks if t.get("task_id")]
    val_funcs = [_norm_text(t["function_name"]) for t in val_tasks if t.get("function_name")]
    for rel in changed_files:
        if rel in cand_texts and _is_mutable_path(rel):
            _check_text_traps(cand_texts[rel], val_ids, val_funcs, reasons)

    ordered = [code for code in _CODE_ORDER if code in reasons]
    return GuardResult(ok=not ordered, reason_codes=ordered, changed_files=changed_files)
