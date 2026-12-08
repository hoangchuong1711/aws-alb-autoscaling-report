# Website High Availability với ALB và EC2 Auto Scaling

Đồ án môn Cloud Computing, đợt 2, học kỳ 1 năm học 2026–2027. Nhóm Compute & Networking thực hiện dưới sự hướng dẫn của giảng viên Huỳnh Xuân Phụng.

## Thành viên

| Họ tên | MSSV |
| --- | --- |
| Nguyễn Lê Hoàng Chương | 24110172 |
| Trần Minh Luân | 24110278 |

## Mục tiêu và kiến trúc dự kiến

Website sẽ chạy trên các EC2 thuộc một Auto Scaling Group (ASG) trải trên hai Availability Zone. Application Load Balancer (ALB) nhận lưu lượng HTTP, kiểm tra sức khỏe các máy chủ qua Target Group và chỉ chuyển yêu cầu đến các máy khỏe. CloudWatch theo dõi CPU, trạng thái hệ thống và lỗi; các alarm gửi thông báo qua SNS. Nhóm sẽ đo tải, độ trễ và quá trình scale-out/scale-in ở các tuần tiếp theo.

![Sơ đồ kiến trúc dự kiến tuần 1](docs/architecture/HAWeb_Kien_truc_du_kien_Tuan_1.drawio.png)

Thiết kế tuần 1: vùng `us-east-1`, VPC `10.0.0.0/16`, hai public subnet `10.0.0.0/24` và `10.0.1.0/24`. Sơ đồ thể hiện kiến trúc **dự kiến**, không xác nhận rằng toàn bộ thành phần đã được triển khai.

## Tài liệu hiện có

- [Báo cáo tuần 1](docs/Bao_cao_tuan_1.docx): khảo sát dịch vụ, thiết kế kiến trúc và minh chứng thực hành tuần 1.
- [Sơ đồ kiến trúc tuần 1](docs/architecture/HAWeb_Kien_truc_du_kien_Tuan_1.drawio.png): ảnh để xem trực tiếp hoặc đưa vào báo cáo.

## Tiến độ

| Tuần | Nội dung | Trạng thái |
| --- | --- | --- |
| 1 | Khảo sát, thiết kế, chuẩn bị VPC/subnet/route/security group và báo cáo | Báo cáo đã có |
| 2 | Triển khai Launch Template, Target Group, ALB và ASG; kiểm tra từng thành phần | Dự kiến |
| 3 | Tích hợp CloudWatch, SNS, alarm và hạ tầng bằng CloudFormation/CDK | Dự kiến |
| 4 | Load test, kiểm tra failover, phân tích chi phí và hoàn thiện báo cáo/demo | Dự kiến |

Các tệp triển khai và kết quả đo sẽ được thêm khi nhóm thực hiện trên AWS Learner Lab. Không sử dụng mã hoặc ảnh minh chứng từ repo nhóm khóa trước làm kết quả của nhóm này.

## Quy ước cho các tuần sau

- Báo cáo đặt trong `docs/` theo tên `Bao_cao_tuan_<n>.docx`; sơ đồ đặt trong `docs/architecture/`.
- Ảnh chụp màn hình minh chứng đặt trong `docs/images/tuan<n>/`. Ảnh cần hiển thị Account ID, Region và thời gian khi có thể.
- Số liệu thí nghiệm và biểu đồ đặt trong `docs/data/tuan<n>/`; ghi kèm thời điểm, cấu hình và cách chạy để có thể đối chiếu.
- Mã CloudFormation/CDK đặt trong `infra/`; script khởi tạo và load test đặt trong `scripts/`. Chỉ thêm tệp khi đã viết và kiểm tra.
- Không đưa access key, mật khẩu, tệp `.pem` hoặc thông tin bí mật lên Git.

## Giới hạn AWS Learner Lab

Chỉ dùng `us-east-1` hoặc `us-west-2`, dùng `LabRole`/`LabInstanceProfile` có sẵn, gắn tag `Project=HAWeb` và `Owner=24110172`. ASG tối đa 4 EC2; tổng EC2 trong region tối đa 9 máy và 32 vCPU, EBS tối đa 100 GB (gp2/gp3). Dừng hoặc xóa tài nguyên không cần dùng sau buổi lab và tổng hợp chi phí thực tế vào báo cáo cuối kỳ.
