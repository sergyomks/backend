from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_cors import CORS
import pusher
import mysql.connector
from mysql.connector import Error
from datetime import datetime
import os

app = Flask(__name__)
CORS(app)

# Configuración de Pusher - REEMPLAZA CON TUS CREDENCIALES
pusher_client = pusher.Pusher(
    app_id='2068509',
    key='7efdd9d7e3e5057921f4',  # Tu key de Pusher
    secret='c15e340a1ec6da70b58a',
    cluster='us2',  # Tu cluster
    ssl=True
)

# Configuración de MySQL - Usa variables de entorno o valores por defecto
MYSQL_CONFIG = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', ''),
    'database': os.getenv('MYSQL_DATABASE', 'mensaje_db')
}

def get_db_connection():
    """Obtener conexión a MySQL"""
    try:
        connection = mysql.connector.connect(**MYSQL_CONFIG)
        return connection
    except Error as e:
        print(f"Error al conectar a MySQL: {e}")
        return None

def init_database():
    """Inicializar la base de datos y crear tabla si no existe"""
    connection = get_db_connection()
    if not connection:
        print("⚠️ No se pudo conectar a MySQL. Verifica las credenciales.")
        return False
    
    try:
        cursor = connection.cursor()
        # Crear base de datos si no existe
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {MYSQL_CONFIG['database']}")
        cursor.execute(f"USE {MYSQL_CONFIG['database']}")
        
        # Crear tabla de mensajes
        create_table_query = """
        CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(100) NOT NULL,
            message TEXT NOT NULL,
            timestamp VARCHAR(20) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
        cursor.execute(create_table_query)
        connection.commit()
        print("✅ Base de datos y tabla inicializadas correctamente")
        return True
    except Error as e:
        print(f"Error al inicializar la base de datos: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/')
def index():
    # Servir el index.html ubicado en ../frontend
    return send_from_directory('../frontend', 'index.html')

@app.route('/send_message', methods=['POST'])
def send_message():
    try:
        data = request.get_json()
        username = data.get('username')
        message = data.get('message')
        
        if not username or not message:
            return jsonify({'error': 'Username y mensaje son requeridos'}), 400
        
        # Crear objeto mensaje con estructura unificada
        timestamp = datetime.now().strftime('%H:%M:%S')
        message_data = {
            'username': username,
            'message': message,
            'timestamp': timestamp
        }
        
        # Guardar mensaje en MySQL
        connection = get_db_connection()
        if connection:
            try:
                cursor = connection.cursor()
                insert_query = """
                INSERT INTO messages (username, message, timestamp)
                VALUES (%s, %s, %s)
                """
                cursor.execute(insert_query, (username, message, timestamp))
                connection.commit()
                cursor.close()
                connection.close()
            except Error as e:
                print(f"Error al guardar en MySQL: {e}")
        
        # Enviar mensaje a través de Pusher
        pusher_client.trigger('my-channel', 'my-event', message_data)
        
        return jsonify({'status': 'success', 'message': message_data})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/get_messages', methods=['GET'])
def get_messages():
    connection = get_db_connection()
    if not connection:
        return jsonify({'messages': []})
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT username, message, timestamp 
            FROM messages 
            ORDER BY created_at ASC
        """)
        messages = cursor.fetchall()
        cursor.close()
        connection.close()
        return jsonify({'messages': messages})
    except Error as e:
        print(f"Error al obtener mensajes: {e}")
        return jsonify({'messages': []})

if __name__ == '__main__':
    # Inicializar la base de datos al iniciar
    init_database()
    app.run(debug=True, host='0.0.0.0', port=5001)
