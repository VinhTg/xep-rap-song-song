# Đưa trang lên Google Cloud Run

Cần một tài khoản Google có bật thanh toán và [Google Cloud CLI](https://cloud.google.com/sdk/docs/install). Google tự dựng image từ `Dockerfile`, máy bạn không cần Docker. Chạy các lệnh từ thư mục gốc của repo, thay `MA_DU_AN` bằng mã dự án của bạn.

```powershell
gcloud auth login
```

```powershell
gcloud config set project MA_DU_AN
```

```powershell
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
```

```powershell
gcloud run deploy xep-rap --source . --region asia-east1 --allow-unauthenticated --cpu 4 --memory 4Gi --min-instances 0 --max-instances 1 --timeout 300 --scaling-cpu-target disabled
```

Lệnh cuối in ra địa chỉ `https://…run.app`. Bản này dùng thuật toán ghép ô cũ.

## Bản chạy BOLT

BOLT nằm trong repo riêng tư ITHackPackingSolver, clone cạnh repo này. Sau khi đã tạo dịch vụ bằng các lệnh trên, dùng script sau để đưa web kèm BOLT lên và để cập nhật về sau:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/deploy_bolt.ps1 -Project MA_DU_AN
```

- Thêm `-Try` để chỉ tạo một địa chỉ thử `https://bolt---…run.app`, người xem vẫn ở bản cũ.
- Thêm `-BuildAccount TEN@MA_DU_AN.iam.gserviceaccount.com` nếu dự án dùng tài khoản dựng riêng.
- Mã BOLT được lưu trong Cloud Storage và Artifact Registry của dự án. Người xem trang không tải được, nhưng ai có quyền trong dự án Google Cloud thì đọc được. Đừng mở công khai hai nơi đó.
- Đừng chạy lại lệnh `gcloud run deploy --source .` ở trên, vì nó đưa trang về thuật toán cũ.

## Cấu hình

- `--max-instances 1` là bắt buộc: lượt xếp nằm trong bộ nhớ của một máy, nên máy thứ hai sẽ không thấy lượt đó. Nó cũng chặn chi phí tăng theo số máy.
- `--scaling-cpu-target disabled` giữ cho trang vẫn mở được khi đang xếp. Thiếu nó, Cloud Run thấy bộ giải dùng hết CPU thì coi máy đã đầy và trả lỗi 429 cho người xem khác.
- `asia-east1` (Đài Loan) thuộc nhóm giá thấp, nơi phần miễn phí được tính đủ.

## Giữ trong mức miễn phí

Mức miễn phí mỗi tháng là 180.000 vCPU-giây, tức 45.000 giây với 4 vCPU. Cloud Run tính cả thời gian phục vụ trang, không chỉ lúc xếp.

Trang chỉ cho xếp tổng cộng 1.200 giây mỗi ngày, khoảng 10 lượt 120 giây hoặc nhiều lượt nhanh. Bộ đếm nằm trong bộ nhớ, nên về 0 khi Cloud Run tắt máy lúc vắng người. Vì vậy đây là cách hạn chế, **không phải mức trần chi phí**. Muốn có mức trần thật, vào **Billing → Budgets & caps → Create new**, chọn **Spend cap enforcement** cho dịch vụ Cloud Run của dự án.

Chạm trần thì trang tạm dừng tới đầu tháng sau hoặc tới khi bạn gỡ trần. Google tính trần theo giá gốc, trước ưu đãi và có độ trễ. Phần miễn phí có giá gốc khoảng 125.000 đ/tháng, nên đặt trần thấp hơn có thể làm trang dừng dù chưa mất tiền.

Tăng giới hạn cho ngày trình diễn:

```powershell
gcloud run services update xep-rap --region asia-east1 --update-env-vars DAILY_SECONDS=7200
```

Tắt trang nhưng giữ dự án:

```powershell
gcloud run services delete xep-rap --region asia-east1
```

Cách này để lại image trong Artifact Registry, có thể tính phí lưu trữ khi vượt mức miễn phí. Nếu dự án chỉ dùng cho trang này thì xóa cả dự án là gọn nhất:

```powershell
gcloud projects delete MA_DU_AN
```

## Khác gì bản chạy trên máy

- Mỗi lúc chỉ một người xếp. Đóng hoặc tải lại trang thì lượt của mình dừng sau khoảng 25 giây.
- Lượt nào quá giờ 30 giây sẽ bị dừng.
- `deploy_bolt.ps1` đưa kèm 1.000 test ban tổ chức đã công khai, nếu ZIP đó có trong `Demo_Hackathon/`. Lệnh `--source .` thì không, trang chỉ có 4 bộ của ban tổ chức.
- Số bộ có thể ít hơn chạy trên máy tính, vì CPU chậm hơn mà thời gian tìm cố định. Trang có ghi chú điều này.
