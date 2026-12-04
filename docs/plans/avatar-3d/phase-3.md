# Giai đoạn 3 — Biểu cảm theo ngữ cảnh

Mục tiêu: avatar cười, buồn, ngạc nhiên… đúng ngữ cảnh câu trả lời. Đây là giai
đoạn **duy nhất đụng backend** (`voice_agent/`).

## Cách làm

```
LLM ──► "[happy] Chào bạn!" ──► processor tách thẻ ──┬─► TTS đọc "Chào bạn!"
                                                    └─► RTVI server message ──► client đổi biểu cảm
```

1. Sửa prompt (`voice_agent/config/prompts.py`) để LLM chèn thẻ biểu cảm ở đầu
   câu, từ một danh sách cố định.
2. Thêm một processor Pipecat đứng giữa LLM và TTS: tách thẻ khỏi văn bản và gửi
   sự kiện biểu cảm qua RTVI. Sự kiện RTVI hiện đã đăng ký trong
   `voice_agent/events/rtvi.py`.
3. Client nhận sự kiện, đặt expression VRM (`happy`, `sad`, `angry`,
   `surprised`, `relaxed`…) và trả về trung tính sau một khoảng thời gian.

Danh sách thẻ ban đầu (đủ nhỏ để LLM tuân thủ): `neutral`, `happy`, `sad`,
`surprised`, `thinking`. Thêm khi cần.

## Các bước

| # | Việc | Xong khi |
|---|---|---|
| 3.1 | Sửa prompt, thử với LLM đang dùng | LLM chèn thẻ nhất quán, bằng tiếng Việt vẫn đúng định dạng |
| 3.2 | Processor tách thẻ, đặt đúng vị trí trong `pipeline/builder.py` | TTS không đọc ra thẻ |
| 3.3 | Gửi sự kiện biểu cảm qua RTVI | Client nhận được sự kiện |
| 3.4 | Client: đặt expression, mượt khi chuyển, tự về trung tính | Biểu cảm đổi tự nhiên |

### Điều cần chú ý

- Thẻ có thể bị chia giữa hai đoạn văn bản khi LLM stream. Processor phải xử lý
  thẻ nằm vắt qua ranh giới đoạn.
- LLM đôi khi quên thẻ hoặc bịa thẻ lạ: bỏ qua và giữ biểu cảm trước đó.
- Bot dự phòng (LLM thứ hai) cũng phải tuân thủ cùng định dạng.
- Thêm kiểm thử cho processor tách thẻ.

**Xong khi:** bot biểu cảm đúng ngữ cảnh trong hội thoại thật, và TTS không bao
giờ đọc ra thẻ.

## Kết quả

### 3.1 Prompt

`voice_agent/config/prompts.py`: thêm `EXPRESSION_TAGS` và
`EXPRESSION_INSTRUCTION`, nối vào `DEFAULT_SYSTEM_INSTRUCTION` nên LLM chính và
LLM dự phòng dùng chung. Ai tự đặt `LLM_SYSTEM_INSTRUCTION` thì phải tự thêm
đoạn này.

Thử với Groq `openai/gpt-oss-120b` (nhiệt độ 0.2), 10 câu hỏi tiếng Việt gồm
vui, buồn, thông tin và một câu tiếng Anh: 14/14 câu có thẻ ở đầu, 0 thẻ lạ,
10/10 câu trả lời bắt đầu bằng thẻ, câu hỏi tiếng Anh vẫn trả lời tiếng Việt.
Cảm xúc chọn hợp lý (tin buồn → `sad` rồi `neutral`, trúng số → `happy`).

Chưa thấy `surprised` và `thinking` được dùng trong 10 câu này. Mới thử một lần
trên một LLM; chưa thử LLM dự phòng.

Prompt mới phải đi cùng 3.2; thiếu processor tách thẻ thì TTS đọc ra thẻ.

### 3.2 Processor tách thẻ

`voice_agent/pipeline/processors/expression_tags.py`:

- `ExpressionTagParser`: bộ tách thuần, nhận chữ theo từng đoạn. Gặp `[` thì giữ
  lại cho đến khi biết có phải thẻ không, nên thẻ vắt qua ranh giới đoạn
  (`"["`, `"hap"`, `"py]"`) vẫn đúng. Mọi chữ ngắn trong ngoặc vuông đều bị bỏ
  khỏi lời nói, kể cả thẻ lạ (`[excited]`) hay thẻ bị dịch (`[vui vẻ]`); chỉ thẻ
  trong `EXPRESSION_TAGS` mới được báo. `[1]`, `[2.5]`, `[]` giữ nguyên là chữ.
  Dấu cách ngay sau thẻ bị bỏ để câu không có hai dấu cách. Hết phản hồi mà còn
  `[hap` dở thì trả lại như chữ thường.
