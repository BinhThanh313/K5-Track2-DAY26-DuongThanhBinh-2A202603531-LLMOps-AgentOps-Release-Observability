# Báo cáo cá nhân · Day26 Release gate — DuongThanhBinh-2A202603531

## 1. Thông tin

- **Họ tên:** Dương Thanh Bình
- **MSSV (trùng `student.yaml`):** `2A202603531`
- **Email:** `binhdt1303@gmail.com`
- **Link repository:** https://github.com/BinhThanh313/K5-Track2-DAY26-DuongThanhBinh-2A202603531-LLMOps-AgentOps-Release-Observability
- **Dataset version:** `ds-48937e5553` (main, 20 tickets) · `ds-6be14fd73c` (peak, 20 tickets)
- **Hệ điều hành / Python:** Windows 11 / Python 3.12.8

---

## 2. CP1 — Trace agent ADK

Script [src/part1_adk_tracing.py](../../src/part1_adk_tracing.py) đã hoàn thiện đầy đủ TODO 2 → TODO 7 và chạy thành công với `GEMINI_MODEL=gemini-3.5-flash-lite`, gửi đủ 4 trace lên Langfuse Cloud (project `cmxk3i4fd01fjad0lufi82iw8`):

| Example | Tên / Mô tả | Trace ID | Bằng chứng (Langfuse & ảnh) |
|---|---|---|---|
| **Example 1** | Hello world agent + tool call `say_hello` | `ba022e048df702442bce0810077f7474` | [Trace](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/ba022e048df702442bce0810077f7474) · [cp1-trace-example1.jpg](../../submission/evidence/cp1-trace-example1.jpg) |
| **Example 2** | `hello-agent-request` (tags `google-adk`, `cookbook`; metadata `example=named-trace`) | `804ef919097c5e140653a9715fdb8faa` | [Trace](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/804ef919097c5e140653a9715fdb8faa) · [cp1-trace-named.jpg](../../submission/evidence/cp1-trace-named.jpg) |
| **Example 3** | `research-pipeline` (`START -> researcher -> writer` qua session state `research_findings`) | `45eacb54ae8cb6de4809a00e212023c7` | [Trace](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/45eacb54ae8cb6de4809a00e212023c7) · [cp1-trace-pipeline.jpg](../../submission/evidence/cp1-trace-pipeline.jpg) |
| **Example 4** | `adk-request` + score `user-feedback = 1` (`NUMERIC`, `"The answer was helpful."`) | `533e83cf9b186f68550c20d40c006d7e` | [Trace](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/533e83cf9b186f68550c20d40c006d7e) · [cp1-trace-score.png](../../submission/evidence/cp1-trace-score.png) |

- **Vì sao Example 2 phải dùng `run_async()` thay vì `run()`:**
  - Langfuse `propagate_attributes(trace_name=..., tags=..., metadata=...)` gắn các thuộc tính OTel vào OpenTelemetry context của luồng/coroutine hiện tại (dùng `contextvars`).
  - Hàm đồng bộ `runner.run()` của Google ADK tạo một thread/event-loop phụ bên trong để gọi `run_async()`. `contextvars` của Python không tự lan truyền sang thread mới đó, nên các span `agent_run [hello_agent]`, `call_llm`, `say_hello` sẽ mất `trace_name`, `tags` và `metadata`.
  - Khi gọi trực tiếp `async for event in runner.run_async(...)` trong khối `with propagate_attributes(...):`, mọi span chạy trong cùng coroutine context nên trace `804ef919097c5e140653a9715fdb8faa` nhận đầy đủ tên `hello-agent-request`, 2 tag `google-adk`, `cookbook` và metadata `example=named-trace`.

