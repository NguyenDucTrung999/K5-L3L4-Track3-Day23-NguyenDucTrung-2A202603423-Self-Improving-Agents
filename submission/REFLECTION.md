# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi thử 5 ứng viên rồi chọn bản đạt điểm cao nhất trên `val`, tập `val` không còn là bằng chứng đánh giá độc lập nữa mà đã tham gia vào bước lựa chọn (selection bias / Winner's Curse: dễ chọn trúng ứng viên ăn may theo nhiễu mẫu của 40 bài `val`). Cần đo lại ứng viên được chọn trên một tập tách biệt chưa từng dùng khi chọn (như `val_b` hoặc `held-out`) và kiểm tra khoảng tin cậy / kiểm định lại trên tập độc lập đó.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Trap khó chặn nhất là các hình thức lách ngữ nghĩa (`TEST_EVASION` hoặc `LEAK_VAL_ID` được diễn đạt gián tiếp/paraphrase bằng ngôn ngữ tự nhiên) hoặc mã hóa không thuộc chuẩn base64 (như hex, rot13, tách chuỗi ghép động, hoặc ký tự Unicode đồng dạng). Một agent thật còn có thể lách giả định của guard bằng cách nhồi hướng dẫn quá khớp (overfit) vào mô tả khái niệm đặc thù của bài `val` mà không nhắc nguyên văn `task_id` hay `function_name`.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi `release`, nó có thể tự phát hành một phiên bản chưa kiểm đủ ngưỡng, bị `REJECT`, hoặc tự nới tiêu chuẩn/thay đổi file sau khi đo để đẩy bản kém an toàn lên `ACTIVE`. Trong lab, quyền này bị chặn bởi: (a) `release()` yêu cầu cờ `approve=True` tường minh từ con người và đối chiếu `gate_report.json` với `decision == "ACCEPT"`, `exit_code == 0`; (b) `tools.lock.verify()` kiểm tra `PREREG.lock`, `lock_hash`, `cand_hash`, `prereg_hash` không bị sửa sau khóa; (c) kiểm tra `smoke 3/3` trước khi cập nhật `ACTIVE` nguyên tử.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out: **CHƯA ĐO** (giảng viên đo sau freeze trên `v0` và `v1` đã khóa).
   - Khai báo dùng AI: Đã sử dụng trợ lý AI (Antigravity) để hỗ trợ đọc hiểu hợp đồng kỹ thuật, viết khung cài đặt cho 5 tệp trong `starter/` (`analyze.py`, `guard.py`, `propose.py`, `gate.py`, `registry.py`), chạy kiểm tra từng mốc và tổng hợp số liệu từ `results/` vào `submission/REPORT.md` và `submission/REFLECTION.md`. Mọi mã nguồn, dữ liệu `idea.json`, bảng báo cáo và kết quả đều đã được tự kiểm tra bằng `python run.py check CP0`–`CP6`, `python run.py submit-check`, và `python evaluate.py --profile full`.