- `ExpressionTagProcessor`: bản đầu bọc bộ tách trong `FrameProcessor` đặt sau LLM,
  trước TTS. **Đã xoá (2026-11-20)** vì tin gửi từ chỗ đó tới sai thứ tự; xem mục
  "Độ lệch giữa mặt và giọng". `split_tags` (bộ tách dạng cả chuỗi) và
  `attach_expression_tags` thay thế nó.

Kiểm thử: `tests/test_expression_tags.py`, 28 ca (bộ tách, kể cả cắt giữa từng
ký tự; `split_tags`; `attach_expression_tags` trên TTS giả và trên một
`TTSService` thật qua `pipecat.tests.utils.run_test`). Chạy bằng
`.venv/bin/python -m unittest discover -s tests`. Dùng `unittest` vì dự án chưa
có pytest.

Cuộc gọi thật đã xác nhận TTS không đọc ra thẻ (xem mục Kiểm tra).

Điều cần xem ở 3.4: lịch sử hội thoại do aggregator ghi sau TTS nên **không có
thẻ**; nếu LLM thấy các câu trả lời cũ không thẻ, nó có thể bắt đầu bỏ thẻ ở
các lượt sau. Cần thử hội thoại dài.

### 3.3 Gửi sự kiện biểu cảm qua RTVI

Mỗi thẻ hợp lệ thành một tin RTVI `server-message`:

```json
{"label": "rtvi-ai", "type": "server-message",
 "data": {"type": "avatar-expression", "expression": "sad"}}
```

Client nghe bằng `RTVIEvent.ServerMessage` và lọc `data.type === "avatar-expression"`.
Hằng số `EXPRESSION_MESSAGE_TYPE` nằm trong `expression_tags.py`.

**Cách gửi (hiện tại, hướng A):** `attach_expression_tags(tts)` giữ thẻ trong chữ đi vào TTS. Khi TTS
đẩy `AggregatedTextFrame` của một câu (đúng thứ tự với âm thanh, ngay trước âm thanh câu đó),
bộ bọc `tts.push_frame` bỏ thẻ khỏi khung rồi đẩy tin RTVI ngay sau, nên mỗi tin đi cùng câu của nó.
Chi tiết, số đo và các giới hạn ở mục "Độ lệch giữa mặt và giọng".

**Các bản trước đã bỏ:**
- `RTVIServerMessageFrame` là khung hệ thống, đi ngay lập tức, nên tin tới client lúc LLM vừa viết
  chữ, sớm hơn giọng vài trăm ms đến vài giây.
- `OutputTransportMessageFrame` đặt sau LLM, trước TTS (bản `ExpressionTagProcessor`): chỉ đúng với
  thẻ đầu của lượt. Từ thẻ thứ hai, tin tới sai thứ tự vì mọi câu của một lượt dùng chung một audio
  context và bộ gộp câu cần nhìn trước. Đã đo và xoá.

### 3.4 Client đặt biểu cảm

- `voice-screen.tsx` nghe `RTVIEvent.ServerMessage`, giữ biểu cảm mới nhất trong
  state và truyền xuống `AvatarStage`. Thẻ lạ bị bỏ qua, giữ biểu cảm trước đó.
  Biểu cảm bị xoá khi `orbState` về `listening` (hết lượt bot); thẻ của lượt sau
  tới trong lúc "suy nghĩ", sau mốc đó.
- `use-avatar-state.ts`: bảng `EXPRESSIONS` (thẻ → phần đè lên tư thế) và
  `useAvatarPose(state, muted, expression)`. Biểu cảm chỉ có hiệu lực khi
  `state === "speaking"`; hết nói thì tư thế quay về của trạng thái, nên "tự về
  trung tính" đến từ chính việc chuyển trạng thái, không cần bộ đếm giờ.
- Chuyển mượt nhờ `damp` sẵn có trong `avatar-stage.tsx` (cảm xúc, nghiêng, cúi,
  điểm nhìn).
- Model mặc định (VRM 0.x) có `joy / sorrow / fun / angry` và một nhóm tuỳ chỉnh tên
  `Surprised` (VRM 0.x không có preset `surprised`). Ánh xạ: `happy` → joy 0.5; `sad` →
  sorrow 0.45 và cúi đầu; `surprised` → nhóm `Surprised` 0.6, ngẩng đầu và một chút joy; `thinking` → nghiêng
  đầu, nhìn lên như trạng thái suy nghĩ; `neutral` → mặt trung tính, thay cho
  nụ cười nhẹ nền của trạng thái nói.