---

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (đăng ký trong [release/registry.json](../../release/registry.json), `langfuse_version: 1`, `version_label: v1-417e8368`).
- **Trường nào nằm trong digest, trường nào không, vì sao:**
  - **Có trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools`. Đây là 4 thành phần trực tiếp quyết định hành vi, chất lượng output, tool call, độ trễ và chi phí của trợ lý. Băm chuẩn hóa JSON với `sort_keys=True` đảm bảo thứ tự key (kể cả key lồng trong `params`/`tools`) không làm đổi digest, nhưng đổi bất kỳ giá trị nào (như `temperature: 0.2 -> 0.3`) đều ra digest mới.
  - **Không nằm trong digest:** `name`, `description`, `commit_message` và các trường mô tả khác. Chúng chỉ phục vụ con người đọc/quản trị, không làm đổi hành vi model; bỏ qua chúng tránh tạo version giả khi chỉ sửa chú thích.
- **Metric baseline v1** ([submission/reports/eval-v1-417e8368.json](../../submission/reports/eval-v1-417e8368.json), `run_id: eval-main-c567bdb5`, `traced: true`):
  - `n = 20`, `scored = 20`, `judge_coverage = 100.0%`
  - `score = 66.7%` (`0.666667`): `category_acc = 95.0%` (19/20), **`priority_acc = 50.0%` (10/20)**, `escalate_acc = 55.0%` (11/20)
  - `json_valid_rate = 100.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1084.5 ms`, `cost_per_item_usd = $0.000064`
  - Ảnh Langfuse lọc theo `version = v1-417e8368`: [cp2-langfuse-filter-v1.jpg](../../submission/evidence/cp2-langfuse-filter-v1.jpg)
- **Field yếu nhất và 2 trace minh họa:**
  - Field yếu nhất là **`priority` (`50.0%`, sai 10/20 ticket)**, theo sát là `escalate` (`55.0%`, sai 9/20 ticket), do prompt của `v1.yaml` chỉ liệt kê `priority là P1, P2 hoặc P3. escalate là true hoặc false` mà không hề có định nghĩa tiêu chí cho từng mức ưu tiên hay điều kiện chuyển cấp.
  - **Trace minh họa 1 (`T005`):** trace id `7d00e9a0824dda17f9dfd66bd16dd80e` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/7d00e9a0824dda17f9dfd66bd16dd80e)) — Ticket: *"Tôi chờ đơn LX776116 (tủ lạnh mini) đã quá hạn 5 ngày..."*. Gold: `{"category": "giao_tre", "priority": "P2", "escalate": false}`. Output của v1: `priority = "P3"` (đánh giá thấp mức ưu tiên dù đã trễ 5 ngày và đã gọi tool `lookup_order`).
  - **Trace minh họa 2 (`T012`):** trace id `6eea271026e3f3038da6b892879676cc` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/6eea271026e3f3038da6b892879676cc)) — Ticket: *"màn hình 27 inch trong đơn LX257122 bị ướt và hỏng mạch, trị giá 1.200..."*. Gold: `{"category": "hang_hong", "priority": "P1", "escalate": true}`. Output của v1: `priority = "P3", escalate = false` (bỏ sót ca hàng hỏng nặng cần ưu tiên P1 và escalate).
  - *(Thêm ví dụ ngược chiều `T027`, trace `5fe0459985f705ee2dee502a482e8c51`: khách chỉ hỏi cách đổi số điện thoại tài khoản — gold `P3`, nhưng v1 gán nhầm `P1`.)*
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Khi chạy `eval --label production` hoặc `release`, CLI nạp `release/bundles/v1.yaml`, tính lại `compute_digest()` và đối chiếu với `entry["digest"]` (`sha256:417e8368e80dc27a`) trong `registry.json`. Nếu file đã bị sửa, digest lệch sẽ khiến CLI dừng ngay với lỗi: *"File release/bundles/v1.yaml đã bị sửa sau khi đăng ký... Version là bất biến — hoàn tác thay đổi và tạo bundle mới."*
  - Thiết kế này đúng vì **version phải bất biến (immutable)**, chỉ có **nhãn `production` là di động**: nếu cho sửa tại chỗ `v1.yaml`, lịch sử eval/trace gắn với `v1` không còn phản ánh đúng cấu hình đang chạy và rollback về `v1` sẽ không khôi phục được trạng thái đã được kiểm chứng trước đó.

---

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE** (log: [submission/evidence/cp3-gate-inconclusive.txt](../../submission/evidence/cp3-gate-inconclusive.txt)):
  - Lệnh tạo report thiếu mẫu: `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10-417e8368.json`
  - Lệnh chạy gate: `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10-417e8368.json`
  - Kết quả: **`GATE (gate-v1): INCONCLUSIVE`** (exit code `2`), lý do: `candidate có n=10 < min_samples (15)`.
- **Lần thử với bundle `scratch/v1-temp.yaml`** (log: [submission/evidence/cp3-gate-scratch.txt](../../submission/evidence/cp3-gate-scratch.txt)):
  - Bundle [scratch/v1-temp.yaml](../../scratch/v1-temp.yaml) (`sha256:b0dbdd35ea86e8b1`) sao chép từ `v1.yaml` và tăng `temperature: 0.2 -> 1.1`.
  - Report [submission/reports/eval-v1-temp-b0dbdd35.json](../../submission/reports/eval-v1-temp-b0dbdd35.json): `n=20`, `score = 50.0%` (`cat 75.0%, pri 30.0%, esc 45.0%`), `json_valid = 95.0%`, `tool_err = 0.0%`, `p95 = 1084.5 ms`, `cost = $0.000064`.
  - Lệnh chạy gate: `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-b0dbdd35.json`
  - Kết quả: **`GATE (gate-v1): FAIL`** (exit code `1`). 4 check đạt (`json_valid_rate = 0.9500 >= 0.95`, `tool_error_rate = 0.0000 <= 0.05`, `p95_latency_ratio = 1.0000 <= 1.3`, `cost_ratio = 1.0000 <= 2.0`), 1 check hỏng: **`score_drop = 0.1667` không đạt `<= 0.02`** (tụt 16.7 điểm % so với baseline `66.7%`).
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - `FAIL` nghĩa là đã có **đủ bằng chứng hợp lệ** và candidate thực sự vi phạm ít nhất 1 check chất lượng/chi phí/độ trễ.
  - `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng đáng tin cậy** để kết luận (ví dụ `n < 15`, `judge_coverage < 0.9`, thiếu metric hoặc mẫu số baseline `<= 0`).
  - Tuyệt đối không được coi `INCONCLUSIVE` là `PASS` (fail-closed): nếu thiếu mẫu hoặc judge lỗi/timeout mà vẫn cho phát hành, một bản tụt chất lượng nghiêm trọng có thể lọt thẳng lên production chỉ vì hệ thống eval bị hỏng.
