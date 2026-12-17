#!/bin/bash
set -euo pipefail
dnf install -y httpd
meta=http://169.254.169.254/latest
token=$(curl -fsS --retry 3 -X PUT "$meta/api/token" -H 'X-aws-ec2-metadata-token-ttl-seconds: 300')
get_meta() {
  curl -fsS --retry 3 -H "X-aws-ec2-metadata-token: $token" "$meta/meta-data/$1"
}
iid=$(get_meta instance-id)
az=$(get_meta placement/availability-zone)
cat >/var/www/html/index.html <<EOF
<!doctype html><html lang="vi"><meta charset="utf-8">
<title>HAWeb | Cloud Computing</title>
<style>body{font:20px system-ui;color:#18364c;background:#eef5fa;margin:10% auto;max-width:620px}main{background:white;padding:36px;border-top:6px solid #057768}small{color:#057768}code{font-size:18px}</style>
<main><small>HAWeb / Cloud Computing</small><h1>Máy chủ đang phản hồi</h1>
<p>Instance ID &nbsp; <code>$iid</code></p><p>Availability Zone &nbsp; <code>$az</code></p>
<p>Region &nbsp; <code>us-east-1</code></p></main></html>
EOF
echo ok >/var/www/html/health
# Allow only the tester's IP at the ALB for /work before registering targets.
cat >/var/www/cgi-bin/haweb-work <<'PY'
#!/usr/bin/python3
import hashlib
import os
if os.environ.get("SCRIPT_NAME") != "/work" or os.environ.get("PATH_INFO"):
    print("Status: 403 Forbidden\r\nContent-Type: text/plain\r\n\r\nblocked")
else:
    hashlib.pbkdf2_hmac("sha256", b"HAWeb", b"demo", 350000)
    print("Content-Type: text/plain\r\nCache-Control: no-store\r\n\r\nok")
PY
chmod 755 /var/www/cgi-bin/haweb-work
cat >/etc/httpd/conf.d/haweb.conf <<'CONF'
ScriptAlias /work /var/www/cgi-bin/haweb-work
<Location "/cgi-bin/">
    Require all denied
</Location>
CONF
httpd -t
systemctl enable --now httpd
curl -fsS http://127.0.0.1/health
