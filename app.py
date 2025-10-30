import os
from flask import Flask, request, jsonify, render_template
import pymysql.cursors
import pusher
from dotenv import load_dotenv
from flask_cors import CORS

load_dotenv()

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": ["https://frontendchats.vercel.app/", "http://localhost:5500"]}})

# Configuración de Pusher (usar nombres de variables de entorno estándar y configurarlas en el .env)
pusher_client = pusher.Pusher(
    app_id=os.getenv('PUSHER_APP_ID'),
    key=os.getenv('PUSHER_KEY'),
    secret=os.getenv('PUSHER_SECRET'),
    cluster=os.getenv('PUSHER_CLUSTER'),
    ssl=True
)

# Conexión a MySQL (usar nombres de variables de entorno estándar y configurarlas en el .env)
def get_db_connection():
    return pymysql.connect(
        host=os.getenv('MYSQL_HOST'),
        user=os.getenv('MYSQL_USER'),
        password=os.getenv('MYSQL_PASSWORD'),
        database=os.getenv('MYSQL_DB'),
        cursorclass=pymysql.cursors.DictCursor
    )

# Crear tabla si no existe (solo para desarrollo)
@app.before_request
def create_table():
    conn = get_db_connection()
    with conn.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50),
                message TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    conn.close()

# Endpoint para recibir mensajes
@app.route('/messages', methods=['POST'])
def send_message():
    data = request.json
    username = data['username']
    message = data['message']

    # Guardar en MySQL
    conn = get_db_connection()
    with conn.cursor() as cursor:
        cursor.execute("INSERT INTO messages (username, message) VALUES (%s, %s)", (username, message))
        conn.commit()
    conn.close()

    # Enviar por Pusher
    pusher_client.trigger('chat-channel', 'new-message', {
        'username': username,
        'message': message
    })

    return jsonify({'status': 'ok'})

# Endpoint para obtener historial
@app.route('/messages', methods=['GET'])
def get_messages():
    conn = get_db_connection()
    with conn.cursor() as cursor:
        cursor.execute("SELECT * FROM messages ORDER BY timestamp ASC")
        messages = cursor.fetchall()
    conn.close()
    return jsonify(messages)

# Health check para Render
@app.route('/health')
def health():
    return "OK", 200

if __name__ == '__main__':
    app.run(debug=True, port=5001)