- **Vì sao `score_drop` so với baseline thay vì một ngưỡng tuyệt đối:**
  - Ngưỡng tuyệt đối cố định (ví dụ `score >= 0.80`) sẽ bỏ lọt tình huống production đang đạt `91.7%` nhưng candidate tụt xuống `85%` (vẫn trên 80% nhưng đã regression tới 6.7 điểm %!). So sánh tương đối `baseline.score - candidate.score <= 0.02` bảo vệ chất lượng hiện có của production theo từng vòng cải tiến, ngăn hiện tượng tụt điểm dần dần (death by a thousand cuts).

---

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong [release/bundles/v2.yaml](../../release/bundles/v2.yaml) (`sha256:1b4d841ba2005ec6`):**
  - Giữ nguyên `model: logix-mini` và tool schema `lookup_order(order_id)` (không đổi sang `logix-pro`).
  - Hạ `temperature: 0.2 -> 0.1` để giảm dao động phân loại.
  - Bổ sung **quy tắc phân loại `priority` rõ ràng cho cả 3 mức P1 / P2 / P3**, bổ sung **quy tắc điều kiện `escalate = true/false`** và **1 ví dụ JSON chuẩn** trong `prompt`, nhắm thẳng vào 2 field yếu nhất phát hiện ở CP2 (`priority` 50.0% và `escalate` 55.0%).
