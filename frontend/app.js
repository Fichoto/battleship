const GRID_SIZE = 10;
const API_BASE = '/api';

let gameId = null;
let gameGrid = {};

document.addEventListener('DOMContentLoaded', () => {
    const newGameBtn = document.getElementById('newGameBtn');
    newGameBtn.addEventListener('click', startNewGame);
    
    renderGrid();
});

function renderGrid() {
    const gridContainer = document.getElementById('gameGrid');
    gridContainer.innerHTML = '';
    gameGrid = {};
    
    for (let row = 0; row < GRID_SIZE; row++) {
        for (let col = 0; col < GRID_SIZE; col++) {
            const cell = document.createElement('button');
            cell.className = 'cell';
            cell.textContent = '';
            cell.dataset.row = row;
            cell.dataset.col = col;
            cell.addEventListener('click', () => shootCell(row, col, cell));
            gridContainer.appendChild(cell);
            gameGrid[`${row},${col}`] = cell;
        }
    }
    
    disableAllCells();
}

function disableAllCells() {
    Object.values(gameGrid).forEach(cell => {
        cell.disabled = true;
        cell.classList.add('disabled');
    });
}

function enableAllCells() {
    Object.values(gameGrid).forEach(cell => {
        cell.disabled = false;
        cell.classList.remove('disabled');
    });
}

function startNewGame() {
    const newGameBtn = document.getElementById('newGameBtn');
    newGameBtn.disabled = true;
    
    fetch(`${API_BASE}/game/new`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        }
    })
    .then(response => {
        if (!response.ok) throw new Error('Failed to create game');
        return response.json();
    })
    .then(data => {
        gameId = data.game_id;
        document.getElementById('gameId').textContent = gameId.substring(0, 8) + '...';
        document.getElementById('shipsLeft').textContent = data.ships_total;
        document.getElementById('status').textContent = 'Active';
        document.getElementById('message').textContent = 'New game started!';
        document.getElementById('message').className = '';
        
        renderGrid();
        enableAllCells();
        newGameBtn.disabled = false;
    })
    .catch(error => {
        console.error('Error:', error);
        document.getElementById('message').textContent = 'Failed to create game';
        newGameBtn.disabled = false;
    });
}

function shootCell(row, col, cellElement) {
    if (!gameId) {
        document.getElementById('message').textContent = 'Start a new game first!';
        return;
    }
    
    if (cellElement.classList.contains('fired')) {
        return;
    }
    
    fetch(`${API_BASE}/game/${gameId}/shoot`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            row: row,
            col: col
        })
    })
    .then(response => {
        if (!response.ok) {
            if (response.status === 404) throw new Error('Game not found');
            if (response.status === 400) throw new Error('Invalid move');
            throw new Error('Server error');
        }
        return response.json();
    })
    .then(data => {
        const messageEl = document.getElementById('message');
        
        if (data.result === 'already_shot') {
            messageEl.textContent = 'Already shot this location!';
            messageEl.className = 'already';
            return;
        }
        
        if (data.result === 'hit') {
            cellElement.classList.add('hit');
            cellElement.textContent = 'H';
            messageEl.textContent = 'HIT!';
            messageEl.className = 'hit';
        } else if (data.result === 'miss') {
            cellElement.classList.add('miss');
            cellElement.textContent = 'M';
            messageEl.textContent = 'Miss...';
            messageEl.className = 'miss';
        } else if (data.result === 'sunk') {
            cellElement.classList.add('sunk');
            cellElement.textContent = 'S';
            messageEl.textContent = 'Ship SUNK!';
            messageEl.className = 'sunk';
        }
        
        cellElement.disabled = true;
        cellElement.classList.add('fired');
        
        document.getElementById('shipsLeft').textContent = data.ships_left;
        document.getElementById('status').textContent = data.status === 'won' ? 'WON' : 'Active';
        
        if (data.game_over) {
            disableAllCells();
            messageEl.textContent = 'Game Over! You Won!';
            messageEl.className = 'sunk';
        }
    })
    .catch(error => {
        console.error('Error:', error);
        document.getElementById('message').textContent = 'Shot failed: ' + error.message;
    });
}
