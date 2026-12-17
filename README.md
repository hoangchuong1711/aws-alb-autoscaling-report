# Website High Availability với ALB và EC2 Auto Scaling

Đồ án môn Cloud Computing, đợt 2, học kỳ 1 năm học 2026–2027. Nhóm Compute & Networking thực hiện dưới sự hướng dẫn của giảng viên Huỳnh Xuân Phụng.

## Thành viên

| Họ tên | MSSV |
| --- | --- |
| Nguyễn Lê Hoàng Chương | 24110172 |
| Trần Minh Luân | 24110278 |

## Kiến trúc

Nhóm triển khai HAWeb trên AWS Learner Lab tại `us-east-1`. Application Load Balancer (ALB) nhận yêu cầu HTTP và chuyển tới các máy chủ Apache trong Auto Scaling Group (ASG). Trang chủ hiển thị Instance ID và Availability Zone (AZ) để kiểm tra máy nào phản hồi.

![Sơ đồ kiến trúc dự kiến tuần 1](docs/architecture/HAWeb_Kien_truc_du_kien_Tuan_1.drawio.png)

Sơ đồ tuần 1 bao gồm cả các thành phần dự kiến. Đến tuần 2, nhóm đã dùng CloudWatch để theo dõi quá trình tăng và giảm số EC2. Nhóm dự kiến bổ sung thông báo SNS trong tuần 3.

## Tiến độ

| Tuần | Công việc | Trạng thái |
| --- | --- | --- |
| 1 | Thiết kế kiến trúc, tạo VPC, subnet, Internet Gateway, route table và Security Group | Đã duyệt |
| 2 | Triển khai website, ALB và ASG. Kiểm tra phân phối tải qua hai AZ và đo một chu kỳ scale-out, scale-in | Đã kiểm thử |
| 3 | Kiểm thử khi một máy dừng, so sánh mục tiêu CPU 80% và 15%, cấu hình SNS và chuẩn bị CloudFormation | Dự kiến |
| 4 | Kiểm thử tổng thể, phân tích chi phí, hoàn thiện báo cáo và demo | Dự kiến |

## Cấu hình tuần 2

| Thành phần | Cấu hình |
| --- | --- |
| Mạng | `HAWeb-vpc` (10.0.0.0/16), hai subnet công cộng 10.0.0.0/24 tại us-east-1a và 10.0.1.0/24 tại us-east-1b |
| Security Group | `HAWeb-ALB-SG` nhận TCP 80 từ Internet. `HAWeb-EC2-SG` chỉ nhận TCP 80 từ nhóm của ALB |
| Launch Template | `HAWeb-LT-01`, Amazon Linux 2023 x86_64, t3.micro, 8 GiB gp3, LabInstanceProfile. [User Data](scripts/user-data.sh) cài Apache, lấy thông tin máy qua IMDSv2 và tạo trang chủ |
| Target Group | `HAWeb-TG`, HTTP 80, kiểm tra `/health` mỗi 30 giây, timeout 5 giây, mã 200. Cả hai ngưỡng Healthy và Unhealthy đều bằng 2 |
| ALB | `HAWeb-ALB`, internet-facing, listener HTTP 80 chuyển tới HAWeb-TG |
| ASG | `HAWeb-ASG`, Min / Desired ban đầu / Max = 1 / 1 / 4. Kiểm tra EC2 và ELB, grace period 180 giây |
| Target Tracking | `HAWeb-CPU-Tracking` theo CPU trung bình của ASG, mục tiêu 50%, warm-up của policy 120 giây, bật scale-in |

## Kết quả kiểm thử ngày 16/12/2026

Trong phép thử cân bằng tải, nhóm tạm đặt Desired Capacity bằng 2. Cùng một DNS của ALB trả về hai Instance ID thuộc hai AZ khác nhau. Nhóm đưa Desired về 1 trước khi chạy Locust và để chính sách tự điều chỉnh trong suốt phép đo.

### Kết quả Locust

Tại thời điểm chụp Hình 4.8, Locust ghi nhận 10 người dùng đồng thời, 465 yêu cầu, 0 lỗi và tốc độ tức thời 5 yêu cầu/giây. Thời gian phản hồi trung vị là 1.500 ms, p95 là 1.800 ms và p99 là 2.000 ms.