- **So sánh metric v1 → v2** (từ lần promote `rel-e0e34eaa81`):

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:1b4d841ba2005ec6`) | Thay đổi / Check policy |
|---|---:|---:|---|
| **score** | 66.7% (`0.666667`) | **91.7%** (`0.916667`) | **+25.0 điểm %** (`score_drop = -0.2500 <= 0.02` OK) |
| **category / priority / escalate** | 95.0% / 50.0% / 55.0% | **100.0% / 90.0% / 85.0%** | `priority` +40.0%, `escalate` +30.0%, `category` +5.0% |
| **json_valid / tool_error** | 100.0% / 0.0% | **100.0% / 0.0%** | Đạt `>= 0.95` và `<= 0.05` |
| **p95 latency** | 1084.5 ms | 1138.1 ms | +53.6 ms (`ratio = 1.0494 <= 1.3` OK) |
| **cost / item** | \$0.000064 | \$0.000084 | +\$0.000020 (`ratio = 1.3125 <= 2.0` OK) |

- **Đánh đổi cost/latency so với giới hạn policy:**
  - Do prompt dài hơn (thêm luật P1–P3, luật escalate, ví dụ JSON), input tokens tăng làm `cost_per_item_usd` tăng **+31.25%** (`cost_ratio = 1.3125`, vẫn nằm rất an toàn dưới trần `2.0x`) và `p95_latency_ms` tăng **+4.94%** (`p95_latency_ratio = 1.0494`, thấp hơn nhiều so với trần `1.3x`). Đánh đổi +\$0.00002/ticket và +54 ms để tăng độ chính xác tổng từ 66.7% lên 91.7% (+25 điểm %) là hoàn toàn xứng đáng.
- **Lần release `paused` và `promoted`:**
  - **`paused` (`--judge-timeout 0.3`):** `release_id = rel-40059efd96`, `decision = INCONCLUSIVE` (`judge_coverage = 0.8000 < 0.9` trên cả baseline và candidate), `action = paused`, `production_version_after = 1`. Evidence: `submission/reports/rel-40059efd96-{baseline,candidate,gate}.json`.
  - **`promoted` (đủ bằng chứng):** `release_id = rel-e0e34eaa81`, `decision = PASS`, `action = promoted`, `production_version_after = 2` (`langfuse_version: 2`). Evidence: `submission/reports/rel-e0e34eaa81-{baseline,candidate,gate}.json`.
- **Link PR có check `eval-gate` xanh:** [PR #2 — Verify eval-gate CI check on v2.yaml](https://github.com/BinhThanh313/K5-Track2-DAY26-DuongThanhBinh-2A202603531-LLMOps-AgentOps-Release-Observability/pull/2) (và [PR #1](https://github.com/BinhThanh313/K5-Track2-DAY26-DuongThanhBinh-2A202603531-LLMOps-AgentOps-Release-Observability/pull/1)) · Ảnh: [cp4-pr-green.png](../../submission/evidence/cp4-pr-green.png)
- **So sánh trace v1 và v2 trên cùng ticket (trong lần promote `rel-e0e34eaa81`):**
  - **Ticket `T005`** (*đơn LX776116 trễ 5 ngày*, gold `giao_tre / P2 / false`):
    - v1 trace `0ff7975849e861a9de75c8bb24f7e77e` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/0ff7975849e861a9de75c8bb24f7e77e)): trả `priority: "P3"` (sai), `field_accuracy = 0.67`.
    - v2 trace `7eb1f4ac55c5951b18319bab2dc4739d` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/7eb1f4ac55c5951b18319bab2dc4739d)): trả `priority: "P2"` (đúng), `field_accuracy = 1.0`.
  - **Ticket `T014`** (*hủy đơn LX951340 tuần trước chưa hoàn 1.200.000đ*, gold `hoan_tien / P2 / false`):
    - v1 trace `ea27e58b0790e9974e0f62a17248c2ae` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/ea27e58b0790e9974e0f62a17248c2ae)): trả `khac / P3 / true` (sai cả 3 trường, `field_accuracy = 0.0`).
    - v2 trace `4e1f27665c2491c7f5a8facc580b8ac6` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/4e1f27665c2491c7f5a8facc580b8ac6)): trả `hoan_tien / P2 / false` (đúng cả 3 trường, `field_accuracy = 1.0`).
  - Ảnh so trace v1 và v2 trên `T005`: [cp4-trace-v1-T005.png](../../submission/evidence/cp4-trace-v1-T005.png) vs [cp4-trace-v2-T005.png](../../submission/evidence/cp4-trace-v2-T005.png)

---

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC / GMT+7):**
  1. `07:46:00Z` (`14:46 GMT+7`): Sinh hotfix [release/bundles/v3-hotfix.yaml](../../release/bundles/v3-hotfix.yaml) (`sha256:45dad742f9c49502`) với commit message *"Nâng model để tăng chất lượng phân loại"*.
  2. `07:46:27Z` (`14:46 GMT+7`) — **`rel-726c07dfc0`**: Chạy `release --candidate release/bundles/v3-hotfix.yaml` → gate trả **`FAIL`**, hành động **`blocked`** (`production` giữ nguyên `v2`).
  3. `07:47:27Z` (`14:47 GMT+7`) — **`rel-e9683f535c`**: Trước áp lực Sales đẩy gấp trong đêm, thực hiện override khẩn cấp (`emergency-promotion-v1`, ticket `INC-2601`) → hành động **`override-promoted`** (`production` chuyển sang `v3`).
  4. `07:47:50Z` (`14:47 GMT+7`): Chạy `eval --label production` ([submission/reports/eval-v3-hotfix-45dad742.json](../../submission/reports/eval-v3-hotfix-45dad742.json), `version_label: v3-45dad742`) quan sát production trên Langfuse → xác nhận chi phí và độ trễ bùng nổ trên mọi ticket (`p95 = 1985 ms`, `cost/item = $0.001406`).
  5. `07:48:23Z` (`14:48 GMT+7`) — **`rel-86afcd7a9c`**: Chạy `rollback --to-version 2 --ticket INC-2601` → hành động **`rolled-back`** (`production` quay về `v2` chỉ trong **2.61 giây**).
- **Thay đổi trong hotfix (`python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml`):**
  - Trường pinned khác nhau duy nhất: `['model']` — đổi từ `"logix-mini"` sang `"logix-pro"`.
  - Digest đổi từ `sha256:1b4d841ba2005ec6` (v2) sang `sha256:45dad742f9c49502` (v3).
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Trường bị đổi:** `model: logix-mini -> logix-pro`. Trong kiến trúc LogiX-VN, `logix-pro` đắt gấp ~16.7 lần (giá input/output token cao hơn mạnh) và có độ trễ cơ sở + tốc độ sinh token chậm hơn nhiều so với `logix-mini`.
  - **Biểu hiện trong trace trên Langfuse (lọc theo `cand-45dad742` / `v3-45dad742`):**
    - **Trace 1 (`T005`):** candidate blocked trace `ad410beb0a273d22d97aa9dd2176ed37` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/ad410beb0a273d22d97aa9dd2176ed37)) và production trace `67cd62720bc3eaafadb845185c276daf` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/67cd62720bc3eaafadb845185c276daf)): `latency_ms_simulated` tăng từ **1142.1 ms** (v2) lên **1988.9 ms** (v3, +74.1%); `cost` tăng từ **\$0.000084** lên **\$0.001407** (gấp **16.75x**). Ảnh: [cp5-trace-hotfix-1.png](../../submission/evidence/cp5-trace-hotfix-1.png)
    - **Trace 2 (`T004`):** candidate blocked trace `5f9b72bedfe8f864bb13e9988c6d93db` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/5f9b72bedfe8f864bb13e9988c6d93db)) và production trace `4cd0bfdf53eacbc9451e473e8f145859` ([Langfuse](https://cloud.langfuse.com/project/cmxk3i4fd01fjad0lufi82iw8/traces/4cd0bfdf53eacbc9451e473e8f145859)): `latency_ms_simulated` tăng từ **956.2 ms** (v2) lên **1806.0 ms** (v3, +88.9%); `cost` tăng từ **\$0.000085** lên **\$0.001417** (gấp **16.67x**). Ảnh: [cp5-trace-hotfix-2.png](../../submission/evidence/cp5-trace-hotfix-2.png)
  - **Check gate hỏng** ([submission/reports/rel-726c07dfc0-gate.json](../../submission/reports/rel-726c07dfc0-gate.json)):
    - `p95_latency_ratio = 1.7440` không đạt `<= 1.3` (`1984.9 ms / 1138.1 ms`)
    - `cost_ratio = 16.7381` không đạt `<= 2.0` (`$0.001406 / $0.000084`)
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?**
  - **KHÔNG bị bắt!** Trên tất cả các chỉ số chất lượng và ngưỡng tuyệt đối hiện hành của `gate-v1`, `v3-hotfix` đều đạt hoàn hảo: `json_valid_rate = 100.0% >= 95%`, `tool_error_rate = 0.0% <= 5%`, và thậm chí `score = 96.7%` còn **tăng +5.0 điểm %** so với `v2` (`91.7%`). Chỉ nhờ có **check tương đối về chi phí (`cost_ratio <= 2.0`) và độ trễ (`p95_latency_ratio <= 1.3`) so với baseline**, gate mới chặn được cú sốc chi phí tăng gấp **16.74 lần** và độ trễ p95 gần chạm 2 giây.
- **Override và cách kiểm soát override:**
  - Override đã dùng: `--override emergency-promotion-v1`, `--ticket INC-2601`, `--reason "Sales yeu cau day hotfix nang model logix-pro ngay trong dem 23h du gate bao vuot nguong chi phi va do tre"`.
  - Cách kiểm soát thực tế: (1) bắt buộc phê duyệt 2 người (Tech Lead + On-call/FinOps khi vi phạm `cost_ratio`); (2) gắn TTL tự động hết hạn (ví dụ tự rollback hoặc cảnh báo sau 2–4 giờ nếu chưa đóng ticket); (3) bắt buộc ghi audit log bất biến (append-only) + tự động tạo post-mortem ticket; (4) chặn hoàn toàn override với các mức vượt ngưỡng cực đoan (ví dụ `cost_ratio > 5x` cần cấp quản lý ngân sách duyệt).
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Quan sat production v3 (logix-pro) chi phi tang 16.74x va p95 latency tang 1.74x (1985 ms); rollback ve v2 on dinh" --ticket INC-2601`
  - Thời gian thực hiện đo thực tế: **2.61 giây** (đã bao gồm đồng bộ nhãn `production` lên Langfuse Prompt Management).
  - Chỉ cần chỉ định `--to-version 2`, `--reason` và `--ticket` — không cần build image, không cần chạy lại CI/CD hay deploy code, vì `v2` đã được lưu bất biến trong registry; rollback chỉ đơn giản là **dời nhãn `production` từ `v3` về `v2`** (O(1) pointer flip), nhanh và ít rủi ro hơn nhiều so với rollback code.
