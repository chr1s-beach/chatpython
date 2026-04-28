import socket, threading, tkinter as tk, json, struct, rsa, random
from tkinter import simpledialog, scrolledtext
from cryptography.fernet import Fernet
from datetime import datetime

COLOR_LIST = ["#e6194b","#3cb44b","#ffe119","#4363d8","#f58231",
              "#911eb4","#46f0f0","#f032e6","#bcf60c","#fabebe"]

def send_packet(sock,data):
    sock.sendall(struct.pack("!I",len(data))+data)

def recv_packet(sock):
    raw=b''
    while len(raw)<4:
        p=sock.recv(4-len(raw))
        if not p: return None
        raw+=p
    l=struct.unpack("!I",raw)[0]
    data=b''
    while len(data)<l:
        p=sock.recv(l-len(data))
        if not p: return None
        data+=p
    return data

host=input("IP server: ")
port=int(input("Porta: "))

server=socket.socket()
server.bind((host,port))
server.listen()

clients={}
colors={}
subadmins=set()
lock=threading.Lock()

pub,priv=rsa.newkeys(2048)
print("🔑 RSA generata")

tmp=tk.Tk(); tmp.withdraw()
admin=simpledialog.askstring("Admin","Nome admin:")
if not admin: exit()
tmp.destroy()
admin+="[ADMIN]"

# GUI
root=tk.Tk()
root.title(f"Server Chat - {admin}")
root.configure(bg="#000000")

chat=scrolledtext.ScrolledText(root,state='disabled',bg="#000000",fg="#ffffff")
chat.pack()

msg_entry=tk.Entry(root,bg="#111111",fg="#ffffff")
msg_entry.pack(fill="x")
cmd_entry=tk.Entry(root,bg="#222222",fg="#00ffff")
cmd_entry.pack(fill="x")

chat.tag_config("admin",foreground="#00ff00")
chat.tag_config("subadmin",foreground="#00ffff")

def log(text,user=None):
    ts=datetime.now().strftime("%H:%M:%S")
    chat.config(state='normal')

    if user:
        if user==admin: tag="admin"
        elif user in subadmins: tag="subadmin"
        else:
            tag=colors.get(user,"#ffffff")
            chat.tag_config(tag,foreground=tag)
        chat.insert(tk.END,f"[{ts}] {user}: ",tag)
        chat.insert(tk.END,f"{text}\n")
    else:
        chat.insert(tk.END,f"[{ts}] {text}\n","subadmin")

    chat.config(state='disabled')
    chat.yview(tk.END)

def broadcast(data):
    for s,i in list(clients.items()):
        try:
            send_packet(s,i["cipher"].encrypt(json.dumps(data).encode()))
        except: pass

def send_to(user,data):
    if user == admin:
        log(data["text"], data["username"])
        return
    for s,i in clients.items():
        if i["username"]==user:
            try: send_packet(s,i["cipher"].encrypt(json.dumps(data).encode()))
            except: pass

def handle_command(cmd,user,sock=None):
    p=cmd.split()
    if not p: return

    if p[0]=="/eve":
        users=[i["username"] for i in clients.values()]+[admin]
        msg="Utenti: "+", ".join(users)
        if sock:
            send_to(user, {"type":"info","text":msg,"username":"SYSTEM"})
        else: log(msg)

    elif p[0]=="/info":
        msg="/eve /info /priv /kick /admin /demote /exit"
        if sock:
            send_to(user, {"type":"info","text":msg,"username":"SYSTEM"})
        else: log(msg)

    elif p[0]=="/priv" and len(p)>=3:
        target=p[1]
        text=" ".join(p[2:])
        send_to(target, {"type":"message","username":f"[PRIVATO]{user}","text":text,"color":"#ff8800"})

    elif p[0]=="/kick" and (user==admin or user in subadmins):
        target=p[1]
        for s,i in list(clients.items()):
            if i["username"]==target:
                try: send_packet(s,i["cipher"].encrypt(json.dumps({"type":"kick"}).encode()))
                except: pass
                s.close()
                del clients[s]
                broadcast({"type":"info","text":f"{target} espulso"})
                log(f"{target} espulso")

    elif p[0]=="/admin" and user==admin:
        target=p[1]
        subadmins.add(target)
        broadcast({"type":"info","text":f"{target} promosso sub-admin"})

    elif p[0]=="/demote" and user==admin:
        target=p[1]
        subadmins.discard(target)
        broadcast({"type":"info","text":f"{target} rimosso sub-admin"})

def handle(sock,addr):
    try:
        send_packet(sock,pub.save_pkcs1())
        enc=recv_packet(sock)
        if not enc: return
        key=rsa.decrypt(enc,priv)
        cipher=Fernet(key)
        fingerprint=key.decode()[:16]
        print(f"🔒 {addr} connesso | fingerprint {fingerprint}")
        send_packet(sock,cipher.encrypt(json.dumps({"type":"ok"}).encode()))
        name=cipher.decrypt(recv_packet(sock)).decode().strip()

        with lock:
            if name in colors or name==admin:
                send_packet(sock,cipher.encrypt(json.dumps({"type":"error"}).encode()))
                sock.close(); return
            color=random.choice(COLOR_LIST)
            clients[sock]={"username":name,"cipher":cipher}
            colors[name]=color

        send_packet(sock,cipher.encrypt(json.dumps({"type":"color","color":color}).encode()))
        log(f"{name} connesso")
        broadcast({"type":"info","text":f"{name} connesso"})

        while True:
            pkt=recv_packet(sock)
            if not pkt: break
            try:
                msg=cipher.decrypt(pkt).decode()
            except:
                break

            if msg=="/exit": break
            if msg.startswith("/"): handle_command(msg,name,sock)
            else:
                log(msg,name)
                broadcast({"type":"message","username":name,"text":msg,"color":colors[name]})
    finally:
        sock.close()
        if sock in clients: del clients[sock]
        log(f"{name} disconnesso")

def accept():
    while True:
        try:
            c,a=server.accept()
            threading.Thread(target=handle,args=(c,a),daemon=True).start()
        except: break

threading.Thread(target=accept,daemon=True).start()

def send_msg(e=None):
    msg=msg_entry.get().strip()
    if msg:
        if msg.startswith("/"): handle_command(msg,admin)
        else:
            log(msg,admin)
            broadcast({"type":"message","username":admin,"text":msg,"color":"#00ff00"})
        msg_entry.delete(0,tk.END)

def send_cmd(e=None):
    cmd=cmd_entry.get().strip()
    if cmd.startswith("/"): handle_command(cmd,admin)
    cmd_entry.delete(0,tk.END)

msg_entry.bind("<Return>",send_msg)
cmd_entry.bind("<Return>",send_cmd)

root.protocol("WM_DELETE_WINDOW", root.destroy)
log(f"Server avviato come {admin}")
root.mainloop()