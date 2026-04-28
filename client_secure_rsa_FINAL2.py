import socket,threading,tkinter as tk,json,struct,rsa
from tkinter import simpledialog,scrolledtext
from cryptography.fernet import Fernet
from datetime import datetime
import sys

def send_packet(sock,data):
    sock.sendall(struct.pack("!I",len(data))+data)

def recv_packet(sock):
    raw=b''
    while len(raw)<4:
        try:
            p=sock.recv(4-len(raw))
        except: return None
        if not p: return None
        raw+=p
    l=struct.unpack("!I",raw)[0]
    data=b''
    while len(data)<l:
        try:
            p=sock.recv(l-len(data))
        except: return None
        if not p: return None
        data+=p
    return data

host=input("IP server: ")
port=int(input("Porta: "))

sock=socket.socket()
sock.connect((host,port))

pub=recv_packet(sock)
pubkey=rsa.PublicKey.load_pkcs1(pub)

key=Fernet.generate_key()
send_packet(sock,rsa.encrypt(key,pubkey))
cipher=Fernet(key)
recv_packet(sock)

print("🔐 Handshake completato | fingerprint:",key.decode()[:16])

tmp=tk.Tk(); tmp.withdraw()
name=simpledialog.askstring("Nome","Nome:")
if not name: exit()
tmp.destroy()

send_packet(sock,cipher.encrypt(name.encode()))
resp=json.loads(cipher.decrypt(recv_packet(sock)))
if resp["type"]=="error":
    print("Nome già usato"); exit()

my_color=resp["color"]

root=tk.Tk()
root.configure(bg="#000000")
root.title(f"Chat Client - {name}")

chat=scrolledtext.ScrolledText(root,state='disabled',bg="#000000",fg="#ffffff")
chat.pack()

msg_entry=tk.Entry(root,bg="#111111",fg="#ffffff")
msg_entry.pack(fill="x")
cmd_entry=tk.Entry(root,bg="#222222",fg="#00ffff")
cmd_entry.pack(fill="x")

def log(user,text,color="#ffffff"):
    ts=datetime.now().strftime("%H:%M:%S")
    chat.config(state='normal')
    chat.tag_config(color,foreground=color)
    chat.insert(tk.END,f"[{ts}] {user}: ",color)
    chat.insert(tk.END,f"{text}\n")
    chat.config(state='disabled')
    chat.yview(tk.END)

def send_msg(e=None):
    msg=msg_entry.get().strip()
    if msg:
        try: send_packet(sock,cipher.encrypt(msg.encode()))
        except: root.quit()
        msg_entry.delete(0,tk.END)

def send_cmd(e=None):
    cmd=cmd_entry.get().strip()
    if cmd.startswith("/"):
        try: send_packet(sock,cipher.encrypt(cmd.encode()))
        except: root.quit()
        cmd_entry.delete(0,tk.END)

msg_entry.bind("<Return>",send_msg)
cmd_entry.bind("<Return>",send_cmd)

def recv():
    while True:
        pkt=recv_packet(sock)
        if not pkt: break
        try:
            data=json.loads(cipher.decrypt(pkt))
        except: break
        if data["type"]=="message":
            log(data["username"],data["text"],data.get("color","#ffffff"))
        elif data["type"]=="info":
            log("INFO",data["text"],"#00ffff")
        elif data["type"]=="kick":
            log("SYSTEM","Sei stato espulso","#ff0000")
            break
    root.quit()

threading.Thread(target=recv,daemon=True).start()
root.protocol("WM_DELETE_WINDOW",root.quit)
root.mainloop()