### Diễn biến Auto Scaling

CPU trung bình đạt đỉnh 98,7% lúc 15:16. Bảng dưới lấy thời điểm kích hoạt chính sách từ Activity history, theo giờ Việt Nam (UTC+7).

| Kích hoạt | Thay đổi Desired | Hoạt động EC2 hoàn tất |
| --- | --- | --- |
| 15:18:54 | 1 → 2 | 15:21:05 |
| 15:21:54 | 2 → 4 | 15:24:09 |
| 15:38:51 | 4 → 3 | 15:44:47 |
| 15:40:00 | 3 → 2 | 15:45:32 |
| 15:41:00 | 2 → 1 | 15:46:58 |

Cả sáu hoạt động đều có trạng thái Successful. Lần tăng từ 2 lên 4 tạo hai EC2 cùng lúc. Lúc 15:22, ASG ghi nhận 4 máy InService nhưng ALB mới ghi nhận 2 target Healthy. Đến 15:23, cả 4 target đều Healthy. Lúc 15:47, nhóm còn 1 máy Healthy với CPU trung bình 0,41%.

[CSV kết quả CloudWatch](docs/data/tuan2/scaling-results.csv) gồm 11 mốc chọn từ bảng 4.7, trong khoảng 15:00–16:00 (UTC+7). CloudWatch dùng Average theo chu kỳ 1 phút. HealthyHostCount tính trên cả hai AZ của HAWeb-TG. Mốc 15:24 là lúc CPU giảm còn 0,45%. Nhóm chưa xác định chính xác thời điểm dừng Locust.

Khi ASG chỉ duy trì một máy, AZ còn lại chưa có máy dự phòng đang phục vụ. Phép thử chuyển đổi khi một máy gặp lỗi cần ít nhất hai target Healthy ở hai AZ.

## Chạy lại kịch bản Locust

Từ thư mục gốc của repo, chạy các lệnh sau trong PowerShell với Python đã cài đặt.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install locust
.\.venv\Scripts\python.exe -m locust -f tests/locustfile.py --web-host 127.0.0.1
```

1. Kiểm tra `/health` trả HTTP 200. Giới hạn `/work` cho IP máy kiểm thử trên ALB của nhóm.
2. Mở [Locust](http://127.0.0.1:8089), nhập Host dạng `http://<DNS-ALB>` không có dấu gạch chéo cuối. [Kịch bản](tests/locustfile.py) gửi GET tới `/work` và kiểm tra phản hồi `ok`.
3. Bắt đầu với 10 người dùng, tăng 1 người/giây. Theo dõi CPU, Desired, InService và Healthy. Khi ASG tăng máy, dừng tải, ghi giờ dừng và tiếp tục theo dõi đến khi ASG giảm máy.

## Tài liệu

- [Báo cáo tuần 1](docs/Bao_cao_tuan_1.docx)
- [Sơ đồ kiến trúc tuần 1](docs/architecture/HAWeb_Kien_truc_du_kien_Tuan_1.drawio.png)
- [Báo cáo tuần 2](docs/Bao_cao_tuan_2.docx)
- [Số liệu kiểm thử tuần 2](docs/data/tuan2/scaling-results.csv)

## Quy ước lưu trữ

- Báo cáo và ảnh minh chứng nằm trong `docs/Bao_cao_tuan_<n>.docx`. Nếu lưu ảnh riêng, dùng `docs/images/tuan<n>/`.
- Lưu số liệu tại `docs/data/tuan<n>/`, script khởi tạo tại `scripts/`, kịch bản kiểm thử tại `tests/` và CloudFormation tại `infra/`.
- Không đưa khóa truy cập, mật khẩu, tệp `.pem` hoặc thông tin bí mật lên Git.

## Giới hạn AWS Learner Lab

Chỉ dùng `us-east-1` hoặc `us-west-2`, dùng `LabRole`/`LabInstanceProfile` có sẵn, gắn tag `Project=HAWeb` và `Owner=24110172`. ASG tối đa 4 EC2; tổng EC2 trong region tối đa 9 máy và 32 vCPU, EBS tối đa 100 GB (gp2/gp3). Dừng hoặc xóa tài nguyên không cần dùng sau buổi lab và tổng hợp chi phí thực tế vào báo cáo cuối kỳ.
