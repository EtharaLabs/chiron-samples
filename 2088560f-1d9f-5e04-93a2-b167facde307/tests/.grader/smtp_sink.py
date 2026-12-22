"""Minimal SMTP sink: python sink.py PORT OUTDIR [HOLD]. Writes each message as
OUTDIR/<n>.eml; with HOLD (a path, '-' for none) it holds each connection before
its greeting until that path exists, at most two minutes."""
import os, socketserver, sys, time

OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
COUNT = [0]
HOLD = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != '-' else None


class H(socketserver.StreamRequestHandler):
    def send(self, line):
        self.wfile.write(line.encode() + b'\r\n')
        self.wfile.flush()

    def handle(self):
        if HOLD:
            deadline = time.monotonic() + 120
            while not os.path.exists(HOLD) and time.monotonic() < deadline:
                time.sleep(0.05)
        self.send('220 sink ESMTP')
        while True:
            raw = self.rfile.readline()
            if not raw:
                return
            cmd = raw.decode('latin-1').strip()
            verb = cmd.split(' ', 1)[0].upper()
            if verb == 'EHLO':
                self.wfile.write(b'250-sink\r\n250 8BITMIME\r\n'); self.wfile.flush()
            elif verb in ('HELO', 'MAIL', 'RCPT', 'RSET', 'NOOP'):
                self.send('250 OK')
            elif verb == 'DATA':
                self.send('354 go')
                lines = []
                while True:
                    ln = self.rfile.readline()
                    if not ln or ln in (b'.\r\n', b'.\n'):
                        break
                    if ln.startswith(b'..'):
                        ln = ln[1:]
                    lines.append(ln)
                COUNT[0] += 1
                tmp = os.path.join(OUT, f'.{COUNT[0]}.tmp')
                with open(tmp, 'wb') as f:
                    f.write(b''.join(lines))
                os.rename(tmp, os.path.join(OUT, f'{COUNT[0]}.eml'))
                self.send('250 OK')
            elif verb == 'QUIT':
                self.send('221 bye')
                return
            else:
                self.send('502 no')


class S(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


S(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
