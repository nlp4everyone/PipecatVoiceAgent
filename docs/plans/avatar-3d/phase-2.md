# Giai đoạn 2 — Mấp máy môi theo giọng bot

Mục tiêu: miệng avatar khớp với giọng bot, không giật, hợp với tiếng Việt.

## Cách làm

Dùng `AnalyserNode` trên `MediaStreamTrack` của bot (đã có hạ tầng tương tự ở
`lib/visualizer.ts`) để lấy biên độ và dải tần, làm mượt, rồi ánh xạ sang các
expression `aa / ih / ou / ee / oh`.

- Biên độ quyết định mức mở miệng.
- Dải tần chính (thấp / giữa / cao) gợi ý hình miệng gần đúng.
- Giới hạn cường độ tối đa cho chibi: đầu to nên miệng mở quá lố sẽ lộ ngay.
- Tiếng Việt có nhiều nguyên âm hơn 5 hình miệng của VRM; một số âm sẽ gộp
  chung một hình. Với avatar cách điệu, chênh lệch này thường khó thấy, nhưng
  phải xem bằng mắt với giọng VieNeu thật.
- Thanh điệu đổi cao độ chứ không đổi hình miệng nên không xử lý riêng.

## Các bước

| # | Việc | Xong khi |
|---|---|---|
| 2.1 | `use-avatar-lipsync`: lấy biên độ và dải tần từ track của bot | Có tín hiệu 0–1 theo thời gian |
| 2.2 | Làm mượt (tấn công nhanh, thả chậm) và giới hạn cường độ | Miệng không giật |
| 2.3 | Ánh xạ sang expression VRM | Miệng đổi hình theo giọng |
| 2.4 | Tinh chỉnh với giọng VieNeu và model đã chọn | Nhìn tự nhiên khi bot nói vài câu dài |
| 2.5 | *(Tuỳ chọn)* Hướng nhẹ theo chữ: ánh xạ nguyên âm sang viseme | Chỉ làm nếu 2.4 chưa đủ đẹp **và** TTS có mốc thời gian theo từ |

### Điều chưa biết

VieNeu và Cartesia có trả mốc thời gian theo từ hay không: đã kiểm tra ở 2.5
bên dưới.

**Xong khi:** nói chuyện vài phút với bot, miệng khớp giọng và không giật.

## Kết quả

### 2.1–2.3 Lip-sync theo biên độ

`components/avatar/use-avatar-lipsync.ts`: `AnalyserNode` trên track của bot,
năng lượng trung bình quyết định độ mở, ba dải tần (200–700, 700–1800,
1800–4000 Hz) chia tỉ lệ cho `aa / oh+ou / ee+ih`. Làm mượt bằng `damp`
(`ATTACK` nhanh, `RELEASE` chậm), giới hạn `MAX_OPEN = 0.7`.

### 2.4 Tinh chỉnh với giọng VieNeu thật

Gọi bot thật với giọng "Mai Anh" (`vieneu-v3-turbo`). Nhận xét: miệng ổn, khớp
nhịp ngắt nghỉ; đôi lúc thấy hơi nhanh. Hằng số hiện tại `ATTACK = 35`,
`RELEASE = 12`, `NOISE_FLOOR = 0.12`, `FULL_LEVEL = 0.5`, `MAX_OPEN = 0.7`.

**Đã chốt (2026-11-18), chấp nhận bằng mắt.** Lần ghi gốc ở trên chưa nói dùng model nào (nhiều khả năng là
Mocking Spit, mặc định lúc đó). Ngày 2026-11-16 người dùng xem lại trên iPhone khi gọi bot thật với
`AvatarSample_E` (model dùng lâu dài): lip-sync rõ, không quá lệch (nhận xét bằng mắt, chưa đo độ trễ bằng số).
Giữ nguyên hằng số hiện tại (`ATTACK = 35`, `RELEASE = 12`); gợi ý `ATTACK = 20`, `RELEASE = 7` ở bản ghi gốc
chưa bao giờ được áp dụng và không còn cần. Phần phần mềm gần như chắc chắn nhỏ (`AnalyserNode` đọc đúng track
đang phát); phần khó đoán là độ trễ đầu ra âm thanh của máy, nhất là tai nghe Bluetooth, chỉ đo được bằng quay
chậm từ thiết bị thứ hai. Nếu sau này thấy miệng lệch ở một thiết bị cụ thể thì mới đo lại; hướng sửa là thêm
độ trễ nhỏ cho miệng. Chi tiết ở `phase-1.md`, mục "Lip-sync trên `AvatarSample_E`".

**Việc tuỳ chọn, hạ ưu tiên (2026-11-19):** `use-avatar-lipsync.ts` import `MathUtils` từ `three` (dùng `clamp` ở dòng 47
và `damp` ở dòng 96), nên bậc sprite, vốn import file này, kéo theo chunk `three.core` (~377 KB; xem `phase-4.md`,
mục sprite). Chỉ người vào thẳng bậc sprite mới chịu: máy không có WebGL, hoặc máy đã nhớ là không chạy nổi 3D
(`quality.ts`, `shouldUseSprite`). Máy tự hạ từ 3D xuống sprite giữa chừng đã tải `three.core` rồi nên không tiết kiệm
được gì; người chỉ dùng quả cầu không bị ảnh hưởng. **Quyết định: không làm bây giờ.** Nếu làm: thay bằng hai hàm
`clamp` và `damp` tự viết (`x + (y - x) * (1 - exp(-lambda * dt))`), build để kiểm tra `three.core` đã biến khỏi chunk
sprite chưa (chưa kiểm tra đường import khác có kéo `three` hay không), rồi xem lại lip-sync trên thiết bị vì sai công
thức sẽ đổi cảm giác miệng mà không báo lỗi.