- Các giá trị biên độ chỉnh qua `/?avatar-expression` và cuộc gọi thật.
- **Cảm xúc và lip-sync tranh nhau vùng miệng.** *(Ghi chép cũ: số đo dưới đây là của
  `Mocking_Spit_Strawberry`, không đúng cho `AvatarSample_E`; các hằng số `MOUTH_*_OVERLAP` đã bị thay,
  xem mục "Sửa phần miệng của cảm xúc (2026-12-04)".)* Đo trên file model: `joy` làm
  dịch 824/826 đỉnh thuộc vùng miệng của `a/i/u/e/o` (mức dịch trung bình 0.055,
  gần bằng miệng "a" 0.063, cùng chiều, cos +0.67); `sorrow` dịch 807/826 đỉnh,
  mạnh hơn (0.098) và ngược chiều (cos −0.50). Hai thứ cộng dồn nên bản đầu
  (joy 0.8, sorrow 0.7) cho miệng quá lố khi vui và gần như không mở khi buồn.
  Sửa: hạ cường độ như trên và bù trong `avatar-stage.tsx` bằng hệ số nhân độ mở
  của miệng nói (`MOUTH_JOY_OVERLAP = 0.6` giảm, `MOUTH_SORROW_OVERLAP = 0.8`
  tăng, kẹp 0.3–1.8). Sau khi sửa, người thử thấy miệng đã được điều chỉnh.
  Đây là giải pháp bù chứ không triệt để: model chỉ có hình cảm xúc dính vào
  miệng. Cách sạch hơn là model có morph cảm xúc ở mắt/mày tách khỏi miệng.

## Kiểm tra

**Mô phỏng hội thoại dài** (Groq `openai/gpt-oss-120b`, nhiệt độ 0.2, 13 lượt gồm
vui, buồn, ngạc nhiên, hỏi thông tin; lịch sử gửi lại với câu trả lời **đã bỏ
thẻ**, đúng như aggregator ghi): 13/13 lượt có thẻ, 13/13 lượt mở đầu bằng thẻ,
0 thẻ lọt vào lời nói sau khi tách. Thẻ dùng: happy 10, thinking 7, neutral 4,
sad 2, surprised 1. Rủi ro "LLM bỏ thẻ vì lịch sử không có thẻ" **không xảy ra**
trong lần thử này. Chỉ một cuộc, một mô hình, một lần chạy.

Nhận xét chất lượng: bản prompt đầu dùng `thinking` quá nhiều (6–7 lần mỗi
cuộc 13 lượt, ổn định qua 3 lần chạy), cả cho câu hỏi gợi mở và khi liệt kê lời
khuyên (ba câu liên tiếp), nên avatar nghiêng đầu nhìn lên liên tục.

Siết lại: `EXPRESSION_INSTRUCTION` nay mô tả khi nào dùng từng thẻ, `neutral` là
mặc định cho thông tin, giải thích, lời khuyên và câu hỏi thông thường, còn
`thinking` chỉ khi thật sự ngập ngừng, hiếm khi dùng. Chạy lại cùng kịch bản
(Groq `openai/gpt-oss-120b`, 2 lần thành công, lần thứ ba bị giới hạn tốc độ 429):

| | neutral | happy | sad | surprised | thinking |
|---|---|---|---|---|---|
| Trước (3 lần) | 3–6 | 8 | 2 | 0–2 | 6–7 |
| Sau (2 lần) | 10–12 | 6–7 | 2 | 0–1 | 0 |

`thinking` hết, thẻ vẫn ở đầu mọi lượt, không lọt vào lời nói. Đổi lại `neutral`
tăng (mặt đơn điệu hơn), `happy` giảm nhẹ, `surprised` vẫn hiếm. Mới 2 lần chạy
nên số liệu chỉ để tham khảo. Chưa thử trong cuộc gọi thật.

**Cuộc gọi thật** (người thử): TTS không đọc ra thẻ; mặt đổi theo câu nói; miệng
khi vui/buồn đã ổn hơn sau khi chỉnh.

