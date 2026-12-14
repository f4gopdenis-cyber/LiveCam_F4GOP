#!/usr/bin/env python3
# Faux rigctld pour les essais : memes options (-m -r -s -T -t) et meme protocole texte
import socketserver, sys
args = sys.argv[1:]
opt = {args[i]: args[i + 1] for i in range(0, len(args) - 1, 2) if args[i].startswith("-")}
model = int(opt["-m"])
class H(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            c = line.decode().strip()
            r = {"f": "%d" % (21074000 + model), "m": "PKTUSB\n3000", "l STRENGTH": "6", "t": "1"}.get(c, "RPRT -1")
            self.wfile.write((r + "\n").encode())
socketserver.ThreadingTCPServer.allow_reuse_address = True
socketserver.ThreadingTCPServer((opt.get("-T", "127.0.0.1"), int(opt["-t"])), H).serve_forever()
