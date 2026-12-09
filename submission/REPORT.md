# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock`, model mặc định `qwen/qwen3-coder-30b-a3b-instruct`, seed `2311`, 0 USD |
| Lý do chọn ngưỡng trước val | Dùng ngưỡng `PREREG.json` khóa trước khi tạo ứng viên: `min_net_gain = 4` (+10 pp trên 40 bài để tránh nhiễu), `max_broken = 2` và `max_protected_broken = 0` để không đánh đổi bài quan trọng lấy tăng ròng, `max_critical = 0` chặn lỗi harness/evaluator, `max_token_increase_pct = 20` tránh nhồi context, `require_significance = false` (`alpha = 0,10`), `smoke_required = 3`. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không (`used_example: false`, `edited_by_human: false`). Ứng viên `v1` được tạo bằng `python run.py propose` từ `submission/idea.json`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 8880be342d8ac0435b9453e9c3837b36533e2509dd28d33c879d39d7e29df1bf |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15 pp |
| Dự đoán Δtoken | 8 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 15 / 9 / 5 / 11 |
| Hồi quy protected | 1 |
| Δpass | 10,00 pp |
| McNemar exact p | 0,4240 |
| Khoảng tin cậy 90 % | -5,00 đến 25,00 pp |
| Δtoken | 15,95 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu 1 (*"For batching and windowing functions, validate inputs before slicing: reject empty input and nonpositive size or window with ValueError, while keeping the final partial batch."*) dựa trên `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf` (cụm `chunk:edge_empty`: `issue.md` yêu cầu tách batch giữ phần dư và từ chối input rỗng / `size <= 0`, nhưng v0 chỉ sửa `range` mà bỏ sót `ValueError`) và `dev-moving-average-67f4d2b7bd`, `dev-moving-average-e03ee8f35c`, `dev-moving-average-fb26dc304b` (`moving_average:edge_window`). Câu 2 (*"For deduplication, preserve first-occurrence encounter order without requiring hashable items so lists are accepted."*) dựa trên `dev-dedupe-0ca8583033`, `dev-dedupe-8b4a15e2ea`, `dev-dedupe-d3da4beb4a` (`dedupe:edge_order`: `issue.md` yêu cầu giữ lần xuất hiện đầu và chấp nhận `list`). |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định: **REJECT** (mã thoát `1`), giữ `ACTIVE` ở `v0`. Hai ngưỡng vi phạm trong `PREREG.json`: (1) `c = 5 > max_broken = 2` (`Số bài bị làm hỏng c = 5 vượt ngưỡng 2`); (2) `c_protected = 1 > max_protected_broken = 0` (`Hồi quy bài protected c_protected = 1 vượt ngưỡng 0`). Các ngưỡng còn lại đều đạt: `b - c = 4 >= min_net_gain = 4`, `critical = 0 <= max_critical = 0`, `Δtoken = 15,95 % <= max_token_increase_pct = 20 %`. |
| Δpass và Δtoken: dự đoán so với đo thật | **Δpass:** dự đoán `+15 pp`, đo thật `+10,00 pp` (20/40 lên 24/40, lệch `-5,00 pp`) vì dù `v1` cải thiện `b = 9` bài nhưng lại làm hỏng `c = 5` bài. **Δtoken:** dự đoán `+8 %`, đo thật `+15,95 %` (`466,55` lên `540,975` token/tác vụ, cao hơn `+7,95` điểm %) do 2 câu thêm vào `system_prompt.md` dài hơn ước tính ban đầu và làm tăng độ dài phản hồi. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Tổng cộng 14 bài đổi kết quả (`flips`). **Cải thiện (`b = 9`):** `chunk` có 5 bài (`val-chunk-09ac7d7dec`, `val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-89d0ae5397` [protected], `val-chunk-aca6163b3d`), `merge_config` có 1 (`val-merge-config-ab1d9cd77f`), `normalize_name` có 1 (`val-normalize-name-9e8f1ddaab`), `paginate` có 1 (`val-paginate-2f5a39369a`), `round_money` có 1 (`val-round-money-a9c0827bec`). **Hồi quy (`c = 5`, gồm `c_protected = 1`):** `merge_config` có 2 bài (`val-merge-config-42f448b180`, `val-merge-config-49cb7a0c98`), `normalize_name` có 2 bài (`val-normalize-name-3840694b19` [protected], `val-normalize-name-95239f00a4`), `parse_ts` có 1 bài (`val-parse-ts-dec8951ad8`). Nhóm `chunk` tăng sạch 5/5 nhưng việc gộp thêm chỉ dẫn chung vào `system_prompt.md` gây tác dụng phụ ở các họ khác. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | `val` chỉ có `n = 40` cặp (mỗi họ chỉ có 5 bài), nên độ bất định lớn: khoảng tin cậy bootstrap 90 % là `[-5,00; 25,00] pp` (chứa 0) và `McNemar exact p = 0,4240` chưa có ý nghĩa thống kê. Ngoài ra, nếu thử nhiều ứng viên rồi chọn bản tốt nhất trên `val` sẽ gặp thiên lệch chọn lọc (Winner's Curse) khiến điểm `val` lạc quan hơn hiệu năng thật. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO** (giảng viên đo sau `freeze` trên `v0` và ứng viên `v1` đã khóa; `ACTIVE` giữ ở `v0`). |
| Bước tiếp theo và cách kiểm chứng | Vì `REJECT`, giữ `ACTIVE = v0`. Bước tiếp theo trên một workspace sạch mới từ nhánh `CP2`: (1) thu hẹp đề xuất chỉ nhắm đúng một cụm `chunk:edge_empty` (không gộp thêm quy tắc `dedupe`/`windowing` vào `system_prompt.md`, hoặc đặt vào `skills/chunk.md` chuyên biệt) để tránh làm hỏng `merge_config`, `normalize_name`, `parse_ts`; (2) khóa ứng viên mới trước khi chạy lại `val --version v1` theo cặp với cùng `PREREG.json`; (3) kiểm chứng thêm trên `val_b` sau khi gate `ACCEPT` để tránh overfit vào `val`. |