**Tần suất `surprised` (2026-11-21).** Gọi thẳng Groq `openai/gpt-oss-120b`, nhiệt độ
0.2, system prompt mặc định, mỗi câu 3 lần (30 lần gọi). 6 câu gợi ngạc nhiên:
"Thật á? Tôi không tin nổi luôn!" → `surprised` 3/3; câu sinh nhật bất ngờ →
`surprised` 2, `happy` 1; trúng số, gặp lại bạn cũ sau 20 năm, thư trúng tuyển →
`happy` 3/3 mỗi câu; "bạch tuộc có ba trái tim" → `neutral` 3/3. 4 câu đối chứng
(thông tin, lời khuyên, chào hỏi): 0 lần `surprised`. Kết luận: LLM dùng `surprised`
khi người nói tỏ ra ngạc nhiên và không dùng nhầm, còn tin vui nó chọn `happy`; nên
`surprised` hiếm vì ít dịp, không phải vì LLM quên thẻ. Không sửa prompt. Một mô
hình, 6 câu, chưa thử LLM dự phòng. Phía avatar (2026-11-21, ảnh tĩnh Chrome
headless trên `/?avatar-expression`): **lỗi thật**. `avatar-stage` gọi `setValue("surprised")`
nhưng model chỉ có nhóm tên `Surprised` (S hoa), nên biểu cảm này không bao giờ có tác dụng, avatar
chỉ ngẩng đầu và cười nhẹ, gần như `neutral`. Đã sửa bằng bảng `EXPRESSION_NAME` trong
`avatar-stage.tsx` (nay ở `use-avatar-state.ts`); sau sửa miệng tròn mở, khác rõ `neutral` và `happy`. Mắt vẫn không mở to
(morph mắt/mày riêng của VRoid chỉ dịch 3-6 mm). Thêm `MOUTH_SURPRISED_OVERLAP = 0.5` để giảm
độ mở miệng nói khi đang ngạc nhiên; hệ số này đoán bằng mắt, chưa đo như `joy`/`sorrow`.
Thử với miệng giả (`/?avatar-expression&mouth=sim`, ảnh tĩnh): ở `Surprised` 0.8 miệng mở lớn hơn
cả `neutral` mở hết cỡ và gần như luôn mở, nên hạ xuống 0.6; sau đó miệng mở ngang `happy` và
`neutral`. Chuyển cảnh `Surprised` lên 0.77 sau 0,5 s và về 0 sau ~0,75 s, mượt như các cảm xúc
khác. Chưa thử với giọng thật.

**LLM dự phòng, giả lập (2026-11-23).** Chưa có LLM dự phòng thật, nên gọi trực tiếp hai model Groq khác
qua API, kịch bản 13 lượt như trên (system prompt mặc định, nhiệt độ 0.2, lịch sử đã bỏ thẻ, tách bằng
`split_tags`), mỗi model một lần chạy:

| Model | Lượt mở đầu bằng thẻ | Lượt không thẻ | Thẻ lọt vào lời nói | Thẻ dùng |
|---|---|---|---|---|
| `openai/gpt-oss-20b` | 13/13 | 0 | 0 | neutral 8, happy 4, sad 1, surprised 1 |
| `qwen/qwen3.8-27b` | 5/13 | 8 | 0 | neutral 10, happy 1 |

`gpt-oss-20b` tuân thủ tốt như model chính. `qwen3.8-27b` hay quên thẻ (8/13 lượt): không làm hỏng
giọng vì không thẻ nào lọt ra lời nói, nhưng avatar giữ biểu cảm cũ nên gần như đơ. Chưa rõ nó quên
do prompt hay do lịch sử không có thẻ. Kết luận: việc tuân thủ thẻ phụ thuộc model dự phòng được chọn;
prompt dùng chung chưa đủ để đảm bảo. Nếu dùng model kiểu `qwen` làm dự phòng thì cần siết prompt và
thử lại. Đây không phải chạy qua pipeline `LLMSwitcher` thật.

**Nguyên nhân `qwen` quên thẻ, và cách sửa (2026-11-23).** `qwen3.8-27b` làm đúng ở lượt 1, rồi bỏ thẻ
ngay khi lịch sử có câu trả lời không thẻ, tức là nó bắt chước lịch sử. Đã thử, mỗi cách một lần chạy:

| Cách | Lượt mở đầu bằng thẻ |
|---|---|
| Prompt hiện tại, lịch sử bỏ thẻ | 5/13 |
| + câu nhấn mạnh "câu nào cũng phải có thẻ, dù lịch sử không hiện thẻ" | 5/13 |
| + bản ngắn hơn của câu trên | 4/13 |
| Prompt hiện tại, **lịch sử giữ thẻ** (2 lần chạy) | 13/13, 13/13 |

Siết prompt không có tác dụng nên không sửa `prompts.py`. Chỉ giữ thẻ trong lịch sử mới sửa được
(thẻ vẫn bị bỏ khỏi lời nói và phụ đề, chỉ để lại ở phần LLM nhìn thấy). Hiện chưa làm: lịch sử do
aggregator ghi từ `TTSTextFrame` đã bỏ thẻ, nên cần đổi chỗ bỏ thẻ ở `attach_expression_tags`. Model chính
`gpt-oss-120b` chưa cần vì không bị ảnh hưởng. Chỉ nên làm nếu thực sự dùng model kiểu `qwen` làm
LLM chính hoặc dự phòng.

