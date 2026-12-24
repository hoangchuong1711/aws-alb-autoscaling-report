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

Sơ đồ tuần 1 bao gồm cả các thành phần dự kiến. Tuần 3, nhóm bổ sung CloudWatch Dashboard, alarm, SNS, kiểm thử failover và CloudFormation.

![Kiến trúc HAWeb tuần 3](docs/architecture/HAWeb_Kien_truc_Tuan_3.drawio.png)

Mở bản draw.io trên [Drive](https://app.diagrams.net/#G1Vqq0mkCmCu9GEkRv2bTgdJNQAju8cCtO#%7B%22pageId%22%3A%224ApYTXciH4zhBeaEJsqS%22%7D).

## Tiến độ

| Tuần | Công việc | Trạng thái |
| --- | --- | --- |
| 1 | Thiết kế kiến trúc, tạo VPC, subnet, Internet Gateway, route table và Security Group | Đã duyệt |
| 2 | Triển khai website, ALB và ASG. Kiểm tra phân phối tải qua hai AZ và đo một chu kỳ scale-out, scale-in | Đã duyệt |
| 3 | Failover, kiểm thử CPU 80% và 15%, CloudWatch/SNS, CloudFormation | Đã kiểm thử, chờ duyệt |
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


## Kết quả tuần 3 (23–24/12/2026)

- **Failover:** ASG tạm đặt 2/2/4 để có hai target Healthy ở hai AZ. Kết thúc EC2 trực tiếp: 7 lỗi HTTP 502 và 14 timeout trong 770 yêu cầu (2,73%), máy mới phản hồi sau khoảng 178 giây. Thay máy qua ASG, giữ Desired=2: 0 lỗi/1.056 yêu cầu (528/528 lần gọi `/health` thành công) qua `/` và `/health`, máy thay thế phản hồi sau khoảng 119 giây. Đây là graceful failover một EC2, không phải thử mất toàn bộ AZ. [CSV hai lượt](docs/data/tuan3/failover/).
- **Monitoring:** Dashboard HAWeb-Dashboard theo dõi CPU, capacity, health, request count, latency và HTTP 5xx. HAWeb-HighCPU (≥85%, 2/2 phút) gửi SNS HAWeb-Alerts và kích hoạt step scaling +1, ASG tăng 1 → 2. Lượt 20 người dùng: 1.975 request, 0 lỗi. [CSV alarm test](docs/data/tuan3/alarm-test/).
- **Bảo mật:** ALB-SG nhận TCP 80 từ Internet, HAWeb-EC2-SG chỉ nhận TCP 80 từ HAWeb-ALB-SG. Quy tắc WebSG trong YAML cũng giới hạn nguồn ở AlbSG. Listener ưu tiên `/work*` với IP được phép, từ chối nguồn khác bằng 403. CloudFormation dùng chính xác `/work` và TesterCidr. Nhóm dùng LabInstanceProfile, không tạo IAM role mới.
- **IaC:** [infra/ha-web-cfn.yaml](infra/ha-web-cfn.yaml) tạo VPC, hai subnet, ALB/TG, hai LT, ASG, Dashboard và alarm. Stack thử nghiệm `haweb-w3-cfn` CREATE_COMPLETE (25 tài nguyên), UPDATE_COMPLETE (1/1/4 → 2/2/4), cùng DNS phản hồi từ hai AZ, DELETE_COMPLETE lúc 19:45:41 UTC+7. Dùng SNS topic có sẵn, EmergencyScaling=off; không lặp lại bài kiểm thử tải/trigger SNS trên stack mới.

### So sánh CPU target 15% và 80%

Cùng 200 người dùng, tốc độ tăng 5 người/giây, mỗi người gọi `/work` theo chu kỳ 40 giây, timeout 10 giây, chạy 12 phút và đo cửa sổ đầu tiên 600 giây đủ tải.

| Chỉ số | CPU 15% | CPU 80% |
| --- | ---: | ---: |
| Thời gian đủ 200 users | 680 s | 680 s |
| Request /work (600 s) | 3.008 | 2.963 |
| Thành công | 3.008 | 1.691 |
| Lỗi | 0 | 1.272 |
| Tỷ lệ lỗi | 0% | 42,93% |
| p50 (ms) | 2.237,60 | 7.590,19 |
| p95 (ms) | 8.124,97 | 10.290,00 |
| p99 (ms) | 8.922,70 | 10.340,01 |
| /health | 120/120 | 120/120 |
| Số EC2 tối đa | 4 | 3 |
| Từ lúc đủ tải đến lần tăng Desired đầu tiên | 3 phút 03 giây | 3 phút 43 giây |
| Từ lúc dừng đến Desired = 1 | 21 phút 37 giây | 18 phút 21 giây |
| Thay đổi Desired | 1→4→3→2→1 | 1→2→3→2→1 |

Trong 600 giây đầu đủ tải, mức 80% ghi nhận 1.272 lỗi trên 2.963 yêu cầu (42,93%). Tính cả 12 phút, mức này có 1.386 lỗi trên 3.595 yêu cầu (38,55%). Các phân vị tính cả yêu cầu lỗi. Mức 15% phục vụ thành công thêm 1.317 yêu cầu trong 600 giây và dùng thêm một EC2 ở đỉnh tải. Kết luận này chỉ áp dụng cho kịch bản đã thử.

### Phân biệt dữ liệu kiểm thử

- `unpaced15/` và `unpaced80/` dùng [locustfile.py](tests/locustfile.py). Mỗi người chờ ngẫu nhiên 0,5 đến 1 giây sau mỗi phản hồi. Tỷ lệ lỗi trong 600 giây đủ tải lần lượt là 97,41% và 99,91%.
- Các thư mục `paced*` dùng [locust_retest.py](tests/locust_retest.py) và [run_retest.py](tests/run_retest.py) với `constant_pacing(40)`. Hai lượt 80% lúc 14:26 và 18:26 dừng sau 307 và 88 giây đủ tải do 5 lỗi trong 50 yêu cầu gần nhất. Từ 18:33, ngưỡng này chỉ phát cảnh báo. Bảng trên dùng hai lượt hoàn chỉnh lúc 13:41 và 18:33.

- [15% hoàn chỉnh](docs/data/tuan3/paced15_20261224_134150/summary.txt)
- [80% hoàn chỉnh](docs/data/tuan3/paced80_20261224_183323/summary.txt)
- [80% dừng sớm lần 1](docs/data/tuan3/paced80_20261224_142624/summary.txt)
- [80% dừng sớm lần 2](docs/data/tuan3/paced80_20261224_182623/summary.txt)
- [15% tải liên tục](docs/data/tuan3/unpaced15/), [80% tải liên tục](docs/data/tuan3/unpaced80/)

### Chạy lại kiểm thử tuần 3

Chỉ chạy trên ALB của nhóm trong AWS Learner Lab được phép. Trước khi chạy, xác nhận endpoint/IP nguồn và trạng thái Healthy; sửa HOST trong hai script khi DNS thay đổi. Đặt CPU target trên AWS trước khi chạy, tham số 15/80 của script chỉ dùng để gắn tên lượt.

```powershell
.\.venv\Scripts\python.exe -m pip install locust requests
.\.venv\Scripts\python.exe tests\failover.py
# Đặt target CPU 15% hoặc 80% trên AWS, chạy riêng từng lượt
.\.venv\Scripts\python.exe tests\run_retest.py 15
.\.venv\Scripts\python.exe tests\run_retest.py 80
```

Chờ scale-in và ổn định giữa hai lượt. Script failover gửi GET / và /health, không gọi API quản trị AWS. Script chạy lại xuất CSV/HTML/trace vào docs/data/tuan3/paced*/. Không dùng đồng thời hai bài kiểm thử tải.


## Tài liệu

- [Báo cáo tuần 1](docs/Bao_cao_tuan_1.docx)
- [Sơ đồ kiến trúc tuần 1](docs/architecture/HAWeb_Kien_truc_du_kien_Tuan_1.drawio.png)
- [Báo cáo tuần 2](docs/Bao_cao_tuan_2.docx)
- [Số liệu kiểm thử tuần 2](docs/data/tuan2/scaling-results.csv)
- [Báo cáo tuần 3](docs/Bao_cao_tuan_3.docx)
- [Dữ liệu tuần 3](docs/data/tuan3/)

## Quy ước lưu trữ

- Báo cáo và ảnh minh chứng nằm trong `docs/Bao_cao_tuan_<n>.docx`. Nếu lưu ảnh riêng, dùng `docs/images/tuan<n>/`.
- Lưu số liệu tại `docs/data/tuan<n>/`, script khởi tạo tại `scripts/`, kịch bản kiểm thử tại `tests/` và CloudFormation tại `infra/`.
- Không đưa khóa truy cập, mật khẩu, tệp `.pem` hoặc thông tin bí mật lên Git.

## Giới hạn AWS Learner Lab

Chỉ dùng `us-east-1` hoặc `us-west-2`, dùng `LabRole`/`LabInstanceProfile` có sẵn, gắn tag `Project=HAWeb` và `Owner` theo thành viên hoặc nhóm. ASG tối đa 4 EC2; tổng EC2 trong region tối đa 9 máy và 32 vCPU, EBS tối đa 100 GB (gp2/gp3). Dừng hoặc xóa tài nguyên không cần dùng sau buổi lab và tổng hợp chi phí thực tế vào báo cáo cuối kỳ.
