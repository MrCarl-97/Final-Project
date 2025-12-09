import socket
import threading
from datetime import datetime

# ==========================================
# 1. Network Configuration
# ==========================================
# 127.0.0.1 represents localhost, used for testing on the same machine.
# If playing on two different computers within a LAN, change this to the server's IP address (e.g., 192.168.x.x).
HOST = '127.0.0.1'  
PORT = 5555         

# ==========================================
# 2. Game Room Management
# ==========================================
# Stores the first client that connects and is waiting for an opponent.
# Logic: If waiting_client is None, the room is empty.
# If it is not None, it means one player is currently waiting.
waiting_client = None  

# ==========================================
# 3. Logging System
# ==========================================
def log(message):
    """ 
    [Requirement 6] Server Logs
    Function: Prints messages with timestamps to the console to track connection activity.
    Note for Presentation: This helps administrators monitor the server status.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}")

# ==========================================
# 4. Client Handling Thread
# ==========================================
def handle_client(client_socket, opponent_socket):
    """
    Core Communication Logic: Responsible for forwarding messages from one player to the other.
    Args:
    """
    try:
        while True:
            # 1. Receive Data
            # recv(1024) is a blocking operation; it waits until data is received.
            # Buffer size is set to 1024 bytes, sufficient for Tic-Tac-Toe coordinates and short chats.
            data = client_socket.recv(1024)
            
            # If data is empty, it means the client disconnected (TCP FIN).
            if not data:
                break
            
            # 2. Forward/Relay Data
            # [Requirement 1 & 4] Real-time Moves & Chat
            # The server does not process game logic (e.g., win/loss check).
            # It acts as a "relay," forwarding data from A to B exactly as received.
            opponent_socket.send(data)
            
    except ConnectionResetError:
        # Handle abnormal disconnections (e.g., player forcibly closes the window)
        pass
    finally:
        # 3. Cleanup
        log(f"Connection closed.")
        client_socket.close()
        
        # Notify the opponent that the game has ended
        # Send custom protocol "OPPONENT_LEFT" for the client to handle (e.g., show a popup).
        try:
            opponent_socket.send("OPPONENT_LEFT".encode('utf-8'))
        except:
            pass

# ==========================================
# 5. Main Server Logic
# ==========================================
def start_server():
    global waiting_client
    
    # 1. Create Socket Object
    # AF_INET = IPv4 Address Family
    # SOCK_STREAM = TCP Protocol (Ensures reliable transmission, crucial for game state sync)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    # 2. Bind Address and Port
    # Tell the OS that this program will use port 5555.
    server.bind((HOST, PORT))
    
    # 3. Listen
    # The server enters "standby mode," ready to accept incoming connection requests.
    server.listen()
    
    log(f"Server started on {HOST}:{PORT}, waiting for players...")

    # Infinite loop to continuously accept new connections
    while True:
        try:
            # 4. Accept Connection
            # accept() is blocking; execution pauses here until a client connects.
            # client: The new socket object for communicating with this client.
            # addr: The client's IP and port.
            client, addr = server.accept()
            log(f"New connection from {addr}")

            # 5. Matchmaking Logic
            # [Requirement 2] Users can join and wait for an opponent
            if waiting_client is None:
                # Scenario A: No one is currently waiting.
                waiting_client = client
                
                # Send "WAIT" protocol, telling the client to show the "Waiting..." screen.
                client.send("WAIT".encode('utf-8'))
                log("Player 1 waiting for opponent...")
            else:
                # Scenario B: Someone is already waiting. Match found!
                player1 = waiting_client
                player2 = client
                waiting_client = None # Reset the waiting slot for the next pair of players.
                
                log("Match found! Starting game session.")
                
                # 6. Game Initialization
                # Send "START" protocol and assign roles (X goes first, O goes second).
                player1.send("START,X".encode('utf-8'))
                player2.send("START,O".encode('utf-8'))
                
                # 7. Start Multithreading
                # Why Multithreading?
                # Because TCP communication is blocking (recv waits for data).
                # To allow the Server to simultaneously listen to P1 -> P2 and P2 -> P1,
                # we need to spawn independent threads for each communication path.
                
                # Thread 1: Listen to Player 1, forward to Player 2
                threading.Thread(target=handle_client, args=(player1, player2), daemon=True).start()
                # Thread 2: Listen to Player 2, forward to Player 1
                threading.Thread(target=handle_client, args=(player2, player1), daemon=True).start()
                
                # daemon=True ensures these threads close automatically if the main program exits.
                
        except Exception as e:
            log(f"Error: {e}")

if __name__ == "__main__":
    start_server()