**Hội thoại dài hơn (2026-11-23).** Mô phỏng 36 lượt (vui, buồn, ngạc nhiên, thông tin, lời khuyên, một
câu tiếng Anh), system prompt mặc định, nhiệt độ 0.2, lịch sử đã bỏ thẻ, tách bằng `split_tags`.
Gọi API trực tiếp, mỗi dòng là một lần chạy:

| Model | Lượt mở đầu bằng thẻ | Lượt không thẻ | Thẻ lọt vào lời nói | Mở đầu bằng thẻ theo 3 phần (12 lượt) | Thẻ dùng |
|---|---|---|---|---|---|
| `openai/gpt-oss-120b` lần 1 | 36/36 | 0 | 0 | 12 / 12 / 12 | neutral 41, happy 12, sad 5, surprised 1 |
| `openai/gpt-oss-120b` lần 2 | 36/36 | 0 | 0 | 12 / 12 / 12 | neutral 49, happy 11, sad 5, surprised 2 |
| `openai/gpt-oss-20b` | 36/36 | 0 | 0 | 12 / 12 / 12 | neutral 34, happy 12, sad 2 |

Không thấy dấu hiệu LLM bỏ thẻ dần khi hội thoại dài ra, kể cả khi lịch sử không có thẻ. `thinking`
không được dùng (đúng ý sau khi siết prompt) và `surprised` hiếm. Không có lượt nào lỗi sau các lần thử
lại khi gặp 429. Giới hạn: mô phỏng qua API, hai model, 36 lượt, chưa phải hội thoại bằng giọng thật hay qua
`LLMSwitcher`.

**Chưa kiểm tra** (cập nhật một phần ở mục "Gọi bot thật tự động (2026-12-04)")
- Độ lệch giữa lúc mặt đổi và lúc giọng nói phát: đã đo trên Linux Chrome, xem
  mục dưới. Lỗi thứ tự đã sửa bằng hướng A và nghe thử ổn trên iPhone; chưa đo số
  trên iPhone.
- LLM dự phòng thật qua `LLMSwitcher` (chưa cấu hình trên máy này); mới thử giả lập bằng model khác, xem dưới.
- Lúc đầu có lần người thử không thấy biểu cảm, sau đó thấy; chưa có log để biết
  nguyên nhân.
- Hội thoại dài thật bằng giọng (mới mô phỏng 36 lượt bằng API).

## Độ lệch giữa mặt và giọng (đo 2026-11-20)

**Cách đo:** Chrome chạy tự động trên Linux (micro giả phát giọng VieNeu tiếng
Việt), gọi bot thật với STT và TTS chạy trên máy. Log tạm trong `voice-screen.tsx`
ghi `performance.now()` khi nhận tin `avatar-expression`, `BotStartedSpeaking` và
`BotStoppedSpeaking`; log đã gỡ sau khi đo. Chỉ đo thứ tự thời gian phía trình
duyệt, không nghe được giọng, không đo iPhone hay tai nghe Bluetooth.

| Lượt | Tin biểu cảm | `bot-start` | `bot-stop` |
|---|---|---|---|
| Lời chào | `neutral` @ 4,44 s | 4,77 s | 7,42 s |
| Trả lời 1 câu | `happy` @ 14,12 s | 14,44 s | 17,17 s |
| Trả lời 3 câu (buồn, vui, ngạc nhiên) | `sad` @ 18,90 s, `happy` @ 18,94 s | 19,26 s | 29,82 s |
| Cùng lượt 3 câu | `surprised` @ 29,82 s | | |

- **Thẻ đầu của lượt:** tin tới sớm hơn `bot-start` khoảng 0,3 s. Nhỏ.
- **Từ thẻ thứ hai:** sai. `sad` và `happy` tới cách nhau 41 ms, cùng trước khi giọng
  bắt đầu, nên mặt nhảy ngay sang `happy` và câu buồn được nói với mặt vui.
  `surprised` tới sát `bot-stop`, tức cuối lượt. Chỉ một lượt 3 câu, một lần chạy.
- **Doc 3.3 nói chưa đúng:** "tin tới sau âm thanh câu trước và gần lúc câu sau
  bắt đầu phát" chỉ đúng với thẻ đầu. Phần "đọc từ mã Pipecat" đã bỏ sót hai điều
  dưới đây.