### 2.5 Viseme theo chữ: bỏ

Điều kiện làm 2.5 là TTS có mốc thời gian theo từ. Đã kiểm tra:

- **VieNeu**: không có. `/v1/audio/speech` không nhận tham số timestamp; gọi
  thật ở chế độ `sse` chỉ trả `speech.audio.delta` và `speech.audio.done`, với
  các khoá `type`, `audio`, `usage`.
- **Cartesia**: có, đọc từ tài liệu (chưa gọi thật vì chưa có khoá). Tham số
  `add_timestamps` (mặc định `false`) làm server gửi thông điệp
  `type: "timestamps"` với `word_timestamps.{words,start,end}` tính bằng giây.
  Pipecat đã xử lý sẵn (`pipecat/services/cartesia/tts.py`). Docs không nói
  model hay ngôn ngữ nào hỗ trợ; tiếng Việt (`vi`) có trong danh sách ngôn ngữ
  nhưng chưa xác nhận có timestamp. Changelog Sonic 3.5 ghi thời điểm bắt đầu
  từ có thể đổi.

Bot đang dùng VieNeu nên bỏ 2.5; biên độ là lựa chọn thực tế.

## Hướng cải thiện sau

Chỉ đáng làm nếu hình miệng sai rõ (ví dụ "u" ra hình "a") hoặc avatar trở
thành điểm nhấn chính. Muốn mô phỏng đúng cần ba thứ:

1. **Dữ liệu âm vị có thời gian**: mốc âm vị từ TTS (Cartesia có
   `add_phoneme_timestamps`, chưa kiểm tra với tiếng Việt), hoặc forced
   alignment trên văn bản và âm thanh đã sinh, hoặc mô hình âm thanh → khuôn
   mặt (kiểu Audio2Face).
2. **Model đủ hình miệng**: VRM chỉ có 5 hình, không đủ cho môi khép (b, m, p),
   răng cắn môi (f, v), môi chu (u, ô, ơ). Cần viseme (kiểu 15 viseme Oculus)
   hoặc ARKit 52 blendshape. Chưa kiểm tra model Mocking Spit có đủ không.
3. **Động học và đồng bộ**: coarticulation (hình miệng phụ thuộc âm trước và
   sau), nhìn trước (môi chuyển trước tiếng một chút), bù độ trễ đệm và phát
   cho mốc thời gian từ TTS.

Riêng tiếng Việt: thanh điệu không đổi hình miệng; nhiều nguyên âm đôi và ba
(ia, ua, ươ, uyê) đổi hình trong một âm tiết; phụ âm cuối p, m khép môi còn
t, c, ng, nh thì không. Chữ viết gần với âm đọc nên từ chữ ra âm vị khá dễ.

| Mức | Cần gì | Độ chính xác |
|---|---|---|
| Hiện tại | Biên độ + phổ | Ổn cho avatar cách điệu |
| Trung bình | Mốc từ + chữ + biên độ (đổi sang Cartesia) | Hình miệng đúng hơn, nhịp vẫn theo biên độ |
| Cao | Mốc âm vị + model có viseme + coarticulation | Khớp sát |

Mức trung bình: chữ chọn hình (a, i, u, e, o), biên độ thật quyết định lúc mở
và mức mở. Mốc theo từ không cho biết nguyên âm nằm ở đâu trong từ.

## Đo lip-sync bằng số (2026-12-04)

**Cách đo:** 12 đoạn giọng VieNeu ("Mai Anh") phát qua WebAudio vào đúng `createVisualizerAnalyser` và
`mouthTargets` trong Chrome headless trên Linux; làm mượt tính lại bằng cùng công thức `damp`. Độ trễ lấy từ
tương quan chéo giữa độ mở miệng và biên độ file. **Không qua WebRTC, chưa tính độ trễ loa hay tai nghe.**

| 30 khung/giây | `ATTACK/RELEASE` 35/12 (đang dùng) | 20/7 |
|---|---|---|
| Độ trễ miệng so với tiếng, trung vị (nhỏ nhất – lớn nhất) | 70 ms (50–110) | 80 ms (50–310) |
| Tương quan với biên độ, trung vị | 0,50 | 0,45 |
| Khép miệng (< 0,08) ở quãng nghỉ ≥ 250 ms | 4/5 | 1/5 |
| Số lần đổi chiều mỗi giây | 3,7 | 1,7 |

Ở 20 khung/giây: độ trễ trung vị 60 ms (35/12) và 110 ms (20/7), lớn nhất 350 ms ở cả hai; khép ở quãng nghỉ
2/5 và 0/5.

- **Giữ 35/12:** 20/7 êm hơn nhưng hay không kịp khép miệng. Mẫu quãng nghỉ nhỏ (5).
- **Miệng ít biên độ:** tổng viseme trung vị khoảng 0,60, trần `MAX_OPEN` 0,7; 66% khung có tiếng đạt từ 0,55.
  Nâng `FULL_LEVEL` có thể cho nhiều biên độ hơn (chưa thử).
- **Sprite:** mô phỏng ngưỡng hiện tại ở 20 khung/giây, ảnh `closed/small/wide` chiếm 4% / 7% / 89% số khung,
  đổi ảnh 1,4 lần/giây. `WIDE_ON = 0.35` nhiều khả năng quá thấp. Chưa chỉnh.
- Biểu cảm cộng dồn với miệng nói đã sửa riêng, xem `phase-3.md`, mục "Sửa phần miệng của cảm xúc".
