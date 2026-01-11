import json
import uuid
import os
import random
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, jsonify
from flask_cors import CORS
app = Flask(__name__)
CORS(app)

# Database configuration
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = int(os.getenv('DB_PORT', 5432))
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'postgres')
DB_NAME = os.getenv('DB_NAME', 'battleship')

GRID_SIZE = 10
SHIP_LENGTHS = [5, 4, 3, 3, 2]


def get_db_connection():
    """Create and return a database connection."""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME
        )
        return conn
    except psycopg2.OperationalError as e:
        raise Exception(f"Database connection failed: {str(e)}")


def init_db():
    """Initialize database tables on startup."""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS games (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                board JSONB NOT NULL,
                shots JSONB NOT NULL DEFAULT '{}',
                ships_left INTEGER NOT NULL DEFAULT 5,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """)
        
        conn.commit()
        cur.close()
    except Exception as e:
        print(f"Database initialization error: {str(e)}")
    finally:
        if conn:
            conn.close()


def generate_board():
    """Generate a random board with ships placed."""
    board = [[None for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]
    ship_id = 0
    
    for ship_length in SHIP_LENGTHS:
        placed = False
        while not placed:
            orientation = random.choice(['h', 'v'])
            if orientation == 'h':
                row = random.randint(0, GRID_SIZE - 1)
                col = random.randint(0, GRID_SIZE - ship_length)
                if all(board[row][col + i] is None for i in range(ship_length)):
                    for i in range(ship_length):
                        board[row][col + i] = ship_id
                    placed = True
            else:
                row = random.randint(0, GRID_SIZE - ship_length)
                col = random.randint(0, GRID_SIZE - 1)
                if all(board[row + i][col] is None for i in range(ship_length)):
                    for i in range(ship_length):
                        board[row + i][col] = ship_id
                    placed = True
        
        ship_id += 1
    
    return board


def get_game(game_id):
    """Retrieve a game from database."""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT * FROM games WHERE id = %s", (game_id,))
        game = cur.fetchone()
        cur.close()
        return game
    except Exception as e:
        raise Exception(f"Error retrieving game: {str(e)}")
    finally:
        if conn:
            conn.close()


def save_game(game):
    """Save or update a game in database."""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("""
            UPDATE games 
            SET board = %s, shots = %s, ships_left = %s, status = %s
            WHERE id = %s
        """, (
            json.dumps(game['board']),
            json.dumps(game['shots']),
            game['ships_left'],
            game['status'],
            game['id']
        ))
        
        conn.commit()
        cur.close()
    except Exception as e:
        raise Exception(f"Error saving game: {str(e)}")
    finally:
        if conn:
            conn.close()


@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok"}), 200


@app.route('/api/game/new', methods=['POST'])
def new_game():
    """Create a new game."""
    conn = None
    try:
        board = generate_board()
        game_id = str(uuid.uuid4())
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO games (id, board, shots, ships_left, status)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            game_id,
            json.dumps(board),
            json.dumps({}),
            len(SHIP_LENGTHS),
            'active'
        ))
        
        conn.commit()
        cur.close()
        
        return jsonify({
            "game_id": game_id,
            "grid_size": GRID_SIZE,
            "ships_total": len(SHIP_LENGTHS)
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/game/<game_id>', methods=['GET'])
def get_game_state(game_id):
    """Get public game state (shots, ships_left, status)."""
    try:
        game = get_game(game_id)
        if not game:
            return jsonify({"error": "Game not found"}), 404
        
        return jsonify({
            "game_id": game_id,
            "shots": game['shots'],
            "ships_left": game['ships_left'],
            "status": game['status'],
            "game_over": game['status'] != 'active'
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/game/<game_id>/shoot', methods=['POST'])
def shoot(game_id):
    """Process a shot in the game."""
    try:
        game = get_game(game_id)
        if not game:
            return jsonify({"error": "Game not found"}), 404
        
        if game['status'] != 'active':
            return jsonify({"error": "Game is not active"}), 400
        
        data = request.get_json()
        if not data or 'row' not in data or 'col' not in data:
            return jsonify({"error": "Missing row or col in request"}), 400
        
        row = int(data['row'])
        col = int(data['col'])
        
        if row < 0 or row >= GRID_SIZE or col < 0 or col >= GRID_SIZE:
            return jsonify({"error": "Invalid row or col"}), 400
        
        shot_key = f"{row},{col}"
        board = game['board']
        shots = game['shots']
        
        if shot_key in shots:
            return jsonify({
                "result": "already_shot",
                "ships_left": game['ships_left'],
                "game_over": False,
                "status": game['status']
            }), 200
        
        cell = board[row][col]
        result = "miss"
        
        if cell is not None:
            result = "hit"
            shots[shot_key] = "hit"
            
            ship_cells = [(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE) 
                         if board[r][c] == cell]
            
            hit_cells = [f"{r},{c}" for r, c in ship_cells if f"{r},{c}" in shots and shots[f"{r},{c}"] == "hit"]
            
            if len(hit_cells) == len(ship_cells):
                result = "sunk"
                game['ships_left'] -= 1
                if game['ships_left'] == 0:
                    game['status'] = 'won'
        else:
            shots[shot_key] = "miss"
        
        game['shots'] = shots
        save_game(game)
        
        return jsonify({
            "result": result,
            "ships_left": game['ships_left'],
            "game_over": game['status'] != 'active',
            "status": game['status']
        }), 200
    except ValueError:
        return jsonify({"error": "Invalid row or col format"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.before_request
def before_request():
    """Initialize database on first request."""
    if not hasattr(app, 'db_initialized'):
        init_db()
        app.db_initialized = True


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