### Nguyên nhân (đọc `pipecat/services/tts_service.py`, Pipecat 1.8.1)

1. **Mọi câu của một lượt dùng chung một audio context** (`_turn_context_id`).
   Khung không phải hệ thống đi qua `_serialization_queue`, và hàng đợi này chỉ nhả
   khung kế tiếp khi cả context trước đã phát hết. Nên tin biểu cảm xếp sau
   *câu đầu* phải chờ cả lượt, không chỉ chờ câu trước nó.
2. **Bộ gộp câu cần nhìn trước.** Câu 1 chỉ được đóng khi chữ đầu của câu 2 tới.
   Processor hiện đẩy tin `happy` ngay sau thẻ, tức *trước* chữ đầu của câu 2, nên
   tin được xếp vào hàng đợi trước khi câu 1 kịp vào. Đó là lý do `sad` và `happy`
   tới liền nhau.

### Đã thử và bỏ (2026-11-20)

Hoãn tin tới sau đoạn chữ đầu tiên theo thẻ (để bộ gộp đóng câu trước rồi mới xếp
tin). Chạy lại cùng kịch bản: `sad` tới đúng lúc giọng bắt đầu (19,61 s so với
19,95 s), nhưng `happy` và `surprised` cùng tới lúc `bot-stop` (29,23 s). Nguyên
nhân 1 vẫn còn, nên chỉ sửa được thẻ đầu. Không giữ thay đổi này; bản diff nằm ở
scratchpad của phiên, không trong repo.

### Hướng A: đã thử và chạy được (2026-11-20, đã commit ở `d2da6b7`)

Thẻ đi cùng chữ vào TTS thay vì bị tách ở trước. `attach_expression_tags(tts)` trong
`expression_tags.py`, gọi ở `pipeline/builder.py` thay cho `ExpressionTagProcessor` (đã xoá):

- một text transformer bỏ thẻ khỏi chữ gửi đi tổng hợp giọng;
- `tts.push_frame` được bọc (ở mức đối tượng): khi TTS đẩy `AggregatedTextFrame` của
  một câu (đúng thứ tự với âm thanh, ngay trước âm thanh câu đó), bỏ thẻ khỏi
  khung rồi đẩy tin RTVI ngay sau. `TTSTextFrame` (phụ đề, lịch sử hội thoại) cũng
  được bỏ thẻ nhưng không gửi tin lần hai.

Đo lại cùng kịch bản 3 câu, hai lần chạy (Linux Chrome, giọng VieNeu), thời điểm
tính từ `bot-start`:

| Lần | `sad` | `happy` | `surprised` | `bot-stop` |
|---|---|---|---|---|
| 1 | −0,29 s | +3,5 s | +6,3 s | +9,2 s |
| 2 | −0,30 s | +4,8 s | +8,3 s | +11,4 s |

Tin tới rải theo lượt, khoảng cách giữa các tin gần bằng thời lượng từng câu, thay
vì dồn ở đầu hoặc cuối như trước. Log phía server cho thấy chữ gửi TTS không có
thẻ, và chữ trong phụ đề ở trang không có thẻ. Chưa thấy lỗi nào.

**Nghe thử trên iPhone (2026-11-20, người dùng, Safari, qua `tailscale serve`, bot
thật, bản build có hướng A):** mặt đổi cùng lúc giọng chuyển sang câu mới; câu buồn
hiện mặt buồn; không lần nào đọc ra chữ thẻ; phụ đề không có thẻ hay ngoặc vuông.
Nhận xét bằng mắt và tai, không đo bằng số, không ghi riêng từng lượt.

**Giới hạn:** số đo ở trên chỉ là thứ tự thời gian phía trình duyệt trên Linux,
hai lần chạy, một kịch bản; đánh giá "đúng lúc" trên iPhone là của người nghe.

**Còn phải xem:**
- Lịch sử hội thoại của LLM vẫn không có thẻ (như trước), vì `TTSTextFrame` bị bỏ
  thẻ; rủi ro "LLM bỏ thẻ ở lượt sau" vẫn chỉ được kiểm bằng mô phỏng.
- Câu chỉ gồm thẻ (`[happy]` một mình, hoặc thẻ lẻ sau câu cuối): từng gây lỗi, **đã sửa
  (2026-12-04)**, xem mục "Sửa lỗi thẻ lẻ".
