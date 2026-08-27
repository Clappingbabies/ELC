# 🔒 E2EE Direct LAN Chat

A lightweight, zero-dependency serverless command-line chat application designed for direct peer-to-peer communication over Ethernet or LAN links.

## ✨ Features

* **End-to-End Encryption (E2EE):** Key exchange powered by **X25519** (ECDH) and authenticated encryption via **AES-256-GCM**.
* **Zero Cloud / No Server:** Connects directly via TCP sockets over local networks.
* **Deterministic Handshake:** Automatic role resolution (Server/Client) based on IP numerical precedence—no race conditions.
* **Real-time UX:** Live `Peer is typing...` indicators handled frame-by-frame via raw console input streams (`msvcrt`).
* **Audio Cues:** Subtle sound notifications on message events using Windows native audio (`winsound`).

## 🛠️ Security Architecture

1. **Key Generation:** Each peer generates an ephemeral X25519 keypair at launch.
2. **Public Key Exchange:** Raw public keys are exchanged over the socket.
3. **Key Derivation:** SHA-256 HKDF derives a shared 256-bit AES key from the Diffie-Hellman secret.
4. **Framing & Nonces:** Every payload is prefixed with a fresh random 12-byte nonce and big-endian length header.

## 🚀 Quick Start

### 1. Requirements

* Python 3.8+
* Windows OS (uses native `msvcrt` and `winsound`)

### 2. Installation

Clone the repository and install dependencies:

```bash
git clone [https://github.com/YOUR_USERNAME/e2ee-lan-chat.git](https://github.com/YOUR_USERNAME/e2ee-lan-chat.git)
cd e2ee-lan-chat
pip install -r requirements.txt
```

### 3. Usage

1. Connect two PCs via Ethernet or ensure both are on the same local subnet.
2. Edit the `KNOWN_IPS` variable inside `chat.py` with your static IP configurations:
   ```python
   KNOWN_IPS = ["192.168.50.1", "192.168.50.2"]
   ```
3. Run the script on both machines:
   ```bash
   python chat.py
   ```

## 📜 License

Distributed under the [MIT License](LICENSE)."# ELC" 
"# ELC" 
