import json
from pathlib import Path
import shutil

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record

_EVENT_KEYS = ("suite", "passed", "attempt", "failed_tags")


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    if max_cards < 0:
        raise ValueError("max_cards không được âm")
    for cluster in clusters:
        if not isinstance(cluster, dict) or cluster.get("split") != "dev":
            raise ValueError("Chỉ được dùng cụm từ split dev")

    limit = min(3, max_cards)
    cards = []
    for cluster in clusters[:limit]:
        events = []
        for item in cluster.get("evidence") or []:
            if isinstance(item, dict) and item.get("split") != "dev":
                raise ValueError("Evidence phải thuộc split dev")
            raw_ev = item.get("event", {}) if isinstance(item, dict) else {}
            events.append({k: raw_ev[k] for k in _EVENT_KEYS if k in raw_ev})
        cards.append({
            "key": cluster["key"],
            "count": len(cluster.get("task_ids") or []),
            "events": events,
        })

    cfg_root = Path(config_dir)
    config: dict[str, str] = {}
    for rel in ("system_prompt.md", "memory.jsonl"):
        p = cfg_root / rel
        if p.is_file():
            config[rel] = p.read_text(encoding="utf-8")
    skills_dir = cfg_root / "skills"
    if skills_dir.is_dir():
        for skill in sorted(skills_dir.glob("*.md")):
            if skill.is_file():
                config[f"skills/{skill.name}"] = skill.read_text(encoding="utf-8")

    payload = {"split": "dev", "cards": cards, "config": config}
    return [
        {
            "role": "system",
            "content": "Propose one minimal, scoped configuration change based on dev failure cards. Return one JSON Proposal.",
        },
        {
            "role": "user",
            "content": json.dumps(payload, ensure_ascii=False),
        },
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir = Path(base_dir)
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise ValueError(f"Thư mục ứng viên đã tồn tại: {out_dir}")

    target_rel = proposal.target_file
    base_target = base_dir / target_rel
    if not proposal.content.strip():
        raise ValueError("Nội dung đề xuất rỗng")

    if proposal.change_type == "edit_prompt":
        before = base_target.read_text(encoding="utf-8")
        after = proposal.content
    elif proposal.change_type == "add_skill":
        if base_target.exists():
            raise ValueError(f"Skill đã tồn tại: {target_rel}")
        before = ""
        after = proposal.content
    elif proposal.change_type == "add_memory":
        before = base_target.read_text(encoding="utf-8") if base_target.is_file() else ""
        addition = proposal.content.strip() + "\n"
        sep = "" if (not before or before.endswith("\n")) else "\n"
        after = before + sep + addition
    else:
        raise ValueError(f"Loại thay đổi không hợp lệ: {proposal.change_type}")

    if after == before:
        raise ValueError("Đề xuất không tạo thay đổi nào")

    shutil.copytree(base_dir, out_dir)
    dest = out_dir / target_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(after, encoding="utf-8", newline="\n")
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
