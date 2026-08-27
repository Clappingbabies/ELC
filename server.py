import socket
import threading

HOST = '192.168.50.1'  # Updated to your PC's new static IP
PORT = 8888

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((HOST, PORT))
server.listen()

clients = []
usernames = []

def broadcast(message):
    for client in clients:
        try:
            client.send(message)
        except:
            index = clients.index(client)
            clients.remove(client)
            client.close()
            username = usernames[index]
            usernames.remove(username)
            broadcast(f"[*] {username} left the chat.".encode('utf-8'))
            break

def handle(client):
    while True:
        try:
            message = client.recv(1024)
            broadcast(message)
        except:
            break

def receive():
    print(f"[*] Chat server running on {HOST}:{PORT}...")
    while True:
        client, address = server.accept()
        print(f"[*] Connection established with {str(address)}")

        client.send("USERNICK".encode('utf-8'))
        username = client.recv(1024).decode('utf-8')
        usernames.append(username)
        clients.append(client)

        print(f"[*] Username assigned: {username}")
        broadcast(f"[*] {username} joined the chat!".encode('utf-8'))
        client.send("[*] Connected to the chat server successfully!\n".encode('utf-8'))

        thread = threading.Thread(target=handle, args=(client,))
        thread.start()

if __name__ == "__main__":
    receive()