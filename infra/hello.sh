#!/bin/bash
set -euo pipefail

cat > /opt/hello.py <<'EOF'
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            body = b"ok\n"
        else:
            self.send_response(404)
            body = b"not found\n"
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("", 80), Handler).serve_forever()
EOF

cat > /etc/systemd/system/hello.service <<'EOF'
[Unit]
Description=hello
After=network-online.target

[Service]
ExecStart=/usr/bin/python3 /opt/hello.py
Restart=always
DynamicUser=yes
AmbientCapabilities=CAP_NET_BIND_SERVICE

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now hello
