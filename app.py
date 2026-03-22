import os
from flask import Flask, request
from flask_socketio import SocketIO, emit, disconnect

app = Flask(__name__)
app.config['SECRET_KEY'] = 'titan_messenger_pro_secret'
# cors_allowed_origins="*" থাকার কারণে যেকোনো জায়গা থেকে HTML ফাইলগুলো ব্যাকএন্ডে কানেক্ট করতে পারবে
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=1e8)

# Database / Global State
users = {}  # {sid: {"name": name, "avatar": url}}
messages_history =[]
typing_users = set()

# Admin Stats & System State
server_state = {
    "chat_locked": False,
    "maintenance": False,
    "total_messages": 0,
    "peak_users": 0
}

def broadcast_admin_update():
    current_count = len(users)
    if current_count > server_state["peak_users"]:
        server_state["peak_users"] = current_count
        
    socketio.emit('admin_update', {
        "users": users,
        "stats": server_state
    })

@app.route('/')
def home():
    return "Titan Messenger Backend is Running Successfully!"

@socketio.on('join')
def on_join(data):
    if server_state['maintenance']:
        emit('system_action', {'cmd': 'maintenance', 'status': True})
        return disconnect()
        
    users[request.sid] = {"name": data['name'], "avatar": data['avatar']}
    
    emit('update_users', users, broadcast=True)
    broadcast_admin_update()
    
    emit('load_history', messages_history, to=request.sid)
    if server_state['chat_locked']:
        emit('system_action', {'cmd': 'lock_chat', 'locked': True}, to=request.sid)

@socketio.on('disconnect')
def on_disconnect():
    if request.sid in users:
        name = users[request.sid]['name']
        del users[request.sid]
        
        if name in typing_users:
            typing_users.remove(name)
            emit('user_typing', {n: True for n in typing_users}, broadcast=True)
            
        emit('update_users', users, broadcast=True)
        broadcast_admin_update()

@socketio.on('typing')
def on_typing(data):
    name = data['name']
    if data['isTyping']:
        typing_users.add(name)
    elif name in typing_users:
        typing_users.remove(name)
    emit('user_typing', {n: True for n in typing_users}, broadcast=True)

@socketio.on('chat_msg')
def on_msg(data):
    if server_state['chat_locked']:
        return
        
    server_state['total_messages'] += 1
    messages_history.append(data)
    
    if len(messages_history) > 200:
        messages_history.pop(0)
        
    emit('receive_msg', data, broadcast=True)
    broadcast_admin_update()

@socketio.on('admin_command')
def handle_admin(data):
    action = data.get('action')
    
    if action == 'global_notice':
        emit('admin_alert', data['payload'], broadcast=True)
        
    elif action == 'toggle_lock':
        server_state['chat_locked'] = not server_state['chat_locked']
        emit('system_action', {'cmd': 'lock_chat', 'locked': server_state['chat_locked']}, broadcast=True)
        
    elif action == 'clear_chat':
        messages_history.clear()
        emit('system_action', {'cmd': 'clear_chat'}, broadcast=True)
        
    elif action == 'force_dark':
        emit('system_action', {'cmd': 'force_theme', 'theme': 'dark'}, broadcast=True)
        
    elif action == 'force_light':
        emit('system_action', {'cmd': 'force_theme', 'theme': 'light'}, broadcast=True)
        
    elif action == 'download_logs':
        emit('download_ready', messages_history, to=request.sid)
        
    elif action == 'maintenance':
        # Now acts as a Toggle ON/OFF
        server_state['maintenance'] = not server_state['maintenance']
        if server_state['maintenance']:
            # Notify everyone and kick
            emit('system_action', {'cmd': 'maintenance', 'status': True}, broadcast=True)
        else:
            # Maintenance Off
            pass
        broadcast_admin_update()
        
    elif action == 'indiv_kick':
        target = data.get('target_sid')
        if target in users:
            emit('system_action', {'cmd': 'kicked'}, to=target)
            del users[target]
            emit('update_users', users, broadcast=True)
            broadcast_admin_update()
            
    elif action == 'indiv_warn':
        target = data.get('target_sid')
        emit('system_action', {'cmd': 'warn_user', 'text': data['payload']}, to=target)
        
    elif action == 'indiv_rename':
        target = data.get('target_sid')
        new_name = data.get('payload')
        if target in users and new_name:
            users[target]['name'] = new_name
            new_avatar = f"https://api.dicebear.com/7.x/avataaars/svg?seed={new_name}"
            users[target]['avatar'] = new_avatar
            
            emit('update_users', users, broadcast=True)
            broadcast_admin_update()
            emit('system_action', {'cmd': 'name_changed', 'newName': new_name, 'newAvatar': new_avatar}, to=target)

if __name__ == '__main__':
    # OS clear command consistent with your original code
    os.system('cls' if os.name == 'nt' else 'clear')
    # Use environment port for hosting compatibility
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host='0.0.0.0', port=port)