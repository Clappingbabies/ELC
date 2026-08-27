"""
E2EE Direct LAN Chat
--------------------
A peer-to-peer, end-to-end encrypted terminal chat application.

Security Protocol:
  1. Ephemeral X25519 keypair generated on launch.
  2. Public key exchange over TCP socket.
  3. Shared secret derived via HKDF (SHA-256).
  4. AES-256-GCM authenticated encryption for all chat payloads.
"""

import socket
import threading
import os
import time
import sys
import winsound
import msvcrt
from datetime import datetime

from colorama import init, Fore, Style
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey, X25519PublicKey
)
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

init(autoreset=True)

PUBKEY_LEN = 32
NONCE_LEN = 12
LENGTH_HEADER = 4
PORT = 5000

CONTROL_TYPING = "\x00__TYPING__\x00"
CONTROL_STOP_TYPING = "\x00__STOP_TYPING__\x00"

YOU_COLOR = Fore.CYAN
PEER_COLOR = Fore.MAGENTA
SYSTEM_COLOR = Fore.YELLOW
BORDER_COLOR = Fore.GREEN

class SharedState:
    def __init__(self):
        self.prompt = ""
        self.buffer = ""
        self.lock = threading.Lock()

    def redraw_line(self):
        with self.lock:
            text = self.prompt + self.buffer
        print(f"\r{text}" + " " * 20, end="", flush=True)

state = SharedState()

def timestamp():
    return datetime.now().strftime("%H:%M:%S")

def play_send_sound():
    try:
        winsound.Beep(1200, 60)
    except Exception:
        pass

def play_receive_sound():
    try:
        winsound.Beep(700, 90)
    except Exception:
        pass

def ip_to_int(ip):
    parts = ip.split(".")
    return int(parts[0]) << 24 | int(parts[1]) << 16 | int(parts[2]) << 8 | int(parts[3])

def get_my_local_ip():
    """Finds active IP address on the default network adapter."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        my_ip = s.getsockname()[0]
        s.close()
        return my_ip
    except Exception:
        return "127.0.0.1"

def establish_connection(my_ip, peer_ip, port):
    i_am_server = ip_to_int(my_ip) < ip_to_int(peer_ip)

    if i_am_server:
        print(SYSTEM_COLOR + f"Listening on port {port}...")
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("0.0.0.0", port))
        listener.listen(1)
        conn, _ = listener.accept()
        listener.close()
        conn.settimeout(None)
        return conn
    else:
        print(SYSTEM_COLOR + f"Connecting to {peer_ip}:{port}...")
        while True:
            try:
                conn = socket.create_connection((peer_ip, port), timeout=1)
                conn.settimeout(None)
                return conn
            except OSError:
                time.sleep(0.5)
                continue

def exchange_keys(sock):
    private_key = X25519PrivateKey.generate()
    sock.sendall(private_key.public_key().public_bytes_raw())
    
    peer_public_bytes = recv_exact(sock, PUBKEY_LEN)
    peer_public_key = X25519PublicKey.from_public_bytes(peer_public_bytes)

    shared_secret = private_key.exchange(peer_public_key)

    aes_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"p2p-lan-chat-v1",  # Generic protocol identifier
    ).derive(shared_secret)

    return aes_key

def recv_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("Connection closed")
        data += chunk
    return data

def send_message(sock, aesgcm, plaintext):
    nonce = os.urandom(NONCE_LEN)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode(), None)
    payload = nonce + ciphertext
    sock.sendall(len(payload).to_bytes(LENGTH_HEADER, "big") + payload)
    play_send_sound()

def send_control(sock, aesgcm, control_text):
    nonce = os.urandom(NONCE_LEN)
    ciphertext = aesgcm.encrypt(nonce, control_text.encode(), None)
    payload = nonce + ciphertext
    sock.sendall(len(payload).to_bytes(LENGTH_HEADER, "big") + payload)

def receive_loop(sock, aesgcm):
    while True:
        try:
            length = int.from_bytes(recv_exact(sock, LENGTH_HEADER), "big")
            payload = recv_exact(sock, length)
            nonce, ciphertext = payload[:NONCE_LEN], payload[NONCE_LEN:]
            text = aesgcm.decrypt(nonce, ciphertext, None).decode()

            if text == CONTROL_TYPING:
                print(f"\r{PEER_COLOR}[{timestamp()}] Peer is typing...{Style.RESET_ALL}" + " " * 20, end="", flush=True)
            elif text == CONTROL_STOP_TYPING:
                state.redraw_line()
            else:
                play_receive_sound()
                peer_line = f"{PEER_COLOR}[{timestamp()}] << Peer: {Style.RESET_ALL}{text}"
                print(f"\r{peer_line}\n", end="", flush=True)
                state.redraw_line()
        except (ConnectionError, OSError):
            print(SYSTEM_COLOR + "\nConnection closed.")
            os._exit(0)

def custom_input(sock, aesgcm):
    with state.lock:
        state.buffer = ""
        prompt = state.prompt
    print(prompt, end="", flush=True)

    typing_sent = False
    while True:
        ch = msvcrt.getwch()

        if ch == "\x03":  # Ctrl+C
            raise KeyboardInterrupt

        elif ch in ("\r", "\n"):  # Enter
            print()
            if typing_sent:
                send_control(sock, aesgcm, CONTROL_STOP_TYPING)
            with state.lock:
                result = state.buffer
                state.buffer = ""
            return result

        elif ch == "\x08":  # Backspace
            with state.lock:
                if state.buffer:
                    state.buffer = state.buffer[:-1]
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
                still_has_text = bool(state.buffer)
            if not still_has_text and typing_sent:
                send_control(sock, aesgcm, CONTROL_STOP_TYPING)
                typing_sent = False

        else:
            with state.lock:
                state.buffer += ch
            sys.stdout.write(ch)
            sys.stdout.flush()
            if not typing_sent:
                send_control(sock, aesgcm, CONTROL_TYPING)
                typing_sent = True

def main():
    my_ip = get_my_local_ip()

    print(BORDER_COLOR + "+--------------------------------------------------+")
    print(BORDER_COLOR + "|            SECURE E2EE TERMINAL LINK             |")
    print(BORDER_COLOR + "+--------------------------------------------------+")
    print(SYSTEM_COLOR + f"Detected IP on this machine: {my_ip}\n")

    if len(sys.argv) > 1:
        peer_ip = sys.argv[1]
    else:
        peer_ip = input("Enter target Peer IP address: ").strip()

    sock = establish_connection(my_ip, peer_ip, PORT)
    print(SYSTEM_COLOR + "Connected. Exchanging keys...")

    aes_key = exchange_keys(sock)
    aesgcm = AESGCM(aes_key)

    print(BORDER_COLOR + "\n[+] SECURE CHANNEL ESTABLISHED (AES-256-GCM)")
    print(SYSTEM_COLOR + "Type a message and press Enter. Ctrl+C to quit.\n")

    threading.Thread(target=receive_loop, args=(sock, aesgcm), daemon=True).start()

    while True:
        state.prompt = f"{YOU_COLOR}[{timestamp()}] >> You  : {Style.RESET_ALL}"
        msg = custom_input(sock, aesgcm)
        if msg.strip():
            send_message(sock, aesgcm, msg)

if __name__ == "__main__":
    main()