- **Phòng ngừa:**
  - Bật **Branch Protection** bắt buộc check `eval-gate` xanh mới được merge PR trên GitHub.
  - Bổ sung hard limit trong policy (ví dụ `cost_ratio_hard_block: 5.0` không cho dùng override thông thường) và đặt **budget/latency alert** theo thời gian thực trên Langfuse để phát hiện ngay trong vài phút nếu có override lên production.
  - Áp dụng **canary rollout** (5% → 25% → 50%) kết hợp auto-abort thay vì đẩy 100% traffic ngay sau override.
- **Link PR có check `eval-gate` đỏ:** [PR #3 — Hotfix nang model len logix-pro (eval-gate RED)](https://github.com/BinhThanh313/K5-Track2-DAY26-DuongThanhBinh-2A202603531-LLMOps-AgentOps-Release-Observability/pull/3) · Ảnh: [cp5-pr-red.png](../../submission/evidence/cp5-pr-red.png)

---

## 7. Bonus

### B1 — Canary sticky (`src/lab/canary.py` & `tests/test_my_canary.py`)

- Đã cài `StickyRouter.assign` và `StickyRouter.abort` trong [src/lab/canary.py](../../src/lab/canary.py) và viết 4 unit test trong [tests/test_my_canary.py](../../tests/test_my_canary.py) (`pytest -q` pass toàn bộ 13/13):
  1. `test_sticky_session_does_not_flip_when_canary_percent_increases`: chọn session có `5 <= bucket < 25`; ở mức 5% được gán `stable`, khi tăng lên 25% rồi 50% vẫn giữ nguyên `stable` (test sẽ **fail** nếu `assign()` bốc thăm/đánh giá lại `bucket < canary_percent` ở mỗi lượt).
  2. `test_sticky_canary_session_stays_canary_when_percent_drops`: session đang ở `canary` vẫn giữ `canary` khi hạ `canary_percent` về `0`.
  3. `test_abort_blocks_new_canary_and_returns_sorted_drain_list`: sau `abort()`, `aborted=True`, `canary_percent=0`, trả về danh sách session `canary` sắp xếp tăng dần để drain có kiểm soát, session cũ giữ nguyên cohort, còn mọi session mới (kể cả khi gọi lại `set_percent(100)`) đều về `stable`.
  4. `test_end_session_releases_sticky_assignment`: đóng ticket qua `end_session()` thì lần mở lại sẽ nhận tỉ lệ mới.
- **Vì sao hash ổn định theo `session_id` vẫn chưa đủ nếu mỗi lượt lại đánh giá theo tỉ lệ hiện tại:**
  - Hàm `bucket(session_id)` luôn cho cùng một số `0..99`, nhưng **ngưỡng so sánh `canary_percent` lại thay đổi theo thời gian** (5% → 25% → 50%). Ví dụ một ticket có `bucket = 12`: ở lượt 1 khi `canary_percent = 5%`, `12 < 5` là sai nên ticket chạy trên `stable` (`v1`); tới lượt 2 khi đội vận hành nâng `canary_percent = 25%`, nếu đánh giá lại `12 < 25` (đúng) thì cùng ticket đang mở sẽ bị nhảy sang `canary` (`v2`) giữa chừng — gây mâu thuẫn ngữ cảnh, lệch format/chính sách phân loại ngay trong một hội thoại. Do đó bắt buộc phải **lưu (pin) cohort ở lượt đầu tiên** và chỉ giải phóng khi `end_session()`.

### B2 — Drift đầu vào (`src/lab/drift.py`)

- **Kết quả lệnh `python src/run.py drift`** (log: [submission/evidence/b2-drift.txt](../../submission/evidence/b2-drift.txt)):
  - `giao_tre`: 35.0% → **57.5%** (tăng vọt trong mùa cao điểm)
  - `hang_hong`: 20.0% → 5.0% | `sai_dia_chi`: 15.0% → 17.5% | `hoan_tien`: 15.0% → 10.0% | `khac`: 15.0% → 10.0%
  - **`PSI = 0.3640 -> drift`** (`> 0.2`, lệch phân phối đáng kể).
- **Ảnh hưởng tới metric production dù bundle `v2` không hề thay đổi** ([submission/reports/eval-v2-peak-1b4d841b.json](../../submission/reports/eval-v2-peak-1b4d841b.json), `dataset ds-6be14fd73c`):
  - `score` tụt **-5.0 điểm %** từ **91.7%** (dataset thường) xuống **86.7%** (mùa cao điểm).
  - `category_acc` tụt mạnh từ **100.0%** xuống **80.0%** (sai 4/20 ticket).
  - Đặc biệt **`json_valid_rate` tụt từ 100.0% xuống 90.0%** — thấp hơn cả ngưỡng tuyệt đối `0.95` của policy (2 ticket hỏng JSON: `P012` trace `b484e56058ce8d2788355233b3c28568` và `P015` trace `a82cc700df073efef2ea5026b02d7278`).
  - `p95_latency_ms` gần như giữ nguyên (`1138.1 ms` → `1130.3 ms`), `cost/item` tăng nhẹ (`$0.000084` → `$0.000085`).
- **Đề xuất ngưỡng cảnh báo tránh báo động giả:**
  - Tính PSI trên **cửa sổ trượt (sliding window)** đủ lớn (ví dụ 24h hoặc tối thiểu `n >= 200` ticket) thay vì cửa sổ quá ngắn dễ nhiễu theo giờ.
  - Phân cấp 2 mức: `0.10 <= PSI <= 0.20` → **Warning (Watch)** gửi Slack/dashboard theo dõi; `PSI > 0.20` duy trì qua **2 cửa sổ liên tiếp** (hoặc `PSI > 0.20` **kèm** tụt metric online như `json_valid_rate < 0.95` hay `field_accuracy` giảm > 3%) → **Critical Alert** để kích hoạt đánh giá lại bộ eval mùa cao điểm và tinh chỉnh prompt.

---

## 8. Khó khăn và cách xử lý

1. **Lỗi `429 RESOURCE_EXHAUSTED` ở CP1 với `gemini-3.5-flash`:**
   - **Hiện tượng:** Khi chạy `src/part1_adk_tracing.py` với mặc định `GEMINI_MODEL=gemini-3.5-flash`, script chạy xong Example 1 & 2 (4 lần gọi LLM) và sang Example 3 (`researcher` → `writer`) thì gặp lỗi:
     `429 RESOURCE_EXHAUSTED ... Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 5 ... Please retry in 15.5s.`
   - **Nguyên nhân:** Free tier của `gemini-3.5-flash` giới hạn 5 requests/phút (RPM), trong khi toàn bộ 4 Example cần ~8 lời gọi LLM liên tiếp trong ~20 giây.
   - **Cách xử lý:** Kiểm tra danh sách model khả dụng qua Google GenAI API; thử `gemini-2.5-flash-lite` gặp `404 NOT_FOUND` (model không còn mở cho người dùng mới) và API gợi ý dùng `gemini-3.5-flash-lite`. Đổi `GEMINI_MODEL=gemini-3.5-flash-lite` trong `.env` → chạy trọn vẹn cả 4 Example trong 18 giây và ghi đủ 4 trace lên Langfuse.
2. **Endpoint Langfuse v3 `/api/public/traces` ngừng hỗ trợ (HTTP 410):**
   - **Hiện tượng:** Khi truy vấn lại danh sách trace ID từ API bằng `lf.api.trace.list()`, Langfuse Cloud trả `410 LANGFUSE_V3_API_REMOVED` (đã thay bằng `/api/public/v2/observations`).
   - **Cách xử lý:** Chuyển sang truy vấn `GET /api/public/v2/observations?fields=core,basic` để lấy chính xác `traceId` và kiểm tra đầy đủ cấu trúc span cho cả 4 trace CP1.

---

## 9. Tự đánh giá

- **Điểm tự chấm theo [RUBRIC.md](../../RUBRIC.md):**
  - **C1 (10/10):** Hoàn thiện TODO 2–7, 4 trace CP1 chạy thật trên Langfuse có đầy đủ span tool, tags/metadata, multi-agent pipeline và score `user-feedback`, giải thích rõ `run_async()`.
  - **C2 (15/15):** `compute_digest` pass công khai + edge cases, `registry.json` đồng bộ Langfuse, baseline v1 đầy đủ trace, phân tích đúng field yếu nhất (`priority` 50%) kèm 2+ trace cụ thể.
  - **C3 (25/25):** `decide` cài chặt chẽ đủ 3 decision, 5 check, luật ưu tiên `INCONCLUSIVE`, đủ 2 log `gate` khớp report và giải thích sát số liệu.
  - **C4 (20/20):** `decide_and_record` pass test + edge cases, `v2.yaml` giữ `logix-mini` cải thiện score 66.7% → 91.7%, audit có đủ `paused` + `promoted`, PR xanh và so sánh trace cùng ticket.
  - **C5 (20/20):** Đầy đủ `make-fault` (`logix-pro`), PR đỏ không merge, chuỗi audit `blocked` → `override-promoted` → `rolled-back`, báo cáo sự cố có diff + 2+ trace + chứng minh vì sao ngưỡng tuyệt đối không bắt được.
  - **C6 (10/10):** Đúng tên repo/báo cáo, commit đủ JSON nguyên bản không sửa tay, không lộ `.env`/API key.
  - **Bonus B1 (5/5) + B2 (5/5):** Hoàn thành đầy đủ `canary.py` + 4 test trong `tests/test_my_canary.py`, `drift.py` + log `drift` + report `eval --dataset peak`.
  - **Tổng tự chấm:** 100/100 (+10/10 bonus).
- **Điều học được nhiều nhất:** Một thay đổi trông rất hợp lý trên commit message (*"Nâng model để tăng chất lượng phân loại"*) có thể vượt qua mọi ngưỡng chất lượng tuyệt đối (`score` tăng lên 96.7%, `json_valid` 100%, `tool_error` 0%) nhưng vẫn phá vỡ SLA và ngân sách (chi phí tăng 16.74x, p95 latency tăng 1.74x). Kết hợp **config bundle bất biến có digest + eval gate tương đối so với baseline + Langfuse trace gắn version + rollback bằng dời nhãn** giúp phát hiện và khôi phục sự cố chỉ trong vài giây thay vì mò mẫm nhiều ngày.

---

## 10. Tài liệu tham khảo

- **Tài liệu đã dùng:**
  - Slide & đề bài Day26 (`README.md`, `CHECKPOINTS.md`, `RULES.md`, `RUBRIC.md`, `SUBMISSION.md`).
  - Langfuse Docs — OpenTelemetry & Google ADK Integration (`https://langfuse.com/docs/integrations/google-adk`).
  - Google ADK Python Documentation (`google-adk` v2.16 `Workflow` / `Runner.run_async`).
- **Công cụ AI đã dùng:**
  - **Antigravity (Gemini):** hỗ trợ đọc cấu trúc repo, gợi ý cài đặt các hàm TODO (`part1_adk_tracing.py`, `bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py`), viết unit test cho `StickyRouter`, chẩn đoán lỗi quota 429 và tổng hợp số liệu từ các file report JSON/trace thật chạy bằng MSSV `2A202603531`. Toàn bộ code đã được kiểm thử qua `pytest -q` và đối chiếu trực tiếp với kết quả chạy thực tế.
