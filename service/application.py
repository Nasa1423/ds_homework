"""Сервер приложений: проверяет число и хранит историю в PostgreSQL."""
import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pg8000.dbapi

MAX_NUMBER = int(os.getenv('MAX_NUMBER', '1000000'))
APP_HOST = os.getenv('APP_HOST', '127.0.0.1')
APP_PORT = int(os.getenv('APP_PORT', '38081'))


def process_number(number):
    """Одна транзакция: проверка, запись и освобождение общей блокировки."""
    db = pg8000.dbapi.connect(
        host=os.getenv('DB_HOST', '127.0.0.1'),
        port=int(os.getenv('DB_PORT', '5432')),
        user=os.getenv('DB_USER', 'student'),
        password=os.getenv('DB_PASSWORD', ''),
        database=os.getenv('DB_NAME', 'student'),
        timeout=5,
    )
    try:
        cursor = db.cursor()
        cursor.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
        cursor.execute("SET LOCAL lock_timeout = '3s'")
        cursor.execute('SELECT id FROM processing_guard WHERE id=1 FOR UPDATE')
        if cursor.fetchone() is None:
            raise RuntimeError('Нет строки блокировки')
        cursor.execute('SELECT 1 FROM request_history WHERE number=%s LIMIT 1', (number,))
        if cursor.fetchone():
            outcome = 'DUPLICATE_NUMBER'
        else:
            cursor.execute('SELECT 1 FROM processed_numbers WHERE number=%s', (number + 1,))
            if cursor.fetchone():
                outcome = 'PREDECESSOR_OF_PROCESSED'
            else:
                cursor.execute('INSERT INTO processed_numbers VALUES (%s)', (number,))
                outcome = 'OK'
        cursor.execute('INSERT INTO request_history VALUES (%s, %s)', (number, outcome))
        db.commit()
        return outcome
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# HTTP-обвязка: чтение запроса и отправка JSON-ответа.
class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(6)

    def log_message(self, *args):
        pass

    def reply(self, status, data):
        body = json.dumps(data).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != '/increment':
            self.reply(404, {'error': 'NOT_FOUND'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            content_type = self.headers.get('Content-Type', '').split(';')[0].strip().lower()
            if self.headers.get('Transfer-Encoding') or not 0 < length <= 4096:
                raise ValueError('Размер запроса')
            if content_type != 'application/json':
                raise ValueError('Ожидается JSON')
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError('Неполный запрос')
            data = json.loads(raw.decode('utf-8'))
            number = data['number']
            if type(number) is not int or not 0 <= number <= MAX_NUMBER:
                raise ValueError('Число вне диапазона')
        except (ValueError, KeyError, TypeError, UnicodeError, OSError):
            self.reply(400, {'error': 'INVALID_INPUT'})
            return
        try:
            outcome = process_number(number)
        except Exception:
            self.reply(503, {'error': 'DATABASE_UNAVAILABLE'})
            return
        if outcome != 'OK':
            logging.error('%s number=%s', outcome, number)
            self.reply(409, {'error': outcome})
            return
        self.reply(200, {'result': number + 1})


if __name__ == '__main__':
    logging.basicConfig(filename=os.getenv('APP_LOG', 'application.log'), level=logging.ERROR)
    server = ThreadingHTTPServer((APP_HOST, APP_PORT), Handler)
    server.serve_forever()
