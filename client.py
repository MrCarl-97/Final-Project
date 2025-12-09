import socket
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext

# ==========================================
# 1. Network Configuration
# ==========================================
# This must match the HOST and PORT defined in server.py.
# Use '127.0.0.1' for local testing on one machine.
HOST = '127.0.0.1'
PORT = 5555

class TicTacToeClient:
    def __init__(self):
        # ==========================================
        # 2. UI Initialization (Tkinter)
        # ==========================================
        # Initialize the main window
        self.window = tk.Tk()
        self.window.title("Multiplayer Tic-Tac-Toe")
        
        # [Requirement 7] Intuitive and user-friendly front end
        # Setting a fixed window size ensures consistent layout.
        self.window.geometry("500x400")

        # ==========================================
        # 3. Game State Initialization
        # ==========================================
        self.turn = False            # Boolean: True if it is currently this user's turn
        self.my_symbol = ""          # Assigned by server: "X" or "O"
        self.opponent_symbol = ""    # "O" or "X"
        self.board = [""] * 9        # Internal list to track the state of 9 cells
        self.game_active = False     # Prevents clicking buttons when waiting or game over
        
        # [Requirement 5] Track wins, losses, and draws
        # These counters track the session statistics.
        self.wins = 0
        self.losses = 0
        self.draws = 0

        # ==========================================
        # 4. Network Setup
        # ==========================================
        # Create a TCP socket (SOCK_STREAM) for reliable communication.
        self.client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.connect_to_server()

        # Build the Graphical User Interface (Buttons, Labels, Chat)
        self.create_widgets()
        
        # ==========================================
        # 5. Threading for Network Listener
        # ==========================================
        # [Critical Architecture Decision]
        # Why Multithreading? 
        # The GUI runs on the main thread. Network operations like 'recv()' are blocking.
        # If we run 'recv()' on the main thread, the window will freeze and become unresponsive.
        # Solution: Start a separate daemon thread specifically to listen for incoming messages.
        receive_thread = threading.Thread(target=self.receive_messages)
        receive_thread.daemon = True  # Daemon threads automatically close when the main program exits
        receive_thread.start()

        # Start the GUI event loop
        self.window.mainloop()

    def connect_to_server(self):
        """ Attempts to connect to the server using the defined HOST and PORT. """
        try:
            self.client.connect((HOST, PORT))
        except:
            # Show error if server is not running
            messagebox.showerror("Error", "Cannot connect to server")
            self.window.destroy()

    def create_widgets(self):
        """ Layout: Top Status | Left Board | Right Chat """
        
        # 1. Status Label (Displays "Waiting...", "Your Turn", etc.)
        self.status_label = tk.Label(self.window, text="Connecting...", font=("Arial", 12, "bold"))
        self.status_label.pack(pady=5)

        # Container Frame
        frame_mid = tk.Frame(self.window)
        frame_mid.pack(expand=True, fill="both", padx=10)

        # 2. Game Board (Left Side)
        frame_board = tk.Frame(frame_mid)
        frame_board.pack(side="left", padx=10)
        
        self.buttons = []
        for i in range(9):
            # Create 9 buttons in a 3x3 grid
            # lambda idx=i: passes the specific index (0-8) to make_move
            btn = tk.Button(frame_board, text="", font=("Arial", 20), width=3, height=1,
                            command=lambda idx=i: self.make_move(idx))
            btn.grid(row=i//3, column=i%3, padx=2, pady=2)
            self.buttons.append(btn)
        
        # 3. Chat and Stats (Right Side)
        frame_right = tk.Frame(frame_mid)
        frame_right.pack(side="right", fill="both", expand=True)

        # Scoreboard
        self.score_label = tk.Label(frame_right, text="Win: 0 | Loss: 0 | Draw: 0")
        self.score_label.pack()

        # [Requirement 4] Players can message each other
        # ScrolledText allows users to see conversation history.
        self.chat_area = scrolledtext.ScrolledText(frame_right, height=10, width=25, state='disabled')
        self.chat_area.pack(pady=5)
        
        # Input Field
        self.msg_entry = tk.Entry(frame_right)
        self.msg_entry.pack(fill="x", side="left", expand=True)
        self.msg_entry.bind("<Return>", self.send_chat) # Bind "Enter" key to send

        btn_send = tk.Button(frame_right, text="Send", command=self.send_chat)
        btn_send.pack(side="right")

    def make_move(self, index):
        """ 
        Handles Logic when a user clicks a grid button.
        1. Validate: Is game active? Is it my turn? Is the cell empty?
        2. Update Local UI.
        3. Send move to Server.
        """
        if self.game_active and self.turn and self.board[index] == "":
            # Update local board instantly for responsiveness
            self.update_board(index, self.my_symbol)
            self.turn = False
            self.status_label.config(text="Opponent's Turn")
            
            # [Protocol] Send Move
            # Format: "MOVE,index" (e.g., "MOVE,4")
            # [Requirement 1] Moves update instantly
            self.client.send(f"MOVE,{index}".encode('utf-8'))
            
            # Check for win/loss after moving
            self.check_game_status()

    def update_board(self, index, symbol):
        """ 
        [Requirement 3] Synchronization
        Updates the internal board state and the GUI button text.
        """
        self.board[index] = symbol
        self.buttons[index].config(text=symbol, state="disabled")

    def send_chat(self, event=None):
        """ Handles sending chat messages. """
        msg = self.msg_entry.get()
        if msg:
            # Display my own message locally
            self.chat_area.config(state='normal')
            self.chat_area.insert(tk.END, f"Me: {msg}\n")
            self.chat_area.see(tk.END) # Scroll to bottom
            self.chat_area.config(state='disabled')
            self.msg_entry.delete(0, tk.END)
            
            # [Protocol] Send Chat
            # Format: "CHAT,message"
            self.client.send(f"CHAT,{msg}".encode('utf-8'))

    def receive_messages(self):
        """ 
        Background Thread: Listens for incoming data from Server.
        This loop runs forever until connection breaks.
        """
        while True:
            try:
                # Blocking call: waits here until data arrives
                message = self.client.recv(1024).decode('utf-8')
                if not message:
                    break
                
                # === Protocol Parsing Logic ===
                
                if message == "WAIT":
                    # Server says: You are the first player. Wait.
                    self.status_label.config(text="Waiting for opponent...")
                    self.game_active = False
                
                elif message.startswith("START"):
                    # Server says: Second player joined. Game Start.
                    # Format: "START,X" or "START,O"
                    _, symbol = message.split(",")
                    self.my_symbol = symbol
                    self.opponent_symbol = "O" if symbol == "X" else "X"
                    self.game_active = True
                    self.reset_board()
                    
                    if self.my_symbol == "X":
                        self.turn = True
                        self.status_label.config(text=f"Game Start! You are X. Your Turn.")
                    else:
                        self.turn = False
                        self.status_label.config(text=f"Game Start! You are O. Opponent's Turn.")

                elif message.startswith("MOVE"):
                    # Server forwarded opponent's move.
                    # Format: "MOVE,index"
                    _, index = message.split(",")
                    idx = int(index)
                    # Update board with OPPONENT's symbol
                    self.update_board(idx, self.opponent_symbol)
                    self.turn = True
                    self.status_label.config(text="Your Turn")
                    self.check_game_status()

                elif message.startswith("CHAT"):
                    # Server forwarded opponent's chat.
                    # Format: "CHAT,message"
                    _, chat_msg = message.split(",", 1)
                    self.chat_area.config(state='normal')
                    self.chat_area.insert(tk.END, f"Opponent: {chat_msg}\n")
                    self.chat_area.see(tk.END)
                    self.chat_area.config(state='disabled')
                
                elif message == "OPPONENT_LEFT":
                    # Opponent disconnected
                    messagebox.showinfo("Info", "Opponent disconnected.")
                    self.window.quit()

            except Exception as e:
                print(f"Error: {e}")
                break

    def check_game_status(self):
        """ 
        [Requirement 5] Win/Loss Logic
        Checks rows, columns, and diagonals for a win.
        """
        winner = None
        # All 8 possible winning lines
        winning_combinations = [
            (0, 1, 2), (3, 4, 5), (6, 7, 8), # Rows
            (0, 3, 6), (1, 4, 7), (2, 5, 8), # Cols
            (0, 4, 8), (2, 4, 6)             # Diagonals
        ]

        # Check if any combination has same non-empty symbols
        for a, b, c in winning_combinations:
            if self.board[a] == self.board[b] == self.board[c] and self.board[a] != "":
                winner = self.board[a]
                break

        if winner:
            self.game_active = False
            if winner == self.my_symbol:
                self.wins += 1
                self.status_label.config(text="You Won!")
                messagebox.showinfo("Game Over", "You Won!")
            else:
                self.losses += 1
                self.status_label.config(text="You Lost!")
                messagebox.showinfo("Game Over", "You Lost!")
            self.update_score()
            self.reset_game_request()
            
        elif "" not in self.board:
            # Board full, no winner = Draw
            self.game_active = False
            self.draws += 1
            self.status_label.config(text="Draw!")
            messagebox.showinfo("Game Over", "It's a Draw!")
            self.update_score()
            self.reset_game_request()

    def update_score(self):
        self.score_label.config(text=f"Win: {self.wins} | Loss: {self.losses} | Draw: {self.draws}")

    def reset_game_request(self):
        """ 
        Resets logic (simplified for this project).
        Wait for next START command or manual restart.
        """
        pass 

    def reset_board(self):
        """ Clears board for new game. """
        self.board = [""] * 9
        for btn in self.buttons:
            btn.config(text="", state="normal")

if __name__ == "__main__":
    TicTacToeClient()