- Bọc `tts.push_frame` ở mức đối tượng phụ thuộc việc Pipecat gọi `self.push_frame`.
  Quyết định giữ cách này thay vì lớp con (5 nhà cung cấp TTS ở `factory.py`, mỗi
  nhà một lớp là quá nhiều); thay vào đó `AttachToRealTTSTest` chạy trên một
  `TTSService` thật và **sẽ fail nếu nâng cấp Pipecat làm đổi cách TTS đẩy khung**
  (đã thử bằng cách bỏ dòng gán `tts.push_frame`: test fail). Nếu đổi nhà cung cấp
  TTS thì vẫn phải thử lại, nhất là Cartesia ở chế độ TOKEN, nơi
  `AggregatedTextFrame` được gộp khác (xem `tts_service.py` `_is_streaming_tokens`).

Hướng B (mỗi câu một audio context) và C (chỉ giữ thẻ đầu) không còn cần thiết.
Kịch bản đo nằm ở scratchpad (`run.mjs`, `pad.wav`), không trong repo.

## Gọi bot thật tự động (2026-12-04)

**Cách đo:** bot và web chạy từ mã nguồn trên máy (cổng 7860, 5173), Chrome headless trên Linux, bậc nhẹ.
`getUserMedia` được thay bằng luồng WebAudio phát giọng người dùng do VieNeu tạo (giọng "Mai Anh"); tin RTVI
được ghi lại từ data channel. STT, TTS tự host; LLM là Groq theo cấu hình mặc định. Một lần chạy, chạy
trước khi sửa lỗi thẻ lẻ. Kịch bản nằm ở scratchpad của phiên, không trong repo.

| Kiểm tra | Kết quả |
|---|---|
| 12 lượt bằng giọng qua STT → LLM → TTS | 12/12 có phản hồi; lời chào và 12 câu trả lời đều mở đầu bằng thẻ |
| `surprised` | 3/3 câu gây ngạc nhiên. Hai ảnh chụp đã xem: miệng mở tròn |
| Thẻ trong phụ đề | Không thấy ngoặc vuông trong 69 tin `bot-output` / `bot-tts-text` |
| Thẻ đầu của lượt | Tới trước `bot-started-speaking` khoảng 0,3 s |
| Thẻ thứ hai (2 lượt có) | Tới 3,3 s và 2,3 s sau `bot-started-speaking`, tức rải theo câu |

Giới hạn: người dùng là giọng tổng hợp; ảnh tĩnh không đánh giá được độ tự nhiên khi chuyển động; chưa phải
iPhone; chưa phải LLM dự phòng hay TTS khác.

Ghi nhận thêm:
- `bot-llm-text` và `bot-transcription` vẫn chứa thẻ (đó là chữ thô của LLM). Không thấy `apps/web` hay
  `apps/mobile` dùng hai sự kiện này; client mới nếu dùng thì phải tự bỏ thẻ.
- Container `voice-agent` đang chạy trên máy được tạo ngày 2026-10-11 và không có `expression_tags.py`;
  muốn dùng bản đó thì phải build lại (`make up`).

## Sửa lỗi thẻ lẻ (2026-12-04)

**Lỗi:** chữ chỉ gồm thẻ vẫn được gửi sang TTS dưới dạng chuỗi rỗng. Tái hiện trong cuộc gọi thật (gửi chữ
qua RTVI `send-text`, ép LLM chỉ trả `[happy]`): VieNeu trả HTTP 400, sau khoảng 3 s thêm lỗi
`completed with no audio`; client nhận cả hai tin `error` (`fatal: false`), bot im lặng.

**Cách sửa:** `attach_expression_tags` gắn thêm bộ lọc `_SkipTagOnlyText` vào TTS. Bộ lọc chữ chạy **trước
khi** Pipecat mở audio context, và kết quả rỗng thì câu bị bỏ qua ngay. Lần thử chặn ở `run_tts` trước đây
bị treo vì lúc đó context đã mở. Thẻ không kèm chữ nào cũng **không gửi tin biểu cảm**: nó không có câu để
đi cùng, và gửi ngay có thể đổi mặt khi câu trước còn đang phát. Ở chế độ TOKEN bộ lọc không bỏ gì, vì thẻ có
thể là một token riêng trong khi câu của nó chưa tới.

**Kiểm tra:**
- 28 test qua, gồm trên `TTSService` thật: thẻ lẻ không gọi `run_tts`, không có `TTSStartedFrame`, `ErrorFrame`
  hay tin biểu cảm, xong dưới 2 s.
- `VieNeuTTSService` thật: `[happy]` không lỗi, không audio (0,06 s); `[sad] Buồn quá. [happy]` chỉ nói
  "Buồn quá.", chỉ gửi `sad`, không lỗi.
- Cuộc gọi thật (gửi chữ qua RTVI): hai lượt LLM chỉ trả `[happy]` bị bỏ qua, không có tin `error`, các lượt
  sau trả lời bình thường.

**Còn lại:**
- Lượt chỉ có thẻ thì bot vẫn im lặng và không có câu trả lời nào được ghi vào lịch sử. Trong lần thử, lượt
  sau LLM thấy hai tin người dùng liền nhau và lại trả `[happy]`; câu ép là tình huống nhân tạo, chưa biết
  có xảy ra trong hội thoại thường không.
- Chế độ TOKEN (Cartesia) chưa thử với TTS thật.
- Bộ lọc được gắn bằng thuộc tính riêng `tts._text_filters`; `AttachToRealTTSTest` sẽ fail nếu Pipecat đổi
  đường này.

## Sửa phần miệng của cảm xúc (2026-12-04)

**Lỗi:** hai hệ số bù `MOUTH_JOY_OVERLAP = 0.6` và `MOUTH_SORROW_OVERLAP = 0.8` được thêm ở `94d0eb8`
(2026-10-31), khi model mặc định còn là `Mocking_Spit_Strawberry`, và không được đo lại khi đổi sang
`AvatarSample_E`. Số đỉnh 826 ghi ở mục 3.4 khớp file Mocking Spit.

Đo lại trên file `.vrm` (độ hở môi theo chiều dọc, 1,00 = miệng "a" mở hết):

| Morph trên `AvatarSample_E` | Độ hở môi | Code cũ giả định |
|---|---|---|
| `joy` | +1,52 | mở thêm 0,6 |
| `sorrow` | +0,58 | khép bớt 0,8 (ngược chiều) |
| `surprised` | +1,41 | 0,5, đoán bằng mắt |
| `fun` | −0,01 | không dùng |

Nên `happy` và `surprised` há miệng cả khi bot im, và với `sad` code còn tăng độ mở miệng nói.

**Cách sửa** (`80a5d70`, `components/avatar/mouth-parts.ts`): model VRoid tách morph `Fcl_BRW_*`, `Fcl_EYE_*`,
`Fcl_MTH_*`, còn expression bind `Fcl_ALL_*` (trong vùng miệng, `ALL` bằng đúng `MTH`, sai lệch 0 mm). Phần
`MTH` được trừ bớt bằng trọng số âm, mắt và mày giữ nguyên cường độ:

| Cảm xúc | Phần miệng giữ lại (`keep`) | Ghi chú |
|---|---|---|
| `happy` | 0,25 | Phần đã trừ bù bằng `Fcl_MTH_Fun` (cười khép) |
| `sad` | 0,5 | |
| `Surprised` | 0,5 | Thử 0,3 thì gần giống `neutral` |

Miệng nói nhân thêm `1 − 0,8 × độ hở còn lại`, kẹp 0,5–1. Các giá trị `keep` và 0,8 chỉnh bằng mắt trên ảnh.
Model không tách morph như vậy vẫn dùng cách co giãn cũ cho `happy` và `sad` (hệ số của Mocking Spit); hệ số
cũ cho `surprised` đã bỏ. Chưa chạy thử model khác.

Độ hở môi ước tính khi đang nói (cộng tuyến tính từ số đo trên; phần giọng lấy trung vị 0,47 của 12 đoạn
VieNeu, xem `phase-2.md`):

| | Thẻ `neutral` | Không thẻ | `happy` | `sad` | `surprised` |
|---|---|---|---|---|---|
| Trước | 0,47 | 0,78 | 1,09 | 0,90 | 1,49 |
| Sau | 0,47 | 0,53 | 0,59 | 0,55 | 0,80 |

**Sprite** (`3f8b42a`): `sprite-capture.tsx` gọi `surprised` chữ thường nên ảnh sprite không có biểu cảm
này. `EXPRESSION_NAME` nay ở `use-avatar-state.ts` và dùng chung. Chụp lại 16 ảnh: 9 ảnh `happy`, `sad`,
`surprised` đổi; 7 ảnh `neutral`, `thinking`, `blink` giống từng byte.

**Kiểm tra:** `tsc -b` và build qua. So ảnh trước và sau trên Chrome headless (trang `/?avatar-expression`, bậc
nhẹ, mức miệng ghim tạm ở 0 và 0,47) và so 16 sprite. Gọi thử bản build qua địa chỉ Tailscale từ máy này
(gửi chữ, bậc sprite và nhẹ): bot trả lời, trang không báo lỗi.

**Chưa kiểm tra:** chuyển động khi gọi bằng mic thật; iPhone. `surprised` có thể quá nhẹ vì mắt model gần như
không mở to; muốn rõ hơn thì tăng `keep` của `Surprised`, rồi chụp lại sprite.
